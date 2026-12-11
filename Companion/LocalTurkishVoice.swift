// iPhone-only foundation. The watch never loads speech models.
import AVFAudio
import CoreML
import FluidAudio
import Foundation
import MossTTSNano
import WhisperKit

@MainActor final class MasalLocalTurkishVoice {
    enum Failure: LocalizedError {
        case busy, notPrepared, emptySpeech, invalidAudio
        var errorDescription: String? {
            switch self {
            case .busy: return "Önceki konuşma hâlâ işleniyor."
            case .emptySpeech: return "Konuşma anlaşılamadı."
            case .notPrepared: return "Önce iPhone’da Türkçe konuşma modelini hazırla."
            case .invalidAudio: return "Ses hazırlanamadı."
            }
        }
    }

    private let model = "openai_whisper-small"
    private var recognizer: WhisperKit?
    private var isTranscribing = false

    // Explicit setup only. No utterance is part of this model download.
    func prepare() async throws {
        guard !isTranscribing else { throw Failure.busy }
        isTranscribing = true
        defer { isTranscribing = false }
        if recognizer == nil {
            recognizer = try await WhisperKit(.init(
                model: model, verbose: false, prewarm: false, load: true, download: true
            ))
        }
    }

    func transcribe(_ wav: Data) async throws -> String {
        guard !isTranscribing else { throw Failure.busy }
        guard wav.count > 44, wav.count <= 640_100,
              let format = AVAudioFormat(standardFormatWithSampleRate: 16_000, channels: 1)
        else { throw Failure.invalidAudio }
        let pcm = try MasalWAV.decode(wav, output: format)
        guard let channel = pcm.floatChannelData?[0] else { throw Failure.invalidAudio }
        let samples = Array(UnsafeBufferPointer(start: channel, count: Int(pcm.frameLength)))
        isTranscribing = true
        defer { isTranscribing = false }
        // No setup or network fallback can be reached from the audio path.
        guard let engine = recognizer else { throw Failure.notPrepared }
        try Task.checkCancellation()
        let results: [TranscriptionResult] = try await engine.transcribe(audioArray: samples,
            decodeOptions: .init(task: .transcribe, language: "tr", temperatureFallbackCount: 0,
                                 detectLanguage: false, skipSpecialTokens: true, withoutTimestamps: true))
        try Task.checkCancellation()
        let text = results.map(\.text).joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { throw Failure.emptySpeech }
        return text
    }
}

@MainActor final class MasalCloudVoicePreview {
    enum Failure: Error { case badResponse, empty, unavailableVoice, invalidAudio }
    static let enabled = ProcessInfo.processInfo.arguments.contains("--masal-cloud-preview")
    private let local = MasalLocalTurkishVoice()
    private var moss: MossTTSNanoModel?

    func prepare() async throws { try await local.prepare() }

    // Provisioning is explicit: no downloads or external TTS calls in a turn.
    private func fallbackModel() throws -> MossTTSNanoModel? {
        if let moss { return moss }
        guard let url = MasalLocalModel.path(argument: "--masal-moss-model", resource: "MossNano", suffix: nil)
        else { return nil }
        let loaded = try MossTTSNanoModel(modelDirectory: url)
        moss = loaded
        return loaded
    }

    private func renderSpeech(_ text: String) async throws -> Data {
        do {
            return try await Self.synthesize(text)
        } catch {
            try Task.checkCancellation()
            if error is CancellationError { throw error }
            guard let model = try fallbackModel() else { throw error }
            return try await Self.synthesizeMoss(text, with: model)
        }
    }

    private static func synthesizeMoss(_ text: String, with model: MossTTSNanoModel) async throws -> Data {
        var pcm: [Int16] = []
        var receivedEnd = false
        // No reference recording: built-in voice only, no cloning.
        for try await chunk in model.synthesizeStream(text: text) {
            try Task.checkCancellation()
            if chunk.isFinal { receivedEnd = true; break }
            let mono = chunk.mono
            guard !mono.isEmpty, mono.count % 3 == 0,
                  pcm.count + mono.count / 3 <= 45 * 16_000 else { throw Failure.invalidAudio }
            // 48kHz stereo -> mono -> 16kHz. A simple anti-alias average for each group of 3.
            for i in stride(from: 0, to: mono.count, by: 3) {
                let v = (mono[i] + mono[i + 1] + mono[i + 2]) / 3
                guard v.isFinite else { throw Failure.invalidAudio }
                pcm.append(Int16((max(-1, min(1, v)) * 32767).rounded()))
            }
        }
        try Task.checkCancellation()
        guard receivedEnd, !pcm.isEmpty else { throw Failure.invalidAudio }
        return MasalWAV.encode(pcm[...])
    }

    func reply(to wav: Data, endpoint: URL, credential: String) async throws -> MasalVoiceReply {
        let text = try await local.transcribe(wav)
        var request = URLRequest(url: endpoint.appendingPathComponent("v2").appendingPathComponent("reply"))
        request.httpMethod = "POST"
        request.timeoutInterval = 45
        request.setValue("Bearer " + credential, forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: ["text": text])
        let session = URLSession(configuration: .ephemeral, delegate: MasalPreviewNoRedirect(), delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        let (bytes, response) = try await session.bytes(for: request)
        guard let response = response as? HTTPURLResponse, response.statusCode == 200,
              response.mimeType == "text/event-stream" else { throw Failure.badResponse }

        var answer = ""
        var complete = false
        for try await line in bytes.lines {
            try Task.checkCancellation()
            guard line.hasPrefix("data: "), line.utf8.count < 16_384,
                  let parsed = try? JSONDecoder().decode(Event.self, from: Data(line.dropFirst(6).utf8)) else { continue }
            if parsed.type == "error" { throw Failure.badResponse }
            if parsed.type == "message_stop" { complete = true; break }
            if parsed.type == "content_block_delta", parsed.delta?.type == "text_delta" {
                answer += parsed.delta?.text ?? ""
                guard answer.utf8.count <= 8_000 else { throw Failure.badResponse }
            }
        }
        guard complete else { throw Failure.badResponse }
        let parsed = Self.message(answer)
        guard !parsed.text.isEmpty else { throw Failure.empty }
        let speech = try await renderSpeech(parsed.text)
        // First wiring only: audio + expression. No fabricated lip timing or video.
        return MasalVoiceReply(text: parsed.text, expression: parsed.expression,
            audioWav: speech.base64EncodedString(), visemes: [], action: nil)
    }

    private struct Event: Decodable {
        struct Delta: Decodable { let type: String; let text: String? }
        let type: String
        let delta: Delta?
    }

    private static func message(_ raw: String) -> (text: String, expression: String) {
        let lines = raw.trimmingCharacters(in: .whitespacesAndNewlines).split(
            separator: "\n", maxSplits: 1, omittingEmptySubsequences: false)
        guard let header = lines.first, header.hasPrefix("MIMIK:") else {
            return (raw.trimmingCharacters(in: .whitespacesAndNewlines), "neutral")
        }
        let label = header.dropFirst(6).trimmingCharacters(in: .whitespacesAndNewlines)
        let map = ["neşeli": "joy", "empatik": "concern", "ciddi": "serious", "şaşkın": "surprise"]
        let text = lines.count > 1 ? lines[1].trimmingCharacters(in: .whitespacesAndNewlines) : ""
        return (text, map[label] ?? "neutral")
    }

    private struct PCMChunk: Sendable { let rate: Double; let samples: [Float] }
    private static func synthesize(_ text: String) async throws -> Data {
        let voice = AVSpeechSynthesisVoice(language: "tr-TR")
        guard let voice, voice.language.lowercased().hasPrefix("tr") else { throw Failure.unavailableVoice }
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = voice
        let synthesizer = AVSpeechSynthesizer()
        let stream = AsyncThrowingStream<PCMChunk, Error> { continuation in
            synthesizer.write(utterance) { source in
                guard let pcm = source as? AVAudioPCMBuffer else {
                    continuation.finish(throwing: Failure.invalidAudio); return
                }
                let n = Int(pcm.frameLength)
                guard n > 0 else { continuation.finish(); return }
                guard pcm.format.channelCount == 1 else {
                    continuation.finish(throwing: Failure.invalidAudio); return
                }
                let samples: [Float]
                if let ptr = pcm.floatChannelData?[0] {
                    samples = Array(UnsafeBufferPointer(start: ptr, count: n))
                } else if let ptr = pcm.int16ChannelData?[0] {
                    samples = (0..<n).map { Float(ptr[$0]) / 32768 }
                } else {
                    continuation.finish(throwing: Failure.invalidAudio); return
                }
                continuation.yield(PCMChunk(rate: pcm.format.sampleRate, samples: samples))
            }
        }
        defer { if synthesizer.isSpeaking { synthesizer.stopSpeaking(at: .immediate) } }
        var samples = [Float]()
        var sampleRate: Double?
        for try await chunk in stream {
            try Task.checkCancellation()
            guard (8_000...48_000).contains(chunk.rate), sampleRate == nil || chunk.rate == sampleRate,
                  samples.count + chunk.samples.count <= Int(chunk.rate * 45) else { throw Failure.invalidAudio }
            sampleRate = chunk.rate
            samples += chunk.samples
        }
        try Task.checkCancellation()
        guard let sampleRate, samples.count > 1 else { throw Failure.invalidAudio }
        let count = Int(Double(samples.count) * 16_000 / sampleRate)
        let pcm: [Int16] = (0..<count).map { i in
            let x = min(Double(samples.count - 1), Double(i) * sampleRate / 16_000)
            let a = Int(x), b = min(samples.count - 1, a + 1)
            let v = samples[a] + Float(x - Double(a)) * (samples[b] - samples[a])
            return Int16((max(-1, min(1, v.isFinite ? v : 0)) * 32767).rounded())
        }
        return MasalWAV.encode(pcm[...])
    }
}

private final class MasalPreviewNoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

/// Paths refer to prepared resources inside the app or explicit developer-supplied local assets.
private enum MasalLocalModel {
    static func path(argument: String, resource: String, suffix: String?) -> URL? {
        let arguments = ProcessInfo.processInfo.arguments
        if let index = arguments.firstIndex(of: argument), index + 1 < arguments.count,
           arguments[index + 1].hasPrefix("/") {
            return URL(fileURLWithPath: arguments[index + 1])
        }
        return Bundle.main.url(forResource: resource, withExtension: suffix)
    }
}

/// Processes one ordered Silero window at a time. Nothing is uploaded or run on the watch.
@MainActor final class MasalLocalVAD {
    private let model: VadManager
    private var state = VadStreamState.initial()
    private var pending: [Int16] = []
    private var inFlight: [Int16] = []
    private var runner: Task<Void, Never>?
    private var valid = true
    private static let window = VadManager.chunkSize
    private static let backlogLimit = 4 * window
    private enum Failure: Error { case invalidProbability }

    static func prepare() async throws -> MasalLocalVAD? {
        guard let url = MasalLocalModel.path(argument: "--masal-silero-model", resource: "silero-vad", suffix: "mlmodelc")
        else { return nil }
        let options = MLModelConfiguration()
        options.computeUnits = .cpuOnly
        let loaded = try await MLModel.load(contentsOf: url, configuration: options)
        return MasalLocalVAD(model: VadManager(vadModel: loaded))
    }

    private init(model: VadManager) { self.model = model }

    func submit(_ pcm: [Int16], deliver: @escaping @MainActor ([Int16], Float?) -> Void,
                restore: @escaping @MainActor ([Int16]) -> Void) {
        guard valid else { return }
        if pending.count + pcm.count > Self.backlogLimit {
            // Fail over even if inference is still awaiting an OS callback.
            let outstanding = inFlight + pending + pcm
            stop()
            restore(outstanding)
            return
        }
        pending += pcm
        guard runner == nil, pending.count >= Self.window else { return }
        runner = Task { [weak self] in
            guard let self else { return }
            defer { self.runner = nil }
            var current: [Int16] = []
            do {
                while self.valid && self.pending.count >= Self.window {
                    current = Array(self.pending.prefix(Self.window))
                    self.pending.removeFirst(Self.window)
                    self.inFlight = current
                    let normalized = current.map { Float($0) / 32768 }
                    let result = try await self.model.processStreamingChunk(normalized, state: self.state)
                    try Task.checkCancellation()
                    guard self.valid else { return }
                    guard result.probability.isFinite, (0...1).contains(result.probability) else {
                        throw Failure.invalidProbability
                    }
                    self.state = result.state
                    self.inFlight.removeAll(keepingCapacity: true)
                    deliver(current, result.probability)
                    current.removeAll(keepingCapacity: true)
                }
            } catch {
                guard !Task.isCancelled, self.valid else { return }
                self.valid = false
                current += self.pending
                self.pending.removeAll()
                self.inFlight.removeAll()
                restore(current)
            }
        }
    }

    func stop() {
        valid = false
        pending.removeAll()
        inFlight.removeAll()
        runner?.cancel()
    }
}

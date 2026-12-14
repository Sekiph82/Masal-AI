import AVFAudio
import Foundation

/// Maintained solely by the input tap; no main-thread allocation or lock in the PCM math.
private final class MicResampler: @unchecked Sendable {
    private let step: Double
    private var previous: Float?
    private var untilNext = 0.0

    init(rate: Double) { step = rate / 16_000 }

    func samples(_ buffer: AVAudioPCMBuffer) -> [Int16] {
        guard let channel = buffer.floatChannelData else { return [] }
        let frames = Int(buffer.frameLength)
        let channels = Int(buffer.format.channelCount)
        guard channels > 0, frames > 0 else { return [] }
        var result = [Int16]()
        result.reserveCapacity(Int(Double(frames) / step) + 2)
        func emit(_ raw: Float) {
            let bounded = raw.isFinite ? max(-1, min(1, raw)) : 0
            result.append(Int16((bounded * 32767).rounded()))
        }
        for i in 0..<frames {
            var x: Float = 0
            for c in 0..<channels {
                x += buffer.format.isInterleaved ? channel[0][i * channels + c] : channel[c][i]
            }
            x /= Float(channels)
            if let prior = previous {
                while untilNext <= 1 {
                    emit(prior + (x - prior) * Float(untilNext))
                    untilNext += step
                }
                untilNext -= 1
            } else {
                emit(x)
                untilNext = step
            }
            previous = x
        }
        return result
    }
}

struct MasalSpeechGate {
    enum Event { case none, began, complete(Data) }
    #if os(watchOS)
    /// Half the phone's level: the watch microphone has no automatic gain without voice processing.
    static let floor = 0.0065
    #else
    static let floor = 0.013
    #endif
    private let preRoll = 4_000 // 250 ms @ 16k.
    private var leading = [Int16]()
    private var speech = [Int16]()
    private var hot = 0
    private var quiet = 0
    private var active = false

    mutating func accept(_ pcm: [Int16], speaking: Bool, voiceProbability: Float? = nil) -> Event {
        guard !pcm.isEmpty else { return .none }
        let sum = pcm.reduce(0.0) { total, value in
            let v = Double(value) / 32768.0
            return total + v * v
        }
        let loud: Bool
        if let voiceProbability {
            loud = voiceProbability >= (active ? 0.35 : (speaking ? 0.70 : 0.55))
        } else {
            loud = sqrt(sum / Double(pcm.count)) >= (speaking ? 0.024 : Self.floor)
        }
        if !active {
            leading.append(contentsOf: pcm)
            // Retain the 250 ms *before* a full neural window as well.
            let historyLimit = preRoll + (voiceProbability == nil ? 0 : pcm.count)
            if leading.count > historyLimit { leading.removeFirst(leading.count - historyLimit) }
            hot = loud ? hot + pcm.count : 0
            if hot >= 2_080 {
                active = true
                speech = leading
                leading.removeAll(keepingCapacity: true)
                quiet = 0
                return .began
            }
            return .none
        }
        speech.append(contentsOf: pcm)
        quiet = loud ? 0 : quiet + pcm.count
        if quiet >= 11_520 || speech.count >= 297_600 {
            let end = min(297_600, speech.count - max(0, quiet - 2_080))
            let body = MasalWAV.encode(speech.prefix(end))
            self = MasalSpeechGate()
            return .complete(body)
        }
        return .none
    }
}

enum MasalWAV {
    static func encode(_ pcm: ArraySlice<Int16>) -> Data {
        var data = Data()
        data.reserveCapacity(44 + pcm.count * 2)
        func word<T: FixedWidthInteger>(_ inValue: T) {
            var v = inValue.littleEndian
            withUnsafeBytes(of: &v) { data.append(contentsOf: $0) }
        }
        data.append(contentsOf: "RIFF".utf8)
        word(UInt32(36 + pcm.count * 2))
        data.append(contentsOf: "WAVEfmt ".utf8)
        word(UInt32(16))
        word(UInt16(1))
        word(UInt16(1))
        word(UInt32(16_000))
        word(UInt32(32_000))
        word(UInt16(2))
        word(UInt16(16))
        data.append(contentsOf: "data".utf8)
        word(UInt32(pcm.count * 2))
        for v in pcm { word(v) }
        return data
    }

    enum Failure: Error { case malformed }

    static func decode(_ data: Data, output: AVAudioFormat) throws -> AVAudioPCMBuffer {
        let bytes = [UInt8](data)
        func tag(_ offset: Int, _ name: String) -> Bool {
            guard offset + 4 <= bytes.count else { return false }
            return bytes[offset..<offset + 4].elementsEqual(name.utf8)
        }
        func w16(_ at: Int) -> Int { Int(bytes[at]) | Int(bytes[at + 1]) << 8 }
        func w32(_ at: Int) -> Int { w16(at) | w16(at + 2) << 16 }
        guard bytes.count >= 44, tag(0, "RIFF"), tag(8, "WAVE"), w32(4) == bytes.count - 8 else {
            throw Failure.malformed
        }
        var p = 12
        var rate = 0
        var pcm: Range<Int>?
        while p + 8 <= bytes.count {
            let n = w32(p + 4)
            let start = p + 8
            guard n <= bytes.count - start else { throw Failure.malformed }
            if tag(p, "fmt ") {
                guard n >= 16, w16(start) == 1, w16(start + 2) == 1, w16(start + 14) == 16 else { throw Failure.malformed }
                rate = w32(start + 4)
            } else if tag(p, "data") {
                guard pcm == nil, n % 2 == 0 else { throw Failure.malformed }
                pcm = start..<start + n
            }
            p = start + n + (n & 1)
        }
        guard let pcm, (8_000...48_000).contains(rate),
              pcm.count >= 2, pcm.count <= 2 * 45 * rate else { throw Failure.malformed }
        let samples = pcm.count / 2
        let frameCount = Int((Double(samples) * output.sampleRate / Double(rate)).rounded())
        guard frameCount > 0,
              let buffer = AVAudioPCMBuffer(pcmFormat: output, frameCapacity: AVAudioFrameCount(frameCount)),
              let out = buffer.floatChannelData else { throw Failure.malformed }
        buffer.frameLength = AVAudioFrameCount(frameCount)
        func value(_ idx: Int) -> Float { Float(Int16(bitPattern: UInt16(w16(pcm.lowerBound + 2 * idx)))) / 32768 }
        for i in 0..<frameCount {
            let x = min(Double(samples - 1), Double(i) * Double(rate) / output.sampleRate)
            let a = Int(x)
            let ratio = Float(x - Double(a))
            let first = value(a)
            out[0][i] = first + (value(min(a + 1, samples - 1)) - first) * ratio
        }
        return buffer
    }
}

@MainActor final class MasalVoiceAudio {
    enum Failure: Error { case inputUnavailable, playbackUnavailable }
    private var engine: AVAudioEngine?
    private var playback: AVAudioPlayerNode?
    // Expression clip sounds (laugh, yawn...) play beside speech through the same
    // voice-processed engine, so echo cancellation also covers them.
    private var effects: AVAudioPlayerNode?
    private var effectToken = UUID()
    private(set) var effectPlaying = false
    private var playbackFormat: AVAudioFormat?
    private var ownsSession = false
    private var queued = MasalQueuedAudio()
    // iOS may stop the engine right after start (voice processing / route change).
    // Without a restart the microphone stays dead and replies cannot play.
    private var onInput: (@MainActor ([Int16]) -> Void)?
    private var configObserver: NSObjectProtocol?
    private var recoveries: [Date] = []

    var isPlaying: Bool { playback?.isPlaying ?? false }
    var elapsed: Double? {
        guard let playback, playback.isPlaying,
              let render = playback.lastRenderTime, let clock = playback.playerTime(forNodeTime: render),
              clock.sampleRate > 0 else { return nil }
        return max(0, Double(clock.sampleTime) / clock.sampleRate)
    }

    func start(input: @escaping @MainActor ([Int16]) -> Void) throws {
        stop()
        onInput = input
        let session = AVAudioSession.sharedInstance()
        #if os(iOS)
        try session.setCategory(.playAndRecord, mode: .voiceChat, options: [.defaultToSpeaker])
        #else
        // watchOS: no .voiceChat. Its voice processor crashed the watch's audiomxd
        // (EXC_BAD_ACCESS in VoiceProcessor) and the watch rebooted.
        try session.setCategory(.playAndRecord, mode: .default, options: [])
        #endif
        try session.setActive(true)
        ownsSession = true
        do {
            let engine = AVAudioEngine()
            let node = engine.inputNode
            #if os(watchOS)
            // No echo canceller on the watch (see above); MasalConversation ignores the
            // microphone while Masal is speaking, so there is no barge-in there.
            #else
            // Don't silently fall back to echo-driven false interruptions.
            try node.setVoiceProcessingEnabled(true)
            #endif
            let inputFormat = node.outputFormat(forBus: 0)
            guard inputFormat.sampleRate >= 8_000, inputFormat.channelCount > 0,
                  inputFormat.commonFormat == .pcmFormatFloat32,
                  let playbackFormat = AVAudioFormat(standardFormatWithSampleRate: 24_000, channels: 1)
            else { throw Failure.inputUnavailable }
            let playback = AVAudioPlayerNode()
            engine.attach(playback)
            engine.connect(playback, to: engine.mainMixerNode, format: playbackFormat)
            let effects = AVAudioPlayerNode()
            engine.attach(effects)
            engine.connect(effects, to: engine.mainMixerNode, format: playbackFormat)
            self.effects = effects
            let resampler = MicResampler(rate: inputFormat.sampleRate)
            node.installTap(onBus: 0, bufferSize: 1_024, format: nil) { buffer, _ in
                let ready = resampler.samples(buffer)
                if !ready.isEmpty {
                    DispatchQueue.main.async { input(ready) }
                }
            }
            self.engine = engine
            self.playback = playback
            self.playbackFormat = playbackFormat
            engine.prepare()
            try engine.start()
            configObserver = NotificationCenter.default.addObserver(
                forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main
            ) { [weak self] _ in
                Task { @MainActor in self?.recoverEngine() }
            }
        } catch {
            stop()
            throw error
        }
    }

    func play(_ bytes: Data, finished: @escaping @MainActor () -> Void) throws {
        guard let playback, let playbackFormat, engine?.isRunning == true else { throw Failure.playbackUnavailable }
        let buffer = try MasalWAV.decode(bytes, output: playbackFormat)
        stopSpeech()
        playback.scheduleBuffer(buffer, at: nil, options: [], completionCallbackType: .dataPlayedBack) { _ in
            DispatchQueue.main.async { finished() }
        }
        playback.play()
    }

    /// Plays one clip sound (24 kHz mono WAV); a new sound or stopEffect() replaces it.
    func playEffect(_ bytes: Data) throws {
        guard let effects, let playbackFormat, engine?.isRunning == true else { throw Failure.playbackUnavailable }
        let buffer = try MasalWAV.decode(bytes, output: playbackFormat)
        stopEffect()
        let token = UUID()
        effectToken = token
        effectPlaying = true
        effects.scheduleBuffer(buffer, at: nil, options: [], completionCallbackType: .dataPlayedBack) { _ in
            DispatchQueue.main.async { [weak self] in
                if self?.effectToken == token { self?.effectPlaying = false }
            }
        }
        effects.play()
    }

    func stopEffect() {
        effectToken = UUID()
        effectPlaying = false
        effects?.stop()
    }

    func beginQueuedReply() -> UUID {
        stopSpeech()
        return queued.begin()
    }

    func enqueueQueued(_ bytes: Data, id: UUID) async throws {
        try await waitForQueue(id: id, until: { $0.hasCapacity })
        guard let playback, let playbackFormat, engine?.isRunning == true else { throw Failure.playbackUnavailable }
        let buffer = try MasalWAV.decode(bytes, output: playbackFormat)
        guard let token = queued.reserve(id) else { throw CancellationError() }
        playback.scheduleBuffer(buffer, at: nil, options: [], completionCallbackType: .dataPlayedBack) { [weak self] _ in
            DispatchQueue.main.async { self?.queued.complete(token) }
        }
        if !playback.isPlaying { playback.play() }
    }

    func drainQueued(id: UUID) async throws {
        try await waitForQueue(id: id, until: { $0.isEmpty })
        stopSpeech()
    }

    private func waitForQueue(id: UUID, until ready: (MasalQueuedAudio) -> Bool) async throws {
        let clock = ContinuousClock()
        let cutoff = clock.now.advanced(by: .seconds(50))
        while true {
            try Task.checkCancellation()
            guard queued.epoch == id else { throw CancellationError() }
            guard engine?.isRunning == true, clock.now < cutoff else { throw Failure.playbackUnavailable }
            if ready(queued) { return }
            try await Task.sleep(nanoseconds: 10_000_000)
        }
    }

    func stopSpeech() {
        queued.reset()
        playback?.stop()
    }

    private func recoverEngine() {
        guard let engine, !engine.isRunning, let input = onInput else { return }
        let now = Date()
        recoveries = recoveries.filter { now.timeIntervalSince($0) < 10 } + [now]
        guard recoveries.count <= 3 else { return }
        do { try engine.start() } catch {
            // Rebuild the graph; keep the callback so listening resumes.
            try? start(input: input)
        }
    }

    func stop() {
        if let configObserver { NotificationCenter.default.removeObserver(configObserver) }
        configObserver = nil
        stopSpeech()
        stopEffect()
        if let engine {
            engine.inputNode.removeTap(onBus: 0)
            engine.stop()
        }
        engine = nil
        playback = nil
        effects = nil
        playbackFormat = nil
        if ownsSession {
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            ownsSession = false
        }
    }
}

import AVFoundation
import Foundation

/// Apple Turkish voice rendered to 16 kHz WAV on this device (iPhone and Apple Watch); no network.
/// Used for device-local answers such as calendar and Loop glucose, which must not leave the device.
enum MasalLocalSpeech {
    enum Failure: Error { case unavailableVoice, invalidAudio }

    private struct PCMChunk: Sendable { let rate: Double; let samples: [Float] }
    static func wav(_ text: String) async throws -> Data {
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

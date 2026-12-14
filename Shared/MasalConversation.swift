import AVFAudio
#if os(iOS)
import AVFoundation
import CoreImage
#endif
import Combine
import Foundation
import SwiftUI
#if os(iOS)
import UIKit
#else
import WatchKit
#endif

@MainActor final class MasalConversation: ObservableObject {
    enum Phase: Equatable { case inactive, permission, listening, thinking, speaking, stopped }
    @Published private(set) var phase: Phase = .inactive
    @Published private(set) var fault = ""
    @Published private(set) var expression = "neutral"
    /// Seconds of reply audio played so far, the clock the talking face follows.
    var speechElapsed: Double? { audio.elapsed }
    /// The DH_live talking face as JPEG frames, arriving from the server while the reply plays.
    private(set) var talkingFrames: [Data] = []
    private(set) var talkingFps = 25.0
    private(set) var talkingID = UUID()
    private var talkingFetch: Task<Void, Never>?
    private let audio = MasalVoiceAudio()
    private let generation = MasalReplyGeneration()
    #if os(iOS)
    private var neuralVAD: MasalLocalVAD?
    private let cloudPreview = MasalCloudVoicePreview.enabled ? MasalCloudVoicePreview() : nil
    private let calendarReader = MasalCalendarReader()
    #endif
    #if canImport(HealthKit)
    private let glucoseReader = MasalGlucoseReader()
    #endif
    private var microphone = MasalSpeechGate()
    #if os(watchOS)
    /// Microphone loudness (RMS, 0...1) for the watch's small level bar, about 10 times a second.
    @Published private(set) var micLevel: Double = 0
    private var levelTick = 0

    private func showLevel(_ pcm: [Int16]) {
        levelTick += 1
        guard levelTick % 4 == 0, !pcm.isEmpty else { return }
        let sum = pcm.reduce(0.0) { total, value in
            let v = Double(value) / 32768.0
            return total + v * v
        }
        micLevel = sqrt(sum / Double(pcm.count))
    }
    #endif
    private var transport: MasalVoiceTransport?
    private var configuration: MasalPrivateConfiguration?
    private var incoming: Task<Void, Never>?
    private var permission: Task<Void, Never>?
    private var captureID = UUID()
    private var hasGreeted = false
    private var active = false
    private var cues = [MasalVoiceReply.Viseme]()
    private var cueIndex = 0
    private var lastCueClock = 0.0
    private var audioRelease = Date.distantPast
    private(set) var phaseStart = Date()
    private(set) var waitingForOpening = false

    func open(_ config: MasalPrivateConfiguration, greet: Bool = true) {
        if active && configuration == config { return }
        let differentConfiguration = configuration != config
        close(resetGreeting: differentConfiguration)
        configuration = config
        do {
            transport = try MasalVoiceTransport(endpoint: config.endpoint, credential: config.credential)
        } catch {
            fail("Özel MASAL bağlantısını kontrol et.", stop: true)
            return
        }
        captureID = UUID()
        let capture = captureID
        active = true
        fault = ""
        changePhase(.permission)
        permission = Task { [weak self] in
            let allowed = await AVAudioApplication.requestRecordPermission()
            guard !Task.isCancelled, let self, self.captureID == capture, self.active else { return }
            if allowed {
                #if os(iOS)
                if let preview = self.cloudPreview {
                    do { try await preview.prepare() }
                    catch {
                        guard !Task.isCancelled, self.captureID == capture else { return }
                        self.fail("iPhone Türkçe konuşma modeli hazırlanamadı.", stop: true)
                        return
                    }
                    guard !Task.isCancelled, self.captureID == capture else { return }
                    let preparedVAD = try? await MasalLocalVAD.prepare()
                    guard !Task.isCancelled, self.captureID == capture, self.active else { return }
                    self.neuralVAD = preparedVAD
                    self.begin(capture, greet: greet)
                    return
                }
                #endif
                self.begin(capture, greet: greet)
            } else {
                self.fail("Mikrofon izni kapalı.", stop: true)
            }
        }
    }

    private func begin(_ capture: UUID, greet: Bool) {
        do {
            try audio.start { [weak self] pcm in
                guard let self, self.active, self.captureID == capture else { return }
                #if os(iOS)
                if let vad = self.neuralVAD {
                    vad.submit(pcm, deliver: { [weak self] samples, probability in
                        guard let self, self.active, self.captureID == capture else { return }
                        self.heard(samples, voiceProbability: probability)
                    }, restore: { [weak self] samples in
                        guard let self, self.active, self.captureID == capture else { return }
                        self.neuralVAD = nil
                        // Replay queued samples in capture-sized pieces; don't let a backlog
                        // create one huge energy window that would mask silence.
                        for start in stride(from: 0, to: samples.count, by: 512) {
                            self.heard(Array(samples[start..<min(start + 512, samples.count)]))
                        }
                    })
                    return
                }
                #endif
                self.heard(pcm)
            }
        } catch {
            fail("Çift yönlü ses bu ses çıkışında başlatılamadı.", stop: true)
            return
        }
        changePhase(.listening)
        if greet, !hasGreeted {
            hasGreeted = true
            request(wav: nil)
        }
    }

    private func heard(_ pcm: [Int16], voiceProbability: Float? = nil) {
        #if os(watchOS)
        // Without an echo canceller the watch would hear its own speaker. Use the
        // phase, not audio.isPlaying: the player node keeps reporting "playing"
        // after its last buffer until it is stopped, which muted the watch for good.
        if phase == .speaking || audio.effectPlaying || Date() < audioRelease {
            microphone = MasalSpeechGate()
            micLevel = 0
            return
        }
        showLevel(pcm)
        // Never "speaking" here (see above); the stale isPlaying raised the threshold.
        let speaking = false
        #else
        let speaking = audio.isPlaying || audio.effectPlaying || Date() < audioRelease
        #endif
        switch microphone.accept(pcm, speaking: speaking, voiceProbability: voiceProbability) {
        case .none:
            return
        case .began:
            // Mark the old reply stale before stopping the player, whose callback may still fire.
            invalidateSpeech()
            expression = "neutral"
            fault = ""
            changePhase(.listening)
        case let .complete(wav):
            request(wav: wav)
        }
    }

    private func request(wav: Data?) {
        guard active, let transport else { return }
        incoming?.cancel()
        let ticket = generation.next()
        waitingForOpening = wav == nil
        expression = "neutral"
        changePhase(.thinking)
        incoming = Task { [weak self] in
            do {
                let reply: MasalVoiceReply
                if let wav {
                    #if os(iOS)
                    if let self, let preview = self.cloudPreview {
                        guard self.active, self.generation.owns(ticket) else { return }
                        let id = self.audio.beginQueuedReply()
                        try await preview.streamReply(to: wav, endpoint: transport.endpoint,
                                                      credential: transport.credential, revision: ticket,
                                                      localReply: { [weak self] text in
                            // Calendar and Loop answers stay on the phone: answered before any cloud request.
                            guard let self else { return nil }
                            if MasalLocalCalendar.isRequest(text) { return await self.calendarReader.today() }
                            if MasalLocalGlucose.isRequest(text) { return await self.glucoseReader.latest() }
                            return nil
                        }) { [weak self] bytes, label in
                            guard let self, self.active, self.generation.owns(ticket) else { throw CancellationError() }
                            try await self.audio.enqueueQueued(bytes, id: id)
                            try Task.checkCancellation()
                            guard self.active, self.generation.owns(ticket) else { throw CancellationError() }
                            self.expression = label
                            self.changePhase(.speaking)
                        }
                        try await self.audio.drainQueued(id: id)
                        guard !Task.isCancelled, self.active, self.generation.owns(ticket) else { return }
                        self.audioRelease = Date().addingTimeInterval(0.15)
                        self.changePhase(.listening)
                        return
                    }
                    reply = try await transport.turn(wav: wav, generation: ticket)
                    #else
                    reply = try await transport.turn(wav: wav, generation: ticket)
                    #endif
                } else {
                    #if os(iOS)
                    if let self, let preview = self.cloudPreview {
                        guard self.active, self.generation.owns(ticket) else { return }
                        let id = self.audio.beginQueuedReply()
                        try await self.generation.playLocalOpening(ticket: ticket, render: {
                            try await preview.opening()
                        }, play: { bytes in
                            try await self.audio.enqueueQueued(bytes, id: id)
                            try Task.checkCancellation()
                            guard self.active, self.generation.owns(ticket) else { throw CancellationError() }
                            self.expression = "welcome"
                            self.changePhase(.speaking)
                            try await self.audio.drainQueued(id: id)
                        })
                        self.waitingForOpening = false
                        self.audioRelease = Date().addingTimeInterval(0.15)
                        self.changePhase(.listening)
                        return
                    }
                    #endif
                    reply = try await transport.opening()
                }
                guard !Task.isCancelled, let self, self.active, self.generation.owns(ticket) else { return }
                self.consume(reply, ticket: ticket, allowDeviceAction: wav != nil)
            } catch {
                guard !Task.isCancelled, let self, self.active, self.generation.owns(ticket) else { return }
                self.invalidateSpeech()
                self.fail("MASAL yanıtına ulaşılamadı. Bir daha konuşabilirsin.", stop: false)
            }
        }
    }

    private func consume(_ reply: MasalVoiceReply, ticket: UInt64, allowDeviceAction: Bool) {
        expression = allowDeviceAction ? (Self.knownExpressions.contains(reply.expression) ? reply.expression : "neutral") : "welcome"
        guard let bytes = reply.audio else {
            expression = "neutral"
            changePhase(.listening)
            return
        }
        cues = reply.visemes.filter {
            $0.start.isFinite && $0.end.isFinite && $0.amount.isFinite
              && $0.start >= 0 && $0.start < $0.end && $0.end <= 45
        }.sorted { $0.start < $1.start }
        cueIndex = 0
        lastCueClock = 0
        startTalkingFace(reply.faceStream, ticket: ticket)
        let action = allowDeviceAction ? reply.action : nil
        do {
            try audio.play(bytes) { [weak self] in
                guard let self, self.active, self.generation.owns(ticket) else { return }
                self.audioRelease = Date().addingTimeInterval(0.15)
                self.cues.removeAll()
                self.stopTalkingFace()
                self.changePhase(.listening)
                if let action { self.perform(action, ticket: ticket) }
            }
            changePhase(.speaking)
        } catch {
            fail("Gelen ses oynatılamadı.", stop: false)
        }
    }

    private func perform(_ action: MasalVoiceReply.DeviceAction, ticket: UInt64) {
        if action.type == "local_calendar_today" {
            speakCalendar(ticket: ticket)
            return
        }
        if action.type == "local_glucose_latest" {
            #if canImport(HealthKit)
            speakLocal(ticket: ticket) { [weak self] in await self?.glucoseReader.latest() ?? MasalLocalGlucose.unavailable }
            #else
            speakLocal(ticket: ticket) { MasalLocalGlucose.unavailable }
            #endif
            return
        }
        guard active, generation.owns(ticket), action.type == "dial_contact", let alias = action.alias, alias == "karıcım" else { return }
        guard let url = configuration?.phoneURL(alias: alias) else {
            fail("Karıcım için bir numara seçilmemiş.", stop: false)
            return
        }
        // Do not leave the app microphone open while the system call prompt is active.
        close(resetGreeting: false)
        #if os(iOS)
        UIApplication.shared.open(url, options: [:]) { [weak self] accepted in
            if !accepted { Task { @MainActor in self?.resumeAfterHandoff() } }
        }
        #else
        WKApplication.shared().openSystemURL(url)
        #endif
    }

    /// Reads today's events on this iPhone and speaks them with the local Turkish voice.
    private func speakCalendar(ticket: UInt64) {
        #if os(iOS)
        speakLocal(ticket: ticket) { [weak self] in await self?.calendarReader.today() ?? MasalLocalCalendar.unavailable }
        #else
        speakLocal(ticket: ticket) { MasalLocalCalendar.phoneOnly }
        #endif
    }

    /// Device-local answer (calendar, Loop glucose) spoken with the on-device Turkish voice; nothing is sent.
    private func speakLocal(ticket: UInt64, text produce: @escaping @MainActor () async -> String) {
        guard active, generation.owns(ticket) else { return }
        changePhase(.thinking)
        incoming = Task { [weak self] in
            let text = await produce()
            guard let self, !Task.isCancelled, self.active, self.generation.owns(ticket) else { return }
            do {
                let wav = try await MasalLocalSpeech.wav(text)
                guard !Task.isCancelled, self.active, self.generation.owns(ticket) else { return }
                try self.audio.play(wav) { [weak self] in
                    guard let self, self.active, self.generation.owns(ticket) else { return }
                    self.audioRelease = Date().addingTimeInterval(0.15)
                    self.changePhase(.listening)
                }
                self.changePhase(.speaking)
            } catch {
                guard self.active, self.generation.owns(ticket) else { return }
                self.fail(text, stop: false)
            }
        }
    }

    func resumeAfterHandoff() {
        #if os(iOS)
        guard UIApplication.shared.applicationState == .active, let config = configuration else { return }
        open(config, greet: false)
        #endif
    }

    private func invalidateSpeech() {
        generation.cancel()
        waitingForOpening = false
        incoming?.cancel()
        incoming = nil
        if audio.isPlaying || audio.effectPlaying { audioRelease = Date().addingTimeInterval(0.15) }
        audio.stopSpeech()
        audio.stopEffect()
        cues.removeAll()
        stopTalkingFace()
    }

    private func stopTalkingFace() {
        talkingFetch?.cancel()
        talkingFetch = nil
        talkingFrames = []
    }

    /// Pulls new face frames every 0.2 s while this reply plays; the face shows the newest
    /// frame not later than the audio clock, so a slow network only holds the last frame.
    private func startTalkingFace(_ stream: MasalVoiceReply.FaceStream?, ticket: UInt64) {
        stopTalkingFace()
        talkingID = UUID()
        guard let stream, let transport, stream.fps > 0, stream.fps <= 30,
              stream.frames > 0, stream.frames <= 1500 else { return }
        talkingFps = stream.fps
        talkingFetch = Task { [weak self] in
            var next = 0
            while !Task.isCancelled {
                guard let batch = try? await transport.face(stream.id, from: next) else {
                    try? await Task.sleep(for: .milliseconds(400))
                    continue
                }
                guard let self, !Task.isCancelled, self.generation.owns(ticket) else { return }
                #if os(iOS)
                // iPhone: one-second H.264 chunks, decoded off the main actor into JPEG frames.
                let chunks = (batch.chunks ?? []).compactMap { Data(base64Encoded: $0) }
                for chunk in chunks {
                    let frames = await Task.detached(priority: .userInitiated) { MasalFaceChunk.frames(chunk) }.value
                    guard !Task.isCancelled, self.generation.owns(ticket) else { return }
                    self.talkingFrames.append(contentsOf: frames)
                }
                next += chunks.count
                let total = (stream.frames + 24) / 25
                if batch.done && chunks.isEmpty || next >= total { return }
                if chunks.isEmpty { try? await Task.sleep(for: .milliseconds(150)) }
                #else
                let frames = (batch.frames ?? []).compactMap { Data(base64Encoded: $0) }
                self.talkingFrames.append(contentsOf: frames)
                next += frames.count
                if batch.done && frames.isEmpty || next >= stream.frames { return }
                if frames.count < 40 { try? await Task.sleep(for: .milliseconds(200)) }
                #endif
            }
        }
    }

    /// The face starts an expression clip's own sound; ignored while closed or speaking.
    func playClipSound(_ bytes: Data) {
        guard active, phase == .listening || phase == .thinking else { return }
        try? audio.playEffect(bytes)
    }

    func close(resetGreeting: Bool = true) {
        captureID = UUID()
        active = false
        invalidateSpeech()
        permission?.cancel()
        permission = nil
        audio.stop()
        transport = nil
        #if os(iOS)
        neuralVAD?.stop()
        neuralVAD = nil
        #endif
        microphone = MasalSpeechGate()
        fault = ""
        expression = "neutral"
        if resetGreeting { hasGreeted = false }
        changePhase(.inactive)
    }

    private func fail(_ message: String, stop: Bool) {
        if stop { close(resetGreeting: false) }
        fault = message
        expression = "neutral"
        changePhase(stop ? .stopped : .listening)
        #if os(watchOS)
        WKInterfaceDevice.current().play(.failure)
        #endif
    }

    func mouth(at _: Date) -> MasalMouth {
        guard phase == .speaking, let time = audio.elapsed else { return .closed }
        if time < lastCueClock { cueIndex = 0 }
        lastCueClock = time
        guard !cues.isEmpty else { return .closed }
        while cueIndex + 1 < cues.count && cues[cueIndex].end <= time { cueIndex += 1 }
        let cue = cues[cueIndex]
        guard cue.start <= time, time < cue.end else { return .closed }
        var pose = MasalMouth.forCue(cue.shape, amount: cue.amount)
        guard pose.aperture > 0 else { return pose }
        // Envelope is tied to the real audio clock, with exact mouth closure on MBP/rest.
        let ramp = min(0.035, (cue.end - cue.start) * 0.35)
        if ramp > 0 {
            let previousIsOpen = cueIndex > 0 && cue.start - cues[cueIndex - 1].end < 0.010
                && MasalMouth.forCue(cues[cueIndex - 1].shape, amount: cues[cueIndex - 1].amount).aperture > 0
            let nextIsOpen = cueIndex + 1 < cues.count && cues[cueIndex + 1].start - cue.end < 0.010
                && MasalMouth.forCue(cues[cueIndex + 1].shape, amount: cues[cueIndex + 1].amount).aperture > 0
            if !previousIsOpen { pose.aperture *= Self.ease((time - cue.start) / ramp) }
            if !nextIsOpen { pose.aperture *= Self.ease((cue.end - time) / ramp) }
        }
        return pose
    }

    private func changePhase(_ new: Phase) {
        if phase != new { phaseStart = Date(); phase = new }
    }

    private static let knownExpressions: Set<String> =
        ["neutral", "smile", "joy", "surprise", "serious", "concern", "sad", "shy", "sleepy"]

    private static func ease(_ value: Double) -> Double {
        let x = min(1, max(0, value))
        return x * x * (3 - 2 * x)
    }
}

struct MasalMouth {
    enum Width: String { case narrow, medium, wide }
    var aperture: Double
    let width: Width

    static let closed = MasalMouth(aperture: 0, width: .medium)

    static func forCue(_ key: String, amount: Double) -> MasalMouth {
        let base: Double
        let width: Width
        switch key.uppercased() {
        case "MBP", "REST", "SIL", "SP", "SILENCE": return .closed
        case "AA", "AH", "A": (base, width) = (0.96, .medium)
        case "OH", "OW", "O", "OU": (base, width) = (0.71, .narrow)
        case "U", "UW", "W", "UU", "UO": (base, width) = (0.49, .narrow)
        case "EE", "EH", "E": (base, width) = (0.64, .wide)
        case "II", "IY", "I", "IH": (base, width) = (0.34, .wide)
        case "FV", "F", "V": (base, width) = (0.23, .wide)
        case "SZ", "S", "Z", "CH", "SH", "JH": (base, width) = (0.35, .medium)
        case "TD": (base, width) = (0.31, .wide)
        case "KG": (base, width) = (0.45, .medium)
        case "L": (base, width) = (0.37, .medium)
        case "H": (base, width) = (0.54, .medium)
        default: (base, width) = (0.40, .medium)
        }
        return .init(aperture: base * min(1, max(0, amount)), width: width)
    }
}

#if os(iOS)
/// Decodes one silent H.264 face chunk from the server into JPEG frames for `MasalArtwork.talking`.
enum MasalFaceChunk {
    private static let context = CIContext(options: [.cacheIntermediates: false])

    nonisolated static func frames(_ chunk: Data) -> [Data] {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".mp4")
        defer { try? FileManager.default.removeItem(at: url) }
        guard (try? chunk.write(to: url)) != nil else { return [] }
        let asset = AVURLAsset(url: url)
        let semaphore = DispatchSemaphore(value: 0)
        nonisolated(unsafe) var track: AVAssetTrack?
        asset.loadTracks(withMediaType: .video) { tracks, _ in
            track = tracks?.first
            semaphore.signal()
        }
        semaphore.wait()
        guard let track, let reader = try? AVAssetReader(asset: asset) else { return [] }
        let output = AVAssetReaderTrackOutput(track: track, outputSettings: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
        output.alwaysCopiesSampleData = false
        guard reader.canAdd(output) else { return [] }
        reader.add(output)
        guard reader.startReading() else { return [] }
        var frames: [Data] = []
        while let sample = output.copyNextSampleBuffer() {
            guard let pixels = CMSampleBufferGetImageBuffer(sample) else { continue }
            let image = CIImage(cvPixelBuffer: pixels)
            if let cg = context.createCGImage(image, from: image.extent),
               let jpeg = UIImage(cgImage: cg).jpegData(compressionQuality: 0.85) {
                frames.append(jpeg)
            }
        }
        return frames
    }
}
#endif

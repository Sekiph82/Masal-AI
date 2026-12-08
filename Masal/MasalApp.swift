import Foundation
import Combine
import AVFAudio
import AudioToolbox
import SwiftUI
import WatchKit
import OSLog

@main struct MasalApp: App {
    var body: some Scene { WindowGroup { FaceView() } }
}

struct FaceView: View {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var model = Avatar()
    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: false)) { context in
            GeometryReader { view in
                Button { model.tap() } label: {
                    if let portrait = model.image(at: context.date) {
                        Image(uiImage: portrait)
                            .resizable()
                            .scaledToFill()
                            .frame(width: view.size.width, height: view.size.height)
                            .scaleEffect(model.phase == .listening ? 1.035 : 1)
                            .clipped()
                            .contentShape(Rectangle())
                            .animation(.easeInOut(duration: 0.18), value: model.phase)
                    } else {
                        Color.black
                    }
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Masal")
                .accessibilityHint(model.phase == .listening ? "Dinlemeyi bitir" : "Konuşmak için dokun")
                .accessibilityValue(model.phase == .listening ? "Dinliyor" : "")
            }
        }
        .ignoresSafeArea()
        .background(.black)
        .onChange(of: scenePhase) { _, value in
            // A permission sheet can make the app inactive; do not cancel the prompt.
            if value == .background { model.reset() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { note in
            if (note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt) == AVAudioSession.InterruptionType.began.rawValue {
                model.reset()
            }
        }
    }
}

@MainActor final class Avatar: ObservableObject {
    enum Phase { case idle, permission, listening, speaking }
    @Published private(set) var phase: Phase = .idle
    private let log = Logger(subsystem: "app.masal.watch.prototype", category: "audio")
    private let start = Date()
    private var frames: [UIImage?] = []
    private var runner: Task<Void, Never>?
    private var grant: Task<Void, Never>?
    private var recorder: AVAudioRecorder?
    private var recordingURL: URL?
    private var playback: AVAudioPlayer?
    private var sessionActive = false

    init() {
        frames = (0..<AvatarClock.frameCount).map { i in
            Bundle.main.url(forResource: String(format: "%03d", i), withExtension: "jpg", subdirectory: "Media/Reply")
                .flatMap { UIImage(contentsOfFile: $0.path) }
        }
    }

    func image(at date: Date) -> UIImage? {
        let index: Int
        if phase == .speaking, let playback { index = AvatarClock.replyFrame(at: playback.currentTime) }
        else { index = AvatarClock.idleFrame(at: date.timeIntervalSince(start)) }
        return frames[index] ?? frames.first.flatMap { $0 }
    }

    func tap() {
        switch phase {
        case .idle:
            phase = .permission
            grant = Task { [weak self] in
                let allowed = await AVAudioApplication.requestRecordPermission()
                guard !Task.isCancelled, let self, self.phase == .permission else { return }
                if allowed { self.begin() }
                else { self.fail("Mikrofon izni yok.") }
            }
        case .listening:
            // Second tap explicitly ends the turn if auto-detection hasn't fired.
            respond()
        case .speaking: reset()
        case .permission: break
        }
    }

    private func begin() {
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .default)
            try session.setActive(true)
            sessionActive = true
            let url = FileManager.default.temporaryDirectory.appendingPathComponent("masal-\(UUID().uuidString).caf")
            recordingURL = url
            let r = try AVAudioRecorder(url: url, settings: [
                AVFormatIDKey: Int(kAudioFormatLinearPCM), AVSampleRateKey: 16_000,
                AVNumberOfChannelsKey: 1, AVLinearPCMBitDepthKey: 16
            ])
            recorder = r
            r.isMeteringEnabled = true
            guard r.record() else { fail("Mikrofon başlatılamadı."); return }
            phase = .listening
            WKInterfaceDevice.current().play(.start)
            runner = Task { [weak self] in
                var gate = ListeningGate()
                let anchor = ProcessInfo.processInfo.systemUptime
                while !Task.isCancelled {
                    try? await Task.sleep(for: .milliseconds(64))
                    guard !Task.isCancelled, let self, self.phase == .listening else { return }
                    guard r.isRecording else { self.fail("Mikrofon durdu."); return }
                    r.updateMeters()
                    let t = ProcessInfo.processInfo.systemUptime - anchor
                    if t < 0.28 { continue } // ignore the start haptic
                    switch gate.sample(r.averagePower(forChannel: 0), at: t) {
                    case .wait: continue
                    case .answer: self.respond()
                    case .cancel: self.reset()
                    }
                    return
                }
            }
        } catch { fail("Kayıt: \(error.localizedDescription)") }
    }

    private func respond() {
        runner?.cancel()
        stopRecording()
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .default)
            try session.setActive(true)
            sessionActive = true
            guard let url = Bundle.main.url(forResource: "reply", withExtension: "wav", subdirectory: "Media") else {
                fail("Yanıt sesi bulunamadı."); return
            }
            let p = try AVAudioPlayer(contentsOf: url)
            p.prepareToPlay()
            playback = p
            guard p.play() else { fail("Yanıt sesi başlatılamadı."); return }
            phase = .speaking
            runner = Task { [weak self] in
                while !Task.isCancelled {
                    try? await Task.sleep(for: .milliseconds(35))
                    guard !Task.isCancelled, let self, self.phase == .speaking else { return }
                    if !p.isPlaying { self.reset(); return }
                }
            }
        } catch { fail("Oynatma: \(error.localizedDescription)") }
    }

    private func stopRecording() {
        recorder?.stop()
        recorder = nil
        if let recordingURL { try? FileManager.default.removeItem(at: recordingURL) }
        recordingURL = nil
    }

    private func fail(_ reason: String) {
        log.error("\(reason, privacy: .public)")
        reset()
        WKInterfaceDevice.current().play(.failure)
    }

    func reset() {
        runner?.cancel()
        runner = nil
        grant?.cancel()
        grant = nil
        stopRecording()
        playback?.stop()
        playback = nil
        if sessionActive {
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            sessionActive = false
        }
        phase = .idle
    }
}

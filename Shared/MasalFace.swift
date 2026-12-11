import AVFAudio
import Combine
import SwiftUI
import UIKit
#if os(iOS)
import AVFoundation
import ContactsUI
#endif

@MainActor private final class MasalArtwork: ObservableObject {
    private struct Manifest: Decodable {
        struct Asset: Decodable { let id: String }
        let set: String
        let fps: Int
        let frames_per_clip: Int
        let assets: [Asset]
    }
    private let validClips: Set<String>
    private let fps: Double
    private let frames: Int
    let neutral: UIImage?
    private var activeClip: String?
    private var cache = [Int: UIImage]()
    private var patches = [String: UIImage]()
    private var sounds = [String: Data]()

    init() {
        let url = Bundle.main.url(forResource: "manifest", withExtension: "json", subdirectory: "Media/Expressions")
        let manifest = url.flatMap { try? Data(contentsOf: $0) }
            .flatMap { try? JSONDecoder().decode(Manifest.self, from: $0) }
        let usable = manifest.map { $0.set == "V6" && $0.fps > 0 && $0.frames_per_clip > 0 } ?? false
        validClips = usable ? Set(manifest?.assets.map(\.id) ?? []) : []
        fps = Double(usable ? manifest?.fps ?? 24 : 24)
        frames = usable ? manifest?.frames_per_clip ?? 1 : 1
        neutral = Bundle.main.url(forResource: "neutral", withExtension: "jpg", subdirectory: "Media/Expressions")
            .flatMap { UIImage(contentsOfFile: $0.path) }
    }

    /// Every V6 clip has the same natural length (8 s); nothing is cut short.
    var clipDuration: Double { Double(frames) / fps }

    func has(_ clip: String) -> Bool { validClips.contains(clip) }

    func frame(clip: String, time: TimeInterval, loop: Bool) -> UIImage? {
        guard validClips.contains(clip), time.isFinite else { return nil }
        if activeClip != clip {
            activeClip = clip
            cache.removeAll(keepingCapacity: true)
        }
        let tick = max(0, Int(time * fps))
        let index = loop ? tick % frames : min(frames - 1, tick)
        if let picture = cache[index] { return picture }
        guard let url = Bundle.main.url(forResource: String(format: "%03d", index),
                                        withExtension: "jpg", subdirectory: "Media/Expressions/" + clip),
              let picture = UIImage(contentsOfFile: url.path) else { return nil }
        if cache.count >= 10 { cache.removeAll(keepingCapacity: true) }
        cache[index] = picture
        return picture
    }

    private var talkingKey: (UUID, Int)?
    private var talkingPicture: UIImage?

    /// One decoded frame of the server's talking face (Apple Watch), cached while it is shown.
    func talking(_ frames: [Data], id: UUID, index: Int) -> UIImage? {
        guard frames.indices.contains(index) else { return nil }
        if let key = talkingKey, key.0 == id, key.1 == index { return talkingPicture }
        talkingKey = (id, index)
        talkingPicture = UIImage(data: frames[index])
        return talkingPicture
    }

    /// The clip's own sound (24 kHz mono WAV staged beside its frames).
    func sound(_ clip: String) -> Data? {
        guard validClips.contains(clip) else { return nil }
        if let data = sounds[clip] { return data }
        let data = Bundle.main.url(forResource: clip, withExtension: "wav", subdirectory: "Media/Expressions")
            .flatMap { try? Data(contentsOf: $0) }
        sounds[clip] = data
        return data
    }

    func mouth(_ width: MasalMouth.Width, level: Int) -> UIImage? {
        guard (1...8).contains(level) else { return nil }
        let key = width.rawValue + "_" + String(level)
        if let picture = patches[key] { return picture }
        let next = Bundle.main.url(forResource: key, withExtension: "png", subdirectory: "Media/SpeechAtlas")
            .flatMap { UIImage(contentsOfFile: $0.path) }
        patches[key] = next
        return next
    }
}

@MainActor struct MasalFaceView: View {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var model = MasalConversation()
    @StateObject private var store = MasalConfigurationStore()
    @StateObject private var artwork = MasalArtwork()
    @State private var configure = false
    @State private var suspended = false
    @State private var tapStarted = false
    @State private var idleOrder = Self.makeIdleOrder()

    var body: some View {
        let isAnimating = model.phase == .listening || model.phase == .thinking || model.phase == .speaking
        TimelineView(.animation(minimumInterval: 1.0 / 30.0, paused: !isAnimating)) { time in
            let pose = model.mouth(at: time.date)
            let age = max(0, time.date.timeIntervalSince(model.phaseStart))
            Canvas { ctx, canvas in
                // The whole 9:16 picture, face and T-shirt print, fitted inside the screen.
                let side = min(canvas.width, canvas.height * 9 / 16)
                let tall = side * 16 / 9
                let x = (canvas.width - side) / 2
                let y = (canvas.height - tall) / 2
                let full = CGRect(x: x, y: y, width: side, height: tall)
                if model.phase == .speaking, !model.talkingFrames.isEmpty, let elapsed = model.speechElapsed,
                   let face = artwork.talking(model.talkingFrames, id: model.talkingID,
                                              index: min(model.talkingFrames.count - 1, Int(elapsed * model.talkingFps))) {
                    // Server-rendered DH_live face on the watch, on the reply audio clock.
                    ctx.draw(Image(uiImage: face), in: full)
                } else if let picture = visiblePicture(age: age) {
                    if model.phase == .speaking {
                        // Keep portrait and mouth on one transform. Clips have their
                        // own mouth poses and must not underlie live speech.
                        let mood = speechMotion(model.expression, age: age)
                        ctx.drawLayer { layer in
                            layer.translateBy(x: full.midX, y: full.midY)
                            layer.rotate(by: .degrees(mood.tilt))
                            layer.scaleBy(x: 1.025, y: 1.025)
                            layer.translateBy(x: -full.midX, y: -full.midY + side * mood.lift)
                            layer.draw(Image(uiImage: picture), in: full)
                            // SpeechAtlas PATCH (153, 293, 233, 359) on the 360 x 640 V6 frame.
                            let patch = CGRect(x: x + side * 153 / 360, y: y + side * 293 / 360,
                                               width: side * 80 / 360, height: side * 66 / 360)
                            let level = Int((min(1, max(0, pose.aperture)) * 8).rounded())
                            if let mouth = artwork.mouth(pose.width, level: level) {
                                layer.draw(Image(uiImage: mouth), in: patch)
                            }
                        }
                    } else {
                        ctx.draw(Image(uiImage: picture), in: full)
                    }
                }
            }
            #if os(iOS)
            .overlay {
                // The DH_live video covers the photo once its first frame is ready.
                if model.phase == .speaking, let url = model.talkingVideo {
                    MasalTalkingVideo(url: url, elapsed: model.speechElapsed).allowsHitTesting(false)
                }
            }
            #endif
        }
        .overlay {
            #if os(watchOS)
            if MasalWatchBench.enabled, let picture = store.mediaBenchFrame {
                Image(decorative: picture, scale: 1).resizable().scaledToFill()
                    .accessibilityHidden(true)
            }
            #endif
        }
        .ignoresSafeArea()
        .background(Color.black)
        .contentShape(Rectangle())
        .onTapGesture { portraitTapped() }
        .onLongPressGesture(minimumDuration: 1) { showSettings() }
        .accessibilityLabel("Masal")
        .accessibilityValue(model.fault.isEmpty ? status : model.fault)
        .accessibilityHint("Ayarlar için basılı tut.")
        .accessibilityAction(named: Text("Bağlantı ayarlarını aç")) { showSettings() }
        .accessibilityAction(named: Text("Konuşmayı başlat")) { portraitTapped() }
        .sheet(isPresented: $configure, onDismiss: { startIfReady() }) {
            MasalSetupView(store: store)
        }
        .onAppear {
            store.setMediaBenchForeground(scenePhase == .active)
            #if os(iOS)
            if MasalWatchBench.enabled { return }
            if store.configuration == nil { showSettings() }
            else { startIfReady() }
            #endif
        }
        .onDisappear { store.setMediaBenchForeground(false) }
        .onChange(of: model.phase) { _, phase in
            switch phase {
            case .listening:
                idleOrder = Self.makeIdleOrder()
                if let clip = expressions[model.expression], let sound = artwork.sound(clip) {
                    model.playClipSound(sound)
                }
            case .thinking where !model.waitingForOpening:
                if let sound = artwork.sound("thinking") { model.playClipSound(sound) }
            default: break
            }
        }
        .onChange(of: scenePhase) { _, phase in
            store.setMediaBenchForeground(phase == .active)
            if phase == .background {
                suspended = false
                #if os(watchOS)
                tapStarted = false
                #endif
                model.close()
            } else if phase == .active {
                startIfReady()
            }
        }
        .onChange(of: store.configuration) { _, value in
            if value == nil { model.close() }
            else { startIfReady() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { notice in
            guard let raw = (notice.userInfo?[AVAudioSessionInterruptionTypeKey] as? NSNumber)?.uintValue,
                  let kind = AVAudioSession.InterruptionType(rawValue: raw) else { return }
            switch kind {
            case .began:
                #if os(watchOS)
                store.interruptMediaBench()
                #endif
                suspended = true
                model.close(resetGreeting: false)
            case .ended:
                suspended = false
                startIfReady()
            @unknown default: break
            }
        }
    }

    private func visiblePicture(age: Double) -> UIImage? {
        let picture: UIImage?
        switch model.phase {
        case .speaking:
            picture = artwork.neutral
        case .thinking:
            // The opening has no clip of its own: hold the neutral photo until the greeting plays.
            picture = model.waitingForOpening ? artwork.neutral : artwork.frame(clip: "thinking", time: age, loop: true)
        case .listening:
            // Each clip plays its full length; idle then chains random idle clips with no pauses.
            let length = artwork.clipDuration
            let reply = expressions[model.expression]
            if let reply, age < length {
                picture = artwork.frame(clip: reply, time: age, loop: false)
            } else {
                let idleElapsed = max(0, age - (reply == nil ? 0 : length))
                let slot = Int(idleElapsed / length) % idleOrder.count
                picture = artwork.frame(clip: idleOrder[slot],
                                        time: idleElapsed.truncatingRemainder(dividingBy: length), loop: false)
            }
        default: picture = artwork.neutral
        }
        return picture ?? artwork.neutral
    }

    private static func makeIdleOrder() -> [String] {
        var random = SystemRandomNumberGenerator()
        return makeIdleOrder(using: &random)
    }

    // Keep this policy pure to exercise the production shuffle without an app build.
    private static func makeIdleOrder<R: RandomNumberGenerator>(using random: inout R) -> [String] {
        let candidates = ["listening", "smile", "wink"]
        var order: [String] = []
        for _ in 0..<24 {
            var bag = candidates.shuffled(using: &random)
            if bag.first == order.last { bag.swapAt(0, 1) }
            if order.count == 23 * candidates.count && bag.last == order.first { bag.swapAt(1, 2) }
            order.append(contentsOf: bag)
        }
        return order
    }

    private func speechMotion(_ expression: String, age: Double) -> (tilt: Double, lift: CGFloat) {
        let onset = min(1, age * 4)
        let breath = sin(age * 2.1)
        switch expression {
        case "welcome", "smile", "joy": return ((0.7 + breath * 0.22) * onset, CGFloat(-0.002 * onset))
        case "surprise": return (0, CGFloat(-0.006 * exp(-age * 2) * onset))
        case "concern", "sad": return ((-0.8 + breath * 0.12) * onset, CGFloat(0.003 * onset))
        case "serious": return (0, CGFloat(0.001 * onset))
        default: return (0, CGFloat(breath * 0.001))
        }
    }

    // concern, sad, serious and neutral have no clip: the calm neutral photo shows instead.
    private let expressions = [
        "welcome": "wink", "smile": "smile", "joy": "joy", "surprise": "surprise",
        "shy": "shy", "sleepy": "sleepy"
    ]

    private var status: String {
        switch model.phase {
        case .permission: return "Mikrofon izni bekleniyor"
        case .listening: return "Dinliyor"
        case .thinking: return "Düşünüyor"
        case .speaking: return "Konuşuyor"
        default: return "Hazır"
        }
    }

    private func startIfReady() {
        guard !MasalWatchBench.enabled, !configure, !suspended, scenePhase == .active,
              let config = store.configuration else { return }
        #if os(watchOS)
        guard tapStarted else { return }
        #endif
        model.open(config)
    }

    private func portraitTapped() {
        guard !MasalWatchBench.enabled else { return }
        guard store.configuration != nil else { showSettings(); return }
        #if os(watchOS)
        tapStarted = true
        #endif
        startIfReady()
    }

    private func showSettings() {
        guard !MasalWatchBench.enabled else { return }
        model.close()
        configure = true
    }
}

#if os(iOS)
/// Muted player for the server's talking-face MP4, kept on the reply audio's clock.
private struct MasalTalkingVideo: UIViewRepresentable {
    let url: URL
    let elapsed: Double?

    final class PlayerView: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
        var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
        var source: URL?
        var lastSeek = Date.distantPast
    }

    func makeUIView(context: Context) -> PlayerView {
        let view = PlayerView()
        view.backgroundColor = .clear
        view.playerLayer.videoGravity = .resizeAspect // same 9:16 fit as the photo
        return view
    }

    func updateUIView(_ view: PlayerView, context: Context) {
        if view.source != url {
            view.source = url
            let player = AVPlayer(url: url)
            player.isMuted = true
            player.actionAtItemEnd = .pause // hold the last frame until the audio ends
            view.playerLayer.player = player
        }
        guard let player = view.playerLayer.player, let elapsed else { return }
        let target = CMTime(seconds: elapsed, preferredTimescale: 600)
        if player.timeControlStatus != .playing, player.currentItem?.status == .readyToPlay,
           elapsed < (player.currentItem?.duration.seconds ?? 0) {
            player.seek(to: target, toleranceBefore: .zero, toleranceAfter: .zero)
            player.play()
            view.lastSeek = Date()
        } else if player.timeControlStatus == .playing,
                  abs(player.currentTime().seconds - elapsed) > 0.12,
                  Date().timeIntervalSince(view.lastSeek) > 0.5 {
            player.seek(to: target, toleranceBefore: .zero, toleranceAfter: .zero)
            view.lastSeek = Date()
        }
    }

    static func dismantleUIView(_ view: PlayerView, coordinator: ()) {
        view.playerLayer.player?.pause()
        view.playerLayer.player = nil
    }
}
#endif

@MainActor private struct MasalSetupView: View {
    @ObservedObject var store: MasalConfigurationStore
    @Environment(\.dismiss) private var dismiss
    @State private var endpoint = ""
    @State private var credential = ""
    @State private var spouse = ""
    @State private var sendToWatch = false
    @AppStorage(MasalLocalGlucose.enabledKey) private var loopEnabled = false
    #if os(iOS)
    @AppStorage(MasalLocalCalendar.enabledKey) private var calendarEnabled = false
    #endif
    @State private var fault = ""
    #if os(iOS)
    @State private var chooseSpouse = false
    #endif

    var body: some View {
        NavigationStack {
            Form {
                Section("Özel Windows bağlantısı") {
                    TextField("https:// adresi", text: $endpoint)
                        #if os(iOS)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        #endif
                        .autocorrectionDisabled()
                    SecureField("Cihaz erişim anahtarı", text: $credential)
                }
                Section("Karıcım arama kısayolu") {
                    TextField("İsteğe bağlı telefon numarası", text: $spouse)
                        #if os(iOS)
                        .keyboardType(.phonePad)
                        #endif
#if os(iOS)
                    Button("Rehberden numara seç") { chooseSpouse = true }
#endif
                    Text("Numara cihazda saklanır; istersen eşleşmiş saate de gönderilir.")
                        .font(.caption)
                }
                Section("Loop") {
                    Toggle("Loop kan şekerini sesli oku", isOn: $loopEnabled)
                    Text("Kapalıyken Sağlık verisine erişilmez. Açıkken yalnız Loop'un Sağlık'a yazdığı en yeni kan şekeri bu cihazda okunur; 15 dakikadan eskiyse değer söylenmez. Sunucuya ve yapay zekâya gönderilmez; doz veya yazma yok.")
                        .font(.caption)
                }
                #if os(iOS)
                Section("Takvim") {
                    Toggle("Bugünkü takvimi sesli oku", isOn: $calendarEnabled)
                    Text("Kapalıyken takvime erişilmez. Açıkken yalnız bugünün başlık ve saatleri bu telefonda okunur; sunucuya gönderilmez. iOS, okuma için tam takvim erişimi ister; Masal takvime yazmaz.")
                        .font(.caption)
                }
                Section("Apple Watch") {
                    Toggle("Ayarları eşleşmiş saate gönder", isOn: $sendToWatch)
                    if !store.syncMessage.isEmpty { Text(store.syncMessage).font(.caption) }
                }
                #endif
                if !fault.isEmpty { Text(fault).foregroundStyle(.red) }
                Button("Kaydet") {
                    guard let next = MasalPrivateConfiguration(endpoint: endpoint, credential: credential, spouse: spouse) else {
                        fault = "HTTPS adresini, cihaz anahtarını ve numara biçimini kontrol et."
                        return
                    }
                    guard store.save(next, shareWithWatch: sendToWatch) else {
                        fault = "Cihazın güvenli alanına kaydedilemedi."
                        return
                    }
                    dismiss()
                }
                if store.configuration != nil {
                    Button("Bu cihazdaki ayarları sil", role: .destructive) {
                        if store.clear(shareWithWatch: sendToWatch) { dismiss() }
                        else { fault = "Ayarlar silinemedi." }
                    }
                }
            }
            .navigationTitle("MASAL ayarları")
            #if os(iOS)
            .sheet(isPresented: $chooseSpouse) {
                MasalContactPicker { value in
                    if let value { spouse = value }
                    chooseSpouse = false
                }
            }
            #endif
            .onAppear {
                if let saved = store.configuration {
                    endpoint = saved.endpoint.absoluteString
                    credential = saved.credential
                    spouse = saved.spouse ?? ""
                }
            }
        }
    }
}

#if os(iOS)
/// The native picker yields only the phone number the owner actually selected.
private struct MasalContactPicker: UIViewControllerRepresentable {
    let answer: (String?) -> Void
    func makeCoordinator() -> Coordinator { Coordinator(answer: answer) }

    func makeUIViewController(context: Context) -> CNContactPickerViewController {
        let controller = CNContactPickerViewController()
        controller.delegate = context.coordinator
        controller.displayedPropertyKeys = [CNContactPhoneNumbersKey]
        controller.predicateForEnablingContact = NSPredicate(format: "phoneNumbers.@count > 0")
        controller.predicateForSelectionOfContact = NSPredicate(format: "phoneNumbers.@count == 1")
        controller.predicateForSelectionOfProperty = NSPredicate(format: "key == %@", CNContactPhoneNumbersKey)
        return controller
    }

    func updateUIViewController(_ uiViewController: CNContactPickerViewController, context: Context) {}

    final class Coordinator: NSObject, CNContactPickerDelegate {
        let answer: (String?) -> Void
        init(answer: @escaping (String?) -> Void) { self.answer = answer }
        func contactPickerDidCancel(_ picker: CNContactPickerViewController) { answer(nil) }
        func contactPicker(_ picker: CNContactPickerViewController, didSelect contact: CNContact) {
            answer(contact.phoneNumbers.count == 1 ? contact.phoneNumbers[0].value.stringValue : nil)
        }
        func contactPicker(_ picker: CNContactPickerViewController, didSelect contactProperty: CNContactProperty) {
            answer((contactProperty.value as? CNPhoneNumber)?.stringValue)
        }
    }
}
#endif

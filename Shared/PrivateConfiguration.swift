import Foundation
#if os(watchOS)
import CoreGraphics
#endif
import Combine
import Security
import WatchConnectivity

struct MasalPrivateConfiguration: Codable, Equatable {
    let endpoint: URL
    let credential: String
    let spouse: String?

    init?(endpoint raw: String, credential rawCredential: String, spouse rawSpouse: String) {
        let auth = rawCredential.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let url = URL(string: raw.trimmingCharacters(in: .whitespacesAndNewlines)),
              url.scheme?.lowercased() == "https", url.host != nil,
              url.user == nil, url.password == nil, url.query == nil,
              url.fragment == nil, auth.count >= 32, auth.count <= 512,
              auth.utf8.allSatisfy({ (33...126).contains($0) }) else { return nil }
        let trimmed = rawSpouse.trimmingCharacters(in: .whitespacesAndNewlines)
        let allowed = Set("0123456789+ ()-.")
        let phone = trimmed.filter { "+0123456789".contains($0) }
        let digits = phone.filter { "0123456789".contains($0) }
        guard trimmed.isEmpty || (trimmed.allSatisfy(allowed.contains)
            && (7...15).contains(digits.count)
            && (phone == digits || phone == "+" + digits)) else { return nil }
        self.endpoint = url
        self.credential = auth
        self.spouse = trimmed.isEmpty ? nil : phone
    }

    var validated: MasalPrivateConfiguration? {
        MasalPrivateConfiguration(endpoint: endpoint.absoluteString, credential: credential, spouse: spouse ?? "")
    }

    func phoneURL(alias: String) -> URL? {
        guard alias == "karıcım", let spouse = validated?.spouse else { return nil }
        return URL(string: "tel:" + spouse)
    }
}

private enum MasalKeychain {
    private static let service = "app.masal.voice.configuration.v1"
    private static var lookup: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: service, kSecAttrAccount as String: "device"]
    }

    static func read() -> MasalPrivateConfiguration? {
        var q = lookup
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else { return nil }
        return (try? JSONDecoder().decode(MasalPrivateConfiguration.self, from: data))?.validated
    }

    static func write(_ config: MasalPrivateConfiguration?) -> Bool {
        let q = lookup
        guard let config else {
            let status = SecItemDelete(q as CFDictionary)
            return status == errSecSuccess || status == errSecItemNotFound
        }
        guard let record = try? JSONEncoder().encode(config) else { return false }
        let status = SecItemUpdate(q as CFDictionary, [kSecValueData as String: record] as CFDictionary)
        if status == errSecSuccess { return true }
        guard status == errSecItemNotFound else { return false }
        var new = q
        new[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        new[kSecValueData as String] = record
        return SecItemAdd(new as CFDictionary, nil) == errSecSuccess
    }
}

@MainActor final class MasalConfigurationStore: NSObject, ObservableObject, WCSessionDelegate {
    @Published private(set) var configuration: MasalPrivateConfiguration?
    @Published private(set) var syncMessage = ""
    private var pending: [String: Any]?
    private let mediaBench = MasalWatchBench()
    #if os(watchOS)
    @Published private(set) var mediaBenchFrame: CGImage?
    func interruptMediaBench() { mediaBench.abort() }
    #endif
    private let watchingKey = "masal.configuration.v1"
    private let clearKey = "masal.clear.v1"
    private let revisionKey = "masal.revision.v1"

    override init() {
        configuration = MasalKeychain.read()
        super.init()
        if WCSession.isSupported() {
            let bridge = WCSession.default
            bridge.delegate = self
            bridge.activate()
        }
    }

    func setMediaBenchForeground(_ active: Bool) {
        #if os(watchOS)
        if MasalWatchBench.enabled {
            mediaBench.onFrame = { [weak self] frame in self?.mediaBenchFrame = frame }
        }
        #endif
        mediaBench.setForeground(active)
    }

    // The Apple delegate's reply may be executed asynchronously; carry only
    // immutable bytes and the one-shot callback into the actor.
    private struct BenchReply: @unchecked Sendable { let send: (Data) -> Void }

    nonisolated func session(_ session: WCSession, didReceiveMessageData messageData: Data,
                             replyHandler: @escaping (Data) -> Void) {
        let reply = BenchReply(send: replyHandler)
        Task { @MainActor [weak self] in
            reply.send(self?.mediaBench.receive(messageData) ?? MasalWatchBenchWire.negative)
        }
    }

    nonisolated func session(_ session: WCSession, didReceiveMessageData messageData: Data) {
        Task { @MainActor [weak self] in _ = self?.mediaBench.receive(messageData) }
    }

    nonisolated func sessionReachabilityDidChange(_ session: WCSession) {
        Task { @MainActor [weak self] in self?.mediaBench.sessionChanged() }
    }

    @discardableResult func save(_ value: MasalPrivateConfiguration, shareWithWatch: Bool) -> Bool {
        guard let validated = value.validated, MasalKeychain.write(validated) else { return false }
        configuration = validated
        #if os(iOS)
        if shareWithWatch, let encoded = try? JSONEncoder().encode(validated) {
            pending = [watchingKey: encoded, revisionKey: UUID().uuidString]
            flushToWatch()
        }
        #endif
        return true
    }

    @discardableResult func clear(shareWithWatch: Bool) -> Bool {
        guard MasalKeychain.write(nil) else { return false }
        configuration = nil
        #if os(iOS)
        // Replace an earlier not-yet-delivered configuration with the explicit deletion.
        if shareWithWatch || pending != nil {
            pending = [clearKey: true, revisionKey: UUID().uuidString]
            flushToWatch()
        }
        #endif
        return true
    }

    private func receive(_ data: Data?, clear: Bool, revision: String?) {
        #if os(watchOS)
        let key = "masal.watch.lastHandledRevision"
        guard let revision, UUID(uuidString: revision) != nil,
              UserDefaults.standard.string(forKey: key) != revision else { return }
        let handled: Bool
        if clear {
            handled = self.clear(shareWithWatch: false)
        } else if let data, data.count <= 2048,
                  let decoded = try? JSONDecoder().decode(MasalPrivateConfiguration.self, from: data) {
            handled = self.save(decoded, shareWithWatch: false)
        } else {
            handled = false
        }
        if handled { UserDefaults.standard.set(revision, forKey: key) }
        #endif
    }

    private func flushToWatch() {
        #if os(iOS)
        guard let payload = pending else { return }
        guard WCSession.isSupported(), WCSession.default.activationState == .activated,
              WCSession.default.isPaired, WCSession.default.isWatchAppInstalled else {
            syncMessage = "Saat eşleşince tekrar kaydet."
            return
        }
        do {
            try WCSession.default.updateApplicationContext(payload)
            pending = nil
            syncMessage = "Saat için ayarlar sıraya alındı."
        } catch {
            syncMessage = "Saat ayarları gönderilemedi."
        }
        #endif
    }

    nonisolated func session(_ session: WCSession, activationDidCompleteWith activationState: WCSessionActivationState, error: Error?) {
        // Copy transferable scalars before entering the main actor.
        let data = session.receivedApplicationContext["masal.configuration.v1"] as? Data
        let clear = session.receivedApplicationContext["masal.clear.v1"] as? Bool ?? false
        let revision = session.receivedApplicationContext["masal.revision.v1"] as? String
        Task { @MainActor [weak self] in
            self?.receive(data, clear: clear, revision: revision)
            self?.flushToWatch()
            self?.mediaBench.sessionChanged()
        }
    }

    nonisolated func session(_ session: WCSession, didReceiveApplicationContext applicationContext: [String: Any]) {
        let data = applicationContext["masal.configuration.v1"] as? Data
        let clear = applicationContext["masal.clear.v1"] as? Bool ?? false
        let revision = applicationContext["masal.revision.v1"] as? String
        Task { @MainActor [weak self] in self?.receive(data, clear: clear, revision: revision) }
    }

    #if os(iOS)
    nonisolated func sessionDidBecomeInactive(_ session: WCSession) {}
    nonisolated func sessionDidDeactivate(_ session: WCSession) { session.activate() }
    nonisolated func sessionWatchStateDidChange(_ session: WCSession) {
        Task { @MainActor [weak self] in self?.flushToWatch() }
    }
    #endif
}

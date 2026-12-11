import Foundation

/// Private developer bench: its only source is a constant anonymous pattern.
enum MasalWatchBenchWire {
    static let positive = Data([1])
    static let negative = Data([0])
    private static let prefix = "MASAL-AV-BENCH/1 "

    static func start(_ session: UUID) -> Data {
        Data((prefix + session.uuidString).utf8)
    }

    static func session(from request: Data) -> UUID? {
        guard request.count == prefix.utf8.count + 36, let token = String(data: request, encoding: .utf8),
              token.hasPrefix(prefix) else { return nil }
        return UUID(uuidString: String(token.dropFirst(prefix.count)))
    }

    static func prepare(_ sender: inout MasalWatchPreviewOutbox, session: UUID) -> Bool {
        typealias Packet = MasalWatchPreviewInbox.Envelope
        guard sender.begin(session: session, revision: 1),
              sender.enqueue(Packet(version: 1, session: session, revision: 1, kind: .audio,
                                    index: 0, sample: 0, payload: Data(repeating: 0, count: 640))),
              sender.enqueue(Packet(version: 1, session: session, revision: 1, kind: .image,
                                    sample: 160, width: 16, height: 16,
                                    payload: Data(repeating: 127, count: 16 * 16 * 4))) else { return false }
        return sender.finish()
    }
}

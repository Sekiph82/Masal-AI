import Foundation

/// Single-flight sender for the anonymous Watch bench. The host provides a monotonic
/// time and handles transport I/O; this intentionally never retries delivery.
struct MasalWatchPreviewOutbox {
    typealias Envelope = MasalWatchPreviewInbox.Envelope

    struct Ticket: Equatable, Sendable {
        let id: UUID
        let session: UUID
        let revision: UInt64
        let bytes: Data
    }

    enum Phase: Equatable { case idle, active, finishing, finished, failed, cancelled }
    private(set) var phase = Phase.idle
    private var session: UUID?
    private var revision: UInt64 = 0
    private var pending = [(Envelope.Kind, Data)]()
    private var flight: (ticket: Ticket, kind: Envelope.Kind, sent: Duration)?
    private let timeout = Duration.seconds(2)

    mutating func begin(session id: UUID, revision next: UInt64) -> Bool {
        guard next > 0, id != session || next > revision,
              phase != .active, phase != .finishing,
              let start = Self.encode(Envelope(version: 1, session: id, revision: next, kind: .begin))
        else { return false }
        session = id
        revision = next
        pending = [(.begin, start)]
        flight = nil
        phase = .active
        return true
    }

    mutating func enqueue(_ packet: Envelope) -> Bool {
        guard phase == .active, packet.version == 1, packet.session == session,
              packet.revision == revision,
              (packet.kind == .audio || packet.kind == .image), pending.count < 8,
              let bytes = Self.encode(packet) else { return false }
        pending.append((packet.kind, bytes))
        return true
    }

    mutating func finish() -> Bool {
        guard phase == .active, let session, pending.count < 8,
              let data = Self.encode(Envelope(version: 1, session: session, revision: revision, kind: .finish))
        else { return false }
        pending.append((.finish, data))
        phase = .finishing
        return true
    }

    mutating func next(now: Duration) -> Ticket? {
        guard phase == .active || phase == .finishing, let session else { return nil }
        if let flight {
            if now - flight.sent >= timeout { fail() }
            return nil
        }
        guard !pending.isEmpty else { return nil }
        let (kind, data) = pending.removeFirst()
        let ticket = Ticket(id: UUID(), session: session, revision: revision, bytes: data)
        flight = (ticket, kind, now)
        return ticket
    }

    @discardableResult mutating func acknowledge(_ ticket: Ticket, accepted: Bool, now: Duration) -> Bool {
        guard let flight, flight.ticket == ticket else { return false }
        guard now >= flight.sent, now - flight.sent < timeout, accepted else {
            fail()
            return false
        }
        self.flight = nil
        if flight.kind == .finish { phase = .finished }
        return true
    }

    mutating func expire(_ ticket: Ticket, now: Duration) -> Bool {
        guard let flight, flight.ticket == ticket, now - flight.sent >= timeout else { return false }
        fail()
        return true
    }

    /// Returns one best-effort cancellation packet. An ambiguous failure can
    /// already have reached the receiver, so cancellation is allowed after it.
    mutating func cancel() -> Data? {
        guard phase == .active || phase == .finishing || phase == .failed, let session else { return nil }
        pending.removeAll()
        flight = nil
        phase = .cancelled
        return Self.encode(Envelope(version: 1, session: session, revision: revision, kind: .cancel))
    }

    private mutating func fail() {
        pending.removeAll()
        flight = nil
        phase = .failed
    }

    private static func encode(_ packet: Envelope) -> Data? {
        guard packet.payload?.count ?? 0 <= MasalWatchPreviewInbox.maxEnvelopeBytes else { return nil }
        let encoder = PropertyListEncoder()
        encoder.outputFormat = .binary
        guard let bytes = try? encoder.encode(packet), bytes.count <= MasalWatchPreviewInbox.maxEnvelopeBytes
        else { return nil }
        return bytes
    }
}

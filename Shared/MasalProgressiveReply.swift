import Foundation

/// Parser for the Claude text SSE passed through by the private worker.
struct MasalProgressiveReply {
    enum Failure: Error { case invalidEvent, unexpectedStop, incomplete }
    private struct Event: Decodable {
        struct Delta: Decodable {
            let type: String?
            let text: String?
            let stop_reason: String?
        }
        let type: String
        let delta: Delta?
    }

    private let revision: UInt64
    private var segments: MasalSpeechSegments
    private var header: String? = ""
    private var stopReason: String?
    private var outputBytes = 0
    private(set) var expression = "neutral"
    private(set) var completed = false

    init(revision: UInt64) {
        self.revision = revision
        segments = MasalSpeechSegments(revision: revision)
    }

    mutating func accept(line: String) throws -> [String] {
        guard !completed, line.hasPrefix("data:") else { return [] }
        guard line.utf8.count <= 16_384,
              let event = try? JSONDecoder().decode(Event.self, from: Data(line.dropFirst(5).utf8))
        else { throw Failure.invalidEvent }
        switch event.type {
        case "error":
            throw Failure.invalidEvent
        case "content_block_delta":
            guard event.delta?.type == "text_delta", let delta = event.delta?.text else { return [] }
            guard delta.utf8.count <= 8_000 - outputBytes else { throw Failure.invalidEvent }
            outputBytes += delta.utf8.count
            return try readText(delta)
        case "message_delta":
            if let reason = event.delta?.stop_reason { stopReason = reason }
            return []
        case "message_stop":
            switch stopReason {
            case nil, "end_turn", "stop_sequence":
                var output: [String] = []
                if let tail = header, !tail.hasPrefix("MIMIK:"), !"MIMIK:".hasPrefix(tail) {
                    output = try segments.append(tail, revision: revision)
                }
                output += segments.finish(revision: revision)
                completed = true
                return output
            case "max_tokens":
                // Already delivered sentences stay audible; never read a truncated tail.
                segments.cancel(revision: revision)
                completed = true
                return []
            default:
                throw Failure.unexpectedStop
            }
        default:
            return []
        }
    }

    func requireCompletion() throws {
        guard completed else { throw Failure.incomplete }
    }

    private mutating func readText(_ delta: String) throws -> [String] {
        guard let previous = header else { return try segments.append(delta, revision: revision) }
        let joined = previous + delta
        let start = joined.drop(while: \.isWhitespace)
        let marker = "MIMIK:"
        if marker.hasPrefix(start) {
            header = String(start)
            return []
        }
        if start.hasPrefix(marker) {
            guard let newline = start.firstIndex(where: \.isNewline) else {
                guard start.utf8.count <= 96 else { throw Failure.invalidEvent }
                header = String(start)
                return []
            }
            let label = start[..<newline].dropFirst(marker.count).trimmingCharacters(in: .whitespaces)
            let map = ["neşeli": "joy", "empatik": "concern", "ciddi": "serious", "şaşkın": "surprise",
                       "utangaç": "shy", "uykulu": "sleepy"]
            expression = map[label] ?? "neutral"
            header = nil
            return try segments.append(String(start[start.index(after: newline)...]), revision: revision)
        }
        header = nil
        return try segments.append(String(start), revision: revision)
    }
}

/// Bounded queue accounting. Epoch and chunk identity reject stale/duplicate
/// OS callbacks, including callbacks triggered by AVAudioPlayerNode.stop().
struct MasalQueuedAudio {
    struct Token: Hashable { let epoch: UUID; let chunk: Int }
    private(set) var epoch: UUID?
    private var next = 0
    private var pending: Set<Token> = []
    var hasCapacity: Bool { pending.count < 2 }
    var isEmpty: Bool { pending.isEmpty }

    mutating func begin() -> UUID {
        reset()
        let id = UUID()
        epoch = id
        return id
    }

    mutating func reserve(_ id: UUID) -> Token? {
        guard epoch == id, hasCapacity else { return nil }
        let token = Token(epoch: id, chunk: next)
        next += 1
        pending.insert(token)
        return token
    }

    @discardableResult mutating func complete(_ token: Token) -> Bool { pending.remove(token) != nil }

    mutating func reset() {
        epoch = nil
        pending.removeAll(keepingCapacity: true)
        next = 0
    }
}

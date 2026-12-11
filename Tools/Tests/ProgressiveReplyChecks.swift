import Foundation

private struct Failure: Error {}
private func check(_ condition: @autoclosure () -> Bool, _ label: String) throws {
    guard condition() else { print(label); throw Failure() }
}
private func delta(_ text: String) throws -> String {
    let object: [String: Any] = ["type": "content_block_delta", "delta": ["type": "text_delta", "text": text]]
    return "data: " + String(decoding: try JSONSerialization.data(withJSONObject: object), as: UTF8.self)
}

@main struct ProgressiveReplyChecks {
    static func main() throws {
        var first = MasalProgressiveReply(revision: 7)
        let segments0 = try first.accept(line: delta("MI"))
        let segments1 = try first.accept(line: delta("MIK:neşeli"))
        let segments2 = try first.accept(line: delta("\nPaket hazır. Şimdi"))
        try check(segments0.isEmpty && segments1.isEmpty, "split header stays silent")
        try check(segments2 == ["Paket hazır."] && !first.completed && first.expression == "joy", "first sentence delivered before provider ends")
        let segments3 = try first.accept(line: delta(" bakalım"))
        try check(segments3.isEmpty, "partial tail stays silent")
        do { try first.requireCompletion(); throw Failure() } catch MasalProgressiveReply.Failure.incomplete {}
        let last = try first.accept(line: #"data: {"type":"message_stop"}"#)
        try check(last == ["Şimdi bakalım"], "normal finish flushes tail exactly once")
        let again = try first.accept(line: #"data: {"type":"message_stop"}"#)
        try check(again.isEmpty, "duplicate event ignored")
        try first.requireCompletion()

        var truncated = MasalProgressiveReply(revision: 8)
        let unlabelled = try truncated.accept(line: delta("İlk cümle. Yarım kalan"))
        try check(unlabelled == ["İlk cümle."], "header is optional")
        _ = try truncated.accept(line: #"data: {"type":"message_delta","delta":{"stop_reason":"max_tokens"}}"#)
        let truncatedEnd = try truncated.accept(line: #"data: {"type":"message_stop"}"#)
        try check(truncatedEnd.isEmpty, "token-limited tail never spoken")
        try truncated.requireCompletion()

        var broken = MasalProgressiveReply(revision: 9)
        _ = try broken.accept(line: delta("MIMIK:ciddi\nTam olmayan"))
        do {
            _ = try broken.accept(line: #"data: {"type":"error"}"#)
            throw Failure()
        } catch MasalProgressiveReply.Failure.invalidEvent {}
        do { try broken.requireCompletion(); throw Failure() } catch MasalProgressiveReply.Failure.incomplete {}

        for count in 1...40 {
            var queue = MasalQueuedAudio()
            let a = queue.begin()
            guard let x = queue.reserve(a), let y = queue.reserve(a) else { throw Failure() }
            try check(queue.reserve(a) == nil && !queue.isEmpty, "two-slot backpressure")
            try check(queue.complete(x) && !queue.complete(x), "duplicate completion has no effect")
            try check(queue.hasCapacity && !queue.isEmpty, "one slot remains")
            queue.reset()
            let b = queue.begin()
            guard let z = queue.reserve(b) else { throw Failure() }
            try check(queue.reserve(a) == nil && !queue.complete(y), "an old callback cannot touch the new reply")
            try check(queue.complete(z) && queue.isEmpty && count > 0, "normal drain")
        }
        print("MAS-047: first sentence, interrupted stream, truncated tail and bounded playback ledger passed")
    }
}

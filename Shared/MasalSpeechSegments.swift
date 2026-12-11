import Foundation

/// Local, deterministic segmentation after the caller strips the control header.
/// Emits only complete segments while receiving a reply. The generation is tied
/// to the stream, not the audio player, so late deltas cannot restart playback.
struct MasalSpeechSegments {
    static let maxResponseBytes = 8_000
    static let preferredLength = 180
    private static let abbreviations: Set<String> = [
        "dr", "prof", "doç", "uzm", "av", "bkz", "örn", "ör", "vb", "vs",
        "sn", "dk", "sa", "s", "no", "cad", "sok", "mah", "hz", "yrd"
    ]
    private static let terminals: Set<Character> = [".", "!", "?", "…"]
    private static let closers: Set<Character> = ["”", "’", "\"", "'", ")", "]", "»"]

    enum Failure: Error { case answerTooLong }

    private let revision: UInt64
    private var buffer = ""
    private var receivedBytes = 0
    private var closed = false

    init(revision: UInt64) { self.revision = revision }

    mutating func append(_ delta: String, revision expected: UInt64) throws -> [String] {
        guard !closed, expected == revision else { return [] }
        let bytes = delta.utf8.count
        guard bytes <= Self.maxResponseBytes - receivedBytes else {
            cancel(revision: expected)
            throw Failure.answerTooLong
        }
        receivedBytes += bytes
        buffer += delta
        return extract()
    }

    /// Call only after confirmed normal completion, not on EOF, error or cancel.
    mutating func finish(revision expected: UInt64) -> [String] {
        guard !closed, expected == revision else { return [] }
        closed = true
        let result = buffer.trimmingCharacters(in: .whitespacesAndNewlines)
        buffer = ""
        return result.isEmpty ? [] : [result]
    }

    mutating func cancel(revision expected: UInt64) {
        guard expected == revision else { return }
        closed = true
        buffer = ""
    }

    private mutating func extract() -> [String] {
        var result: [String] = []
        while let count = Self.boundary(in: Array(buffer)) {
            let part = String(buffer.prefix(count)).trimmingCharacters(in: .whitespacesAndNewlines)
            buffer.removeFirst(count)
            if !part.isEmpty { result.append(part) }
        }
        return result
    }

    private static func boundary(in text: [Character]) -> Int? {
        guard text.count > 1 else { return nil }
        var idx = 0
        var nearbyBreak: Int?
        while idx < text.count {
            let ch = text[idx]
            if ch.isWhitespace && idx > 0 && idx <= preferredLength { nearbyBreak = idx + 1 }
            if terminals.contains(ch) {
                var end = idx + 1
                while end < text.count && terminals.contains(text[end]) { end += 1 }
                let punctuationEnd = end
                while end < text.count && closers.contains(text[end]) { end += 1 }
                if end < text.count, text[end].isWhitespace,
                   ch != "." || punctuationEnd > idx + 1 || !isAbbreviation(text, at: idx) {
                    // After closing quotes "dedi." and similar attributions belong
                    // to the same utterance. Wait for one character of context.
                    if end > punctuationEnd {
                        let next = text[end...].first { !$0.isWhitespace }
                        if next == nil { return nil }
                        if next?.isLowercase == true { idx = end; continue }
                    }
                    return end + 1
                }
                // Wait until we know whether trailing punctuation is followed by whitespace.
                idx = end
            } else {
                idx += 1
            }
            if idx > preferredLength, let nearbyBreak { return nearbyBreak }
        }
        return nil
    }

    private static func isAbbreviation(_ text: [Character], at dot: Int) -> Bool {
        var start = dot
        while start > 0 && (text[start - 1].isLetter || text[start - 1].isNumber || text[start - 1] == ".") {
            start -= 1
        }
        let word = String(text[start..<dot]).lowercased(with: Locale(identifier: "tr_TR"))
        if word.isEmpty { return false }
        if abbreviations.contains(word) { return true }
        if word.count == 1 && word.first?.isLetter == true { return true }
        let pieces = word.split(separator: ".", omittingEmptySubsequences: false)
        if pieces.count > 1 && pieces.allSatisfy({ $0.count == 1 && $0.first?.isLetter == true }) { return true }
        // Treat 1. / 2. at a segment's start as list markers, not a sentence.
        return start < dot && text[..<start].allSatisfy(\.isWhitespace) && text[start..<dot].allSatisfy(\.isNumber)
    }
}

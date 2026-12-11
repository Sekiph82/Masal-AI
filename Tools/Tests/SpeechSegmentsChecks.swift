import Foundation

private struct Failure: Error, CustomStringConvertible {
    let description: String
}
private func expect(_ actual: [String], _ wanted: [String], _ why: String) throws {
    if actual != wanted { throw Failure(description: "\(why): \(actual) != \(wanted)") }
}

@main struct SpeechSegmentsChecks {
    static func main() throws {
        var split = MasalSpeechSegments(revision: 8)
        try expect(split.append("Paket hazır", revision: 8), [], "wait for punctuation")
        try expect(split.append(".", revision: 8), [], "another token may follow a period")
        try expect(split.append(" Şimdi devam ediyorum", revision: 8), ["Paket hazır."], "emit before stream completes")
        try expect(split.finish(revision: 8), ["Şimdi devam ediyorum"], "natural final tail")
        try expect(split.finish(revision: 8), [], "tail is delivered once")

        let cases: [(String, [String])] = [
            ("Dr. Ayşe 2.5 sürümünü gördü. Devam edelim.", ["Dr. Ayşe 2.5 sürümünü gördü.", "Devam edelim."]),
            ("T.C. verisini aldım. Oran 3,5 çıktı.", ["T.C. verisini aldım.", "Oran 3,5 çıktı."]),
            ("“Hazır mısın?” dedi. Evet!", ["“Hazır mısın?” dedi.", "Evet!"]),
            ("Bir dakika… Olur.", ["Bir dakika…", "Olur."]),
            ("1. İlk iş tamam. 2. Son iş kaldı.", ["1. İlk iş tamam.", "2. Son iş kaldı."]),
            ("Bekle... Şimdi tamam.", ["Bekle...", "Şimdi tamam."]),
            ("Paket 1.2.3 sürümünde. Bağlantı example.com adresinde.", ["Paket 1.2.3 sürümünde.", "Bağlantı example.com adresinde."])
        ]
        for (text, wanted) in cases {
            var segmenter = MasalSpeechSegments(revision: 9)
            var result: [String] = []
            for char in text { result += try segmenter.append(String(char), revision: 9) }
            result += segmenter.finish(revision: 9)
            try expect(result, wanted, "character-by-character Turkish")
            for index in text.indices {
                var two = MasalSpeechSegments(revision: 9)
                var pieces = try two.append(String(text[..<index]), revision: 9)
                pieces += try two.append(String(text[index...]), revision: 9)
                pieces += two.finish(revision: 9)
                try expect(pieces, wanted, "all two-chunk boundaries")
            }
        }

        var interrupted = MasalSpeechSegments(revision: 10)
        try expect(interrupted.append("Eski cevap. ", revision: 9), [], "old generation suppressed")
        try expect(interrupted.append("Yarım", revision: 10), [], "partial reply")
        interrupted.cancel(revision: 10)
        try expect(interrupted.append(" kalan. ", revision: 10), [], "late after cancel")
        try expect(interrupted.finish(revision: 10), [], "do not speak an interrupted tail")

        let longText = Array(repeating: "Kısa parça", count: 90).joined(separator: " ")
        var length = MasalSpeechSegments(revision: 11)
        var pieces = try length.append(longText, revision: 11)
        guard pieces.count > 1 else { throw Failure(description: "long text should emit while receiving") }
        pieces += length.finish(revision: 11)
        try expect([pieces.joined(separator: " ")], [longText], "word boundaries preserved")
        var bounded = MasalSpeechSegments(revision: 12)
        do {
            _ = try bounded.append(String(repeating: "ş", count: 4001), revision: 12)
            throw Failure(description: "oversized answer must throw")
        } catch MasalSpeechSegments.Failure.answerTooLong {}
        try expect(bounded.finish(revision: 12), [], "oversized answer has no final tail")
        print("MAS-045: Turkish stream, UTF-8 bound, split boundaries and cancel passed")
    }
}

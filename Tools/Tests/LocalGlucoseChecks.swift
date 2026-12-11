import Foundation

// Runs MasalLocalGlucose against Tools/Tests/glucose_cases.json (same cases as the Python reference).
struct GlucoseCases: Decodable {
    struct Sample: Decodable { let mgdl: Double; let measured: String; let source: String }
    struct Summary: Decodable { let name: String; let enabled: Bool; let now: String; let sample: Sample?; let expect: String }
    let source: String
    let requests: [String]
    let not_requests: [String]
    let summaries: [Summary]
}

@main struct LocalGlucoseChecks {
    static func main() throws {
        let url = URL(fileURLWithPath: CommandLine.arguments[1])
        let cases = try JSONDecoder().decode(GlucoseCases.self, from: Data(contentsOf: url))
        let iso = ISO8601DateFormatter()
        precondition(cases.source == MasalLocalGlucose.loopBundle)
        for p in cases.requests { precondition(MasalLocalGlucose.isRequest(p), "request: \(p)") }
        for p in cases.not_requests { precondition(!MasalLocalGlucose.isRequest(p), "not request: \(p)") }
        for c in cases.summaries {
            let sample = c.sample.map {
                MasalLocalGlucose.Sample(mgdl: $0.mgdl, measured: iso.date(from: $0.measured)!, source: $0.source)
            }
            let got = MasalLocalGlucose.summary(sample, enabled: c.enabled, now: iso.date(from: c.now)!)
            precondition(got == c.expect, "\(c.name)\n got: \(got)\nwant: \(c.expect)")
        }
        print("Apple Loop glucose contract: \(cases.summaries.count) summaries, \(cases.requests.count)+\(cases.not_requests.count) intents")
    }
}

import Foundation

// Runs MasalLocalCalendar against Tools/Tests/calendar_cases.json (same cases as Android/server).
struct Cases: Decodable {
    struct Item: Decodable {
        let title: String
        let all_day: Bool?
        let start: String?, end: String?, start_date: String?, end_date: String?
    }
    struct Summary: Decodable { let name, zone, today, expect: String; let events: [Item] }
    let requests: [String]
    let not_requests: [String]
    let summaries: [Summary]
}

func ymd(_ s: String) -> (Int, Int, Int) {
    let p = s.split(separator: "-").map { Int($0)! }
    return (p[0], p[1], p[2])
}

@main struct LocalCalendarChecks {
    static func main() throws {
        let url = URL(fileURLWithPath: CommandLine.arguments[1])
        let cases = try JSONDecoder().decode(Cases.self, from: Data(contentsOf: url))
        let iso = ISO8601DateFormatter()
        for p in cases.requests { precondition(MasalLocalCalendar.isRequest(p), "request: \(p)") }
        for p in cases.not_requests { precondition(!MasalLocalCalendar.isRequest(p), "not request: \(p)") }
        for c in cases.summaries {
            let events = c.events.map { e -> MasalLocalCalendar.Event in
                if e.all_day == true {
                    let (a, b, d) = ymd(e.start_date!), (x, y, z) = ymd(e.end_date!)
                    return .init(title: e.title, allDay: true, start: MasalLocalCalendar.epochDay(year: a, month: b, day: d)!,
                                 end: MasalLocalCalendar.epochDay(year: x, month: y, day: z)!)
                }
                return .init(title: e.title, allDay: false,
                             start: Int64(iso.date(from: e.start!)!.timeIntervalSince1970 * 1000),
                             end: Int64(iso.date(from: e.end!)!.timeIntervalSince1970 * 1000))
            }
            let (y, m, d) = ymd(c.today)
            let got = MasalLocalCalendar.summary(events, year: y, month: m, day: d, zone: TimeZone(identifier: c.zone)!)
            precondition(got == c.expect, "\(c.name)\n got: \(got)\nwant: \(c.expect)")
        }
        print("Apple calendar contract: \(cases.summaries.count) summaries, \(cases.requests.count)+\(cases.not_requests.count) intents")
    }
}

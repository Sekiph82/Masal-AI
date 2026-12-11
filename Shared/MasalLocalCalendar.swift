import Foundation
#if os(iOS)
import EventKit
#endif

/// Phone-only "today in my calendar". Mirrors Android CalendarDay.java and
/// Tools/Tests/calendar_cases.json. Only title and time are used; nothing is sent or logged.
enum MasalLocalCalendar {
    static let enabledKey = "masal.calendar.enabled"
    static let disabled = "Takvim okuma kapalı. MASAL ayarlarından açabilirsin."
    static let denied = "Takvim izni verilmedi. Telefon ayarlarından MASAL'a takvim izni verebilirsin."
    static let unavailable = "Takvime şu an ulaşılamadı."
    static let phoneOnly = "Takvim yalnız telefonda okunur."
    static let requests: Set<String> = [
        "bugun takvimimde ne var", "bugun takvimde ne var", "takvimimde bugun ne var",
        "bugun takvimimde neler var", "bugunku takvimim", "bugunku takvimimi oku",
        "bugun takvimimi oku", "takvimimi oku", "bugun ne randevum var"]
    private static let maxSpoken = 5
    private static let maxTitle = 60

    /// Timed events use epoch milliseconds; all-day events use epoch days [start, end).
    struct Event: Equatable, Sendable {
        let title: String
        let allDay: Bool
        let start: Int64
        let end: Int64
    }

    static func fold(_ utterance: String) -> String {
        let map: [Character: Character] = ["ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
                                           "â": "a", "î": "i", "û": "u"]
        let lowered = utterance.lowercased(with: Locale(identifier: "tr_TR"))
        let mapped = String(lowered.map { raw -> Character in
            let c = map[raw] ?? raw
            return ("a"..."z").contains(c) || ("0"..."9").contains(c) ? c : " "
        })
        return mapped.split(separator: " ").joined(separator: " ")
    }

    static func isRequest(_ utterance: String) -> Bool { requests.contains(fold(utterance)) }

    static func calendar(_ zone: TimeZone) -> Calendar {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = zone
        return cal
    }

    /// Local calendar day [00:00, next 00:00); DST days are not 24 hours.
    static func dayBounds(year: Int, month: Int, day: Int, zone: TimeZone) -> (Int64, Int64)? {
        let cal = calendar(zone)
        guard let start = cal.date(from: DateComponents(year: year, month: month, day: day)),
              let end = cal.date(byAdding: .day, value: 1, to: start) else { return nil }
        return (Int64((start.timeIntervalSince1970 * 1000).rounded()), Int64((end.timeIntervalSince1970 * 1000).rounded()))
    }

    static func epochDay(year: Int, month: Int, day: Int) -> Int64? {
        guard let d = calendar(TimeZone(identifier: "UTC")!).date(from: DateComponents(year: year, month: month, day: day))
        else { return nil }
        return Int64((d.timeIntervalSince1970 / 86_400).rounded(.down))
    }

    static func summary(_ events: [Event], year: Int, month: Int, day: Int, zone: TimeZone) -> String {
        guard let bounds = dayBounds(year: year, month: month, day: day, zone: zone),
              let today = epochDay(year: year, month: month, day: day) else { return unavailable }
        let (dayStart, dayEnd) = bounds
        let chosen = events.filter { e in
            e.allDay ? (e.start <= today && today < e.end) : (e.end > dayStart && e.start < dayEnd)
        }.sorted { a, b in
            if a.allDay != b.allDay { return a.allDay }
            return a.allDay ? false : a.start < b.start
        }
        guard !chosen.isEmpty else { return "Bugün takviminde etkinlik yok." }
        let cal = calendar(zone)
        var out = "Bugün \(chosen.count) etkinlik var."
        for e in chosen.prefix(maxSpoken) {
            let name = title(e.title)
            if e.allDay { out += " Tüm gün: \(name)." }
            else if e.start < dayStart { out += " Dünden devam eden: \(name)." }
            else {
                let t = Date(timeIntervalSince1970: Double(e.start) / 1000)
                let h = cal.component(.hour, from: t), m = cal.component(.minute, from: t)
                out += " Saat \(h).\(m < 10 ? "0" : "")\(m): \(name)."
            }
        }
        if chosen.count > maxSpoken { out += " \(chosen.count - maxSpoken) etkinlik daha var." }
        return out
    }

    static func title(_ raw: String) -> String {
        var t = raw.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
        if t.count > maxTitle {
            // Keep whole words: a word ending exactly at the limit stays.
            let window = String(t.prefix(maxTitle + 1))
            if let cut = window.lastIndex(of: " "), cut > window.startIndex { t = String(window[..<cut]) }
            else { t = String(t.prefix(maxTitle)) }
        }
        while let last = t.last, last.isWhitespace || ".,;:!?".contains(last) { t.removeLast() }
        return t.isEmpty ? "Başlıksız etkinlik" : t
    }
}

#if os(iOS)
/// EventKit needs full event access to read; this type only queries, it never saves or removes.
@MainActor final class MasalCalendarReader {
    private let store = EKEventStore()

    static var enabled: Bool { UserDefaults.standard.bool(forKey: MasalLocalCalendar.enabledKey) }

    func today(now: Date = Date()) async -> String {
        guard Self.enabled else { return MasalLocalCalendar.disabled }
        switch EKEventStore.authorizationStatus(for: .event) {
        case .fullAccess: break
        case .notDetermined:
            guard (try? await store.requestFullAccessToEvents()) == true else { return MasalLocalCalendar.denied }
        default: return MasalLocalCalendar.denied
        }
        let zone = TimeZone.current
        let cal = MasalLocalCalendar.calendar(zone)
        let parts = cal.dateComponents([.year, .month, .day], from: now)
        guard let year = parts.year, let month = parts.month, let day = parts.day,
              let start = cal.date(from: parts), let end = cal.date(byAdding: .day, value: 1, to: start),
              let from = cal.date(byAdding: .day, value: -1, to: start),
              let to = cal.date(byAdding: .day, value: 1, to: end) else { return MasalLocalCalendar.unavailable }
        let found = store.events(matching: store.predicateForEvents(withStart: from, end: to, calendars: nil))
        let events = found.prefix(200).compactMap { e -> MasalLocalCalendar.Event? in
            guard let s = e.startDate, let f = e.endDate else { return nil }
            if e.isAllDay {
                let a = cal.dateComponents([.year, .month, .day], from: s)
                let b = cal.dateComponents([.year, .month, .day], from: f.addingTimeInterval(-1))
                guard let sd = MasalLocalCalendar.epochDay(year: a.year!, month: a.month!, day: a.day!),
                      let ed = MasalLocalCalendar.epochDay(year: b.year!, month: b.month!, day: b.day!) else { return nil }
                return .init(title: e.title ?? "", allDay: true, start: sd, end: max(ed + 1, sd + 1))
            }
            return .init(title: e.title ?? "", allDay: false,
                         start: Int64((s.timeIntervalSince1970 * 1000).rounded()),
                         end: Int64((f.timeIntervalSince1970 * 1000).rounded()))
        }
        return MasalLocalCalendar.summary(events, year: year, month: month, day: day, zone: zone)
    }
}
#endif

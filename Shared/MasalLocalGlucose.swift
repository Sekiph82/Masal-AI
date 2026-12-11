import Foundation
#if canImport(HealthKit)
import HealthKit
#endif

/// MAS-020: newest blood glucose that the Loop app wrote to HealthKit, read on this iPhone/Watch only.
/// Mirrors Tools/Tests/glucose_cases.json. Display only: no dosing, no writing, never sent or logged.
enum MasalLocalGlucose {
    static let enabledKey = "masal.loop.enabled"
    static let loopBundle = "com.C8NYQF627W.loopkit.Loop"
    static let maxAge: TimeInterval = 15 * 60
    static let disabled = "Loop okuma kapalı. MASAL ayarlarından açabilirsin."
    static let missing = "Loop'tan glikoz kaydı bulunamadı. İzin kapalıysa Sağlık ayarlarından açabilirsin."
    static let stale = "Loop'tan güncel değer yok."
    static let invalid = "Loop kaydı doğrulanamadı."
    static let unavailable = "Sağlık verisine şu an ulaşılamadı."
    static let requests: Set<String> = [
        "loop u goster", "loopu goster", "sekerim kac", "kan sekerim kac", "glikozum kac",
        "loop ne diyor", "loop degerim ne", "seker degerim ne"]

    struct Sample: Equatable, Sendable {
        let mgdl: Double
        let measured: Date
        let source: String
    }

    static func isRequest(_ utterance: String) -> Bool { requests.contains(MasalLocalCalendar.fold(utterance)) }

    /// `sample` is the newest Loop-sourced record the reader found (nil when none).
    static func summary(_ sample: Sample?, enabled: Bool, now: Date) -> String {
        guard enabled else { return disabled }
        guard let sample, sample.source == loopBundle else { return missing }
        guard sample.mgdl.isFinite, sample.mgdl > 0, sample.mgdl < 1000, sample.measured <= now else { return invalid }
        let age = now.timeIntervalSince(sample.measured)
        guard age <= maxAge else { return stale }
        let minutes = Int(age / 60)
        let value = Int(sample.mgdl.rounded())
        return "Loop'tan son değer \(value) mg/dL, " + (minutes < 1 ? "az önce." : "\(minutes) dakika önce.")
    }
}

#if canImport(HealthKit)
/// Requests read access to blood glucose only (toShare is empty); queries, never saves or deletes.
@MainActor final class MasalGlucoseReader {
    private let store = HKHealthStore()

    static var enabled: Bool { UserDefaults.standard.bool(forKey: MasalLocalGlucose.enabledKey) }

    func latest(now: Date = Date()) async -> String {
        guard Self.enabled else { return MasalLocalGlucose.disabled }
        guard HKHealthStore.isHealthDataAvailable(),
              let type = HKQuantityType.quantityType(forIdentifier: .bloodGlucose) else { return MasalLocalGlucose.unavailable }
        do {
            // iOS does not reveal a read denial; a denied or revoked permission simply returns no samples.
            try await store.requestAuthorization(toShare: [], read: [type])
            let samples = try await query(type, since: now.addingTimeInterval(-6 * 3600))
            let unit = HKUnit(from: "mg/dL")
            let loop = samples.first { $0.sourceRevision.source.bundleIdentifier == MasalLocalGlucose.loopBundle }
            let sample = loop.map {
                MasalLocalGlucose.Sample(mgdl: $0.quantity.doubleValue(for: unit), measured: $0.startDate,
                                         source: $0.sourceRevision.source.bundleIdentifier)
            }
            return MasalLocalGlucose.summary(sample, enabled: true, now: now)
        } catch {
            return MasalLocalGlucose.unavailable
        }
    }

    private func query(_ type: HKQuantityType, since: Date) async throws -> [HKQuantitySample] {
        let predicate = HKQuery.predicateForSamples(withStart: since, end: nil, options: [])
        let newest = NSSortDescriptor(key: HKSampleSortIdentifierStartDate, ascending: false)
        return try await withCheckedThrowingContinuation { continuation in
            let q = HKSampleQuery(sampleType: type, predicate: predicate, limit: 100, sortDescriptors: [newest]) { _, found, error in
                if let error { continuation.resume(throwing: error) }
                else { continuation.resume(returning: (found as? [HKQuantitySample]) ?? []) }
            }
            store.execute(q)
        }
    }
}
#endif

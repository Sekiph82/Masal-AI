import Foundation

@main struct AppleMarkerClockChecks {
    typealias Clock = MasalAppleMarkerClock
    static func main() {
        func marker(_ i: Int?, _ bytes: Int, _ p: String) -> Clock.Marker {
            .init(bufferIndex: i, byteOffset: bytes, phoneme: p)
        }
        let buffers = Array(repeating: Clock.Buffer(frameCount: 4_800, sourceBytesPerFrame: 4), count: 2)
        precondition(Clock.closures(sourceRate: 48_000, buffers: buffers, markers: [
            marker(0, 14_400, "B"), marker(1, 1_920, "a"), marker(1, 4_800, "m"), marker(1, 9_600, "u")
        ]) == [1_200..<1_760, 2_000..<2_400])
        precondition(Clock.closures(sourceRate: 48_000, buffers: buffers, markers: [
            marker(nil, 12, "p"), marker(1, 16, "a")
        ]).isEmpty)
        for pair in [[marker(0, 1, "p"), marker(1, 16, "a")],
                     [marker(0, 19_200, "p"), marker(1, 16, "a")],
                     [marker(1, 16, "p"), marker(0, 12, "a")],
                     [marker(0, 0, "p"), marker(0, 4, "a")],
                     [marker(0, 0, "a"), marker(0, 24, "m")],
                     []] {
            precondition(Clock.closures(sourceRate: 48_000, buffers: buffers, markers: pair).isEmpty)
        }
        precondition(Clock.closures(sourceRate: .infinity, buffers: buffers, markers: [
            marker(0, 0, "p"), marker(0, 24, "a")
        ]).isEmpty)
        let sparse = Array(repeating: Clock.Buffer(frameCount: 4_800, sourceBytesPerFrame: 2), count: 4)
        precondition(Clock.closures(sourceRate: 48_000, buffers: sparse, markers: [
            marker(0, 0, "p"), marker(3, 0, "a")
        ]).isEmpty)
        print("Apple marker clock synthetic checks passed")
    }
}

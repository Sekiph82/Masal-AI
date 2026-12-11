import Foundation

typealias Timeline = MasalAvatarTimeline

private struct TestFailure: Error, CustomStringConvertible {
    let description: String
}
private func check(_ value: @autoclosure () -> Bool, _ message: String) throws {
    if !value() { throw TestFailure(description: message) }
}
private func pcm(_ revision: UInt64, _ index: UInt32, _ start: Int, _ count: Int = 800) -> Timeline.PCM {
    .init(revision: revision, index: index, start: start, bytes: Data(repeating: 1, count: count * 2))
}
private func frame(_ revision: UInt64, _ pts: Int) -> Timeline.Frame {
    .init(revision: revision, pts: pts, width: 2, height: 2, rowBytes: 8, bgra: Data(repeating: 0, count: 16))
}

@main struct RunTimelineChecks {
    static func main() throws {
        try orderAndClock()
        try endVersusCut()
        try fallback()
        try storageLimits()
        try invalidMedia()
        try reorderScenarios()
        print("MAS-051: six synthetic A/V suites passed")
    }

    static func orderAndClock() throws {
        var line = Timeline()
        try check(line.begin(revision: 1), "begin")
        try check(line.append(pcm(1, 1, 800)) == .outOfOrder, "missing first chunk")
        try check(line.append(pcm(1, 0, 0)) == .accepted, "first chunk")
        try check(line.append(pcm(1, 0, 0)) == .outOfOrder, "duplicate chunk")
        try check(line.append(pcm(1, 1, 801)) == .outOfOrder, "sample gap")
        try check(line.append(frame(1, 0)) == .accepted, "initial video")
        try check(line.append(frame(1, 400)) == .accepted, "second frame")
        try check(line.append(frame(1, 200)) == .outOfOrder, "out-of-order frame")
        try check(line.advance(revision: 1, audibleSamples: 400) == nil, "cannot advance before handoff")
        try check(line.takePCM(revision: 1) == pcm(1, 0, 0), "only chosen player takes PCM")
        try check(line.advance(revision: 1, audibleSamples: 300)?.pts == 0, "playback determines frame")
        try check(line.advance(revision: 1, audibleSamples: 100) == nil, "clock cannot go backwards")
        try check(line.advance(revision: 1, audibleSamples: 400)?.pts == 400, "second frame due")
    }

    static func endVersusCut() throws {
        var line = Timeline()
        line.begin(revision: 11)
        _ = line.append(pcm(11, 0, 0))
        _ = line.append(pcm(11, 1, 800))
        try check(line.finishInput(revision: 11) && line.phase == .draining, "natural end drains")
        try check(line.append(pcm(11, 2, 1600)) == .stale, "no audio after end")
        _ = line.takePCM(revision: 11)
        _ = line.advance(revision: 11, audibleSamples: 800)
        try check(line.phase == .draining, "do not cut queued audio")
        _ = line.takePCM(revision: 11)
        _ = line.advance(revision: 11, audibleSamples: 1600)
        try check(line.phase == .finished, "finishes only after hearing tail")
        try check(!line.begin(revision: 11), "revision cannot be reused")
        line.begin(revision: 12)
        _ = line.append(pcm(12, 0, 0))
        _ = line.append(frame(12, 0))
        try check(line.cancel(revision: 12) && line.pendingPCM == 0 && line.pendingFrames == 0, "cut flush")
        try check(line.append(frame(12, 10)) == .stale && line.takePCM(revision: 12) == nil, "ignore late callbacks")
        line.begin(revision: 13)
        try check(line.append(pcm(12, 0, 0)) == .stale && !line.cancel(revision: 12), "old turn cannot affect new")
    }

    static func fallback() throws {
        for drained in [false, true] {
            var line = Timeline()
            line.begin(revision: 20)
            _ = line.append(pcm(20, 0, 0))
            _ = line.append(pcm(20, 1, 800))
            _ = line.takePCM(revision: 20)
            _ = line.advance(revision: 20, audibleSamples: 800)
            _ = line.append(frame(20, 800))
            if drained { _ = line.finishInput(revision: 20) }
            try check(line.useVisualFallback(revision: 20) && line.pendingFrames == 0, "visual only fallback")
            try check(line.append(frame(20, 900)) == .stale, "failed renderer never regains control")
            try check(line.takePCM(revision: 20)?.index == 1, "audio not replayed or dropped")
            try check(line.advance(revision: 20, audibleSamples: 1600) == nil, "no fabricated lips")
            if !drained { _ = line.finishInput(revision: 20) }
            try check(line.phase == .finished, "fallback still uses natural end")
        }
    }

    static func storageLimits() throws {
        var line = Timeline()
        line.begin(revision: 3)
        for i in 0..<5 {
            try check(line.append(pcm(3, UInt32(i), i * 3200, 3200)) == .accepted, "up to one second")
            _ = line.takePCM(revision: 3)
        }
        try check(line.append(pcm(3, 5, 16000, 3200)) == .backpressure, "dequeue isn't audible progress")
        _ = line.advance(revision: 3, audibleSamples: 3200)
        try check(line.append(pcm(3, 5, 16000, 3200)) == .accepted, "retry after clock advances")
        try check(line.append(frame(3, 1919)) == .tooLate, "drop late render callback")
        for pts in [3000, 3200, 3400, 3600] {
            try check(line.append(frame(3, pts)) == .accepted, "up to four frames")
        }
        try check(line.append(frame(3, 3800)) == .backpressure, "bounded frame count")
        try check(line.advance(revision: 3, audibleSamples: 4000)?.pts == 3600, "show newest due frame only")
        try check(line.append(frame(3, 9000)) == .backpressure, "future frame lead bounded")
        try check(line.append(frame(3, 4001)) == .accepted, "future frame can be retried")
        var small = Timeline()
        small.begin(revision: 4)
        for i in 0..<32 { try check(small.append(pcm(4, UInt32(i), i, 1)) == .accepted, "small PCM blocks") }
        try check(small.append(pcm(4, 32, 32, 1)) == .backpressure, "PCM entry count also bounded")
    }

    static func invalidMedia() throws {
        var line = Timeline()
        line.begin(revision: 5)
        try check(line.append(pcm(5, 0, -1)) == .malformed, "negative offset")
        try check(line.append(pcm(5, 0, 0, 3201)) == .malformed, "oversized PCM")
        try check(line.append(.init(revision: 5, index: 0, start: 0, bytes: Data([1]))) == .malformed, "odd PCM")
        try check(line.append(.init(revision: 5, pts: 0, width: Int.max, height: 2, rowBytes: 1, bgra: Data())) == .malformed, "unsafe geometry")
        try check(line.append(.init(revision: 5, pts: 0, width: 2, height: 2, rowBytes: 7, bgra: Data(repeating: 0, count: 14))) == .malformed, "invalid row width")
        try check(line.append(.init(revision: 5, pts: 0, width: 2, height: 2, rowBytes: 8, bgra: Data())) == .malformed, "incomplete frame")
        try check(line.finishInput(revision: 5) && line.phase == .finished, "empty end has no audio")
    }

    static func reorderScenarios() throws {
        for turn in UInt64(100)..<350 {
            var line = Timeline()
            line.begin(revision: turn)
            let late = turn - 1
            for index in 0..<12 {
                let offset = index * 800
                try check(line.append(pcm(late, UInt32(index), offset)) == .stale, "old PCM dropped")
                try check(line.append(frame(late, offset)) == .stale, "old frame dropped")
                try check(line.append(pcm(turn, UInt32(index), offset)) == .accepted, "valid next audio")
                _ = line.takePCM(revision: turn)
                try check(line.append(frame(turn, offset)) == .accepted, "valid next frame")
                try check(line.advance(revision: turn, audibleSamples: offset)?.pts == offset, "same-clock frame")
            }
            line.cancel(revision: turn)
            try check(line.advance(revision: turn, audibleSamples: 9600) == nil, "cancel blocks clock callbacks")
        }
    }
}

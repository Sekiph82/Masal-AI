"""Verify MASAL idle source clips, phase wiring, and production shuffle without a build."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "Android/app/src/main/java/app/masal/android"
MEDIA = ROOT / "Assets/Animations/V6"
GESTURES = {"listening", "smile", "wink"}
BASE = {"listening", "smile", "joy", "surprise", "thinking", "wink", "shy", "sleepy"}


def verify_media() -> None:
    manifest = json.loads((MEDIA / "manifest.json").read_text(encoding="utf-8"))
    assert (manifest["set"], manifest["fps"], manifest["frames_per_clip"], manifest["duration_ms"]) == ("V6", 24, 192, 8000)
    assert set(manifest["idle"]) == GESTURES
    neutral = MEDIA / manifest["neutral"]["file"]
    assert hashlib.sha256(neutral.read_bytes()).hexdigest() == manifest["neutral"]["sha256"]
    entries = {e["id"]: e for e in manifest["assets"]}
    assert len(manifest["assets"]) == len(entries) == 8 and entries.keys() == BASE
    for key, entry in entries.items():
        clip = MEDIA / entry["video"]
        assert entry["video"] == key + ".mp4"
        assert hashlib.sha256(clip.read_bytes()).hexdigest() == entry["sha256"], str(clip)
        info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,r_frame_rate,nb_frames,width,height:format=duration", "-of", "json", str(clip)]))
        kinds = sorted(st["codec_type"] for st in info["streams"])
        assert kinds == ["audio", "video"], str(clip)
        video = next(st for st in info["streams"] if st["codec_type"] == "video")
        assert (video["r_frame_rate"], video["nb_frames"], video["width"], video["height"]) == ("24/1", "192", 720, 1280), str(clip)
        assert abs(float(info["format"]["duration"]) - 8) <= .05, str(clip)
    print("8 V6 clips: exact hashes, 192 frames at 24 FPS, 720x1280, 8 seconds with sound")


def java_command() -> str:
    """Prefer JAVA_HOME: single-file source launch needs Java 11+, PATH may hold an older JRE."""
    home = os.environ.get("JAVA_HOME")
    if home:
        candidate = Path(home) / "bin" / ("java.exe" if os.name == "nt" else "java")
        if candidate.is_file():
            return str(candidate)
    return "java"


def verify_android(tmp: Path) -> None:
    source = (ANDROID / "IdleGestures.java").read_text(encoding="utf-8")
    body = source[source.index("final class IdleGestures"):]
    harness = tmp / "IdleContract.java"
    harness.write_text("""package app.masal.android;
import java.util.*;
final class IdleContract {
  public static void main(String[] args) {
    Set<String> expected = Set.of("listening", "smile", "wink");
    for (int seed=0; seed<64; seed++) {
      IdleGestures bag = new IdleGestures(new Random(seed));
      String previous = "";
      for (int round=0; round<100; round++) {
        Set<String> seen = new HashSet<>();
        for (int step=0; step<3; step++) {
          String next = bag.next();
          if (previous.equals(next)) throw new AssertionError("adjacent duplicate");
          seen.add(next);
          previous = next;
        }
        if (!expected.equals(seen)) throw new AssertionError("missing gesture");
      }
    }
  }
}
""" + body, encoding="utf-8")
    subprocess.run([java_command(), "-Dfile.encoding=UTF-8", str(harness)], check=True)
    face = (ANDROID / "FaceDisplay.java").read_text(encoding="utf-8")
    # No fixed idle timers: each clip ends naturally and the next idle clip is drawn at random.
    assert "postDelayed" not in face and "setOnCompletionListener" in face and "idleGestures.next()" in face
    assert re.search(r"void startSpeech[^\n]+\n\s*cancelIdle\(", face)
    assert "else { cancelIdle(); stopMotion(); }" in face and "enabled" in face
    gradle = (ROOT / "Android/app/build.gradle").read_text(encoding="utf-8")
    assert "Animations/V6" in gradle and "neutral.jpg" in gradle
    activity = (ANDROID / "MasalActivity.java").read_text(encoding="utf-8")
    assert "3000)" not in activity and "face.audible()" in activity
    print("Android: 6,400 seeded production bags; no timers, speech cancellation and asset staging checked")


def verify_apple(tmp: Path) -> None:
    source = (ROOT / "Shared/MasalFace.swift").read_text(encoding="utf-8")
    begin = source.index("    private static func makeIdleOrder<R:")
    end = source.index("    private func speechMotion", begin)
    policy = source[begin:end].replace("private static func", "static func", 1)
    assert re.findall(r'"([a-z_]+)"', policy) and set(re.findall(r'"([a-z_]+)"', policy)) == GESTURES
    assert "bag.first == order.last" in policy and "bag.last == order.first" in policy
    assert "idleElapsed / length" in source and "clipDuration" in source and "elapsed >= 12" not in source
    assert "paused: !isAnimating" in source and "if phase == .background" in source and "model.close()" in source
    if not shutil.which("swift"):
        print("Apple: source and cadence checked; seeded Swift runtime test skipped (Swift unavailable)")
        return
    harness = tmp / "IdleContract.swift"
    harness.write_text("enum Plan {\n" + policy + """}
struct RNG: RandomNumberGenerator {
    var state: UInt64
    mutating func next() -> UInt64 {
        state &+= 0x9E3779B97F4A7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58476D1CE4E5B9
        z = (z ^ (z >> 27)) &* 0x94D049BB133111EB
        return z ^ (z >> 31)
    }
}
let expected: Set<String> = ["listening", "smile", "wink"]
for seed in 0..<64 {
    var rng = RNG(state: UInt64(seed))
    let order = Plan.makeIdleOrder(using: &rng)
    precondition(order.count == 72 && order.first != order.last)
    for start in stride(from: 0, to: order.count, by: 3) {
        precondition(Set(order[start..<start + 3]) == expected)
    }
    for pair in zip(order, order.dropFirst()) { precondition(pair.0 != pair.1) }
}
""", encoding="utf-8")
    subprocess.run(["swift", str(harness)], check=True)
    print("Apple: 64 seeded production runs passed")


if __name__ == "__main__":
    verify_media()
    with tempfile.TemporaryDirectory() as directory:
        verify_android(Path(directory))
        verify_apple(Path(directory))

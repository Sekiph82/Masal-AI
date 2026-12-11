"""Rebuild every V4 expression clip as a 2 s clip anchored on one neutral face.

Layout (30 FPS, 60 frames): 0.5 s neutral hold, 1 s of the clip's own movement, 0.5 s neutral hold.
The neutral face is frame 0 of listening.mp4 (kept as-is as the neutral loop). The 1 s window is the
part of each source clip that moves farthest from neutral; it fades in/out over 0.2 s inside that
second so the hold-to-motion change has no cut. Output: Assets/Animations/V5 (V4 is untouched).
"""
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Assets" / "Animations" / "V4"
DST = ROOT / "Assets" / "Animations" / "V5"
SIDE, FPS = 336, 30
HOLD, MOVE, RAMP = 15, 30, 6  # 0.5 s neutral, 1 s motion, 0.2 s fades inside the motion


def frames(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={SIDE}:{SIDE},fps={FPS}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SIDE, SIDE, 3).astype(np.float32)


def write(path: Path, data: np.ndarray) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIDE}x{SIDE}",
                    "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
                   input=np.clip(data.round(), 0, 255).astype(np.uint8).tobytes(), check=True)


def anchored(clip: np.ndarray, neutral: np.ndarray) -> np.ndarray:
    distance = np.abs(clip - neutral).mean(axis=(1, 2, 3))
    start = int(np.argmax(np.convolve(distance, np.ones(MOVE), "valid")))
    t = np.arange(RAMP, dtype=np.float32) / RAMP
    ramp = t * t * (3 - 2 * t)
    w = np.ones(MOVE, np.float32)
    w[:RAMP] = ramp
    w[MOVE - RAMP:] = ramp[::-1]
    w = w[:, None, None, None]
    motion = neutral * (1 - w) + clip[start:start + MOVE] * w
    hold = np.repeat(neutral[None], HOLD, axis=0)
    return np.concatenate([hold, motion, hold])


def main() -> int:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    neutral = frames(SRC / "listening.mp4")[0]
    DST.mkdir(exist_ok=True)
    for asset in manifest["assets"]:
        source = SRC / asset["video"]
        if not source.exists():  # approved wink clips are staged from Preview/
            source = ROOT / "Preview" / asset["preview_file"]
        clip = frames(source)
        target = DST / asset["video"]
        if asset["id"] == "listening":
            write(target, clip)  # the neutral loop itself stays 3 s
        else:
            write(target, anchored(clip, neutral))
        asset["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
        print(asset["id"], "done")
    manifest["set"] = "V5"
    manifest["neutral_anchor"] = "listening.mp4 frame 0"
    manifest["clip_layout"] = "expressions: 0.5 s neutral, 1 s motion, 0.5 s neutral (60 frames); listening: 3 s loop (90 frames)"
    manifest["duration_ms"] = 2000
    manifest["frames_per_clip"] = 60
    (DST / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

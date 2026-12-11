"""Make every V4 clip start and end on the same neutral frame so clips chain without jumps.

The neutral frame is frame 0 of listening.mp4. Each clip keeps its own motion in the middle;
the first and last RAMP frames blend from/to the neutral frame (smoothstep), and frame 0 and
the final frame are exactly the neutral frame. Output: Assets/Animations/V5 (V4 is untouched).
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
SIDE, FPS, RAMP = 336, 30, 15  # 0.5 s in and out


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


def weights(n: int) -> np.ndarray:
    w = np.ones(n, np.float32)
    t = np.arange(RAMP, dtype=np.float32) / RAMP
    ramp = t * t * (3 - 2 * t)
    w[:RAMP] = ramp
    w[n - RAMP:] = ramp[::-1]
    w[0] = w[-1] = 0
    return w


def main() -> int:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    neutral = frames(SRC / "listening.mp4")[0]
    DST.mkdir(exist_ok=True)
    for asset in manifest["assets"]:
        source = SRC / asset["video"]
        if not source.exists():  # approved wink clips are staged from Preview/
            source = ROOT / "Preview" / asset["preview_file"]
        clip = frames(source)
        w = weights(len(clip))[:, None, None, None]
        out = neutral * (1 - w) + clip * w
        target = DST / asset["video"]
        write(target, out)
        asset["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
        print(asset["id"], len(clip), "frames")
    manifest["neutral_anchor"] = "listening.mp4 frame 0; every clip starts and ends on it"
    (DST / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

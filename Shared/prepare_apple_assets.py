"""Stage V6 expression frames, clip sounds and the V6 neutral photo's speech atlas; does not build an app."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[1]
V6 = ROOT / "Assets" / "Animations" / "V6"
# Apple frames: the whole 9:16 picture (face and T-shirt print), 24 FPS.
W, H = 360, 640
# Mouth of V6 neutral.jpg at W x H (source geometry: manifest "mouth", fractions of width).
CX, SEAM, HALF = 192.0, 311.0, 31.0
SCALE = HALF / 67  # the V4 atlas was tuned for a 67 px half-mouth at 722 px
PATCH = (153, 293, 233, 359)


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def speech_atlas(dest: Path, neutral: Path) -> None:
    dest.mkdir(exist_ok=True, parents=True)
    base = np.asarray(Image.open(neutral).convert("RGB").resize((W, H), Image.LANCZOS), dtype=np.float32)
    y, x = np.mgrid[:H, :W].astype(np.float32)
    left, top, right, bottom = PATCH
    edge = (smooth((x - left) / 2) * smooth((right - 1 - x) / 2)
            * smooth((y - top) / 2) * smooth((bottom - 1 - y) / 3))[..., None]
    for width, stretch in (("narrow", 0.73), ("medium", 1), ("wide", 1.09)):
        ratio = (x - CX) / (HALF * stretch)
        lateral = np.maximum(0, 1 - ratio * ratio) ** 1.16
        seam = SEAM + 2 * SCALE * np.maximum(0, 1 - ratio * ratio)
        for level in range(1, 9):
            opening = level / 8 * 31 * SCALE * lateral
            upper = seam - opening * .20
            lower = seam + opening * .80
            up_w, down_w = 29 * SCALE, 89 * SCALE
            above = smooth((y - seam + up_w) / np.maximum(upper - seam + up_w, .1))
            below = 1 - smooth((y - lower - 10 * SCALE) / (down_w - 10 * SCALE))
            source_y = np.where(y < upper, y + (seam - upper) * above,
                                np.where(y > lower, y + (seam - lower) * below, seam))
            source_y = np.where(lateral > 0, source_y, y)
            lip = np.stack([map_coordinates(base[..., c], (source_y, x), order=1,
                                             mode="nearest", prefilter=False) for c in range(3)], axis=-1)
            mask = (smooth((y - upper) / (.9 * SCALE))
                    * smooth((lower - y) / (.9 * SCALE)) * smooth(lateral / .13))[..., None]
            depth = np.clip((y - upper) / np.maximum(opening, .05), 0, 1)
            light = (.16 + .51 * np.exp(-((depth - .85) / .40) ** 2)) * (1 - .52 * np.clip(abs(ratio), 0, 1) ** 2)
            cavity = np.array([36., 17., 21.]) + light[..., None] * np.array([68., 37., 44.])
            edited = (1 - mask) * lip + mask * cavity
            surface = edited * edge + base * (1 - edge)
            Image.fromarray(np.uint8(np.rint(np.clip(surface, 0, 255)))).crop(PATCH).save(dest / f"{width}_{level}.png")


def expressions(dest: Path, source: Path) -> None:
    dest.mkdir(exist_ok=True, parents=True)
    manifest = json.loads((source / "manifest.json").read_bytes())
    assert (manifest["set"], manifest["fps"], manifest["frames_per_clip"]) == ("V6", 24, 192)
    allowed = {"listening", "smile", "joy", "surprise", "thinking", "wink", "shy", "sleepy"}
    assert {e["id"] for e in manifest["assets"]} == allowed
    neutral = source / manifest["neutral"]["file"]
    if hashlib.sha256(neutral.read_bytes()).hexdigest() != manifest["neutral"]["sha256"]:
        raise ValueError("V6 neutral checksum changed")
    Image.open(neutral).convert("RGB").resize((W, H), Image.LANCZOS).save(dest / "neutral.jpg", quality=90)
    for entry in manifest["assets"]:
        clip = source / entry["video"]
        if hashlib.sha256(clip.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"V6 clip checksum changed: {clip}")
        frames = dest / entry["id"]
        frames.mkdir()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vf", f"scale={W}:{H}:flags=lanczos,fps=24",
                        "-frames:v", "192", "-an", "-threads", "1", "-q:v", "6",
                        "-start_number", "0", str(frames / "%03d.jpg")], check=True)
        numbered = sorted(frames.glob("*.jpg"))
        assert [f.name for f in numbered] == [f"{i:03d}.jpg" for i in range(192)]
        # The clip's own sound, in the 24 kHz mono 16-bit WAV the speech player already decodes.
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vn", "-ac", "1", "-ar", "24000",
                        "-c:a", "pcm_s16le", str(dest / (entry["id"] + ".wav"))], check=True)
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--media", type=Path, default=ROOT / "Masal" / "Media")
    p.add_argument("--expressions", type=Path, default=V6)
    p.add_argument("--atlas-only", action="store_true")
    args = p.parse_args()
    speech_atlas(args.media / "SpeechAtlas", args.expressions / "neutral.jpg")
    if not args.atlas_only:
        # Never overwrite a working expression pack with half a conversion.
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            expressions(p, args.expressions)
            dest = args.media / "Expressions"
            dest.mkdir(exist_ok=True, parents=True)
            for part in p.rglob("*"):
                if part.is_file():
                    target = dest / part.relative_to(p)
                    target.parent.mkdir(exist_ok=True, parents=True)
                    target.write_bytes(part.read_bytes())


if __name__ == "__main__":
    main()

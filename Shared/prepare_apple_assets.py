"""Stage V4 expressions and the approved portrait's speech atlas; does not build an app."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[1]
CANON = ROOT / "Masal" / "Media" / "Reply" / "000.jpg"
S = 336
PATCH = (140, 188, 220, 254)
V4 = ROOT / "Assets" / "Animations" / "V4"


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def speech_atlas(dest: Path) -> None:
    dest.mkdir(exist_ok=True, parents=True)
    base = np.asarray(Image.open(CANON).convert("RGB").resize((S, S)), dtype=np.float32)
    y, x = np.mgrid[:S, :S].astype(np.float32)
    scale = S / 722
    seams = PchipInterpolator([316, 325, 344, 362, 382, 400, 418, 439, 455],
                              [439, 440, 443, 444, 444, 443, 441, 440, 439])
    seam = seams(np.clip(x / scale, 316, 455)) * scale
    # Fixed source crop. No changes to the eye, glasses, nose or upper cheeks.
    left, top, right, bottom = PATCH
    edge = (smooth((x - left) / 2) * smooth((right - 1 - x) / 2)
            * smooth((y - top) / 2) * smooth((bottom - 1 - y) / 3))[..., None]
    for width, stretch in (("narrow", 0.73), ("medium", 1), ("wide", 1.09)):
        ratio = (x / scale - 385) / (67 * stretch)
        lateral = np.maximum(0, 1 - ratio * ratio) ** 1.16
        for level in range(1, 9):
            opening = level / 8 * 31 * scale * lateral
            upper = seam - opening * .20
            lower = seam + opening * .80
            up_w, down_w = 29 * scale, 89 * scale
            above = smooth((y - seam + up_w) / np.maximum(upper - seam + up_w, .1))
            below = 1 - smooth((y - lower - 10 * scale) / (down_w - 10 * scale))
            source_y = np.where(y < upper, y + (seam - upper) * above,
                                np.where(y > lower, y + (seam - lower) * below, seam))
            source_y = np.where(lateral > 0, source_y, y)
            lip = np.stack([map_coordinates(base[..., c], (source_y, x), order=1,
                                             mode="nearest", prefilter=False) for c in range(3)], axis=-1)
            mask = (smooth((y - upper) / (.9 * scale))
                    * smooth((lower - y) / (.9 * scale)) * smooth(lateral / .13))[..., None]
            depth = np.clip((y - upper) / np.maximum(opening, .05), 0, 1)
            light = (.16 + .51 * np.exp(-((depth - .85) / .40) ** 2)) * (1 - .52 * np.clip(abs(ratio), 0, 1) ** 2)
            cavity = np.array([36., 17., 21.]) + light[..., None] * np.array([68., 37., 44.])
            edited = (1 - mask) * lip + mask * cavity
            surface = edited * edge + base * (1 - edge)
            Image.fromarray(np.uint8(np.rint(np.clip(surface, 0, 255)))).crop(PATCH).save(dest / f"{width}_{level}.png")


def expressions(dest: Path, source: Path) -> None:
    dest.mkdir(exist_ok=True, parents=True)
    manifest = json.loads((source / "manifest.json").read_bytes())
    assert (manifest["set"], manifest["fps"], manifest["frames_per_clip"]) == ("V4", 30, 90)
    assert len(manifest["assets"]) == 12
    allowed = {"listening", "thinking", "speech_ready", "soft_smile", "joy", "surprise", "serious", "concern", "sad", "smile_wink",
               "idle_wink_neutral", "idle_wink_smile"}
    assert {e["id"] for e in manifest["assets"]} == allowed
    approved_previews = {"idle_wink_neutral": "Tek_Goz_Notr.mp4",
                         "idle_wink_smile": "Tek_Goz_Gulumseme.mp4"}
    for entry in manifest["assets"]:
        preview_file = approved_previews.get(entry["id"])
        if preview_file != entry.get("preview_file"):
            raise ValueError("Unexpected source for " + entry["id"])
        clip = ROOT / "Preview" / preview_file if preview_file else source / (entry["id"] + ".mp4")
        if hashlib.sha256(clip.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"V4 clip checksum changed: {clip}")
        frames = dest / entry["id"]
        frames.mkdir()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vf", f"scale={S}:{S}:flags=lanczos,fps=30",
                        "-frames:v", "90", "-an", "-threads", "1", "-q:v", "3",
                        "-start_number", "0", str(frames / "%03d.jpg")], check=True)
        numbered = sorted(frames.glob("*.jpg"))
        assert [f.name for f in numbered] == [f"{i:03d}.jpg" for i in range(90)]
        for picture in numbered:
            with Image.open(picture) as frame:
                assert frame.size == (S, S)
    (dest / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--media", type=Path, default=ROOT / "Masal" / "Media")
    p.add_argument("--expressions", type=Path, default=V4)
    p.add_argument("--atlas-only", action="store_true")
    args = p.parse_args()
    speech_atlas(args.media / "SpeechAtlas")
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

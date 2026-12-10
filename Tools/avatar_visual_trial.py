"""Offline LivePortrait → MuseTalk A/B candidate; requires pinned local engines."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave

LIVE_REV = "9b294b3d0536135442ea73cb01e6cb3ca7029dd3"
MUSE_REV = "c7513c27150a86d8c11222a5058940269fd06196"
FPS = 25


def child(args, cwd=None, timeout=900):
    subprocess.run([str(x) for x in args], cwd=cwd, check=True, timeout=timeout)


def require_checkout(root: Path, revision: str, entry: str):
    actual = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=15,
    ).strip()
    changes = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True, timeout=15,
    )
    if actual != revision or changes or not (root / entry).is_file():
        raise ValueError(f"Expected clean local engine checkout at {revision}")


def audio_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as reader:
        seconds = reader.getnframes() / reader.getframerate()
    if not 0 < seconds <= 8:
        raise ValueError("Use a short WAV of at most 8 seconds")
    return seconds


def check_clip(path: Path, seconds: float, audio: bool):
    data = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        timeout=20,
    ))
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    if video["r_frame_rate"] != f"{FPS}/1" or abs(float(video["duration"]) - seconds) > 0.12:
        raise ValueError("Unexpected video cadence or duration")
    has_audio = any(s["codec_type"] == "audio" for s in data["streams"])
    if has_audio != audio:
        raise ValueError("Unexpected audio track configuration")


def run(args):
    if args.output.exists():
        raise ValueError("Output already exists; use a new MP4 path")
    if args.output.suffix.lower() != ".mp4":
        raise ValueError("Output must be MP4")
    if args.portrait.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        raise ValueError("Use a PNG or JPEG portrait")
    if args.driving.suffix.lower() != ".mp4" or args.voice.suffix.lower() != ".wav":
        raise ValueError("Use an MP4 motion driver and a WAV voice track")
    seconds = audio_seconds(args.voice)
    require_checkout(args.live_repo, LIVE_REV, "inference.py")
    require_checkout(args.muse_repo, MUSE_REV, "scripts/inference.py")

    # MuseTalk 1.5 invokes FFmpeg through an unquoted shell command. Stage only
    # fixed names under a verified shell-safe local scratch path.
    with tempfile.TemporaryDirectory(prefix="masal_face_", dir=args.scratch) as temp:
        if not re.fullmatch(r"[A-Za-z0-9_:/\\.\-]+", temp):
            raise ValueError("Use a local scratch path without spaces or special characters")
        work = Path(temp)
        portrait = work / ("portrait" + args.portrait.suffix.lower())
        shutil.copyfile(args.portrait, portrait)
        driving, wav = work / "driver.mp4", work / "voice.wav"
        ff = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
        child([*ff, "-i", args.driving, "-an", "-t", str(seconds),
               "-vf", f"fps={FPS}", "-pix_fmt", "yuv420p", driving])
        check_clip(driving, seconds, audio=False)
        child([*ff, "-i", args.voice, "-vn", "-c:a", "pcm_s16le", "-ac", "1", "-ar", "16000", wav])

        motion_dir = work / "motion"
        child([args.live_python, "inference.py", "-s", portrait, "-d", driving, "-o", motion_dir],
              cwd=args.live_repo)
        motion = motion_dir / "portrait--driver.mp4"  # never use the side-by-side preview
        check_clip(motion, seconds, audio=False)
        config = work / "trial.json"  # JSON mapping is valid YAML for OmegaConf
        config.write_text(json.dumps({"trial": {
            "video_path": motion.as_posix(), "audio_path": wav.as_posix(),
            "result_name": "candidate.mp4",
        }}), encoding="utf-8")
        results = work / "results"
        ffmpeg_dir = Path(shutil.which("ffmpeg")).parent
        child([args.muse_python, "-m", "scripts.inference", "--inference_config", config,
               "--result_dir", results.as_posix(), "--version", "v15", "--fps", str(FPS),
               "--unet_config", "models/musetalkV15/musetalk.json",
               "--unet_model_path", "models/musetalkV15/unet.pth", "--ffmpeg_path", ffmpeg_dir],
              cwd=args.muse_repo)
        candidate = results / "v15" / "candidate.mp4"
        check_clip(candidate, seconds, audio=True)
        # Use the original WAV in the deliverable, not any audio in the motion driver.
        final = work / "final.mp4"
        child([*ff, "-i", candidate, "-i", args.voice, "-map", "0:v:0", "-map", "1:a:0",
               "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", final])
        check_clip(final, seconds, audio=True)
        try:
            with final.open("rb") as read, args.output.open("xb") as write:
                shutil.copyfileobj(read, write)
        except FileExistsError:
            raise ValueError("Output already exists; refusing to overwrite") from None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("portrait", "driving", "voice", "output", "live-repo", "muse-repo",
                 "live-python", "muse-python", "scratch"):
        p.add_argument(f"--{flag}", type=lambda s: Path(s).resolve(), required=True)
    args = p.parse_args()
    if not all(shutil.which(cmd) for cmd in ("ffmpeg", "ffprobe", "git")):
        p.error("ffmpeg, ffprobe and git must be on PATH")
    try:
        run(args)
    except (OSError, subprocess.SubprocessError, ValueError, wave.Error, StopIteration, KeyError) as exc:
        p.exit(1, f"Visual trial failed: {exc}\n")


if __name__ == "__main__":
    main()

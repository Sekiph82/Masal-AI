"""Render a private offline DH_live Mini preview with Mesa (no app build)."""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from prepare_dh_avatars import REQUIRED, ROOT, UPSTREAM
from dh_closure_gate import parse_closures

WEIGHTS = {
    "checkpoint/DINet_mini/epoch_40_new.pth": REQUIRED["checkpoint/DINet_mini/epoch_40_new.pth"],
    "checkpoint/lstm/lstm_model_epoch_325.pkl": "aa85f6973b541f1bd3075301ed9fd000d4556858ceb0948afd9766874db15b67",
}
RUN = """
import json
from pathlib import Path
import sys
import cv2
import glfw
glfw.init_hint(glfw.PLATFORM, glfw.PLATFORM_NULL)
create_window = glfw.create_window
def cpu_window(*args):
    glfw.window_hint(glfw.CONTEXT_CREATION_API, glfw.OSMESA_CONTEXT_API)
    return create_window(*args)
glfw.create_window = cpu_window
sys.path.append(sys.argv[1])
import demo_mini
if Path("closures.json").is_file():
    sys.path.append(sys.argv[2])
    from dh_closure_gate import apply_closures
    spans = json.loads(Path("closures.json").read_text(encoding="utf-8"))
    original = demo_mini.Audio2bs
    demo_mini.Audio2bs = lambda path, model: apply_closures(original(path, model), spans)
cv2.destroyAllWindows = lambda: None
demo_mini.interface_mini("avatar", "audio.wav", "raw.mp4")
"""


def probe(path):
    return json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=15))["streams"]


def preview_video_filter(missing, expected, delay):
    if not (0 <= delay <= 5):
        raise ValueError("Choose 0–5 video frames of experimental delay")
    return (f"tpad=start_mode=clone:start={delay}:stop_mode=clone:stop={missing},"
            f"trim=end_frame={expected}")


def render(upstream, avatar, audio, output, delay_frames=0, closure_events=None):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(upstream), *args], text=True, timeout=15).strip()

    if git("rev-parse", "HEAD") != UPSTREAM or git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError(f"Use unmodified upstream revision {UPSTREAM}")
    if output.suffix.lower() != ".mp4" or output.exists() or any(
            output.is_relative_to(p) for p in (ROOT, upstream, avatar)):
        raise ValueError("Choose a new private MP4 path outside the source folders")
    with wave.open(str(audio), "rb") as source:
        frames = source.getnframes()
        if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, 16000) or not 8000 <= frames <= 240000:
            raise ValueError("Use 0.5–15 seconds of uncompressed mono 16 kHz PCM16 WAV")
    duration = frames / 16000
    spans = None
    if closure_events is not None:
        if delay_frames:
            raise ValueError("Do not combine frame and coefficient delays")
        if closure_events.stat().st_size > 4096:
            raise ValueError("Phoneme trace too large")
        spans = parse_closures(closure_events.read_text(encoding="utf-8"), math.ceil(duration * 1000))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".dh-preview-") as tmp:
        work = Path(tmp)
        for name, digest in WEIGHTS.items():
            source = upstream / name
            if not source.resolve().is_relative_to(upstream):
                raise ValueError(f"Unexpected weight path: {name}")
            dest = work / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            with dest.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError(f"Unexpected weight digest: {name}")
        (work / "avatar").mkdir()
        for name in ("01.mp4", "combined_data.json.gz"):
            shutil.copyfile(avatar / name, work / "avatar" / name)
        shutil.copyfile(audio, work / "audio.wav")
        if spans:
            (work / "closures.json").write_text(json.dumps(spans), encoding="utf-8")
        env = dict(os.environ, TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", CUDA_VISIBLE_DEVICES="",
                   PYOPENGL_PLATFORM="osmesa", LIBGL_ALWAYS_SOFTWARE="1", OMP_NUM_THREADS="2",
                   OPENBLAS_NUM_THREADS="2")
        env.pop("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", None)
        subprocess.run([sys.executable, "-I", "-c", RUN, str(upstream), str(Path(__file__).resolve().parent)], env=env, cwd=work,
                       check=True, timeout=180)
        raw = work / "raw.mp4"
        [video] = [s for s in probe(raw) if s["codec_type"] == "video"]
        if (video["width"], video["height"], video["avg_frame_rate"]) != (336, 336, "25/1"):
            raise ValueError("Unexpected renderer dimensions or FPS")
        # Preserve the complete original audio; normally DH omits six end frames.
        expected_frames = math.ceil(duration * 25)
        missing = expected_frames - int(video["nb_frames"])
        if not 0 <= missing <= 8:
            raise ValueError("Renderer A/V duration difference exceeds the limit")
        result = work / "preview.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(raw), "-i", str(work / "audio.wav"),
            "-map", "0:v:0", "-map", "1:a:0", "-vf", preview_video_filter(missing, expected_frames, delay_frames),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart",
            str(result)], check=True, timeout=40)
        streams = {s["codec_type"]: s for s in probe(result)}
        if (int(streams["video"]["nb_frames"]) != expected_frames
                or abs(float(streams["audio"]["duration"]) - duration) > 0.025
                or abs(float(streams["audio"]["duration"]) - float(streams["video"]["duration"])) > 0.041):
            raise ValueError("Muxed preview does not cover the source audio")
        os.link(result, output)  # Atomic publication; never replace an existing output.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "avatar", "audio", "out"):
        parser.add_argument("--" + name, type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--delay-frames", type=int, choices=range(6), default=0,
                        help="Offline comparison only: delay video by this many frames without changing audio")
    parser.add_argument("--closure-events", type=lambda p: Path(p).resolve(),
                        help="Offline only: matching eSpeak phoneme onset trace, including any leading silence")
    args = parser.parse_args()
    try:
        render(args.upstream, args.avatar, args.audio, args.out, args.delay_frames, args.closure_events)
    except (ValueError, OSError, EOFError, KeyError, wave.Error, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Offline preview failed: {exc}")

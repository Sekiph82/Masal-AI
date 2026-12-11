"""Local-only DH_live Mini staging for the existing approved V4 clips."""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIPS = ROOT / "Assets" / "Animations" / "V4"
UPSTREAM = "4467e97cd97194c2c54762043cf121c6d313db12"
# Candidates only; no expressions are accepted for conversation before the visual QA.
SPEECH = {"neutral": "listening", "cheerful": "soft_smile", "empathetic": "concern", "serious": "serious"}
# Snapshot of bytes retrieved from the official README's linked archive.
# These digests detect local drift; they are not signatures from the author.
REQUIRED = {
    "checkpoint/scrfd_2.5g_kps.onnx": "32d20c77b9e2dc1d07e94c2ab9d25bdd5cd05eddbe0b46e7b38e7a1eca22e99a",
    "checkpoint/face_landmarker_256x256.pt": "fe4527aed53fe16c9b5825055787c707781022f7b4a76960dfafe7a5441f23ec",
    "checkpoint/DINet_mini/epoch_40_new.pth": "1730b121d97c3f9429eace07cbf454d1b2862b76eeb32b84af8b028c6f5759b9",
}


def verify_checkpoints(upstream: Path):
    for item, digest in REQUIRED.items():
        path = upstream / item
        if not path.is_file() or not path.resolve().is_relative_to(upstream):
            raise ValueError(f"Missing local upstream checkpoint: {item}")
        with path.open("rb") as source:
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(f"Unexpected upstream checkpoint digest: {item}")


def inspect_sources():
    manifest = json.loads((CLIPS / "manifest.json").read_text(encoding="utf-8"))
    approved = {x["id"]: x for x in manifest["assets"]}
    result = {}
    for key, clip in SPEECH.items():
        source = CLIPS / f"{clip}.mp4"
        sha = hashlib.sha256(source.read_bytes()).hexdigest()
        if sha != approved[clip]["sha256"]:
            raise ValueError(f"{clip}: no longer matches approved source")
        out = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,avg_frame_rate,nb_frames,width,height:format=duration",
            "-of", "json", str(source)], timeout=15))
        [stream] = out["streams"]
        if ((stream["codec_type"], stream["avg_frame_rate"], int(stream["nb_frames"]),
             stream["width"], stream["height"]) != ("video", "30/1", 90, 336, 336)
                or abs(float(out["format"]["duration"]) - 3) > .01):
            raise ValueError(f"{clip}: expected silent 30 FPS / 90 frame / 336x336 input")
        result[key] = {"clip": clip, "sha256": sha}
    return result

def run_stage(upstream: Path, env: dict[str, str], *args: str):
    # The pinned upstream FFmpeg writer passes the Windows-only flag even on
    # Linux/macOS. Define its no-op equivalent without editing upstream files.
    launcher = ("import runpy,subprocess,sys;"
                "subprocess.CREATE_NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0);"
                "sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')")
    subprocess.run([sys.executable, "-c", launcher, *args], cwd=upstream,
                   timeout=360, check=True, env=env)


def prepare(upstream: Path, out: Path, profiles: list[str]):
    status = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain",
                                      "--untracked-files=no"], text=True, timeout=15)
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"],
                                       text=True, timeout=15).strip()
    if revision != UPSTREAM or status.strip():
        raise ValueError(f"Use the unmodified DH_live revision {UPSTREAM}")
    verify_checkpoints(upstream)
    # Never enable arbitrary unpickling of externally provided PyTorch weights.
    env = dict(os.environ, TORCH_FORCE_WEIGHTS_ONLY_LOAD="1")
    env.pop("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", None)
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError("Choose a new output folder outside the repository")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="masal-dh-", dir=out.parent) as temp:
        work = Path(temp)
        dest = work / "result"
        dest.mkdir()
        for key in profiles:
            clip = CLIPS / f"{SPEECH[key]}.mp4"
            stage = work / key
            run_stage(upstream, env, "data_preparation_mini.py", str(clip), str(stage))
            run_stage(upstream, env, "data_preparation_web.py", str(stage))
            ready = stage / "assets"
            with gzip.open(ready / "combined_data.json.gz", "rt", encoding="utf-8") as source:
                data = json.load(source)
            if (not isinstance(data.get("frame_num"), int) or data["frame_num"] <= 0
                or len(data.get("json_data", [])) != data["frame_num"]
                or not (ready / "01.mp4").stat().st_size):
                raise ValueError(f"{key}: invalid DH_live avatar package")
            shutil.copytree(ready, dest / key)
        dest.rename(out)

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--upstream", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--profile", choices=SPEECH, action="append")
    args = cli.parse_args()
    if bool(args.upstream) != bool(args.out):
        cli.error("--upstream and --out must be supplied together")
    print(json.dumps(inspect_sources(), ensure_ascii=False, indent=2))
    if args.upstream:
        prepare(args.upstream.resolve(), args.out.resolve(), list(dict.fromkeys(args.profile or ["neutral"])))

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"DH_live preparation blocked: {exc}")

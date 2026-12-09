"""Local Turkish ASR comparison; no microphone, inference API or media upload."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
from math import gcd
import json
from pathlib import Path
from pathlib import PurePosixPath
import re
import statistics
import tarfile
import time
from dataclasses import dataclass

from masal_server import parse_local_command, turkish_lower

INTENTS = ("clock", "call", "confirm", "none")
NICKNAME_PROMPT = "Karıcım, karıcım."


@dataclass(frozen=True)
class Sample:
    name: str
    audio: bytes
    reference: str
    intent: str = "none"


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", turkish_lower(text))


def edits(expected: list[str], got: list[str]) -> int:
    prev = list(range(len(got) + 1))
    for i, word in enumerate(expected, 1):
        row = [i]
        for j, other in enumerate(got, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (word != other)))
        prev = row
    return prev[-1]


def route(text: str) -> str:
    return parse_local_command(text)[1]


def read_fleurs(tsv: Path, archive: Path, count: int) -> list[Sample]:
    refs = {}
    with tsv.open(encoding="utf-8", newline="") as f:
        for row in csv.reader(f, delimiter="\t"):
            if len(row) >= 4 and row[1].lower().endswith(".wav"):
                if route(row[2]) != "none":
                    raise ValueError("FLEURS baseline must not mix labelled command positives")
                refs[PurePosixPath(row[1]).name] = (row[0], row[2])
    wanted = set(sorted(refs, key=lambda n: hashlib.sha256(n.encode()).digest())[:count])
    found = {}
    with tarfile.open(archive, "r|gz") as stream:
        for item in stream:
            name = PurePosixPath(item.name).name
            if item.isfile() and name in wanted and 44 < item.size <= 3_000_000:
                file = stream.extractfile(item)
                if file is not None:
                    found[name] = Sample(name, file.read(), refs[name][1])
                if len(found) == len(wanted):
                    break
    if len(found) != count:
        raise ValueError(f"Expected {count} FLEURS files; found {len(found)}")
    return [found[name] for name in sorted(found)]


def read_commands(manifest: Path) -> list[Sample]:
    root = manifest.parent.resolve()
    samples = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["kind"] != "human" or not row["source"].strip() or not row["license"].strip():
            raise ValueError("Command audio must be real, labelled and authorized")
        if row["intent"] not in INTENTS or route(row["text"]) != row["intent"]:
            raise ValueError("Expected label must match the accepted command grammar")
        path = (root / row["file"]).resolve()
        if root not in path.parents or path.suffix.lower() != ".wav" or path.stat().st_size > 3_000_000:
            raise ValueError("Command WAV must be in manifest directory and at most 3 MB")
        samples.append(Sample(path.name, path.read_bytes(), row["text"], row["intent"]))
    if len({sample.name for sample in samples}) != len(samples):
        raise ValueError("Command WAV names must be unique")
    return samples


def transcribe(model, sample: Sample, vad: bool, prompt: str | None = None) -> tuple[str, float]:
    import numpy as np
    from scipy.io.wavfile import read
    rate, raw = read(io.BytesIO(sample.audio))
    if not 8000 <= rate <= 48000 or raw.ndim not in (1, 2) or (raw.ndim == 2 and raw.shape[1] > 2):
        raise ValueError("Expected mono/stereo WAV between 8 and 48 kHz")
    if raw.dtype.kind == "f":
        audio = raw.astype(np.float32)
    elif raw.dtype.kind == "i":
        audio = raw.astype(np.float32) / np.float32(2 ** (raw.dtype.itemsize * 8 - 1))
    else:
        raise ValueError("Unsupported WAV sample type")
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    audio = np.clip(np.nan_to_num(audio), -1, 1)
    if rate != 16000:
        from scipy.signal import resample_poly
        divider = gcd(rate, 16000)
        audio = resample_poly(audio, 16000 // divider, rate // divider)
    begin = time.perf_counter()
    options = {"language": "tr", "vad_filter": vad, "beam_size": 3}
    if prompt is not None:
        options["initial_prompt"] = prompt
    out, _ = model.transcribe(audio, **options)
    return " ".join(item.text.strip() for item in out).strip()[:1600], time.perf_counter() - begin


def measure(model, samples: list[Sample], vad: bool, prompt: str | None = None) -> dict:
    durations, heard, missing = [], 0, 0
    word_total = word_errors = correct = mismatches = 0
    matrix = {expected: dict.fromkeys(INTENTS, 0) for expected in INTENTS}
    for sample in samples:
        spoken, elapsed = transcribe(model, sample, vad, prompt)
        durations.append(elapsed)
        expected = words(sample.reference)
        got = words(spoken)
        heard += bool(got)
        missing += not got
        word_total += len(expected)
        word_errors += edits(expected, got)
        observed = route(spoken)
        correct += observed == sample.intent
        mismatches += sample.intent != observed
        matrix[sample.intent][observed] += 1
    n = len(samples)
    return {"samples": n, "heard": heard, "empty": missing, "words": word_total,
            "word_errors": word_errors, "wer": round(word_errors / word_total, 4) if word_total else None,
            "matching_intents": correct, "intent_mismatches": mismatches,
            "intent_matrix": matrix,
            "false_call_candidates": sum(matrix[label]["call"] for label in INTENTS if label != "call"),
            "false_confirmation_candidates": sum(matrix[label]["confirm"] for label in INTENTS if label != "confirm"),
            "median_seconds": round(statistics.median(durations), 3) if n else None}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fleurs-tsv", required=True, type=Path)
    p.add_argument("--fleurs-archive", required=True, type=Path)
    p.add_argument("--count", type=int, default=24, choices=range(1, 121), metavar="1..120")
    p.add_argument("--model", required=True, nargs=2, action="append", metavar=("LABEL", "LOCAL_DIR"))
    p.add_argument("--commands-jsonl", type=Path)
    p.add_argument("--nickname-ab", action="store_true",
                   help="Compare baseline and test-only nickname prompt on the same audio")
    p.add_argument("--threads", type=int, default=4, choices=range(1, 17), metavar="1..16")
    args = p.parse_args()
    samples = read_fleurs(args.fleurs_tsv, args.fleurs_archive, args.count)
    cmd = read_commands(args.commands_jsonl) if args.commands_jsonl else []
    from faster_whisper import WhisperModel
    print(json.dumps({"corpus": "google/fleurs:tr_tr/test", "license": "CC-BY-4.0",
                      "dataset": "https://huggingface.co/datasets/google/fleurs",
                      "hash_selection": "SHA256(filename), ascending",
                      "fleurs_items": [x.name for x in samples], "command_items": len(cmd)}), flush=True)
    for label, model_dir in args.model:
        path = Path(model_dir)
        if not (path / "model.bin").is_file():
            p.error("Only already-downloaded local models are allowed")
        model = WhisperModel(str(path.absolute()), device="cpu", compute_type="int8", cpu_threads=args.threads)
        transcribe(model, samples[0], True)  # Separate cold loading from latency measurement.
        arms = (("baseline", None), ("nickname_prompt", NICKNAME_PROMPT)) if args.nickname_ab else (("baseline", None),)
        for vad in (True, False):
            for arm, prompt in arms:
                print(json.dumps({"model": label, "vad": vad, "arm": arm,
                                  "fleurs": measure(model, samples, vad, prompt),
                                  "command": measure(model, cmd, vad, prompt) if cmd else None}), flush=True)
        del model


if __name__ == "__main__":
    main()

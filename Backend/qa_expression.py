"""Quota-free check: distinct live WAVs, tone wiring, and local clock after provider failure."""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import wave

from masal_server import Avatar, ProviderError, Synthesis, read_pcm


def input_wav():
    mem = io.BytesIO()
    with wave.open(mem, "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        f.writeframes(b"\0" * 16000)
    return base64.b64encode(mem.getvalue()).decode("ascii")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voice-root", type=Path, required=True)
    p.add_argument("--espeak", type=Path, required=True)
    p.add_argument("--torch-home", type=Path, required=True)
    args = p.parse_args()
    root = args.voice_root.resolve()
    torch_home = args.torch_home.resolve()
    if not (root / "vislign.py").is_file() or not (torch_home / "hub/checkpoints/model.pt").is_file():
        p.error("Expected local Vislign source and MMS alignment model")
    os.environ["TORCH_HOME"] = str(torch_home)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.setdefault("ESPEAK_DATA_PATH", str(args.espeak.parent))
    sys.path.insert(0, str(root))
    import torch
    torch.set_num_threads(4)
    local = {
        "normal": ("Bugün salı. Takvim cihazda açık.", "neutral"),
        "positive": ("Harika baba, başardık!", "joy"),
    }
    state = {"utterance": ""}
    provider = []
    def fake_answer(utterance, _):
        provider.append(utterance)
        if utterance not in local:
            raise ProviderError("simulated unavailable provider")
        spoken, expression = local[utterance]
        return {"text": spoken, "expression": expression}

    app = Avatar(lambda _: state["utterance"], fake_answer, Synthesis(str(args.espeak), "vislign"),
                 now=lambda: datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc))
    proof = []
    b64 = input_wav()
    for turn, (command, expression) in enumerate((("normal","neutral"), ("positive","joy"),
                                                   ("provider-offline",None), ("Saat kaç?","neutral")), 1):
        state["utterance"] = command
        try:
            r = app.turn("quota_free_test_case", b64, turn, utc_offset_minutes=180)
        except ProviderError:
            assert expression is None
            continue
        assert expression is not None and r["expression"] == expression and r["action"] is None
        raw = base64.b64decode(r["audio_wav"], validate=True)
        _, _, duration = read_pcm(raw, 45)
        assert r["visemes"] and all(c["end"] <= duration for c in r["visemes"])
        if command == "Saat kaç?":
            assert r["text"] == "Saat 15."
        proof.append({"case": command, "expression": expression, "seconds": round(duration, 3),
                      "visemes": len(r["visemes"]), "wav_sha256": hashlib.sha256(raw).hexdigest()})
    assert provider == ["normal", "positive", "provider-offline"]
    assert len({r["wav_sha256"] for r in proof}) == 3
    print(json.dumps({"cases": proof, "model_provider": "in-process stub, no quota",
                      "real_voice": "eSpeak NG + Vislign", "device_animation_verified": False}))


if __name__ == "__main__":
    main()

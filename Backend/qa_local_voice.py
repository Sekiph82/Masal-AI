"""Quota-free localhost check; never opens a microphone, speaker, or AI connection."""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import urllib.request
import wave

from masal_server import Avatar, CLOCK_QUESTIONS, ProviderError, Synthesis, WhisperLocal, read_pcm, server, turkish_lower


def synthetic_pcm(espeak: Path, phrase: str, voice: str) -> bytes:
    raw = subprocess.run([str(espeak), "-b", "1", "-v", voice, "-s", "145", "--stdout", "--stdin"],
                         input=phrase.encode("utf-8"), capture_output=True, check=True, timeout=15).stdout
    import numpy as np
    import torch
    import torchaudio
    with wave.open(io.BytesIO(raw), "rb") as wav:
        rate = wav.getframerate()
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError("Unexpected test synthesis format")
        pcm = wav.readframes(len(raw))
    f32 = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    signal = torchaudio.functional.resample(torch.from_numpy(f32), rate, 16000).numpy()
    signal = np.pad(signal, (3200, 5600))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes((signal.clip(-1, 32767/32768) * 32768).astype("<i2").tobytes())
    return buf.getvalue()


def voice_summary(reply: dict) -> dict:
    _, _, secs = read_pcm(base64.b64decode(reply["audio_wav"], validate=True), 45)
    cues = reply["visemes"]
    if not cues or not all(0 <= x["start"] < x["end"] <= secs for x in cues):
        raise ValueError("Invalid or empty lip timeline")
    return {"seconds": round(secs, 2), "cues": len(cues)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voice-root", type=Path, required=True,
                   help="Local folder with downloaded faster-whisper-small and vislign.py")
    p.add_argument("--espeak", type=Path, required=True)
    p.add_argument("--torch-home", type=Path)
    args = p.parse_args()
    root = args.voice_root.resolve()
    espeak = args.espeak.resolve()
    if not (root / "faster-whisper-small" / "model.bin").is_file() or not (root / "vislign.py").is_file():
        p.error("Install the offline voice models first")
    if not espeak.is_file():
        p.error("Local eSpeak executable not found")
    if args.torch_home:
        torch_home = args.torch_home.resolve()
        if not any((torch_home / "hub" / "checkpoints").glob("*.pt")):
            p.error("Preload the MMS alignment model first")
        os.environ["TORCH_HOME"] = str(torch_home)
    os.environ.setdefault("ESPEAK_DATA_PATH", str(espeak.parent))
    os.environ["HF_HUB_OFFLINE"] = "1"
    sys.path.insert(0, str(root))
    import torch
    torch.set_num_threads(4)
    stt = WhisperLocal(str(root / "faster-whisper-small"))
    tts = Synthesis(str(espeak), "vislign")
    upstream_attempts = []
    def offline_only(*_):
        upstream_attempts.append(True)
        raise ProviderError("no upstream provider in this test")
    app = Avatar(stt, offline_only, tts)
    token = secrets.token_urlsafe(40)
    with server("127.0.0.1", 0, token, app) as loop:
        thread = threading.Thread(target=loop.serve_forever, daemon=True)
        thread.start()
        def post(path, body):
            req = urllib.request.Request(f"http://127.0.0.1:{loop.server_port}/v1/" + path,
                                         json.dumps(body).encode("utf-8"),
                                         {"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as response:
                return json.load(response)
        found = []
        try:
            print(json.dumps({"opening": voice_summary(post("opening", {}))}), flush=True)
            for phrase, speaker in (("Saat kaç?", "tr"), ("Saati göster.", "tr+f3"), ("Saati söyle.", "tr")):
                sample = synthetic_pcm(espeak, phrase, speaker)
                heard = " ".join(turkish_lower(stt(sample)).strip(" .?!").split())
                if heard not in CLOCK_QUESTIONS:
                    print(json.dumps({"probe": phrase, "recognized": False}), flush=True)
                    continue
                reply = post("turn", {"session": secrets.token_hex(16), "generation": 1,
                                      "audio_wav": base64.b64encode(sample).decode("ascii"),
                                      "utc_offset_minutes": 180})
                if not reply["text"].startswith("Saat ") or reply["action"] is not None:
                    raise ValueError("Unexpected clock route")
                found.append(phrase)
                print(json.dumps({"probe": phrase, "recognized": True, "reply": voice_summary(reply)}), flush=True)
        finally:
            loop.shutdown()
            thread.join(2)
    print(json.dumps({"clock_matches": len(found), "upstream_requests": len(upstream_attempts)}), flush=True)
    return 0 if found and not upstream_attempts else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Report MASAL Windows prerequisites without opening audio, sockets, or AI sessions."""
from __future__ import annotations
import argparse
import importlib.metadata
import json
import os
import platform
from pathlib import Path
import ssl
import sys


def version(package):
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


def inspect(root: Path, espeak: Path, tls_cert: Path | None, tls_key: Path | None) -> dict:
    offline_model = root / "faster-whisper-small" / "model.bin"
    align_checkpoint = root / "torch" / "hub" / "checkpoints" / "model.pt"
    speech = {
        "packages": {n: version(n) for n in ("faster-whisper", "ctranslate2", "numpy", "torch", "torchaudio")},
        "espeak_executable_present": espeak.is_file(),
        "espeak_data_present": (espeak.parent / "espeak-ng-data" / "tr_dict").is_file(),
        "whisper_model_present": offline_model.is_file(),
        "align_code_present": (root / "vislign.py").is_file(),
        "align_model_present": align_checkpoint.is_file(),
    }
    ready = all(speech["packages"].values()) and all(v for k, v in speech.items() if k != "packages")
    tls = "not_configured"
    if tls_cert and tls_key:
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(tls_cert, tls_key, password=lambda: "")
            tls = "key_pair_loads; device trust not tested"
        except (OSError, ValueError):
            tls = "unavailable_or_invalid"
    elif tls_cert or tls_key:
        tls = "incomplete"
    return {"platform": platform.system(), "python": platform.python_version(),
            "speech": speech, "local_voice_prerequisites_ready": bool(ready),
            "device_token_present": len(os.environ.get("MASAL_DEVICE_TOKEN","")) >= 32,
            "tls": tls, "external_reachability": "not_tested",
            "power_sleep_or_resume": "not_tested", "listen_address_if_started": "127.0.0.1 by default"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voice-root", type=Path, required=True)
    p.add_argument("--espeak", type=Path, required=True)
    p.add_argument("--tls-cert", type=Path)
    p.add_argument("--tls-key", type=Path)
    a = p.parse_args()
    result = inspect(a.voice_root, a.espeak, a.tls_cert, a.tls_key)
    print(json.dumps(result, indent=2))
    return 0 if result["local_voice_prerequisites_ready"] else 2


if __name__ == "__main__":
    sys.exit(main())

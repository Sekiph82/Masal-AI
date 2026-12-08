"""Generate two fresh Turkish replies and validate their timelines without devices or AI."""
import argparse
import hashlib
import json
import os

from masal_server import CLOSED_VISEMES, Synthesis, read_pcm

SAMPLES = ("Baba, bugün planımız hazır.", "Merhaba, pil yüzdesine bakıyorum.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--espeak", default=os.environ.get("MASAL_ESPEAK_EXE", "espeak-ng"))
    p.add_argument("--align-module", default="vislign")
    args = p.parse_args()
    import torch
    torch.set_num_threads(4)
    tts = Synthesis(args.espeak, args.align_module)
    proof = []
    for text in SAMPLES:
        raw, cues = tts(text)
        _, rate, total = read_pcm(raw, 45)
        assert cues and all(0 <= c["start"] < c["end"] <= total for c in cues)
        assert all(a["end"] <= b["start"] for a, b in zip(cues, cues[1:]))
        closed = [c for c in cues if c["shape"] in CLOSED_VISEMES]
        assert any(c["shape"] == "MBP" for c in closed)
        assert all(c["amount"] == 0 for c in closed)
        proof.append({"seconds": round(total, 3), "cues": len(cues),
                      "mbp": sum(c["shape"] == "MBP" for c in closed),
                      "sample_rate": rate, "sha256": hashlib.sha256(raw).hexdigest()})
    assert proof[0]["sha256"] != proof[1]["sha256"]
    print(json.dumps(proof, indent=2))


if __name__ == "__main__":
    main()

"""MAS-013 access probe: MASAL's real HTTP/auth layer with a fixed reply, loopback only.

Tailscale Serve publishes 127.0.0.1:<port> to the private tailnet. Speech, AI and
device actions are not loaded. The access key is generated per run and never printed.

  python access_probe.py serve [--port 8047]       # key written to a file only you can read
  python access_probe.py check URL --key-file F     # right key -> 200, wrong key -> 401
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

from masal_server import InputError, server

REPLY = {"text": "MASAL erişim denemesi: anahtar doğrulandı.", "probe": True}


class ProbeAvatar:
    def opening(self):
        return REPLY

    def turn(self, *args):
        raise InputError("probe has no speech pipeline")


def post(url: str, key: str) -> int:
    req = urllib.request.Request(url.rstrip("/") + "/v1/opening", data=b"{}", method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:  # default context: certificate and host name are verified
        with urllib.request.urlopen(req, timeout=8, context=ssl.create_default_context()) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8047)
    s.add_argument("--key-file", type=Path, default=Path.home() / ".masal" / "probe_key")
    c = sub.add_parser("check")
    c.add_argument("url")
    c.add_argument("--key-file", type=Path, default=Path.home() / ".masal" / "probe_key")
    a = p.parse_args()

    if a.cmd == "serve":
        key = secrets.token_urlsafe(32)
        a.key_file.parent.mkdir(parents=True, exist_ok=True)
        a.key_file.write_text(key, encoding="utf-8")
        with server("127.0.0.1", a.port, key, ProbeAvatar()) as httpd:
            print(f"MASAL access probe on 127.0.0.1:{a.port}; key file {a.key_file}", flush=True)
            httpd.serve_forever()
        return 0

    key = a.key_file.read_text(encoding="utf-8").strip()
    result = {"url": a.url, "right_key": post(a.url, key), "wrong_key": post(a.url, "x" * len(key))}
    result["pass"] = result["right_key"] == 200 and result["wrong_key"] == 401
    print(json.dumps(result))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

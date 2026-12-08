"""MASAL's private-LAN voice backend. Run with a TLS certificate outside localhost."""
from __future__ import annotations

import argparse
import base64
import hmac
import importlib
import io
import json
import os
import re
import ssl
import subprocess
import tempfile
import threading
import time
import unicodedata
import wave
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

OPENING = "Selam baba, naber? Seni çok özledim. Önce bana bir öpücük ver, sonra benden ne istediğini söyle."
MAX_BODY = 2_120_000
MAX_SECONDS = 20
EXPRESSIONS = frozenset(("neutral", "smile", "joy", "surprise", "serious", "concern", "sad"))
SESSION_ID = re.compile(r"[a-zA-Z0-9_-]{16,80}\Z")
CALL_ALIAS = re.compile(r"(?:lütfen\s+)?kar[ıi]c[ıi]m(?:['’\s]*[ıi])?\s+ara(?:r\s+m[ıi]s[ıi]n)?[.!?]*\Z")


class InputError(ValueError):
    pass


class ProviderError(RuntimeError):
    pass


def turkish_lower(s: str) -> str:
    return unicodedata.normalize("NFC", s).translate(str.maketrans({"I": "ı", "İ": "i"})).lower()


def read_pcm(data: bytes, seconds: int = MAX_SECONDS) -> tuple[bytes, int, float]:
    try:
        with wave.open(io.BytesIO(data), "rb") as f:
            rate = f.getframerate()
            if f.getnchannels() != 1 or f.getsampwidth() != 2 or not 8_000 <= rate <= 48_000:
                raise InputError("mono PCM16 WAV required")
            frames = f.getnframes()
            if not 0 < frames <= seconds * rate:
                raise InputError("invalid WAV duration")
            pcm = f.readframes(frames)
            if len(pcm) != 2 * frames:
                raise InputError("truncated WAV")
            return pcm, rate, frames / rate
    except (EOFError, wave.Error, OSError) as e:
        raise InputError("invalid WAV") from e


def wave_from_b64(text: Any) -> bytes:
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_BODY:
        raise InputError("invalid audio")
    try:
        raw = base64.b64decode(text, validate=True)
    except ValueError as e:
        raise InputError("invalid audio encoding") from e
    _, rate, _ = read_pcm(raw)
    if rate != 16_000:
        raise InputError("input must be 16 kHz")
    return raw


class WhisperLocal:
    def __init__(self, model: str):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(model, device="cpu", compute_type="int8")
        self.lock = threading.Lock()

    def __call__(self, data: bytes) -> str:
        with self.lock:
            segments, _ = self.model.transcribe(io.BytesIO(data), language="tr", vad_filter=True, beam_size=3)
            return " ".join(x.text.strip() for x in segments).strip()[:1600]


class ClaudeConversation:
    """Only the spoken transcript and recent chat go to the opted-in provider."""
    def __init__(self, executable: str):
        self.executable = executable

    def __call__(self, prompt: str, history: list[dict[str, str]]) -> dict[str, str]:
        instruction = (
            "Türkçe konuşan yardımcı MASAL'ın yanıtını hazırla. Kimseyi taklit ettiğini veya gerçek "
            "bir insan olduğunu iddia etme. Kısa, samimi ve doğru konuş. Kullanıcı işlemi senin adına "
            "gerçekleştirmiş gibi konuşma. Yalnız JSON ver: {\"text\":\"...\",\"expression\":\"neutral\"}. "
            "İfade: neutral, smile, joy, surprise, serious, concern, sad. Metin en fazla üç kısa cümle."
        )
        payload = json.dumps({"history": history, "user": prompt}, ensure_ascii=False)
        env = dict(os.environ)
        # Avoid selecting a metered API key unexpectedly.
        for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
            env.pop(name, None)
        try:
            with tempfile.TemporaryDirectory(prefix="masal-chat-") as work:
                proc = subprocess.run(
                    [self.executable, "-p", "--tools", "", "--strict-mcp-config",
                     "--mcp-config", '{"mcpServers":{}}', "--settings", '{"disableAllHooks":true}',
                     "--no-session-persistence",
                     "--output-format", "json", "--system-prompt", instruction],
                    input=payload, capture_output=True, text=True, encoding="utf-8",
                    cwd=work, env=env, timeout=35, check=True,
                )
            result = json.loads(proc.stdout)["result"]
            try:
                obj = json.loads(result)
            except (ValueError, TypeError):
                obj = {"text": str(result), "expression": "neutral"}
            text = str(obj.get("text", "")).strip()[:480]
            if not text:
                raise ProviderError("empty AI reply")
            expression = obj.get("expression", "neutral")
            return {"text": text, "expression": expression if expression in EXPRESSIONS else "neutral"}
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, AttributeError) as e:
            raise ProviderError("AI provider unavailable") from e


class Synthesis:
    """Synthesize locally and align the actual waveform, with no approximated lip cues."""
    def __init__(self, executable: str, align_module: str):
        self.executable = executable
        self.model = importlib.import_module(align_module)
        self.lock = threading.Lock()

    def __call__(self, text: str) -> tuple[bytes, list[dict]]:
        with tempfile.TemporaryDirectory(prefix="masal-tts-") as tmp:
            path = Path(tmp, "reply.wav")
            try:
                subprocess.run(
                    [self.executable, "-v", "tr+f3", "-s", "145", "-w", str(path), "--stdin"],
                    input=text, encoding="utf-8", capture_output=True, check=True, timeout=15,
                )
                raw = path.read_bytes()
                pcm, rate, duration = read_pcm(raw, 45)
                with self.lock:
                    cues = self.model.finalize(self.model.align_visemes_ex(pcm, rate, text)["cues"])
                result = [
                    {"start": max(0, float(c["start"])), "end": min(duration, float(c["end"])),
                     "shape": str(c["viseme"]), "amount": min(1, max(0, float(c.get("alpha", 1))))}
                    for c in cues
                ]
                return raw, [c for c in result if c["start"] < c["end"]]
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, RuntimeError) as e:
                raise ProviderError("voice or lip alignment unavailable") from e


class Avatar:
    def __init__(self, recognizer, answer, synthesize):
        self.recognize, self.answer, self.synthesize = recognizer, answer, synthesize
        self.sessions: OrderedDict[str, tuple[float, list[dict]]] = OrderedDict()
        self.lock = threading.Lock()
        self.opening_cache: dict | None = None

    def _remember(self, sid, utterance, reply):
        with self.lock:
            now = time.monotonic()
            for key, (stamp, _) in list(self.sessions.items()):
                if now - stamp >= 1800:
                    del self.sessions[key]
            history = self.sessions.pop(sid, (now, []))[1]
            history += [{"role": "user", "text": utterance}, {"role": "assistant", "text": reply}]
            self.sessions[sid] = now, history[-8:]
            while len(self.sessions) > 24:
                self.sessions.popitem(last=False)

    def _voice(self, text, expression, action=None):
        raw, cues = self.synthesize(text)
        return {"text": text, "expression": expression, "audio_wav": base64.b64encode(raw).decode("ascii"),
                "visemes": cues, "action": action}

    def opening(self):
        if self.opening_cache is None:
            self.opening_cache = self._voice(OPENING, "smile")
        return self.opening_cache

    def turn(self, sid, audio):
        if not isinstance(sid, str) or not SESSION_ID.fullmatch(sid):
            raise InputError("invalid session")
        utterance = self.recognize(wave_from_b64(audio))
        if not utterance:
            return {"text": "", "expression": "neutral", "audio_wav": None, "visemes": [], "action": None}
        if CALL_ALIAS.fullmatch(turkish_lower(utterance).strip()):
            return self._voice("Tamam, arama ekranını açıyorum.", "neutral",
                               {"type": "dial_contact", "alias": "karıcım"})
        with self.lock:
            stamp, chat = self.sessions.get(sid, (0, []))
            history = list(chat) if time.monotonic() - stamp < 1800 else []
        reply = self.answer(utterance, history)
        voice = self._voice(reply["text"], reply["expression"])
        self._remember(sid, utterance, reply["text"])
        return voice


def server(bind, port, key, avatar, cert=None, private_key=None):
    if bind not in ("127.0.0.1", "localhost") and not (cert and private_key):
        raise ValueError("A certificate and private key are required for non-loopback access")
    if len(key) < 32:
        raise ValueError("MASAL_DEVICE_TOKEN must have at least 32 characters")
    slots = threading.BoundedSemaphore(2)

    class Api(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def log_message(self, fmt, *args):
            # Do not print original audio, text, or bearer keys.
            return

        def send_json(self, status, obj):
            raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            provided = self.headers.get("Authorization", "").encode("utf-8")
            if not hmac.compare_digest(provided, ("Bearer " + key).encode("utf-8")):
                self.send_json(401, {"error": "unauthorized"})
                return
            if self.path not in ("/v1/opening", "/v1/turn"):
                self.send_json(404, {"error": "not found"})
                return
            if not slots.acquire(blocking=False):
                self.send_json(429, {"error": "busy"})
                return
            try:
                n = int(self.headers.get("Content-Length", "-1"))
                if not 2 <= n <= MAX_BODY:
                    raise InputError("invalid body size")
                body = json.loads(self.rfile.read(n))
                if not isinstance(body, dict):
                    raise InputError("object required")
                result = avatar.opening() if self.path.endswith("/opening") else avatar.turn(
                    body.get("session"), body.get("audio_wav"))
                self.send_json(200, result)
            except (InputError, ValueError, UnicodeError):
                self.send_json(400, {"error": "invalid input"})
            except (TimeoutError, ProviderError):
                self.send_json(503, {"error": "provider unavailable"})
            finally:
                slots.release()

    httpd = ThreadingHTTPServer((bind, port), Api)
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(cert, private_key)
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    return httpd


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8047)
    p.add_argument("--cert")
    p.add_argument("--key")
    args = p.parse_args()
    device_token = os.environ.get("MASAL_DEVICE_TOKEN", "")
    if len(device_token) < 32:
        p.error("set MASAL_DEVICE_TOKEN before starting")
    stt = WhisperLocal(os.environ.get("MASAL_WHISPER_MODEL", "small"))
    llm = ClaudeConversation(os.environ.get("MASAL_CLAUDE_EXE", "claude"))
    tts = Synthesis(os.environ.get("MASAL_ESPEAK_EXE", "espeak-ng"), "vislign")
    with server(args.bind, args.port, device_token, Avatar(stt, llm, tts), args.cert, args.key) as h:
        h.serve_forever()

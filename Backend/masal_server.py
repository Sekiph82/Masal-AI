"""MASAL's private-LAN voice backend. Run with a TLS certificate outside localhost."""
from __future__ import annotations

import argparse
import base64
import hmac
import importlib
import io
import json
import math
import heapq
import os
import queue
import re
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import unicodedata
import wave
import urllib.error
import urllib.request
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from dataclasses import dataclass
from github_jobs import GithubIssueRegister, Issue, IssueError, REPO
from typing import Any

OPENING = "Selam baba, naber? Seni çok özledim. Önce bana bir öpücük ver, sonra benden ne istediğini söyle."
MODE_QUESTION = " Proje işi için Claude mu, günlük işler için GPT mi?"
MAX_BODY = 2_120_000
MAX_SECONDS = 20
EXPRESSIONS = frozenset(("neutral", "smile", "joy", "surprise", "serious", "concern", "sad", "shy", "sleepy"))
SESSION_ID = re.compile(r"[a-zA-Z0-9_-]{16,80}\Z")
CALL_ALIAS = re.compile(r"(?:lütfen\s+)?(?:kar[ıi]c[ıi]m(?:[,.]+\s*|\s+))?kar[ıi]c[ıi]m(?:['’\s]*[ıi])?\s+ara(?:r\s+m[ıi]s[ıi]n)?[.!?]*\Z")


CALL_CONFIRM = frozenset(("evet ara", "evet, ara", "aramayı onaylıyorum"))
CALL_CANCEL = frozenset(("vazgeç", "iptal", "hayır", "arama"))


class InputError(ValueError):
    pass


class ProviderError(RuntimeError):
    pass


def turkish_lower(s: str) -> str:
    return unicodedata.normalize("NFC", s).translate(str.maketrans({"I": "ı", "İ": "i"})).lower()


CLOCK_QUESTIONS = frozenset(("saat kaç", "saat kac", "saati göster", "saati goster",
                            "saati söyle", "saati soyle", "şu an saat kaç", "su an saat kac"))


# Exact phrases only; the same folded list lives in the phone apps (MasalLocalCalendar.swift,
# CalendarDay.java) and Tools/Tests/calendar_cases.json. Calendar rows never reach this server.
CALENDAR_REQUESTS = frozenset((
    "bugun takvimimde ne var", "bugun takvimde ne var", "takvimimde bugun ne var",
    "bugun takvimimde neler var", "bugunku takvimim", "bugunku takvimimi oku",
    "bugun takvimimi oku", "takvimimi oku", "bugun ne randevum var"))
# MAS-020: the phone/watch reads Loop's newest HealthKit glucose itself; the value never reaches here.
GLUCOSE_REQUESTS = frozenset((
    "loop u goster", "loopu goster", "sekerim kac", "kan sekerim kac", "glikozum kac",
    "loop ne diyor", "loop degerim ne", "seker degerim ne"))
_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def fold_command(utterance: str) -> str:
    """Turkish-lowercase, drop diacritics and punctuation, collapse spaces."""
    lowered = turkish_lower(utterance).translate(_FOLD)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", lowered).split())


def parse_local_command(utterance: str) -> tuple[str, str]:
    """Return the normalized speech and its stateless clock/call/confirm/calendar class."""
    lowered = turkish_lower(utterance)
    spoken = lowered.strip(" .?!")
    if CALL_ALIAS.fullmatch(lowered.strip()):
        return spoken, "call"
    if spoken in CALL_CONFIRM:
        return spoken, "confirm"
    if " ".join(spoken.split()) in CLOCK_QUESTIONS:
        return spoken, "clock"
    if fold_command(utterance) in CALENDAR_REQUESTS:
        return spoken, "calendar"
    if fold_command(utterance) in GLUCOSE_REQUESTS:
        return spoken, "glucose"
    return spoken, "none"


TR_DAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
TR_MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
             "Eylül", "Ekim", "Kasım", "Aralık")


def today_line(now: datetime) -> str:
    """Date and time for the AI, so 'bugün günlerden ne' has an answer."""
    return (f"Şu an: {now.day} {TR_MONTHS[now.month - 1]} {now.year} {TR_DAYS[now.weekday()]}, "
            f"saat {now:%H:%M}. Tarih, gün veya saat sorulursa bunu kullan.")


def clock_reply(now: datetime) -> str:
    return f"Saat {now.hour}." if now.minute == 0 else f"Saat {now.hour}, {now.minute}."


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
        import numpy as np  # warm up decoder and VAD now, not on the first question
        list(self.model.transcribe(np.zeros(16000, dtype=np.float32), language="tr", **self.OPTIONS)[0])

    # Greedy, one pass, no timestamp tokens: ~30% faster than plain beam 1 and about twice as fast
    # as beam 3 on this laptop's CPU, same Turkish text on the test question (7.7 s -> 5.0 s).
    OPTIONS = {"vad_filter": True, "beam_size": 1, "temperature": 0.0, "condition_on_previous_text": False,
               "without_timestamps": True, "max_new_tokens": 160}

    def __call__(self, data: bytes) -> str:
        import numpy as np
        pcm, rate, _ = read_pcm(data)
        if rate != 16000:
            raise InputError("recognizer needs 16 kHz")
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        samples = self.level(samples)
        log = getattr(STAGES, "log", None)
        if log is not None:
            log.append(f"heard {len(samples) / 16000:.1f}")
        asked = time.monotonic()
        with self.lock:
            if log is not None and time.monotonic() - asked >= 0.1:
                log.append(f"stt-queue {time.monotonic() - asked:.1f}")  # waited for another transcription
            segments, _ = self.model.transcribe(samples, language="tr", **self.OPTIONS)
            return " ".join(x.text.strip() for x in segments if self.trusted(x)).strip()[:1600]

    @staticmethod
    def level(samples):
        """Raise quiet input (the watch has no automatic gain once voice processing is off).
        Whisper invents text, often religious or subtitle lines, on very quiet short clips."""
        import numpy as np
        if samples.size == 0:
            return samples
        peak = float(np.percentile(np.abs(samples), 99.9))
        if peak < 1e-4:
            return samples
        gain = min(20.0, 0.5 / peak)
        return np.clip(samples * gain, -1.0, 1.0) if gain > 1.0 else samples

    @staticmethod
    def trusted(segment) -> bool:
        """Whisper's own silence rule: drop a segment that is probably not speech and decoded poorly."""
        return not (getattr(segment, "no_speech_prob", 0.0) > 0.6 and getattr(segment, "avg_logprob", 0.0) < -1.0)


CLAUDE_INSTRUCTIONS = " ".join((
    "Türkçe konuşan MASAL adlı yardımcıya kısa bir sesli yanıt yaz.",
    "Yüz ifadesi için öncelikle kendi söyleyeceğin yanıtın tonunu seç; kullanıcının sözcüklerini otomatik taklit etme.",
    "Sıradan bilgi için neutral, sıcak karşılama için smile, kutlama için joy, gerçek şaşkınlık için surprise kullan.",
    "Ciddi açıklama için serious, kaygı veya uyarı için concern, üzücü haber için sad seç.",
    "Övüldüğünde veya teşekkür edildiğinde shy, uyku, yatma vakti veya iyi geceler konuşulunca sleepy seç. Belirsizse neutral seç.",
    "Söylenebilecek doğal ve kısa cümleler kullan; kod blokları veya biçimlendirme kullanma.",
    "Gerçek insan olduğunu, bir aramayı veya başka bir işlemi yaptığını iddia etme.",
    "Bir GitHub reposunu incelemiş veya bir proje görevini yürütmüş gibi konuşma.",
))
CLAUDE_REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "expression": {"type": "string", "enum": sorted(EXPRESSIONS)},
    },
    "required": ["text", "expression"],
    "additionalProperties": False,
}


class ClaudeConversation:
    """Claude Messages API with the owner's key (ANTHROPIC_API_KEY). Only transcript text and the short
    in-memory history are sent; audio, contacts, calendar and health values never reach this call."""
    def __init__(self, model: str, client=None, now=None):
        self.now = now or (lambda: datetime.now().astimezone())
        if client is None:
            import anthropic
            client = anthropic.Anthropic(timeout=40.0, max_retries=1)
        self.client = client
        self.model = model

    def __call__(self, prompt: str, history: list[dict[str, str]]) -> dict[str, str]:
        messages = [{"role": h["role"], "content": h["text"]} for h in history
                    if h.get("role") in ("user", "assistant") and h.get("text")]
        messages.append({"role": "user", "content": prompt})
        try:
            reply = self.client.beta.messages.create(
                model=self.model,
                max_tokens=2000,
                system=CLAUDE_INSTRUCTIONS + "\n\n" + today_line(self.now()),
                messages=messages,
                output_config={"effort": "low",
                               "format": {"type": "json_schema", "schema": CLAUDE_REPLY_SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            if reply.stop_reason == "refusal":
                raise ProviderError("AI declined")
            raw = "".join(b.text for b in reply.content if b.type == "text")
            obj = json.loads(raw)
            text = str(obj.get("text", "")).strip()[:480]
            if not text:
                raise ProviderError("empty AI reply")
            expression = obj.get("expression", "neutral")
            return {"text": text, "expression": expression if expression in EXPRESSIONS else "neutral"}
        except ProviderError:
            raise
        except Exception as e:  # SDK connection/status errors, invalid JSON
            raise ProviderError("Claude API unavailable") from e


CLOSED_VISEMES = frozenset(("REST", "MBP", "SIL", "SP", "SILENCE"))
PLAYABLE_VISEMES = CLOSED_VISEMES | frozenset(("AA", "E", "II", "O", "U", "FV", "TD", "SZ", "CH", "KG", "L", "H"))


def normalize_visemes(cues, duration: float) -> list[dict]:
    """Clip to the actual audio, sort, and preserve lip seals over overlaps."""
    edges = {}
    for index, cue in enumerate(cues):
        if index >= 1600:
            raise ValueError("too many mouth cues")
        try:
            start, end = float(cue["start"]), float(cue["end"])
            amount = float(cue.get("alpha", 1))
            shape = str(cue["viseme"]).upper()
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if not all(math.isfinite(n) for n in (start, end, amount)):
            continue
        start, end = max(0.0, start), min(duration, end)
        if start >= end:
            continue
        if shape not in PLAYABLE_VISEMES:
            shape = "REST"
        if shape in CLOSED_VISEMES:
            amount = 0.0
        else:
            amount = min(1.0, max(0.0, amount))
        priority = 0 if shape == "MBP" else 1 if shape in CLOSED_VISEMES else 2
        edges.setdefault(start, []).append((priority, -start, index, end, shape, amount))
        edges.setdefault(end, [])
    times = sorted(edges)
    result, active = [], []
    for start, end in zip(times, times[1:]):
        for candidate in edges[start]:
            heapq.heappush(active, candidate)
        while active and active[0][3] <= start:
            heapq.heappop(active)
        if not active:
            continue
        shape, amount = active[0][4:]
        if result and result[-1]["end"] == start and (result[-1]["shape"], result[-1]["amount"]) == (shape, amount):
            result[-1]["end"] = end
        else:
            result.append({"start": start, "end": end, "shape": shape, "amount": amount})
    if len(result) > 1600:
        raise ValueError("normalized mouth timeline too large")
    return result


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
                    [self.executable, "-b", "1", "-v", "tr+f3", "-s", "145", "-w", str(path), "--stdin"],
                    input=text, encoding="utf-8", capture_output=True, check=True, timeout=15,
                )
                raw = path.read_bytes()
                pcm, rate, duration = read_pcm(raw, 45)
                with self.lock:
                    cues = self.model.finalize(self.model.align_visemes_ex(pcm, rate, text)["cues"])
                return raw, normalize_visemes(cues, duration)
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, RuntimeError) as e:
                raise ProviderError("voice or lip alignment unavailable") from e


def ffmpeg_wav(source: Path, rate: int, timeout: float = 20) -> bytes:
    """Decode any audio file to mono PCM16 WAV at ``rate`` with FFmpeg."""
    exe = os.environ.get("MASAL_FFMPEG") or shutil.which("ffmpeg")
    if not exe:
        raise OSError("ffmpeg not found")
    out = subprocess.run([exe, "-v", "error", "-nostdin", "-i", str(source), "-ac", "1", "-ar", str(rate),
                          "-c:a", "pcm_s16le", "-f", "wav", "-"], capture_output=True, check=True, timeout=timeout)
    # FFmpeg streams an unknown-length header; rewrite it with the real sizes.
    with wave.open(io.BytesIO(out.stdout)) as f:
        pcm = f.readframes(f.getnframes())
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm)
    return buffer.getvalue()


class EdgeSynthesis:
    """Microsoft Edge neural voice (free, no key; sends only the reply text), aligned locally.

    Falls back to the offline eSpeak synthesis when the service is unreachable.
    """
    def __init__(self, align_module: str, fallback=None, voice="tr-TR-EmelNeural", rate="-15%", pitch="+35Hz"):
        import edge_tts  # imported here so the offline server still starts without it
        self.edge_tts = edge_tts
        self.voice, self.rate, self.pitch = voice, rate, pitch
        self.model = importlib.import_module(align_module)
        self.lock = threading.Lock()
        self.fallback = fallback

    def speak(self, text: str) -> bytes:
        import asyncio
        with tempfile.TemporaryDirectory(prefix="masal-edge-") as tmp:
            mp3 = Path(tmp, "reply.mp3")
            speech = self.edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
            asyncio.run(asyncio.wait_for(speech.save(str(mp3)), 20))
            return ffmpeg_wav(mp3, 24_000)

    def align(self, raw: bytes, text: str) -> list[dict]:
        pcm, rate, duration = read_pcm(raw, 45)
        with self.lock:
            cues = self.model.finalize(self.model.align_visemes_ex(pcm, rate, text)["cues"])
        return normalize_visemes(cues, duration)

    def __call__(self, text: str) -> tuple[bytes, list[dict]]:
        try:
            raw = self.speak(text)
            return raw, self.align(raw, text)
        except Exception as e:  # network, service, decoding or alignment failure
            if self.fallback is not None:
                return self.fallback(text)
            raise ProviderError("voice unavailable") from e


class DHLiveFace:
    """Streams a talking face from the local DH_live Mini worker (Tools/dh_live_worker.py).

    start() returns at once with a job id; one background thread feeds the persistent
    worker, which writes JPEG frames while the device is already playing the reply audio.
    Devices fetch new frames with POST /v1/face. A new reply cancels unfinished older ones.
    """
    def __init__(self, python: str, worker: str, upstream: str, avatar: str):
        self.command = [python, "-I", worker, "--upstream", upstream, "--avatar", avatar]
        self.process = None
        self.lines: queue.Queue = queue.Queue()
        self.queue: queue.Queue = queue.Queue()
        self.root = Path(tempfile.mkdtemp(prefix="masal-face-"))
        self.jobs: OrderedDict[str, dict] = OrderedDict()
        self.lock = threading.Lock()
        self.healthy = True
        threading.Thread(target=self._serve, daemon=True).start()

    def _start(self):
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        lines = self.lines = queue.Queue()
        stdout = self.process.stdout
        threading.Thread(target=lambda: [lines.put(l) for l in stdout] and None, daemon=True).start()
        if not json.loads(lines.get(timeout=180)).get("ready"):
            raise RuntimeError("DH_live worker not ready")

    def _stop(self):
        if self.process is not None:
            self.process.kill()
            self.process = None

    def warm(self):
        self.queue.put(None)

    def _serve(self):
        while True:
            job = self.queue.get()
            try:
                if self.process is None or self.process.poll() is not None:
                    self._start()
                self.healthy = True
                if job is None:
                    continue
                if (job["dir"] / "cancel").exists():
                    continue
                job["began"] = time.monotonic()
                self.process.stdin.write(json.dumps({"wav": str(job["wav"]), "out": str(job["dir"])}) + chr(10))
                self.process.stdin.flush()
                answer = json.loads(self.lines.get(timeout=30 + 3 * job["seconds"]))
                if not answer.get("ok"):
                    job["failed"] = True
            except Exception:
                self.healthy = False
                if job is not None:
                    job["failed"] = True
                self._stop()  # a stuck or crashed worker is restarted for the next reply

    def start(self, wav: bytes, pinned: bool = False) -> dict | None:
        """Queue a render of this reply audio; returns the stream descriptor for the device."""
        if not self.healthy:
            return None
        try:
            _, _, seconds = read_pcm(wav, 45)
            job_id = uuid4().hex
            folder = self.root / job_id
            folder.mkdir()
            source = folder / "in.wav"
            source.write_bytes(wav)
            low = folder / "16k.wav"
            low.write_bytes(ffmpeg_wav(source, 16_000))
        except (InputError, OSError, subprocess.SubprocessError, wave.Error, EOFError):
            return None
        job = {"dir": folder, "wav": low, "seconds": seconds, "pinned": pinned, "failed": False}
        with self.lock:
            for old_id, old in list(self.jobs.items()):
                if not old["pinned"] and not (old["dir"] / "done").exists():
                    (old["dir"] / "cancel").touch()
            self.jobs[job_id] = job
            unpinned = [k for k, v in self.jobs.items() if not v["pinned"]]
            for old_id in unpinned[:-6]:
                shutil.rmtree(self.jobs.pop(old_id)["dir"], ignore_errors=True)
        self.queue.put(job)
        frames = math.ceil(seconds * 25)
        self._hold(job, math.ceil(frames / FACE_CHUNK))
        return {"id": job_id, "fps": 25, "frames": frames, "chunk_frames": FACE_CHUNK,
                "chunks": math.ceil(frames / FACE_CHUNK)}

    @staticmethod
    def finished_chunks(folder: Path) -> int:
        try:
            return sum(1 for line in (folder / "c" / "list.csv").read_text(encoding="ascii").splitlines() if line)
        except OSError:
            return 0

    def _hold(self, job: dict, total: int, margin: float | None = None, limit: float = 20.0) -> None:
        """Hold the reply until the face can stay ahead of the voice for the whole reply.

        The device plays audio as soon as the reply arrives and needs chunk k (second k) about
        ``margin`` seconds (fetch + decode) before second k of the audio. With chunks finishing
        every ``pace`` seconds, chunk k is ready at now + (k - done + 1) * pace; holding until that
        is <= k - margin for every remaining k keeps lips and voice in sync even when the laptop
        renders slower than real time (busy CPU), at the cost of a later start.
        """
        margin = FACE_MARGIN if margin is None else margin
        folder, start = job["dir"], time.monotonic()
        seen, seen_at = 0, None
        while time.monotonic() - start < limit and not job["failed"] and not (folder / "done").exists():
            done = self.finished_chunks(folder)
            now = time.monotonic()
            if done != seen:
                if seen == 0:
                    first_at = now
                seen, seen_at = done, now
            if done >= 1:
                began = job.get("began", start)
                # Seconds per chunk: the steady rate once two chunks exist, else the first chunk's time.
                pace = (seen_at - first_at) / (seen - 1) if seen >= 2 else now - began
                pace = max(pace, now - seen_at)  # a slow chunk in progress counts too
                if all(now + (k - done + 1) * pace <= now + k - margin for k in (done, total - 1) if k >= done):
                    return
            time.sleep(0.05)

    def frames(self, job_id: Any, start: Any, watch: bool) -> dict:
        """From ``start`` on, what exists now and whether the render is over.

        Phones get H.264 chunks (one second each, at most 3 per call); the watch gets JPEG
        frames (at most 40 per call). JPEGs are ~10x larger, too much for a phone link.
        """
        if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{32}", job_id):
            raise InputError("invalid face id")
        if type(start) is not int or not 0 <= start < 10_000:
            raise InputError("invalid frame")
        with self.lock:
            job = self.jobs.get(job_id)
        if job is None:
            return {"frames" if watch else "chunks": [], "done": True}
        # Read "over" first: once done exists, every file it covers is already on disk.
        over = job["failed"] or (job["dir"] / "done").exists() or (job["dir"] / "cancel").exists()
        folder, suffix, limit = (job["dir"] / "w", ".jpg", 40) if watch else (job["dir"] / "c", ".mp4", 3)
        items = []
        if not watch:
            # Only chunks the encoder has finished (listed in list.csv) are complete files.
            try:
                finished = sum(1 for line in (folder / "list.csv").read_text(encoding="ascii").splitlines() if line)
            except OSError:
                finished = 0
            limit = max(0, min(limit, finished - start))
        for number in range(start, start + limit):
            try:
                items.append(base64.b64encode((folder / f"{number}{suffix}").read_bytes()).decode("ascii"))
            except OSError:
                break
        if items and len(items) == (40 if watch else 3):
            over = False  # more are already waiting on disk
        return {"chunks" if not watch else "frames": items, "done": over}


WATCH_FACE_FPS = 12.5
FACE_CHUNK = 25
FACE_MARGIN = 0.8  # seconds a phone needs to fetch and decode one chunk before showing it
STAGES = threading.local()


def timed(name, call, *args):
    """Run one pipeline stage and note its seconds for the content-free access log."""
    started = time.monotonic()
    try:
        return call(*args)
    finally:
        log = getattr(STAGES, "log", None)
        if log is not None:
            log.append(f"{name} {time.monotonic() - started:.1f}")


def for_device(reply: dict, face_format: Any) -> dict:
    """Apple Watch gets 12.5 FPS small frames of the same face stream."""
    stream = reply.get("face_stream")
    if face_format != "jpeg" or not stream:
        return reply
    return {**reply, "face_stream": {"id": stream["id"], "fps": WATCH_FACE_FPS,
                                     "frames": math.ceil(stream["frames"] / 2)}}


class LocalProjectHandoffs:
    """Write a local task draft. Never start Claude or send the project transcript."""
    def __init__(self, directory: Path):
        self.directory = directory

    def write(self, prompt: str) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        file = self.directory / f"MASAL_TASK-{stamp}-{uuid4().hex[:6]}.md"
        request = "\n".join("> "+line for line in prompt.splitlines())[:1680]
        with file.open("x", encoding="utf-8", newline="\n") as f:
            f.write("# MASAL · Claude Code görev taslağı\n\n")
            f.write("Kullanıcının sesle verdiği talep. Proje klasörü ve kapsam belirsizse önce kullanıcıya sor. ")
            f.write("Dosyaya otomatik aktarılmış ses çözümüdür; kullanıcı başlatmadan işlem yapma.\n\n")
            f.write(request+"\n")
        return file.name


# Reads gh's raw UTF-8 bytes, so the receiving shell's console encoding cannot change the digest.
DIGEST_COMMAND = ("node -e \"const b=JSON.parse(require('child_process').execFileSync('gh',['issue','view',"
                  "process.argv[1],'--json','body'])).body;console.log(require('crypto').createHash('sha256')"
                  ".update(b,'utf8').digest('hex'))\"")


class ChannelProjectJobs:
    """Dispatch only owner-confirmed requests to configured loopback Claude Code channels."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    def __init__(self, projects: dict, token: str, issues):
        if not isinstance(projects, dict) or not projects or len(projects) > 20 or len(token) < 32:
            raise ValueError("Invalid Claude channel configuration")
        self.projects = {}
        self.issues = issues
        for name, spec in projects.items():
            if (not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9çÇıİğĞöÖşŞüÜ _-]{2,40}",name)
                or not isinstance(spec,dict) or type(spec.get("port")) is not int
                or not 1024<=spec["port"]<=65535 or not isinstance(spec.get("repo"),str)
                or not REPO.fullmatch(spec["repo"])):
                raise ValueError("Invalid configured project")
            self.projects[turkish_lower(name)] = name, spec["port"], spec["repo"]
        self.headers = {"Authorization":"Bearer "+token,"Content-Type":"application/json"}
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}), self.NoRedirect())

    def project(self, text):
        folded = turkish_lower(text)
        matches = [display for k,(display,_,_) in self.projects.items()
                   if re.search(r"(?<!\w)"+re.escape(k)+r"(?:['’]?(?:de|da|te|ta))?(?!\w)",folded)]
        return matches[0] if len(matches)==1 else None

    def _request(self,project,path,body=None):
        port=self.projects[turkish_lower(project)][1]
        url=f"http://127.0.0.1:{port}/{path}"
        try:
            data=None if body is None else json.dumps(body,ensure_ascii=False).encode("utf-8")
            with self.http.open(urllib.request.Request(url,data=data,headers=self.headers),timeout=4) as res:
                return json.loads(res.read(3200))
        except (OSError, ValueError, urllib.error.URLError) as e:
            raise ProviderError("Claude Code channel unavailable") from e

    def public(self,project):
        return self.issues.public(self.projects[turkish_lower(project)][2])

    def create(self,project,text,job_id):
        return self.issues.create(self.projects[turkish_lower(project)][2],text,job_id)

    def send(self,project,issue,job_id):
        text=(f"Read this GitHub Issue in the current repository: {issue.url}\n"
              f"Approved body SHA-256 (UTF-8 from gh issue view --json body): {issue.body_sha256}.\n"
              "Compute the digest with exactly this command; shell pipes may re-encode text (Windows cp1252):\n"
              f"{DIGEST_COMMAND} {issue.url}\n"
              "Verify the issue repository and body digest before working. Use only the approved Issue body, "
              "not comments. If the digest differs, do not act and report the discrepancy. Follow the current "
              "workspace permissions. Reply with report_masal for this job.")
        reply=self._request(project,"jobs",{"id":job_id,"text":text})
        if reply.get("id")!=job_id or not reply.get("accepted"):
            raise ProviderError("Claude Code channel did not accept job")

    def status(self,project,job_id):
        r=self._request(project,"jobs/"+job_id)
        labels={"sent":"Görev kanala ulaştı; Claude henüz durum bildirmedi.",
                "delivering":"Görev kanala iletiliyor.",
                "running":"Claude görev üzerinde çalıştığını bildirdi.",
                "done":"Claude görevi bitirdiğini bildirdi.",
                "blocked":"Claude görevin durduğunu bildirdi."}
        return labels.get(r.get("state"),"Net durum bilgisi yok.")+" "+str(r.get("text",""))[:550]


@dataclass
class PendingProject:
    project: str
    request: str
    job_id: str
    created: float
    public: bool
    issue: Issue | None = None


class Avatar:
    def __init__(self, recognizer, answer, synthesize, handoffs=None, channels=None, now=None, face=None):
        self.recognize, self.answer, self.synthesize = recognizer, answer, synthesize
        self.face = face
        self.now = now if now is not None else lambda: datetime.now().astimezone()
        self.handoffs = handoffs
        self.channels = channels
        self.pending = OrderedDict()
        self.pending_calls: OrderedDict[str, float] = OrderedDict()
        self.jobs = OrderedDict()
        self.modes: OrderedDict[str, float] = OrderedDict()
        self.sessions: OrderedDict[str, tuple[float, list[dict]]] = OrderedDict()
        self.lock = threading.Lock()
        self.opening_cache: dict | None = None
        self.generations: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def _remember(self, sid, utterance, reply, generation=None):
        with self.lock:
            now = time.monotonic()
            if generation is not None and self.generations.get(sid, (0, -1))[1] != generation:
                return False
            for key, (stamp, _) in list(self.sessions.items()):
                if now - stamp >= 1800:
                    del self.sessions[key]
            history = self.sessions.pop(sid, (now, []))[1]
            history += [{"role": "user", "text": utterance}, {"role": "assistant", "text": reply}]
            self.sessions[sid] = now, history[-8:]
            while len(self.sessions) > 24:
                self.sessions.popitem(last=False)
            return True

    def _voice(self, text, expression, action=None, pinned=False):
        stream = None
        if self.face and getattr(self.face, "healthy", True) and hasattr(self.synthesize, "speak"):
            # Reply at once; the face streams while the device plays the audio. No lip cues needed.
            try:
                raw = timed("tts", self.synthesize.speak, text)
            except Exception:
                raw = None
            if raw is not None:
                stream = timed("face", self.face.start, raw, pinned)
                cues = [] if stream else timed("align", self.synthesize.align, raw, text)
            else:
                raw, cues = timed("voice", self.synthesize, text)  # offline fallback voice
        else:
            raw, cues = timed("voice", self.synthesize, text)
            if self.face:
                stream = self.face.start(raw, pinned)
        return {"text": text, "expression": expression, "audio_wav": base64.b64encode(raw).decode("ascii"),
                "visemes": cues, "action": action,
                # Fetch JPEG frames with POST /v1/face; show frame floor(audio_seconds * fps).
                "face_stream": stream}

    def opening(self):
        if self.opening_cache is None:
            self.opening_cache = self._voice(OPENING + (MODE_QUESTION if self.handoffs or self.channels else ""), "smile",
                                             pinned=True)
        return self.opening_cache

    def turn(self, sid, audio, generation=None, utc_offset_minutes=None):
        if not isinstance(sid, str) or not SESSION_ID.fullmatch(sid):
            raise InputError("invalid session")
        if generation is not None and (type(generation) is not int or not 0 <= generation < 2**53):
            raise InputError("invalid generation")
        if utc_offset_minutes is not None and (
            type(utc_offset_minutes) is not int or not -720 <= utc_offset_minutes <= 840
        ):
            raise InputError("invalid device UTC offset")
        audio = wave_from_b64(audio)
        blank = {"text": "", "expression": "neutral", "audio_wav": None, "visemes": [], "action": None,
                 "face_stream": None}
        def current():
            with self.lock:
                return generation is None or self.generations.get(sid, (0, -1))[1] == generation
        if generation is not None:
            with self.lock:
                now = time.monotonic()
                for k, (stamp, _) in list(self.generations.items()):
                    if now-stamp >= 1800:
                        del self.generations[k]
                if generation <= self.generations.get(sid, (0, -1))[1]:
                    return blank
                self.generations.pop(sid,None)
                self.generations[sid] = now,generation
                while len(self.generations)>96:
                    self.generations.popitem(last=False)
        try:
            utterance = timed("stt", self.recognize, audio)
        except (RuntimeError, ValueError, OSError) as e:
            raise ProviderError("speech recognition unavailable") from e
        if not utterance or not current():
            return blank
        spoken, command_class = parse_local_command(utterance)
        if utterance:
            with self.lock:
                if generation is not None and self.generations.get(sid, (0, -1))[1] != generation:
                    return blank
                now_mono = time.monotonic()
                expires = self.pending_calls.pop(sid, 0)
                waiting_call = expires > now_mono
                requested_call = command_class == "call"
                if requested_call:
                    self.pending_calls[sid] = now_mono + 30
                    while len(self.pending_calls) > 24:
                        self.pending_calls.popitem(last=False)
            if requested_call:
                reply = self._voice("Karıcım’ı arayayım mı? Onaylamak için evet ara de.", "neutral")
                return reply if current() else blank
            if command_class == "confirm":
                reply = (self._voice("Arama ekranını açıyorum.", "neutral",
                                     {"type": "dial_contact", "alias": "karıcım"}) if waiting_call else
                         self._voice("Onay bekleyen bir arama yok.", "neutral"))
                return reply if current() else blank
            if waiting_call and spoken in CALL_CANCEL:
                return self._voice("Aramayı iptal ettim.", "neutral") if current() else blank
        if command_class == "clock":
            now = self.now()
            if utc_offset_minutes is not None:
                now = now.astimezone(timezone(timedelta(minutes=utc_offset_minutes)))
            reply = self._voice(clock_reply(now), "neutral")
            return reply if current() else blank
        if command_class == "calendar":
            # The phone reads and speaks today's events itself; nothing goes to an AI provider.
            reply = self._voice("Takvimine bakıyorum.", "neutral", {"type": "local_calendar_today"})
            return reply if current() else blank
        if command_class == "glucose":
            # Read-only HealthKit on the device; no AI call, no value, no dosing.
            reply = self._voice("Loop değerine bakıyorum.", "neutral", {"type": "local_glucose_latest"})
            return reply if current() else blank
        direct=re.match(r"^(?:claude|klod)(?: code)? için[ ,:]+(.+)", utterance, re.I)
        routes = self.handoffs or self.channels
        if routes and re.fullmatch(r"(?:gpt|chat ?gpt|cipiti)(?:['’ ]*(?:yi|i|ile))?(?: (?:seç|devam et))?", spoken):
            with self.lock:
                self.modes.pop(sid,None)
                self.pending.pop(sid,None)
            return self._voice("GPT ile devam edelim. Ne yapayım?", "smile")
        if routes and re.fullmatch(r"(?:claude|klod)(?:['’ ]*(?:u|ile))?(?: (?:seç|devam et))?", spoken):
            with self.lock:
                self.modes[sid]=time.monotonic()
                self.modes.move_to_end(sid)
                while len(self.modes)>24:
                    self.modes.popitem(last=False)
            return self._voice("Hangi projede, ne yapmamı istiyorsun?" if self.channels else
                               "Proje görevini söyle. Claude Code için yerel bir taslak hazırlayayım.", "serious")
        if self.channels and re.fullmatch(r"(?:claude|klod|görev|proje)(?: görevi)? ne durumda",spoken):
            with self.lock:
                job = self.jobs.get(sid)
            if not job:
                return self._voice("Bu oturumda Claude'a gönderilen bir görev yok.", "neutral")
            try:
                return self._voice(self.channels.status(*job),"neutral")
            except ProviderError:
                return self._voice("Claude Code oturumundan şu anda durum alamıyorum.","concern")
        if self.channels and spoken in ("başlat","evet başlat","gönder","evet gönder","vazgeç","iptal"):
            failed = False
            with self.lock:
                command=self.pending.get(sid)
                if not command or time.monotonic()-command.created>(3600 if command.issue else 120):
                    self.pending.pop(sid,None)
                    message="Onay bekleyen güncel bir proje görevi yok."
                elif spoken in ("vazgeç","iptal"):
                    self.pending.pop(sid,None)
                    self.modes.pop(sid,None)
                    message="Görevi göndermedim."
                else:
                    project,request,job_id=command.project,command.request,command.job_id
                    if generation is not None and self.generations.get(sid,(0,-1))[1] != generation:
                        return blank
                    if command.issue is None:
                        try:
                            now_public=self.channels.public(project)
                            if now_public != command.public:
                                self.pending.pop(sid,None)
                                return self._voice("Repo görünürlüğü değişti. Görevi yeniden söyle, sonra onayla.", "concern")
                            command.issue=self.channels.create(project,request,job_id)
                        except IssueError as e:
                            if e.uncertain:
                                self.pending.pop(sid,None)
                                message="GitHub yanıtı kesin değil. Issue açılmış olabilir; kontrol etmeden tekrar açmayacağım."
                            else:
                                message=f"{project} için GitHub Issue açamadım."
                            failed=True
                    if command.issue is not None:
                        try:
                            self.channels.send(project,command.issue,job_id)
                        except ProviderError:
                            failed = True
                            message=f"GitHub Issue {command.issue.number} açıldı ama Claude kanalına ulaştığını doğrulayamadım. Aynı Issue için tekrar başlat diyebilirsin."
                        else:
                            self.pending.pop(sid,None)
                            self.modes.pop(sid,None)
                            self.jobs[sid]=project,job_id
                            self.jobs.move_to_end(sid)
                            while len(self.jobs)>24:
                                self.jobs.popitem(last=False)
                            message=f"{project} için GitHub Issue {command.issue.number} açıldı. Bağlantısını Claude Code kanalına ilettim."
            return self._voice(message,"concern" if failed else "neutral")
        with self.lock:
            project_mode=time.monotonic()-self.modes.get(sid,0)<300
        if direct or project_mode:
            request=direct.group(1) if direct else utterance
            if self.channels:
                if len(request)>340:
                    return self._voice("Görevi sesli olarak eksiksiz geri okuyabilmem için daha kısa söyle.", "serious")
                project=self.channels.project(request)
                if not project:
                    return self._voice("Tek bir bağlı proje adı söyle, ardından yapacağım işi tarif et.", "serious")
                try:
                    is_public=self.channels.public(project)
                except IssueError:
                    return self._voice(f"{project} reposunun görünürlüğünü doğrulayamadım. Görevi kaydetmedim.", "concern")
                with self.lock:
                    if generation is not None and self.generations.get(sid,(0,-1))[1] != generation:
                        return blank
                    self.pending[sid]=PendingProject(project,request,uuid4().hex,time.monotonic(),is_public)
                    self.pending.move_to_end(sid)
                    while len(self.pending)>24:
                        self.pending.popitem(last=False)
                notice=" Repo herkese açık; GitHub Issue metnini herkes görebilir." if is_public else ""
                return self._voice(f"{project} için şu görevi duydum: {request[:340]}.{notice} Doğruysa başlat de.", "serious")
            if self.handoffs:
                try:
                    filename=self.handoffs.write(request)
                except OSError as e:
                    raise ProviderError("cannot save project draft") from e
                with self.lock:
                    self.modes.pop(sid,None)
                return self._voice("Claude Code için görev taslağını Windows'ta kaydettim.", "smile",
                    {"type":"local_project_draft","filename":filename})
            return self._voice("Claude Code kanalı henüz bağlı değil; görevi göndermedim.", "concern")
        with self.lock:
            stamp, chat = self.sessions.get(sid, (0, []))
            history = list(chat) if time.monotonic() - stamp < 1800 else []
        reply = timed("claude", self.answer, utterance, history)
        if not current():
            return blank
        voice = self._voice(reply["text"], reply["expression"])
        return voice if self._remember(sid, utterance, reply["text"], generation) else blank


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

        def note(self, status, detail=""):
            if getattr(self, "quiet", False) and status == 200:
                return  # frame polls would flood the log
            # Content-free access line: path, status, duration and error type only.
            took = time.monotonic() - getattr(self, "started", time.monotonic())
            peer = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()[:40]
            agent = self.headers.get("User-Agent", "")
            kind = "android" if "Dalvik" in agent or "Android" in agent else "apple" if "CFNetwork" in agent or "Darwin" in agent else "?"
            stages = " ".join(getattr(STAGES, "log", None) or [])
            STAGES.log = None
            print(f"{datetime.now():%H:%M:%S} {peer} {kind} {self.path[:20]} {status} {took:.1f}s {stages} {detail}".rstrip(), flush=True)

        def send_json(self, status, obj):
            self.note(status, getattr(self, "detail", ""))
            raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
                # The client may cancel when a new turn begins. Do not retry a
                # dropped response, particularly one containing a device action.
                self.close_connection = True

        def do_POST(self):
            self.started = time.monotonic()
            provided = self.headers.get("Authorization", "").encode("utf-8")
            if not hmac.compare_digest(provided, ("Bearer " + key).encode("utf-8")):
                self.send_json(401, {"error": "unauthorized"})
                return
            if self.path == "/v1/face":
                # Frame polling is light and must not wait behind a running turn.
                try:
                    n = int(self.headers.get("Content-Length", "-1"))
                    if not 2 <= n <= 4096 or avatar.face is None:
                        raise InputError("invalid face request")
                    body = json.loads(self.rfile.read(n))
                    if not isinstance(body, dict):
                        raise InputError("object required")
                    self.quiet = True
                    self.send_json(200, avatar.face.frames(body.get("id"), body.get("from"),
                                                           body.get("face_format") == "jpeg"))
                except (InputError, ValueError, UnicodeError):
                    self.send_json(400, {"error": "invalid input"})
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
                STAGES.log = []
                if not isinstance(body, dict):
                    raise InputError("object required")
                result = avatar.opening() if self.path.endswith("/opening") else avatar.turn(
                    body.get("session"), body.get("audio_wav"), body.get("generation"),
                    body.get("utc_offset_minutes"))
                self.send_json(200, for_device(result, body.get("face_format")))
            except (InputError, ValueError, UnicodeError):
                self.send_json(400, {"error": "invalid input"})
            except (TimeoutError, ProviderError) as e:
                cause = e.__cause__
                self.detail = type(e).__name__ + ": " + str(e)[:60] + (f" <- {type(cause).__name__}" if cause else "")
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


def raise_priority() -> None:
    """Windows: run above normal so other busy work on the laptop does not delay Masal's replies."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x8000)


if __name__ == "__main__":
    raise_priority()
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
    llm = ClaudeConversation(os.environ.get("MASAL_CLAUDE_MODEL", "claude-opus-5-5"))
    tts = Synthesis(os.environ.get("MASAL_ESPEAK_EXE", "espeak-ng"), "vislign")
    if os.environ.get("MASAL_VOICE", "edge") == "edge":
        tts = EdgeSynthesis("vislign", fallback=tts)
    face = None
    dh = [os.environ.get(k) for k in ("MASAL_DH_PYTHON", "MASAL_DH_UPSTREAM", "MASAL_DH_AVATAR")]
    if all(dh):
        face = DHLiveFace(dh[0], str(Path(__file__).resolve().parent.parent / "Tools" / "dh_live_worker.py"), dh[1], dh[2])
        face.warm()
    outbox = os.environ.get("MASAL_CLAUDE_OUTBOX")
    channel_projects = os.environ.get("MASAL_CLAUDE_PROJECTS")
    channels = ChannelProjectJobs(json.loads(channel_projects), os.environ.get("MASAL_CLAUDE_CHANNEL_TOKEN",""),
                GithubIssueRegister(os.environ.get("MASAL_GITHUB_TOKEN",""))) if channel_projects else None
    with server(args.bind, args.port, device_token, Avatar(stt, llm, tts,
                LocalProjectHandoffs(Path(outbox)) if outbox else None, channels, face=face), args.cert, args.key) as h:
        h.serve_forever()

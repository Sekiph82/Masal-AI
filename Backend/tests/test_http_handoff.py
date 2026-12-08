"""Real localhost HTTP, stubbed GitHub and Claude; no accounts or writes needed."""
import contextlib
import json
import threading
import unittest
import urllib.request

from github_jobs import Issue
from masal_server import Avatar, ProviderError, server
from test_server import b64, voice


class Channels:
    def __init__(self):
        self.events = []
        self.visible = True
        self.fail_first = False

    def project(self, text):
        return "FormuLab" if "FormuLab" in text else None

    def public(self, project):
        return self.visible

    def create(self, project, message, key):
        self.events.append(("create", project, key, message))
        return Issue(5, "https://github.com/example/FormuLab/issues/5", "0"*64)

    def send(self, project, issue, key):
        self.events.append(("send", project, key, issue.url))
        if self.fail_first:
            self.fail_first = False
            raise ProviderError("simulated lost channel")

    def status(self, project, key):
        return "Claude işi aldı."


class HandoffHTTP(unittest.TestCase):
    @contextlib.contextmanager
    def api(self):
        channels = Channels()
        utterance = [""]
        def no_gpt(*_):
            raise AssertionError("Project task must not go to GPT")
        avatar = Avatar(lambda _: utterance[0], no_gpt, lambda _: (voice(), []), channels=channels)
        with server("127.0.0.1", 0, "t"*35, avatar) as h:
            runner = threading.Thread(target=h.serve_forever, daemon=True)
            runner.start()
            def speak(text, gen, sid="a"*24):
                utterance[0] = text
                b = {"session": sid, "generation": gen, "audio_wav": b64(voice())}
                req = urllib.request.Request(f"http://127.0.0.1:{h.server_port}/v1/turn",
                    data=json.dumps(b).encode(), headers={"Authorization": "Bearer " + "t"*35})
                with urllib.request.urlopen(req, timeout=2) as reply:
                    return json.load(reply)
            try:
                yield channels, speak
            finally:
                h.shutdown()
                runner.join(2)

    def test_preview_wrong_session_retry_and_exact_destination(self):
        with self.api() as (ch, speak):
            ch.fail_first = True
            phrase = "Claude için FormuLab örnek etiket akışını incele."
            self.assertIn("herkese açık", speak(phrase, 1)["text"])
            self.assertIn("yok", speak("Başlat", 1, "b"*24)["text"])
            self.assertEqual(ch.events, [])
            self.assertIn("doğrulayamadım", speak("Başlat", 2)["text"])
            self.assertIsNone(speak("Başlat", 2)["audio_wav"])
            self.assertIn("ilettim", speak("Başlat", 3)["text"])
            self.assertIn("Claude işi aldı", speak("Görev ne durumda?", 4)["text"])
            self.assertEqual([r[0] for r in ch.events], ["create", "send", "send"])
            self.assertEqual({r[1] for r in ch.events}, {"FormuLab"})
            self.assertEqual(len({r[2] for r in ch.events}), 1)
            self.assertEqual(ch.events[1][3], ch.events[2][3])

    def test_cancel_and_visibility_change_leave_no_records(self):
        with self.api() as (ch, speak):
            text = "Claude için FormuLab örnek etiket akışını incele."
            self.assertIn("herkese açık", speak(text, 1)["text"])
            self.assertIn("göndermedim", speak("Vazgeç", 2)["text"])
            self.assertIn("yok", speak("Başlat", 3)["text"])
            self.assertIn("herkese açık", speak(text, 4)["text"])
            ch.visible = False
            self.assertIn("görünürlüğü değişti", speak("Başlat", 5)["text"])
            self.assertEqual(ch.events, [])

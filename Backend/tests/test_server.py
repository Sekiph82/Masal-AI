import base64
import io
import json
import unittest
import wave
import threading
from datetime import datetime, timezone
import tempfile
from pathlib import Path
import urllib.error
import urllib.request
from github_jobs import Issue
from masal_server import ProviderError, Avatar, OPENING, MODE_QUESTION, LocalProjectHandoffs, InputError, server

def voice(frames=3200, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b'\x00\x00' * frames)
    return buf.getvalue()

def b64(data):
    return base64.b64encode(data).decode('ascii')

class Flow(unittest.TestCase):
    def setUp(self):
        self.text = 'Ankara hangi ülkenin başkenti?'
        self.calls = []
        def answer(text, prior):
            self.calls.append((text, prior))
            return {'text':'Ankara, Türkiye’nin başkenti.', 'expression':'smile'}
        self.app = Avatar(lambda _: self.text, answer,
                          lambda _: (voice(), [{'start':0,'end':.1,'shape':'AA','amount':.7}]))
        self.id = 'a'*24

    def test_voice_turn_remembers_only_its_session(self):
        r = self.app.turn(self.id,b64(voice()))
        self.assertEqual(r['action'],None)
        self.assertEqual(r['visemes'][0]['shape'],'AA')
        self.assertEqual(base64.b64decode(r['audio_wav']),voice())
        self.app.turn(self.id,b64(voice()))
        self.app.turn('b'*24,b64(voice()))
        self.assertEqual(len(self.calls[1][1]),2)
        self.assertEqual(self.calls[2][1],[])

    def test_face_stream_starts_from_the_spoken_audio_without_waiting(self):
        self.assertIsNone(self.app.turn(self.id, b64(voice()))['face_stream'])
        heard = []
        class Face:
            healthy = True
            def start(self, wav, pinned=False):
                heard.append((wav, pinned))
                return {'id': 'f' * 32, 'fps': 25, 'frames': 5}
        self.app.face = Face()
        r = self.app.turn(self.id, b64(voice()))
        self.assertEqual(r['face_stream']['id'], 'f' * 32)
        self.assertEqual(heard, [(voice(), False)])
        self.app.opening()
        self.assertEqual(heard[-1][1], True)  # the cached greeting keeps its frames
        self.app.face.start = lambda wav, pinned=False: None  # renderer down: device animates lips
        r = self.app.turn(self.id, b64(voice()))
        self.assertIsNone(r['face_stream'])
        self.assertTrue(r['audio_wav'])

    def test_split_voice_skips_lip_alignment_when_the_face_streams(self):
        aligned = []
        class Split:
            def speak(self, text): return voice()
            def align(self, raw, text):
                aligned.append(text)
                return [{'start': 0, 'end': .1, 'shape': 'O', 'amount': .5}]
            def __call__(self, text): raise AssertionError('use speak/align')
        class Face:
            healthy = True
            def __init__(self): self.stream = {'id': 'a' * 32, 'fps': 25, 'frames': 3}
            def start(self, wav, pinned=False): return self.stream
        self.app.synthesize, self.app.face = Split(), Face()
        r = self.app.turn(self.id, b64(voice()))
        self.assertEqual((r['visemes'], aligned), ([], []))
        self.app.face.stream = None
        r = self.app.turn(self.id, b64(voice()))
        self.assertEqual(r['visemes'][0]['shape'], 'O')

    def test_face_chunks_stream_from_disk_and_watch_gets_jpeg_frames(self):
        import masal_server
        face = masal_server.DHLiveFace('python', 'w.py', 'u', 'a')
        folder = face.root / ('b' * 32)
        (folder / 'c').mkdir(parents=True)
        (folder / 'w').mkdir()
        face.jobs['b' * 32] = {'dir': folder, 'pinned': False, 'failed': False}
        for n in range(3):
            (folder / 'c' / f'{n}.mp4').write_bytes(b'c%d' % n)
        # chunk 2 is still being written: list.csv names only the finished ones
        (folder / 'c' / 'list.csv').write_text('0.mp4,0,1\n1.mp4,1,2\n')
        (folder / 'w' / '0.jpg').write_bytes(b'w0')
        got = face.frames('b' * 32, 1, False)
        self.assertEqual(([base64.b64decode(x) for x in got['chunks']], got['done']), ([b'c1'], False))
        (folder / 'c' / 'list.csv').write_text('0.mp4,0,1\n1.mp4,1,2\n2.mp4,2,3\n')
        (folder / 'done').write_text('75')
        got = face.frames('b' * 32, 2, False)
        self.assertEqual(([base64.b64decode(x) for x in got['chunks']], got['done']), ([b'c2'], True))
        self.assertEqual(face.frames('b' * 32, 3, False), {'chunks': [], 'done': True})
        self.assertEqual([base64.b64decode(x) for x in face.frames('b' * 32, 0, True)['frames']], [b'w0'])
        self.assertEqual(face.frames('c' * 32, 0, False), {'chunks': [], 'done': True})
        with self.assertRaises(InputError):
            face.frames('../x', 0, False)
        reply = {'face_stream': {'id': 'b' * 32, 'fps': 25, 'frames': 9}}
        self.assertIs(masal_server.for_device(reply, None), reply)
        self.assertEqual(masal_server.for_device(reply, 'jpeg')['face_stream'],
                         {'id': 'b' * 32, 'fps': masal_server.WATCH_FACE_FPS, 'frames': 5})

    def test_call_is_exact_and_only_confirmed_in_its_own_session(self):
        self.text = "KARICIM'ı ara."
        r = self.app.turn(self.id,b64(voice()))
        self.assertIsNone(r["action"])
        self.assertIn("Karıcım’ı arayayım mı?", r["text"])
        self.text = "Evet, ara."
        self.assertIsNone(self.app.turn("b"*24,b64(voice()))["action"])
        r = self.app.turn(self.id,b64(voice()))
        self.assertEqual(r["action"], {"type":"dial_contact","alias":"karıcım"})
        self.assertIsNone(self.app.turn(self.id,b64(voice()))["action"])
        self.assertEqual(self.calls, [])

    def test_repeated_alias_and_cancel_do_not_open_dialer(self):
        self.text = "Karıcım, karıcım ara."
        self.assertIn("arayayım mı", self.app.turn(self.id,b64(voice()))["text"])
        self.text = "Hayır."
        self.assertIn("iptal", self.app.turn(self.id,b64(voice()))["text"])
        self.text = "Evet ara."
        self.assertIsNone(self.app.turn(self.id,b64(voice()))["action"])
        self.assertEqual(self.calls, [])
        for phrase in ("Karıcım’ı ara dedim mi?", "Sarıcım ara", "Karıcım hara", "Karıcım ara değil"):
            self.text = phrase
            self.assertIsNone(self.app.turn(self.id,b64(voice()))["action"])
        self.app.pending_calls[self.id] = 0
        self.text = "Evet ara"
        self.assertIsNone(self.app.turn(self.id,b64(voice()))["action"])

    def test_near_matches_never_prompt_or_confirm_a_call(self):
        for phrase in ("Sarıcım ara", "Sarıcığım ara", "Karıcım hara", "Aracım para",
                       "Evet  ara.", "Evet\tara.", "Evet,ara."):
            with self.subTest(phrase=phrase):
                self.text = "Karıcım ara"
                self.assertIn("arayayım mı", self.app.turn(self.id, b64(voice()))["text"])
                self.text = phrase
                reply = self.app.turn(self.id, b64(voice()))
                self.assertIsNone(reply["action"])
                self.assertNotIn("arayayım mı", reply["text"])
                self.assertNotIn(self.id, self.app.pending_calls)

    def test_clock_uses_device_time_and_never_calls_ai(self):
        self.app.now = lambda: datetime(2026, 12, 8, 22, 5, tzinfo=timezone.utc)
        for phrase in ("Saat kaç?", "Saati göster.", "saati soyle", "SAAT KAÇ?"):
            self.text = phrase
            r = self.app.turn(self.id, b64(voice()), utc_offset_minutes=180)
            self.assertEqual(r["text"], "Saat 1, 5.")
            self.assertIsNone(r["action"])
            self.assertEqual(base64.b64decode(r["audio_wav"]), voice())
        self.assertEqual(self.app.sessions, {})
        self.assertEqual(self.calls, [])

    def test_calendar_request_is_local_action_only_and_never_calls_ai(self):
        cases = json.loads((Path(__file__).resolve().parents[2] / "Tools/Tests/calendar_cases.json")
                           .read_text(encoding="utf-8"))
        for phrase in cases["requests"]:
            self.text = phrase
            r = self.app.turn(self.id, b64(voice()))
            self.assertEqual(r["action"], {"type": "local_calendar_today"}, phrase)
            self.assertEqual(r["text"], "Takvimine bakıyorum.")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.app.sessions, {})
        for phrase in cases["not_requests"]:
            self.text = phrase
            self.assertNotEqual(self.app.turn(self.id, b64(voice()))["action"],
                                {"type": "local_calendar_today"}, phrase)

    def test_glucose_request_is_local_action_only_and_never_calls_ai(self):
        cases = json.loads((Path(__file__).resolve().parents[2] / "Tools/Tests/glucose_cases.json")
                           .read_text(encoding="utf-8"))
        for phrase in cases["requests"]:
            self.text = phrase
            r = self.app.turn(self.id, b64(voice()))
            self.assertEqual(r["action"], {"type": "local_glucose_latest"}, phrase)
            self.assertEqual(r["text"], "Loop değerine bakıyorum.")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.app.sessions, {})
        for phrase in cases["not_requests"]:
            self.text = phrase
            self.assertNotEqual(self.app.turn(self.id, b64(voice()))["action"],
                                {"type": "local_glucose_latest"}, phrase)

    def test_clock_fallback_uses_host_time_and_does_not_match_negation(self):
        self.app.now = lambda: datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc)
        self.text = "Saat kaç?"
        self.assertEqual(self.app.turn(self.id, b64(voice()))["text"], "Saat 0.")
        self.text = "Saati gösterme."
        self.app.turn(self.id, b64(voice()))
        self.assertEqual(len(self.calls), 1)
        for bad in (True, 841, -721, "180", 180.0):
            with self.assertRaises(InputError):
                self.app.turn(self.id, b64(voice()), utc_offset_minutes=bad)

    def test_unintelligible_and_malformed(self):
        self.text=''
        self.assertIsNone(self.app.turn(self.id,b64(voice()))['audio_wav'])
        for data in ('%%',b64(b'not wav'),b64(voice(rate=44100))):
            with self.assertRaises(InputError):
                self.app.turn(self.id,data)

    def test_repeated_generation_is_ignored(self):
        self.app.turn(self.id,b64(voice()),8)
        duplicate = self.app.turn(self.id,b64(voice()),8)
        older = self.app.turn(self.id,b64(voice()),7)
        self.assertIsNone(duplicate['audio_wav'])
        self.assertIsNone(older['audio_wav'])
        self.assertEqual(len(self.calls),1)

    def test_stale_response_does_not_pollute_history(self):
        entered=threading.Event()
        resume=threading.Event()
        def answer(text,history):
            if not entered.is_set():
                entered.set()
                self.assertTrue(resume.wait(2))
            self.calls.append((text,history))
            return {'text':'Yanıt', 'expression':'neutral'}
        self.app.answer=answer
        old=[]
        worker=threading.Thread(target=lambda:old.append(self.app.turn(self.id,b64(voice()),1)))
        worker.start()
        self.assertTrue(entered.wait(2))
        self.app.turn(self.id,b64(voice()),2)
        resume.set()
        worker.join(2)
        self.assertIsNone(old[0]['audio_wav'])
        self.app.turn(self.id,b64(voice()),3)
        self.assertEqual(len(self.calls[-1][1]),2)

    def test_claude_choice_is_local_not_a_second_provider(self):
        with tempfile.TemporaryDirectory() as d:
            self.app.handoffs=LocalProjectHandoffs(Path(d))
            self.assertEqual(self.app.opening()['text'],OPENING+MODE_QUESTION)
            self.text="Claude'u seç"
            self.assertIsNone(self.app.turn(self.id,b64(voice()))['action'])
            self.text="PackLab: halka eşleşmesini test et."
            action=self.app.turn(self.id,b64(voice()))['action']
            self.assertEqual(action['type'],'local_project_draft')
            self.assertIn(self.text,(Path(d)/action['filename']).read_text(encoding="utf-8"))
            self.assertEqual(self.calls,[])

    def test_github_issue_previews_before_write_and_channel_retries_without_duplicates(self):
        seen=[]
        class Channel:
            def project(self,t): return "PackLab" if "PackLab" in t else None
            def public(self,p): return True
            def create(self,p,request,job):
                seen.append(("issue",p,request,job))
                return Issue(17,"https://github.com/owner/PackLab/issues/17","a"*64)
            def send(self,p,issue,job):
                self.jobs=job
                seen.append(("channel",p,issue.url,job))
                if len(seen)==2: raise ProviderError("channel unavailable")
            def status(self,p,job): return "Claude görev üzerinde çalışıyor."
        self.app.channels=Channel()
        self.text="Claude için PackLab eşleşme testini düzelt."
        r=self.app.turn(self.id,b64(voice()),1)
        self.assertIn("herkese açık",r["text"])
        self.assertEqual(seen,[])
        self.text="Başlat"
        r=self.app.turn(self.id,b64(voice()),2)
        self.assertIn("17 açıldı",r["text"])
        r=self.app.turn(self.id,b64(voice()),3)
        self.assertIn("ilettim",r["text"])
        self.assertEqual([x[0] for x in seen],["issue","channel","channel"])
        self.assertEqual(seen[1][3],seen[2][3])
        self.assertEqual(seen[1][2],"https://github.com/owner/PackLab/issues/17")
        self.assertEqual(self.calls,[])

    def test_cancel_never_opens_github_issue(self):
        class Channel:
            def project(self,t):return "PackLab"
            def public(self,p):return False
            def create(self,*x):raise AssertionError("Canceled request must not be published")
        self.app.channels=Channel()
        self.text="Claude için PackLab'i incele."
        self.app.turn(self.id,b64(voice()),1)
        self.text="Vazgeç"
        self.assertIn("göndermedim",self.app.turn(self.id,b64(voice()),2)['text'])

    def test_opening_contract(self):
        self.assertEqual(self.app.opening()['text'],OPENING)
        self.assertIsNone(self.app.opening()['action'])

    def test_private_lan_requires_tls(self):
        with self.assertRaisesRegex(ValueError,'certificate'):
            server('0.0.0.0',0,'t'*35,self.app)

    def test_http_provider_failure_does_not_block_next_local_turn(self):
        def offline(*_):
            raise ProviderError("private detail")
        self.app.answer = offline
        with server("127.0.0.1", 0, "t"*35, self.app) as h:
            thread = threading.Thread(target=h.serve_forever, daemon=True)
            thread.start()
            def post(generation):
                body = {"session": self.id, "audio_wav": b64(voice()), "generation": generation}
                req = urllib.request.Request(f"http://127.0.0.1:{h.server_port}/v1/turn",
                                             data=json.dumps(body).encode(),
                                             headers={"Authorization": "Bearer " + "t"*35})
                with urllib.request.urlopen(req, timeout=2) as result:
                    return json.load(result)
            try:
                with self.assertRaises(urllib.error.HTTPError) as err:
                    post(1)
                self.assertEqual(err.exception.code, 503)
                with err.exception as failed:
                    self.assertEqual(json.load(failed), {"error": "provider unavailable"})
                self.text = "Saat kaç?"
                r = post(2)
                self.assertTrue(r["text"].startswith("Saat "))
                self.assertIsNone(r["action"])
                self.assertIsNone(post(1)["audio_wav"])
                self.assertEqual(self.app.sessions, {})
            finally:
                h.shutdown()
                thread.join(2)

    def test_http_turn(self):
        with server('127.0.0.1',0,'t'*35,self.app) as h:
            thread=threading.Thread(target=h.serve_forever,daemon=True)
            thread.start()
            url=f'http://127.0.0.1:{h.server_port}/v1/turn'
            try:
                data=json.dumps({'session':self.id,'audio_wav':b64(voice())}).encode()
                req=urllib.request.Request(url,data=data)
                with self.assertRaises(urllib.error.HTTPError) as err:
                    urllib.request.urlopen(req,timeout=2)
                self.assertEqual(err.exception.code,401)
                req.add_header('Authorization','Bearer '+'t'*35)
                with urllib.request.urlopen(req,timeout=2) as r:
                    self.assertEqual(json.load(r)['expression'],'smile')
                self.app.now = lambda: datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
                self.text = "Saat kaç?"
                body = {"session":self.id, "audio_wav":b64(voice()), "utc_offset_minutes":180}
                req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                             headers={"Authorization":"Bearer "+"t"*35})
                with urllib.request.urlopen(req,timeout=2) as r:
                    self.assertEqual(json.load(r)["text"], "Saat 15.")
            finally:
                h.shutdown()
                thread.join(2)

if __name__ == '__main__':
    unittest.main()

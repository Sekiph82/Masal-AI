import json
import threading
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from masal_server import Avatar, server
from test_server import b64, voice


class Reconnect(unittest.TestCase):
    def test_timed_out_old_response_is_discarded_after_new_turn(self):
        blocked, release, done = threading.Event(), threading.Event(), threading.Event()
        attempts = []
        def respond(text, history):
            attempts.append((text, [x["text"] for x in history]))
            if len(attempts) == 1:
                blocked.set()
                try:
                    if not release.wait(4):
                        raise AssertionError("test release missing")
                finally:
                    done.set()
            return {"text": "Eski" if len(attempts) == 1 else "Yeni", "expression": "neutral"}
        app = Avatar(lambda _: "Bir yanıt ver", respond, lambda _: (voice(), []))
        with server("127.0.0.1",0,"t"*35,app) as h, ThreadPoolExecutor(max_workers=1) as ex:
            worker = threading.Thread(target=h.serve_forever, daemon=True)
            worker.start()
            def post(gen, token="t"*35, timeout=2):
                data = json.dumps({"session":"a"*24, "audio_wav":b64(voice()), "generation":gen}).encode()
                req=urllib.request.Request(f"http://127.0.0.1:{h.server_port}/v1/turn", data=data,
                                           headers={"Authorization":"Bearer "+token})
                with urllib.request.urlopen(req,timeout=timeout) as reply:
                    return json.load(reply)
            try:
                rejected=ex.submit(post, 1, "t"*35, .20)
                self.assertTrue(blocked.wait(2))
                with self.assertRaises(TimeoutError):
                    rejected.result(timeout=2)
                with self.assertRaises(urllib.error.HTTPError) as unauthorized:
                    post(2, "wrong-token")
                self.assertEqual(unauthorized.exception.code,401)
                reply=post(2)
                self.assertEqual(reply["text"],"Yeni")
                self.assertIsNone(reply["action"])
                release.set()
                self.assertTrue(done.wait(2))
                self.assertIsNone(post(1)["audio_wav"])
                self.assertIsNone(post(2)["audio_wav"])
                self.assertEqual(len(attempts),2)
                self.assertEqual(attempts[1][1],[])
            finally:
                release.set()
                h.shutdown()
                worker.join(2)

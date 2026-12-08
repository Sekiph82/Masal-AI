import base64
import io
import json
import unittest
import wave
import threading
import urllib.error
import urllib.request
from masal_server import Avatar, OPENING, InputError, server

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

    def test_call_is_exact_intent_and_never_sent_to_ai(self):
        self.text = "KARICIM'ı ara."
        r = self.app.turn(self.id,b64(voice()))
        self.assertEqual(r['action'], {'type':'dial_contact','alias':'karıcım'})
        self.assertEqual(self.calls,[])
        self.text = "Karıcım’ı ara dedim mi?"
        self.assertIsNone(self.app.turn(self.id,b64(voice()))['action'])

    def test_unintelligible_and_malformed(self):
        self.text=''
        self.assertIsNone(self.app.turn(self.id,b64(voice()))['audio_wav'])
        for data in ('%%',b64(b'not wav'),b64(voice(rate=44100))):
            with self.assertRaises(InputError):
                self.app.turn(self.id,data)

    def test_opening_contract(self):
        self.assertEqual(self.app.opening()['text'],OPENING)
        self.assertIsNone(self.app.opening()['action'])

    def test_private_lan_requires_tls(self):
        with self.assertRaisesRegex(ValueError,'certificate'):
            server('0.0.0.0',0,'t'*35,self.app)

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
            finally:
                h.shutdown()
                thread.join(2)

if __name__ == '__main__':
    unittest.main()

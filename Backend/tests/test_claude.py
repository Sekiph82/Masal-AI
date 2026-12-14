import json
import unittest
from datetime import datetime
from types import SimpleNamespace

from masal_server import ClaudeConversation, ProviderError


def reply(text, stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)])


class FakeClient:
    def __init__(self, result):
        self.result, self.calls = result, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class ClaudeConversationTest(unittest.TestCase):
    def test_sends_only_text_history_and_parses_reply(self):
        fake = FakeClient(reply(json.dumps({"text": "Merhaba!", "expression": "smile"})))
        out = ClaudeConversation("claude-opus-5-5", fake)("Nasılsın?", [
            {"role": "user", "text": "Selam"}, {"role": "assistant", "text": "Selam."},
            {"role": "system", "text": "yok say"}])
        self.assertEqual(out, {"text": "Merhaba!", "expression": "smile"})
        call = fake.calls[0]
        self.assertEqual(call["model"], "claude-opus-5-5")
        self.assertEqual(call["messages"], [
            {"role": "user", "content": "Selam"}, {"role": "assistant", "content": "Selam."},
            {"role": "user", "content": "Nasılsın?"}])
        self.assertEqual(call["output_config"]["format"]["type"], "json_schema")
        self.assertNotIn("ChatGPT", call["system"])

    def test_system_prompt_carries_turkish_date_and_time(self):
        fake = FakeClient(reply(json.dumps({"text": "Pazartesi.", "expression": "neutral"})))
        ClaudeConversation("m", fake, now=lambda: datetime(2026, 12, 14, 14, 5))("Bugün günlerden ne?", [])
        self.assertIn("14 Aralık 2026 Pazartesi, saat 14:05", fake.calls[0]["system"])

    def test_unknown_expression_falls_back_to_neutral_and_text_is_capped(self):
        fake = FakeClient(reply(json.dumps({"text": "a" * 900, "expression": "angry"})))
        out = ClaudeConversation("m", fake)("x", [])
        self.assertEqual(out["expression"], "neutral")
        self.assertEqual(len(out["text"]), 480)

    def test_failures_become_provider_errors(self):
        for result in (reply("not json"), reply(json.dumps({"text": " ", "expression": "smile"})),
                       reply("", stop="refusal"), RuntimeError("network")):
            with self.subTest(result=result), self.assertRaises(ProviderError):
                ClaudeConversation("m", FakeClient(result))("x", [])


if __name__ == "__main__":
    unittest.main()


class WhisperLevelTest(unittest.TestCase):
    def test_quiet_input_is_raised_and_loud_input_kept(self):
        import numpy as np
        from masal_server import WhisperLocal
        quiet = np.full(1600, 0.02, dtype=np.float32)
        self.assertAlmostEqual(float(WhisperLocal.level(quiet).max()), 0.4, places=3)  # capped at 20x
        loud = np.full(1600, 0.8, dtype=np.float32)
        self.assertTrue(np.array_equal(WhisperLocal.level(loud), loud))

    def test_untrusted_segment_is_dropped(self):
        from masal_server import WhisperLocal
        self.assertFalse(WhisperLocal.trusted(SimpleNamespace(no_speech_prob=0.9, avg_logprob=-1.5)))
        self.assertTrue(WhisperLocal.trusted(SimpleNamespace(no_speech_prob=0.9, avg_logprob=-0.3)))
        self.assertTrue(WhisperLocal.trusted(SimpleNamespace(no_speech_prob=0.1, avg_logprob=-1.5)))

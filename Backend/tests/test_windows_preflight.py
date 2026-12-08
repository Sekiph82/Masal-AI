import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from windows_preflight import inspect


class Preflight(unittest.TestCase):
    def test_missing_and_partial_tls_are_separate(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            data = inspect(p, p / "voice.exe", p / "cert.pem", None)
            self.assertEqual(data["tls"], "incomplete")
            self.assertFalse(data["local_voice_prerequisites_ready"])
            self.assertEqual(data["external_reachability"], "not_tested")

    def test_does_not_expose_token_root_or_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            token = "a-private-integration-fixture-token!"
            with patch.dict(os.environ, {"MASAL_DEVICE_TOKEN": token}):
                data = inspect(p, p / "voice.exe", p / "cert.pem", p / "secret.key")
            self.assertTrue(data["device_token_present"])
            self.assertEqual(data["tls"], "unavailable_or_invalid")
            self.assertNotIn(token, str(data))
            self.assertNotIn("secret.key", str(data))

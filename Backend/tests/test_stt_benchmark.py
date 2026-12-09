import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from benchmark_turkish_stt import NICKNAME_PROMPT, Sample, edits, measure, read_commands, read_fleurs, route, words


class BenchmarkInput(unittest.TestCase):
    def test_routes_match_live_command_grammar(self):
        self.assertEqual(route("SAAT KAÇ?"), "clock")
        self.assertEqual(route("Karıcım, karıcım ara"), "call")
        self.assertEqual(route("Evet, ara."), "confirm")
        self.assertEqual(route("Saat   kaç?"), "clock")
        for rejected in ("Sarıcım ara", "Karıcım hara", "Karıcım ara değil", "Hayır, arama",
                         "Evet  ara.", "Evet\tara.", "Evet,ara.", "Evet ara demedim."):
            self.assertEqual(route(rejected), "none")

    @patch("benchmark_turkish_stt.transcribe")
    def test_intent_matrix_separates_call_and_confirmation_errors(self, transcribe):
        samples = [
            Sample("1", b"", "Saat kaç?", "clock"),
            Sample("2", b"", "Karıcım ara", "call"),
            Sample("3", b"", "Evet ara", "confirm"),
            Sample("4", b"", "Bir para", "none"),
        ]
        model = object()
        transcribe.side_effect = [("Saat kaç?", 1), ("Sarıcım ara", 1),
                                  ("Evet  ara", 1), ("Karıcım ara", 1)]
        baseline = measure(model, samples, True)
        self.assertEqual(baseline["intent_matrix"]["call"]["none"], 1)
        self.assertEqual(baseline["intent_matrix"]["confirm"]["none"], 1)
        self.assertEqual(baseline["false_call_candidates"], 1)
        self.assertEqual(baseline["false_confirmation_candidates"], 0)
        self.assertEqual(baseline["matching_intents"], 1)
        self.assertTrue(all(c.args[3] is None for c in transcribe.call_args_list))

        transcribe.reset_mock()
        transcribe.side_effect = [("Saat kaç?", 1), ("Karıcım ara", 1),
                                  ("Evet ara", 1), ("Evet ara", 1)]
        prompted = measure(model, samples, True, NICKNAME_PROMPT)
        self.assertEqual(prompted["false_call_candidates"], 0)
        self.assertEqual(prompted["false_confirmation_candidates"], 1)
        self.assertEqual(prompted["intent_matrix"]["none"]["confirm"], 1)
        self.assertEqual(prompted["matching_intents"], 3)
        self.assertEqual([c.args for c in transcribe.call_args_list],
                         [(model, sample, True, NICKNAME_PROMPT) for sample in samples])

    def test_turkish_case_and_edits(self):
        self.assertEqual(words("KARICIM, İYİ MİSİN?"), ["karıcım", "iyi", "misin"])
        self.assertEqual(edits(["karıcım", "ara"], ["sarıcım", "ara"]), 1)

    def test_tar_reads_only_requested_sample_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            tsv = root / "test.tsv"
            tsv.write_text("1\ta.wav\tDenemek için bir cümle.\tdenemek için bir cümle\n", encoding="utf-8")
            archive = root / "audio.tar.gz"
            audio = bytes(range(128))
            with tarfile.open(archive, "w:gz") as f:
                info = tarfile.TarInfo("test/a.wav")
                info.size = len(audio)
                f.addfile(info, io.BytesIO(audio))
            row = read_fleurs(tsv, archive, 1)[0]
            self.assertEqual(row.audio, audio)
            self.assertEqual(row.intent, "none")

    def test_commands_require_correct_label_and_real_authorized_audio(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "commands.jsonl"
            row = dict(file="x.wav", text="Saat kaç?", intent="clock", kind="synthetic", source="source", license="license")
            path.write_text(json.dumps(row), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_commands(path)
            row["kind"] = "human"
            row["intent"] = "confirm"
            path.write_text(json.dumps(row), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_commands(path)

if __name__ == "__main__":
    unittest.main()

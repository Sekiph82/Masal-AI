import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from benchmark_turkish_stt import edits, read_commands, read_fleurs, route, words


class BenchmarkInput(unittest.TestCase):
    def test_routes_match_live_command_grammar(self):
        self.assertEqual(route("SAAT KAÇ?"), "clock")
        self.assertEqual(route("Karıcım, karıcım ara"), "call")
        self.assertEqual(route("Evet, ara."), "confirm")
        for rejected in ("Sarıcım ara", "Karıcım hara", "Karıcım ara değil", "Hayır, arama"):
            self.assertEqual(route(rejected), "none")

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

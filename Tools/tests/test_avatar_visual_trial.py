from pathlib import Path
import json
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from Tools import avatar_visual_trial as trial


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools required")
class AvatarVisualTrial(unittest.TestCase):
    def test_adapter_connects_models_and_preserves_audio(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "source portrait.png"
            src.write_bytes(b"fixture: no real portrait")
            driver, voice, output = root / "driving.mp4", root / "voice.wav", root / "candidate.mp4"
            call = trial.child
            call(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:r=30:d=1",
                  "-f", "lavfi", "-i", "sine=frequency=880:duration=1", "-shortest", driver])
            call(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", voice])
            args = SimpleNamespace(
                portrait=src, driving=driver, voice=voice, output=output,
                live_repo=root, muse_repo=root, live_python="live-fixture",
                muse_python="muse-fixture", scratch=root,
            )
            invocations = []
            def stage(argv, cwd=None, timeout=900):
                if argv[0] == "live-fixture":
                    self.assertEqual(argv[1], "inference.py")
                    self.assertEqual(argv[3].name, "portrait.png")
                    motion_dir = argv[7]
                    motion_dir.mkdir()
                    shutil.copyfile(argv[5], motion_dir / "portrait--driver.mp4")
                    invocations.append("motion")
                elif argv[0] == "muse-fixture":
                    cfg = json.loads(argv[4].read_text())["trial"]
                    self.assertEqual(Path(cfg["video_path"]).name, "portrait--driver.mp4")
                    self.assertEqual(Path(cfg["audio_path"]).name, "voice.wav")
                    target = Path(argv[6]) / "v15" / cfg["result_name"]
                    target.parent.mkdir(parents=True)
                    # Deliberately substitute silence to test the final original-audio remux.
                    call(["ffmpeg", "-v", "error", "-i", cfg["video_path"], "-f", "lavfi",
                          "-i", "anullsrc=r=16000:cl=mono", "-c:v", "copy", "-shortest", target])
                    invocations.append("lips")
                else:
                    call(argv, cwd=cwd, timeout=timeout)
            with patch.object(trial, "require_checkout"), patch.object(trial, "child", side_effect=stage):
                trial.run(args)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    trial.run(args)
            self.assertEqual(invocations, ["motion", "lips"])
            trial.check_clip(output, 1.0, audio=True)
            pcm = trial.subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output),
                                                "-vn", "-ar", "8000", "-f", "s16le", "-"])
            self.assertGreater(len(set(pcm)), 50)

    def test_rejects_checkout_revision_mismatch(self):
        with patch.object(trial.subprocess, "check_output", side_effect=["wrong\n", ""]):
            with self.assertRaisesRegex(ValueError, "Expected clean"):
                trial.require_checkout(Path("."), trial.LIVE_REV, "inference.py")

"""Exercise the offline FFmpeg delay on synthetic frames, no avatar or weights."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from render_dh_preview import preview_video_filter


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class PreviewTiming(unittest.TestCase):
    def test_offline_delay_changes_video_indices_not_duration(self):
        # One byte marker repeated in each raw 2×2 gray frame.
        pixels = bytes(mark for mark in (16, 32, 48, 64, 80, 96) for _ in range(4))
        for delay, expected in ((0, [16, 32, 48, 64, 80, 96, 96, 96]),
                                (3, [16, 16, 16, 16, 32, 48, 64, 80])):
            with self.subTest(delay=delay):
                frames = subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "rawvideo", "-pixel_format", "gray",
                    "-video_size", "2x2", "-framerate", "25", "-i", "pipe:0",
                    "-vf", preview_video_filter(2, 8, delay),
                    "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
                ], input=pixels, capture_output=True, check=True, timeout=10).stdout
                self.assertEqual(len(frames), 32)
                self.assertEqual(list(frames[::4]), expected)

    def test_rejects_unbounded_delay(self):
        for delay in (-1, 6):
            with self.subTest(delay=delay), self.assertRaises(ValueError):
                preview_video_filter(2, 8, delay)


if __name__ == "__main__":
    unittest.main()

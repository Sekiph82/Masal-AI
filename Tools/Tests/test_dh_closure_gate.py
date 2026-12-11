"""Timing tests for offline coefficient gating; no avatar or model download."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dh_closure_gate import apply_closures, parse_closures


class ClosureGateTests(unittest.TestCase):
    def test_phoneme_trace(self):
        self.assertEqual(parse_closures("0 _\n240 b\n280 a\n400 M\n440 u\n", 600),
                         ((240, 280), (400, 440)))
        for trace in ("400 a\n300 m", "0 b\n701 a", "0 a\n200 _", "none b\n220 a"):
            with self.subTest(trace=trace), self.assertRaises(ValueError):
                parse_closures(trace, 600)

    def test_close_only_the_cue_and_leave_the_input_unchanged(self):
        original = np.arange(48, dtype=np.float32).reshape((24, 2))
        snapshot = original.copy()
        out = apply_closures(original, ((240, 280),))
        np.testing.assert_array_equal(original, snapshot)
        np.testing.assert_array_equal(out[:5], original[:5])
        np.testing.assert_array_equal(out[5 + 6], [0, 0])
        np.testing.assert_array_equal(out[5 + 8], original[5 + 8 - 3])
        self.assertEqual(out.shape, original.shape)


if __name__ == "__main__":
    unittest.main()

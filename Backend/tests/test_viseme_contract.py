import math
import unittest

from masal_server import normalize_visemes


class Timeline(unittest.TestCase):
    def cue(self, start, end, shape, strength=1):
        return {"start": start, "end": end, "viseme": shape, "alpha": strength}

    def test_lip_seal_wins_on_both_sides_of_open_shape(self):
        result = normalize_visemes([self.cue(.33, .45, "E", .7),
                                    self.cue(.15, .28, "MBP"), self.cue(0, .35, "AA", .8)], .43)
        self.assertEqual([(r["start"], r["end"], r["shape"], r["amount"]) for r in result], [
            (0, .15, "AA", .8), (.15, .28, "MBP", 0), (.28, .33, "AA", .8), (.33, .43, "E", .7)])

    def test_unknowns_and_rest_are_closed_and_bad_cues_ignored(self):
        result = normalize_visemes([self.cue(-.1, .1, "unknown"), self.cue(.25, 3, "rest"),
                                    self.cue(math.nan, 5, "E"), self.cue(.1, math.inf, "AA"),
                                    self.cue(.2, .25, "AA", math.inf), {"bad": 4}], 1)
        self.assertEqual(result, [{"start": 0, "end": .1, "shape": "REST", "amount": 0},
                                  {"start": .25, "end": 1, "shape": "REST", "amount": 0}])

    def test_same_shape_merges_but_silence_gap_remains(self):
        result = normalize_visemes([self.cue(0, .1, "aa", 2), self.cue(.1, .2, "AA"),
                                    self.cue(.3, .5, "AA")], 1)
        self.assertEqual(result, [{"start": 0, "end": .2, "shape": "AA", "amount": 1},
                                  {"start": .3, "end": .5, "shape": "AA", "amount": 1}])

if __name__ == "__main__":
    unittest.main()

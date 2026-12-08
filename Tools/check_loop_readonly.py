"""Synthetic display contract only. No real records, dosing, or network access."""
from datetime import datetime, timedelta, timezone
import math
import unittest


def display(reading, *, now, latest_age, connected):
    if not connected:
        return {"status": "connection_unavailable"}
    if reading is None:
        return {"status": "no_data"}
    value, unit, measured = reading["value"], reading["unit"], reading["measured"]
    if unit not in ("mg/dL", "mmol/L") or type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        return {"status": "invalid_data"}
    if measured.tzinfo is None or measured > now:
        return {"status": "invalid_timestamp"}
    if now - measured > latest_age:
        return {"status": "stale_data"}
    return {"status": "ok", "value": value, "unit": unit, "measured": measured.isoformat()}


class DisplayTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,8,tzinfo=timezone.utc)
        self.row = {"value":111, "unit":"mg/dL","measured":self.now,"secret":"discard"}

    def perform(self, row, connected=True):
        return display(row, now=self.now, latest_age=timedelta(minutes=10), connected=connected)

    def test_valid_projects_only_display_fields(self):
        self.assertEqual(self.perform(self.row),
                         {"status":"ok","value":111,"unit":"mg/dL","measured":self.now.isoformat()})

    def test_disconnected_empty_invalid_and_stale_are_not_values(self):
        self.assertEqual(self.perform(self.row, connected=False), {"status":"connection_unavailable"})
        self.assertEqual(self.perform(None), {"status":"no_data"})
        self.assertEqual(self.perform(dict(self.row, unit="?")), {"status":"invalid_data"})
        self.assertEqual(self.perform(dict(self.row, value=float("nan"))), {"status":"invalid_data"})
        self.assertEqual(self.perform(dict(self.row, measured=self.now+timedelta(minutes=1))), {"status":"invalid_timestamp"})
        self.assertEqual(self.perform(dict(self.row, measured=self.now-timedelta(minutes=11))), {"status":"stale_data"})


if __name__ == "__main__":
    unittest.main()

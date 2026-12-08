"""Test the proposed device-local calendar date contract using fabricated data only."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import unittest


def summarize(day, tz, permission, records):
    if not permission:
        return {"status": "permission_required", "events": []}
    left = datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc)
    right = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
    chosen = []
    for row in records:
        if row["end"].astimezone(timezone.utc) > left and row["start"].astimezone(timezone.utc) < right:
            chosen.append(row)
    chosen.sort(key=lambda row: (not row["all_day"], row["start"].astimezone(timezone.utc)))
    result = [{"title": row["title"], "time": None if row["all_day"] else row["start"].astimezone(tz).strftime("%H:%M")}
              for row in chosen[:5]]
    return {"status": "ok" if result else "empty", "events": result}


class CalendarDay(unittest.TestCase):
    def test_permissions_dont_read_rows(self):
        class NoRead:
            def __iter__(self):
                raise AssertionError("Read before consent")
        self.assertEqual(summarize(date(2026,12,8), ZoneInfo("Europe/Istanbul"), False, NoRead())["status"],
                         "permission_required")

    def test_istanbul_day_excludes_utc_yesterday_and_next_midnight(self):
        t = ZoneInfo("Europe/Istanbul")
        day = date(2026,12,8)
        def row(start, end, title):
            return dict(start=start,end=end,title=title,all_day=False,notes="private")
        vals = [row(datetime(2026,12,7,20,30,tzinfo=timezone.utc), datetime(2026,12,7,21,30,tzinfo=timezone.utc),"geçiş"),
                row(datetime(2026,12,8,21,0,tzinfo=timezone.utc), datetime(2026,12,8,22,0,tzinfo=timezone.utc),"yarın")]
        self.assertEqual(summarize(day,t,True,vals)["events"],[{"title":"geçiş","time":"23:30"}])
        self.assertEqual(summarize(day,t,True,[])["status"],"empty")

    def test_dst_calendar_day_is_not_fixed_to_twenty_four_hours(self):
        t = ZoneInfo("America/New_York")
        start = datetime(2026,11,1,23,30,tzinfo=t)
        end = start + timedelta(minutes=15)
        self.assertEqual(summarize(date(2026,11,1),t,True,[dict(start=start,end=end,title="son",all_day=False)])["events"],
                         [{"title":"son","time":"23:30"}])


if __name__ == "__main__":
    unittest.main()

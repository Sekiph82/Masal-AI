"""MAS-019 source and contract checks for the phone-only calendar bridge (no build, no device).

Runs Android's pure CalendarDay.java on a JDK against Tools/Tests/calendar_cases.json, checks the
server/Java/Swift request lists are identical, and asserts the read-only wiring in app sources.
Swift runtime checks: Tools/check_calendar_bridge.sh on macOS.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / "Android/app/src/main/java/app/masal/android"
sys.path.insert(0, str(ROOT / "Backend"))
from masal_server import CALENDAR_REQUESTS, fold_command  # noqa: E402


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def java_command() -> str | None:
    home = os.environ.get("JAVA_HOME")
    if home:
        candidate = Path(home) / "bin" / ("java.exe" if os.name == "nt" else "java")
        if candidate.is_file():
            return str(candidate)
    return shutil.which("java")


def jstr(s: str) -> str:
    return json.dumps(s)  # JSON string escapes are valid Java for this text


def millis(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


def epoch_day(d: str) -> int:
    return date.fromisoformat(d).toordinal() - date(1970, 1, 1).toordinal()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cases = json.loads(read(ROOT / "Tools/Tests/calendar_cases.json"))
    day_java = read(ANDROID / "CalendarDay.java")
    swift = read(ROOT / "Shared/MasalLocalCalendar.swift")

    # One request list everywhere.
    java_list = set(re.findall(r'"([a-z ]+)"', day_java[day_java.index("REQUESTS"):day_java.index("private static final Locale")]))
    swift_list = set(re.findall(r'"([a-z ]+)"', swift[swift.index("static let requests"):swift.index("]", swift.index("static let requests"))]))
    assert java_list == set(CALENDAR_REQUESTS) == swift_list, (java_list ^ set(CALENDAR_REQUESTS), swift_list ^ set(CALENDAR_REQUESTS))
    assert all(fold_command(p) in CALENDAR_REQUESTS for p in cases["requests"])
    assert not any(fold_command(p) in CALENDAR_REQUESTS for p in cases["not_requests"])

    # Read-only, phone-only wiring.
    manifest = read(ROOT / "Android/app/src/main/AndroidManifest.xml")
    reader = read(ANDROID / "CalendarReader.java")
    activity = read(ANDROID / "MasalActivity.java")
    assert "android.permission.READ_CALENDAR" in manifest and "WRITE_CALENDAR" not in manifest
    assert "Instances.query" in reader and not re.search(r"\.(insert|update|delete)\(", reader)
    assert re.search(r"PROJECTION = \{[^}]*\}", reader) and not re.search(
        r"DESCRIPTION|EVENT_LOCATION|ORGANIZER|ATTENDEE|ACCOUNT_NAME", reader)
    assert "local_calendar_today" in activity
    assert "calendarEnabled" in activity and "READ_CALENDAR" in activity
    for src in (reader, day_java, swift):
        assert not re.search(r"URLSession|HttpsURLConnection|URL\(|Log\.|print\(", src), "calendar code must not log or send"
    assert "requestFullAccessToEvents" in swift and not re.search(r"\.save\(|\.remove\(|requestWriteOnly", swift)
    pbx = read(ROOT / "Masal.xcodeproj/project.pbxproj")
    assert "NSCalendarsFullAccessUsageDescription" in pbx and "MasalLocalCalendar.swift" in pbx
    convo = read(ROOT / "Shared/MasalConversation.swift")
    assert '"local_calendar_today"' in convo and "MasalLocalCalendar" in convo
    preview = read(ROOT / "Companion/LocalTurkishVoice.swift")
    head = preview[preview.index("func streamReply"):preview.index("var request = URLRequest")]
    assert "localReply" in head, "calendar intent must be answered before the cloud request"

    java = java_command()
    if not java:
        print("Contract lists and wiring checked; Java runtime unavailable")
        return 0
    lines = []
    for i, c in enumerate(cases["summaries"]):
        evs = []
        for e in c["events"]:
            if e.get("all_day"):
                evs.append(f'new CalendarDay.Event({jstr(e["title"])}, true, {epoch_day(e["start_date"])}L, {epoch_day(e["end_date"])}L)')
            else:
                evs.append(f'new CalendarDay.Event({jstr(e["title"])}, false, {millis(e["start"])}L, {millis(e["end"])}L)')
        lines.append(f'check({jstr(c["name"])}, CalendarDay.summary(java.util.Arrays.asList({", ".join(evs)}), '
                     f'java.time.LocalDate.parse({jstr(c["today"])}), java.time.ZoneId.of({jstr(c["zone"])})), {jstr(c["expect"])});')
    for p in cases["requests"]:
        lines.append(f'if (!CalendarDay.isRequest({jstr(p)})) throw new AssertionError("request " + {jstr(p)});')
    for p in cases["not_requests"]:
        lines.append(f'if (CalendarDay.isRequest({jstr(p)})) throw new AssertionError("not request " + {jstr(p)});')
    harness = ("package app.masal.android;\nfinal class CalendarHarness {\n"
               "  static void check(String n, String got, String want) {\n"
               "    if (!got.equals(want)) throw new AssertionError(n + \"\\n got: \" + got + \"\\nwant: \" + want);\n  }\n"
               "  public static void main(String[] a) {\n    " + "\n    ".join(lines) + "\n  }\n}\n")
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "app/masal/android"
        src.mkdir(parents=True)
        (src / "CalendarDay.java").write_text(day_java, encoding="utf-8")
        (src / "CalendarHarness.java").write_text(harness, encoding="utf-8")
        javac = str(Path(java).with_name("javac.exe" if os.name == "nt" else "javac"))
        subprocess.run([javac, "-encoding", "UTF-8", "-d", d, str(src / "CalendarDay.java"), str(src / "CalendarHarness.java")], check=True)
        subprocess.run([java, "-Dfile.encoding=UTF-8", "-cp", d, "app.masal.android.CalendarHarness"], check=True)
    print(f"Android calendar contract: {len(cases['summaries'])} summaries, "
          f"{len(cases['requests'])}+{len(cases['not_requests'])} intents; lists identical; read-only wiring checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

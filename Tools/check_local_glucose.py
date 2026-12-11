"""MAS-020 source and contract checks for the device-only Loop glucose readout (no build, no device, no real data).

A Python reference of the spoken summary is checked against Tools/Tests/glucose_cases.json, the server and
Swift request lists must be identical, and the HealthKit wiring must stay read-only and local.
Swift runtime checks: Tools/check_local_glucose.sh on macOS.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from masal_server import CALENDAR_REQUESTS, GLUCOSE_REQUESTS, fold_command  # noqa: E402


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def when(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def summary(sample, *, enabled, now, source, max_minutes):
    if not enabled:
        return "Loop okuma kapalı. MASAL ayarlarından açabilirsin."
    if sample is None or sample["source"] != source:
        return "Loop'tan glikoz kaydı bulunamadı. İzin kapalıysa Sağlık ayarlarından açabilirsin."
    value, measured = sample["mgdl"], when(sample["measured"])
    if not (isinstance(value, (int, float)) and math.isfinite(value) and 0 < value < 1000) or measured > now:
        return "Loop kaydı doğrulanamadı."
    age = (now - measured).total_seconds()
    if age > max_minutes * 60:
        return "Loop'tan güncel değer yok."
    minutes = int(age // 60)
    rounded = int(math.floor(value + 0.5))  # Swift .rounded(): half away from zero for positives
    return f"Loop'tan son değer {rounded} mg/dL, " + ("az önce." if minutes < 1 else f"{minutes} dakika önce.")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cases = json.loads(read("Tools/Tests/glucose_cases.json"))
    swift = read("Shared/MasalLocalGlucose.swift")

    for c in cases["summaries"]:
        got = summary(c["sample"], enabled=c["enabled"], now=when(c["now"]),
                      source=cases["source"], max_minutes=cases["max_age_minutes"])
        assert got == c["expect"], (c["name"], got)
        assert c["expect"] in swift or c["expect"].startswith("Loop'tan son değer"), c["name"]

    block = swift[swift.index("static let requests"):swift.index("]", swift.index("static let requests"))]
    assert set(re.findall(r'"([a-z ]+)"', block)) == set(GLUCOSE_REQUESTS)
    assert not GLUCOSE_REQUESTS & CALENDAR_REQUESTS
    assert all(fold_command(p) in GLUCOSE_REQUESTS for p in cases["requests"])
    assert not any(fold_command(p) in GLUCOSE_REQUESTS for p in cases["not_requests"])
    assert f'loopBundle = "{cases["source"]}"' in swift and "maxAge: TimeInterval = 15 * 60" in swift

    # Read-only HealthKit, glucose only; nothing written, sent or logged.
    assert "requestAuthorization(toShare: [], read: [type])" in swift
    assert not re.search(r"\.save\(|\.delete\(|HKCorrelation|insulin|carb|URLSession|print\(|os_log|Logger\(", swift, re.I)
    convo = read("Shared/MasalConversation.swift")
    assert '"local_glucose_latest"' in convo and "glucoseReader.latest()" in convo
    preview = read("Companion/LocalTurkishVoice.swift")
    head = preview[preview.index("func streamReply"):preview.index("var request = URLRequest")]
    assert "localReply" in head, "Loop intent must be answered before the cloud request"
    server = read("Backend/masal_server.py")
    assert '{"type": "local_glucose_latest"}' in server
    pbx = read("Masal.xcodeproj/project.pbxproj")
    assert pbx.count("NSHealthShareUsageDescription") == 2 and "NSHealthUpdateUsageDescription" not in pbx
    assert "MasalLocalGlucose.swift" in pbx and "MasalLocalSpeech.swift" in pbx
    assert pbx.count('"CODE_SIGN_ENTITLEMENTS" = "Masal/Masal.entitlements"') == 2
    assert pbx.count('"CODE_SIGN_ENTITLEMENTS" = "Masal/MasalWatch.entitlements"') == 2
    assert "NSHealthShareUsageDescription" in read("Masal/AppInfo.plist")
    for name in ("Masal/Masal.entitlements", "Masal/MasalWatch.entitlements"):
        assert "com.apple.developer.healthkit</key>" in read(name)
    face = read("Shared/MasalFace.swift")
    assert "@AppStorage(MasalLocalGlucose.enabledKey) private var loopEnabled = false" in face
    android = read("Android/app/src/main/AndroidManifest.xml")
    assert "health" not in android.lower(), "Android Loop/Health access is out of scope"

    print(f"Loop glucose contract: {len(cases['summaries'])} summaries, "
          f"{len(cases['requests'])}+{len(cases['not_requests'])} intents; lists identical; read-only HealthKit wiring checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

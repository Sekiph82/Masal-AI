"""Check a signed Masal Ad Hoc IPA on macOS (MAS-024). Prints counts and identifiers, never device UDIDs.

usage: python3 -I Tools/verify_masal_ipa.py artifacts/Masal.ipa TEAMID
"""
from __future__ import annotations

import hashlib
import plistlib
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

IOS_ID = "app.masal.ios.prototype"
WATCH_ID = "app.masal.ios.prototype.watchkitapp"


def run(*cmd: str) -> bytes:
    return subprocess.run(cmd, check=True, capture_output=True).stdout


def profile(app: Path) -> dict:
    return plistlib.loads(run("security", "cms", "-D", "-i", str(app / "embedded.mobileprovision")))


def entitlements(app: Path) -> dict:
    return plistlib.loads(run("codesign", "-d", "--entitlements", ":-", str(app)))


def check_app(app: Path, bundle: str, team: str) -> tuple[str, int, str]:
    info = plistlib.loads((app / "Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == bundle, info["CFBundleIdentifier"]
    run("codesign", "--verify", "--deep", "--strict", str(app))
    prof, ent = profile(app), entitlements(app)
    assert team in prof["TeamIdentifier"], "profile team"
    assert not prof.get("ProvisionsAllDevices"), "enterprise profile not expected"
    assert prof["Entitlements"].get("get-task-allow") is False, "not an Ad Hoc distribution profile"
    devices = len(prof.get("ProvisionedDevices", []))
    assert devices > 0, "no registered devices in profile"
    assert prof["ExpirationDate"].replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)
    assert ent.get("com.apple.developer.healthkit") is True, "HealthKit entitlement missing"
    assert ent.get("application-identifier", "").endswith("." + bundle)
    assert "NSHealthShareUsageDescription" in info and "NSHealthUpdateUsageDescription" not in info
    return info.get("CFBundleShortVersionString", "?") + " (" + str(info.get("CFBundleVersion", "?")) + ")", \
        devices, prof["ExpirationDate"].date().isoformat()


def count(root: Path, pattern: str) -> int:
    return sum(1 for _ in root.rglob(pattern))


def main() -> int:
    ipa, team = Path(sys.argv[1]), sys.argv[2]
    with tempfile.TemporaryDirectory() as d:
        with zipfile.ZipFile(ipa) as z:
            z.extractall(d)
        app = Path(d) / "Payload" / "Masal.app"
        watch = app / "Watch" / "MasalWatch.app"
        assert watch.is_dir(), "embedded Watch app missing"
        version, devices, expires = check_app(app, IOS_ID, team)
        wversion, wdevices, _ = check_app(watch, WATCH_ID, team)
        assert "NSCalendarsFullAccessUsageDescription" in plistlib.loads((app / "Info.plist").read_bytes())
        for target in (app, watch):
            assert (target / "Media/Expressions/manifest.json").is_file()
            # V6: 8 clips x 192 frames plus neutral.jpg, and one sound per clip.
            assert count(target / "Media/Expressions", "*.jpg") == 1537
            assert count(target / "Media/Expressions", "*.wav") == 8
            assert count(target / "Media/SpeechAtlas", "*.png") == 24
        assert count(watch / "Media/Reply", "*.jpg") == 90 and (watch / "Media/reply.wav").is_file()
    digest = hashlib.sha256(ipa.read_bytes()).hexdigest()
    print(f"iPhone {IOS_ID} {version}; Watch {WATCH_ID} {wversion}")
    print(f"Ad Hoc profiles: {devices} iPhone-profile devices, {wdevices} Watch-profile devices; expires {expires}")
    print("Signature, HealthKit read entitlement, calendar/health usage text and media counts: OK")
    print(f"SHA-256 {digest}  {ipa.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

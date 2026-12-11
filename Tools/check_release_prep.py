"""Read-only source preflight. Does not start Xcode, Gradle, CI, or signing."""
import json
from pathlib import Path
import plistlib
import re
import shutil
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
apple = ROOT / "Masal.xcodeproj"
pbx = (apple / "project.pbxproj").read_text(encoding="utf-8")
ids = set(re.findall(r'"PRODUCT_BUNDLE_IDENTIFIER"\s*=\s*"([^"]+)"', pbx))
assert ids == {"app.masal.ios.prototype", "app.masal.ios.prototype.watchkitapp"}
with (ROOT / "Masal/AppInfo.plist").open("rb") as f:
    watch = plistlib.load(f)
assert watch["WKCompanionAppBundleIdentifier"] == "app.masal.ios.prototype"
assert '"WATCHOS_DEPLOYMENT_TARGET" = "10.0"' in pbx
assert '"IPHONEOS_DEPLOYMENT_TARGET" = "18.0"' in pbx
ET.parse(apple / "xcshareddata/xcschemes/MasalInstaller.xcscheme")
gradle = (ROOT / "Android/app/build.gradle").read_text(encoding="utf-8")
assert all(x in gradle for x in ("compileSdk 35", "targetSdk 35", "minSdk 26", "app.masal.android"))
workflows = ROOT / ".github/workflows"
for name in ("android-build.yml", "watch-build.yml"):
    body = (workflows / name).read_text(encoding="utf-8")
    on = body.split("\non:\n", 1)[1].split("\npermissions:", 1)[0].strip()
    assert on == "workflow_dispatch:", f"{name} should only run manually"
    assert "Expressions/V6/neutral.jpg" in body or ("1537" in body and "SpeechAtlas" in body)
manifest = json.loads((ROOT / "Assets/Animations/V6/manifest.json").read_text(encoding="utf-8"))
assert manifest["set"] == "V6" and len(manifest["assets"]) == 8
print(json.dumps({"source_checks": "pass", "tools_here": {x: bool(shutil.which(x)) for x in
                 ("xcodebuild", "gradle", "java", "ffmpeg")}, "signing": "not_checked", "build": "not_run"}))

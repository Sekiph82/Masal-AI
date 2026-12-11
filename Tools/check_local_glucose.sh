#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
swiftc -module-cache-path "$work/cache" Shared/MasalLocalCalendar.swift Shared/MasalLocalGlucose.swift \
  Tools/Tests/LocalGlucoseChecks.swift -o "$work/glucose"
"$work/glucose" Tools/Tests/glucose_cases.json
python3 Tools/check_local_glucose.py

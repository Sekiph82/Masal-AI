#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
swiftc -module-cache-path "$work/cache" Shared/MasalLocalCalendar.swift Tools/Tests/LocalCalendarChecks.swift -o "$work/calendar"
"$work/calendar" Tools/Tests/calendar_cases.json
python3 Tools/check_calendar_bridge.py

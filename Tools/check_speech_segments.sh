#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
"${SWIFTC:-swiftc}" -swift-version 6 -warnings-as-errors -parse-as-library -module-cache-path "$work/cache" \
  "$root/Shared/MasalSpeechSegments.swift" "$root/Tools/Tests/SpeechSegmentsChecks.swift" \
  -o "$work/masal-speech-segment-tests"
"$work/masal-speech-segment-tests"

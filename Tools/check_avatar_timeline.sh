#!/usr/bin/env bash
# Foundation-only contract test, not an iOS/watchOS app build.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
"${SWIFTC:-swiftc}" -swift-version 6 -warnings-as-errors -parse-as-library -module-cache-path "$work/cache" \
  "$root/Shared/MasalAvatarTimeline.swift" "$root/Tools/Tests/AvatarTimelineChecks.swift" \
  -o "$work/masal-avatar-timeline-tests"
"$work/masal-avatar-timeline-tests"

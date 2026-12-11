#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
"${SWIFTC:-swiftc}" -swift-version 6 -warnings-as-errors -parse-as-library -module-cache-path "$work/cache" \
   "$root/Shared/MasalSpeechSegments.swift" "$root/Shared/MasalProgressiveReply.swift" \
   "$root/Tools/Tests/ProgressiveReplyChecks.swift" -o "$work/masal-progressive-tests"
"$work/masal-progressive-tests"

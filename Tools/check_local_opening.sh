#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
swiftc -module-cache-path "$work/cache" -swift-version 6 Shared/ReplyGeneration.swift \
  Tools/Tests/LocalOpeningChecks.swift -o "$work/opening"
"$work/opening"

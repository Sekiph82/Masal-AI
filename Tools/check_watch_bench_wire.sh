#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
swiftc -module-cache-path "$work/cache" -swift-version 6 Shared/MasalAvatarTimeline.swift \
  Shared/MasalWatchPreviewInbox.swift Shared/MasalWatchPreviewOutbox.swift Shared/MasalWatchBenchWire.swift \
  Tools/Tests/WatchBenchWireChecks.swift -o "$work/wire"
"$work/wire"

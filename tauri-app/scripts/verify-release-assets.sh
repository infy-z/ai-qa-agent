#!/usr/bin/env bash
# Verify a Anexo release asset list is complete: all 4 platforms,
# Linux as exactly ONE AppImage (no .deb/.rpm/.tar.gz).
#
# Usage:
#   verify-release-assets.sh <file-with-one-asset-name-per-line>
#   gh release view v1.0.0 --json assets --jq '.assets[].name' \
#     | verify-release-assets.sh -
#
# Exit 0 only when the four exact Anexo assets are present:
# Anexo-Debug-Agent-Windows.zip, -macOS-AppleSilicon.zip,
# -macOS-Intel.zip, -Linux.AppImage, and no
# stray Linux package formats. A release missing a platform (e.g. a
# capacity-delayed macOS build) must NOT be called complete.
set -euo pipefail

SRC="${1:?usage: verify-release-assets.sh <asset-list-file|->}"
if [ "$SRC" = "-" ]; then
  ASSETS="$(cat)"
else
  ASSETS="$(cat "$SRC")"
fi

fail=0
note() { echo "$1"; }
bad() { echo "::error::$1" >&2; fail=1; }
count() { printf '%s\n' "$ASSETS" | grep -ciE "$1" || true; }
has() { printf '%s\n' "$ASSETS" | grep -qiE "$1"; }

echo "Release assets:"
printf '%s\n' "$ASSETS" | sed 's/^/  /'

# Windows x64: exact Anexo zip.
if has '^Anexo-Debug-Agent-Windows\.zip$'; then
  note "OK  Anexo-Debug-Agent-Windows.zip"
else
  bad "Missing Anexo-Debug-Agent-Windows.zip"
fi

# macOS: exact Anexo zips, separate native builds.
if has '^Anexo-Debug-Agent-macOS-AppleSilicon\.zip$'; then
  note "OK  Anexo-Debug-Agent-macOS-AppleSilicon.zip"
else
  bad "Missing Anexo-Debug-Agent-macOS-AppleSilicon.zip"
fi
if has '^Anexo-Debug-Agent-macOS-Intel\.zip$'; then
  note "OK  Anexo-Debug-Agent-macOS-Intel.zip"
else
  bad "Missing Anexo-Debug-Agent-macOS-Intel.zip"
fi

# Linux x64: exactly one AppImage, nothing else.
APPIMAGES="$(count '^Anexo-Debug-Agent-Linux\.AppImage$')"
if [ "$APPIMAGES" = "1" ]; then
  note "OK  Anexo-Debug-Agent-Linux.AppImage"
else
  bad "Linux must be exactly 1 AppImage, found $APPIMAGES"
fi
if has '^DebugAgent-|^AI-QA-Agent-'; then
  bad "Stale pre-Anexo asset name present"
fi
if has '\.(deb|rpm)$|linux.*\.tar\.gz$'; then
  bad "Stray Linux package format (.deb/.rpm/.tar.gz) — AppImage only"
fi

if [ "$fail" != "0" ]; then
  echo "RELEASE INCOMPLETE — do not announce as complete." >&2
  exit 1
fi
echo "RELEASE COMPLETE: 4 platforms, Linux single AppImage."

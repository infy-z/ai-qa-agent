#!/usr/bin/env bash
# Verify a Anexo release asset list is complete: all 4 platforms,
# Linux as exactly ONE AppImage (no .deb/.rpm/.tar.gz).
#
# Usage:
#   verify-release-assets.sh <file-with-one-asset-name-per-line>
#   gh release view v1.0.0 --json assets --jq '.assets[].name' \
#     | verify-release-assets.sh -
#
# Exit 0 only when: Windows installer present, macOS Apple Silicon DMG
# present, macOS Intel DMG present, exactly one Linux AppImage, and no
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

# Windows x64: NSIS setup exe (msi may accompany it, never replaces it).
if has '(_x64-setup\.exe|windows.*\.exe)$'; then
  note "OK  Windows x64 installer"
else
  bad "Missing Windows x64 installer (*_x64-setup.exe)"
fi

# macOS Apple Silicon vs Intel: separate native DMGs, told apart by arch.
if has 'aarch64\.dmg$|apple.?silicon.*\.dmg$'; then
  note "OK  macOS Apple Silicon (aarch64.dmg)"
else
  bad "Missing macOS Apple Silicon package (*_aarch64.dmg)"
fi
if has '(_x64\.dmg$|macos-intel.*\.(dmg|zip)$)'; then
  note "OK  macOS Intel (x64.dmg)"
else
  bad "Missing macOS Intel package (*_x64.dmg)"
fi

# Linux x64: exactly one AppImage, nothing else.
APPIMAGES="$(count '\.appimage$')"
if [ "$APPIMAGES" = "1" ]; then
  note "OK  Linux x64 single AppImage"
else
  bad "Linux must be exactly 1 AppImage, found $APPIMAGES"
fi
if has '\.(deb|rpm)$|linux.*\.tar\.gz$'; then
  bad "Stray Linux package format (.deb/.rpm/.tar.gz) — AppImage only"
fi

if [ "$fail" != "0" ]; then
  echo "RELEASE INCOMPLETE — do not announce as complete." >&2
  exit 1
fi
echo "RELEASE COMPLETE: 4 platforms, Linux single AppImage."

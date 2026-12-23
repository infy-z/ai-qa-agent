#!/usr/bin/env bash
set -euo pipefail
# Build Python engine sidecar and place it where Tauri externalBin expects:
# tauri-app/src-tauri/binaries/debugagent-sidecar-<target-triple>[.exe]
cd "$(dirname "$0")/../.."
python3 -m pip install --quiet pyinstaller
python3 -m PyInstaller --noconfirm tauri-app/sidecar/debugagent-sidecar.spec
TRIPLE="${1:-$(rustc -vV | sed -n 's/host: //p')}"
EXT=""; case "$TRIPLE" in *windows*) EXT=".exe";; esac
mkdir -p tauri-app/src-tauri/binaries
cp "dist/debugagent-sidecar$EXT" "tauri-app/src-tauri/binaries/debugagent-sidecar-$TRIPLE$EXT"
echo "sidecar: tauri-app/src-tauri/binaries/debugagent-sidecar-$TRIPLE$EXT"

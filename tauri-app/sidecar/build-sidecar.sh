#!/usr/bin/env bash
set -euo pipefail
# Build Python engine sidecar and place it where Tauri externalBin expects:
# tauri-app/src-tauri/binaries/debugagent-sidecar-<target-triple>[.exe]
cd "$(dirname "$0")/../.."
PY=python; "$PY" --version >/dev/null 2>&1 || PY=python3; "$PY" -m pip install --quiet pyinstaller
"$PY" -m PyInstaller --noconfirm tauri-app/sidecar/debugagent-sidecar.spec
TRIPLE="${1:-$(rustc -vV | sed -n 's/host: //p')}"
EXT=""; case "$TRIPLE" in *windows*) EXT=".exe";; esac
mkdir -p tauri-app/src-tauri/binaries
cp "dist/debugagent-sidecar$EXT" "tauri-app/src-tauri/binaries/debugagent-sidecar-$TRIPLE$EXT"
echo "sidecar: tauri-app/src-tauri/binaries/debugagent-sidecar-$TRIPLE$EXT"

#!/usr/bin/env bash
set -euo pipefail
# Build the Anexo Python capture sidecar and place it where Tauri
# externalBin expects: tauri-app/src-tauri/binaries/anexo-sidecar-<triple>[.exe]
# (tauri.conf.json: externalBin ["binaries/anexo-sidecar"]; Rust spawns it
# via app.shell().sidecar("anexo-sidecar") -- filename only.)
cd "$(dirname "$0")/../.."
export PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1
PY=python; "$PY" --version >/dev/null 2>&1 || PY=python3
"$PY" -m pip install --quiet "pyinstaller>=6.11" -r tauri-app/sidecar/requirements.txt
"$PY" -m PyInstaller --noconfirm --clean tauri-app/sidecar/anexo-sidecar.spec
TRIPLE="${1:-$(rustc -vV | sed -n 's/host: //p')}"
EXT=""; case "$TRIPLE" in *windows*) EXT=".exe";; esac
mkdir -p tauri-app/src-tauri/binaries
cp "dist/anexo-sidecar$EXT" "tauri-app/src-tauri/binaries/anexo-sidecar-$TRIPLE$EXT"
# Smoke test the packaged binary before declaring it built.
"tauri-app/src-tauri/binaries/anexo-sidecar-$TRIPLE$EXT" --healthcheck
echo "sidecar: tauri-app/src-tauri/binaries/anexo-sidecar-$TRIPLE$EXT"

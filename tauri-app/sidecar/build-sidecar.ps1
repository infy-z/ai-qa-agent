# Windows: build anexo-sidecar-<triple>.exe for Tauri externalBin.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")
$env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = "1"
python -m pip install --quiet "pyinstaller>=6.11" -r tauri-app/sidecar/requirements.txt
New-Item -ItemType Directory -Force tauri-app/src-tauri/binaries | Out-Null
$triple = if ($args[0]) { $args[0] } else { "x86_64-pc-windows-msvc" }
pyinstaller --onefile --clean --noconfirm --collect-all playwright `
  --name "anexo-sidecar-$triple" --distpath tauri-app/src-tauri/binaries `
  --workpath build/pyinstaller --specpath build/pyinstaller tauri-app/sidecar/main.py
& "tauri-app/src-tauri/binaries/anexo-sidecar-$triple.exe" --healthcheck

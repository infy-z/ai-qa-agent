# Windows: build anexo-sidecar-<triple>.exe for Tauri externalBin.
# Builds ONLY via anexo-sidecar.spec (hidden imports + Playwright
# driver datas); never ad-hoc flags on main.py.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")
$env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = "1"
python -m pip install --quiet "pyinstaller>=6.11" -r tauri-app/sidecar/requirements.txt
python -m PyInstaller --noconfirm --clean tauri-app/sidecar/anexo-sidecar.spec
New-Item -ItemType Directory -Force tauri-app/src-tauri/binaries | Out-Null
$triple = if ($args[0]) { $args[0] } else { "x86_64-pc-windows-msvc" }
Copy-Item "dist/anexo-sidecar.exe" "tauri-app/src-tauri/binaries/anexo-sidecar-$triple.exe" -Force
& "tauri-app/src-tauri/binaries/anexo-sidecar-$triple.exe" --healthcheck
python tauri-app/sidecar/packaged_smoke.py --sidecar "tauri-app/src-tauri/binaries/anexo-sidecar-$triple.exe" --allow-no-browser

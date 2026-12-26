# PyInstaller spec: bundle the Anexo Python capture sidecar (NDJSON v1).
# This spec is the ONLY supported sidecar build (local scripts and CI):
#   pyinstaller --noconfirm --clean tauri-app/sidecar/anexo-sidecar.spec
# Output: dist/anexo-sidecar[.exe]; callers rename it with the Rust
# target triple for Tauri externalBin: anexo-sidecar-<triple>[.exe].
# Do NOT build main.py directly with ad-hoc flags: that bypass omits
# the auditor/ai_qa hidden imports and Playwright driver datas below
# and ships a sidecar that only passes --healthcheck.
# Chromium is NEVER bundled (PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1); the
# sidecar launches the user's installed Chromium-family browser via
# ANEXO_BROWSER / executable_path.
# Optional env: ANEXO_CODESIGN_IDENTITY + ANEXO_ENTITLEMENTS_FILE
# (macOS signing, set by CI after importing the certificate).
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

os.environ.setdefault("PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD", "1")
ROOT = Path(SPECPATH).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Engine modules are imported lazily by main.py (import auditor,
# from ai_qa...), so name them explicitly; collect_submodules keeps
# this correct when ai_qa grows a module.
hidden = ["auditor"] + collect_submodules("ai_qa")
datas, binaries = [], []
try:
    # Driver (node binary + package data) must ship; browsers must not.
    pw_datas, pw_binaries, pw_hidden = collect_all("playwright")
    datas += pw_datas
    binaries += pw_binaries
    hidden += pw_hidden + ["playwright", "playwright.sync_api"]
except Exception:
    # Playwright absent (stdlib-only dev build): sidecar still runs,
    # browser capture reports unavailable clearly at runtime.
    pass

a = Analysis([str(ROOT / "tauri-app/sidecar/main.py")],
             pathex=[str(ROOT)], binaries=binaries, datas=datas,
             hiddenimports=hidden, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="anexo-sidecar",
          onefile=True,
          # Console subsystem on every OS so --healthcheck and the
          # NDJSON/legacy stdio protocol work when run directly or
          # piped by CI; the Rust GUI spawn hides the window on
          # Windows via CREATE_NO_WINDOW.
          console=True,
          codesign_identity=os.environ.get("ANEXO_CODESIGN_IDENTITY")
          or None,
          entitlements_file=os.environ.get("ANEXO_ENTITLEMENTS_FILE")
          or None)

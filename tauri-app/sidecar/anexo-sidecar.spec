# PyInstaller spec: bundle the Anexo Python capture sidecar (NDJSON v1).
# Build: pyinstaller tauri-app/sidecar/anexo-sidecar.spec
# Output renamed with the Rust target triple for Tauri externalBin:
#   anexo-sidecar-<target-triple>[.exe]
# Chromium is NEVER bundled (PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1); the
# sidecar discovers the user's installed Chromium-family browser.
import os
from pathlib import Path

os.environ.setdefault("PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD", "1")
ROOT = Path(SPECPATH).resolve().parents[1]
hidden = ["auditor", "ai_qa", "ai_qa.accessibility", "ai_qa.contracts",
          "ai_qa.coverage", "ai_qa.crawl", "ai_qa.findings",
          "ai_qa.persistence", "ai_qa.platform", "ai_qa.reports",
          "ai_qa.rules", "ai_qa.telemetry"]
try:
    import playwright  # noqa: F401
    hidden += ["playwright", "playwright.sync_api"]
except ImportError:
    pass
a = Analysis([str(ROOT / "tauri-app/sidecar/main.py")],
             pathex=[str(ROOT)], hiddenimports=hidden, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="anexo-sidecar",
          onefile=True, console=True)

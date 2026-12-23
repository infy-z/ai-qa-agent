# PyInstaller spec: bundle Python debug engine as Tauri sidecar binary.
# Build: pyinstaller tauri-app/sidecar/debugagent-sidecar.spec
# Output binary renamed with Rust target triple for Tauri externalBin, e.g.
# debugagent-sidecar-x86_64-unknown-linux-gnu (.exe on Windows).
from pathlib import Path
ROOT = Path(SPECPATH).resolve().parents[1]
a = Analysis([str(ROOT / "tauri-app/sidecar/audit_sidecar.py")],
             pathex=[str(ROOT)], hiddenimports=["ai_qa", "ai_qa.telemetry",
             "ai_qa.persistence"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="debugagent-sidecar",
          onefile=True, console=True)

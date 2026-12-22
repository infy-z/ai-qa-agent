# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for the AI QA Agent desktop app (v0.4).

Build (on each OS — PyInstaller does not cross-compile):
    pip install pyinstaller
    pyinstaller ai-qa-agent.spec

Produces a single windowed executable: dist/AI-QA-Agent(.exe)
(macOS also gets dist/AI-QA-Agent.app). No console window.
The runtime is stdlib-only (Tkinter GUI + auditor engine), so the
bundle needs no third-party packages. Playwright is intentionally NOT
bundled; the desktop app runs all HTTP/HTML checks without it.
"""
import sys

a = Analysis(
    ["desktop_app.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=["auditor"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["playwright"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AI-QA-Agent",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # windowed: no terminal on Windows/macOS
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="AI-QA-Agent.app",
        icon=None,
        bundle_identifier="com.infy-z.ai-qa-agent",
    )

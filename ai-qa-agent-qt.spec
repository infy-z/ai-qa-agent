# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for the AI QA Agent Qt desktop app (v0.8, PySide6).

Build (on each OS — PyInstaller does not cross-compile):
    pip install -r requirements-dev.txt
    pyinstaller ai-qa-agent-qt.spec

Produces a windowed ONEDIR bundle: dist/AI-QA-Agent/ (executable +
Qt libraries beside it; macOS also gets dist/AI-QA-Agent.app).
Onedir starts faster than onefile (no per-launch extraction) and
keeps the Qt shared libraries as separate, replaceable files —
required for LGPLv3 compliance (see docs/QT-LGPL-COMPLIANCE.md).

Only QtCore/QtGui/QtWidgets (PySide6-Essentials) are used. GPL-only
Qt add-on modules are excluded explicitly below so they can never be
bundled by accident. Playwright/Flet are not bundled in the Qt build;
the Flet fallback ships in the previous release.
"""
import sys

GPL_ONLY_OR_UNUSED_QT = [
    # GPL-only / commercial add-ons — never bundle (LGPL compliance)
    "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtNetworkAuth", "PySide6.QtQuick", "PySide6.QtQml",
    "PySide6.QtQuickWidgets", "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
    "PySide6.Qt3DCore", "PySide6.QtBluetooth", "PySide6.QtNfc",
    "PySide6.QtPositioning", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtSql", "PySide6.QtSvg",
    "PySide6.QtTest", "PySide6.QtXml",
    # Not needed by the Qt build
    "flet", "playwright", "tkinter",
]

a = Analysis(
    ["desktop_app.py"],
    pathex=[],
    binaries=[],
    datas=[("docs/QT-LGPL-COMPLIANCE.md", "docs")],
    hiddenimports=["auditor", "qt_app", "glass_app", "ai_qa"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=GPL_ONLY_OR_UNUSED_QT,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # onedir: binaries live beside the exe
    name="AI-QA-Agent",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # keep Qt libs unmodified/replaceable (LGPL)
    console=False,  # windowed: no terminal on Windows/macOS
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AI-QA-Agent",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="AI-QA-Agent.app",
        icon=None,
        bundle_identifier="com.infy-z.ai-qa-agent",
    )

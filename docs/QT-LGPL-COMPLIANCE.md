# Qt / PySide6 Licence Compliance (v0.8)

AI QA Agent's own code is MIT-licensed (see `LICENSE`). From v0.8 the
default desktop UI uses **PySide6-Essentials** (Qt for Python, The Qt
Company) under **LGPLv3**. This note is the compliance checklist we
follow so the app can be sold/distributed closed-source legally.
It is a summary, not legal advice; verify before charging.

## What we use

- Package: `PySide6-Essentials` only (not the full `PySide6` add-ons).
- Modules imported: **QtCore, QtGui, QtWidgets** — all LGPLv3.
- **No GPL-only Qt modules** are imported or bundled. The PyInstaller
  spec (`ai-qa-agent-qt.spec`) explicitly excludes QtCharts,
  QtDataVisualization, QtMultimedia, QtNetworkAuth, QtQuick/Qml,
  QtWebEngine, Qt3D, Bluetooth/NFC/Positioning/Sensors and other
  add-ons, so they cannot slip into a build by accident. If a future
  feature needs one of those, either buy a Qt commercial licence or
  do not ship that feature in the LGPL build.

## How we comply with LGPLv3

1. **Dynamic linking / replaceable libraries.** PyInstaller *onedir*
   packaging keeps the Qt shared libraries (`.dll` / `.so` / `.dylib`)
   as separate files beside the executable, unmodified and not
   UPX-compressed, so users can replace them with their own build of
   the same Qt version.
2. **Licence + attribution shipped.** This file is bundled in the app
   (`docs/QT-LGPL-COMPLIANCE.md` in the package) and kept in the repo.
   Qt is © The Qt Company Ltd. and other contributors; PySide6 is
   available under LGPLv3 from https://www.qt.io and
   https://doc.qt.io/qtforpython-6/. The full LGPLv3 text:
   https://www.gnu.org/licenses/lgpl-3.0.html
3. **No changes to Qt itself.** We do not patch Qt/PySide6. If we ever
   do, those changes must be shared under LGPLv3.
4. **No restriction on reverse engineering** for debugging the
   LGPL-covered parts, as LGPLv3 requires.
5. **Source offer for Qt:** Qt/PySide6 source is publicly available
   from the Qt Company (links above); our own app source is public in
   this repository under MIT.

## Fallbacks and their licences

- Flet UI (`glass_app.py`, `--flet`, fallback for one release):
  Apache-2.0.
- Tkinter UI (`--tkinter`): Python standard library (PSF licence).
- Audit engine (`auditor.py`, `ai_qa/`): standard library only, MIT.

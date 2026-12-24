# Installing Anexo — Debug Agent

Anexo ships **one native package per platform** — four platforms total.
Download from the [latest release](https://github.com/infy-z/debug-agent-ai/releases/latest);
every older version stays downloadable from
[Releases](https://github.com/infy-z/debug-agent-ai/releases).

| Platform | Package |
|---|---|
| 🪟 Windows x64 | `…_x64-setup.exe` (NSIS; `.msi` also attached) |
| 🍎 macOS Apple Silicon (M1/M2/M3/M4) | `…_aarch64.dmg` |
| 🍎 macOS Intel | `…_x64.dmg` |
| 🐧 Linux x64 | `…_amd64.AppImage` — **single file only** |

No Python, no Node, no signup, no mandatory cloud account. The capture
sidecar travels inside the package.

## 🪟 Windows x64

1. Download the `…_x64-setup.exe` installer (or the `.msi` for managed deployment).
2. Run it and follow the installer.
3. If SmartScreen appears ("Windows protected your PC"), choose
   **More info → Run anyway**. This happens when the build is unsigned;
   Anexo never asks for your Windows password.

## 🍎 macOS — pick your chip first

Apple menu → **About This Mac** → **Chip**:

- **Apple M1 / M2 / M3 / M4** → download `…_aarch64.dmg`
- **Intel** → download `…_x64.dmg`

Then:

1. Open the DMG.
2. Drag **Anexo - Debug Agent** into **Applications**.
3. Launch it from Applications. If Gatekeeper blocks the first launch
   (unsigned build), **right-click → Open**, or allow it under
   **System Settings → Privacy & Security → Open Anyway**.

The Apple Silicon and Intel packages are built on separate native
runners and architecture-verified in CI (`uname -m` must match the
target, or the job fails). There is no universal binary to guess about.

## 🐧 Linux x64 — single AppImage

Linux gets **exactly one file**: the AppImage. No `.deb`, no `.rpm`,
no tarball, no package manager, no root.

```bash
chmod +x Anexo*.AppImage
./Anexo*.AppImage
```

- Built on **Ubuntu 22.04** for wide glibc compatibility; runs on
  Ubuntu 22.04+ and comparable distributions.
- To "uninstall", delete the file. Anexo's data lives in your user
  app-data directory, like any desktop app.
- If your distribution lacks FUSE, run it extracted instead:

  ```bash
  ./Anexo*.AppImage --appimage-extract-and-run
  ```

## Upgrading from DebugAgent / AI QA Agent

Anexo v1.0 upgrades the existing app in place. On first launch it looks
for the legacy app-data directory and keychain entries, backs the old
database up (`.bak`) before migrating, and carries your projects,
history and BYOK keys across. Nothing is wiped; if migration cannot
complete, the backup stays where it was and Anexo says so.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Windows SmartScreen blocks install | **More info → Run anyway** (unsigned build) |
| macOS "app is damaged / can't be opened" | Right-click → **Open**, or **Privacy & Security → Open Anyway**; confirm you downloaded the DMG matching your chip |
| Wrong Mac package downloaded | About This Mac → Chip: Apple M-series = `aarch64`, Intel = `x64` |
| AppImage won't start ("FUSE" error) | `./Anexo*.AppImage --appimage-extract-and-run`, or install your distro's `libfuse2` |
| AppImage "permission denied" | `chmod +x Anexo*.AppImage` first |
| A platform file is missing from the release | macOS builders are capacity-constrained and can land later; the release is complete only when all four platforms are attached. Check the release page again shortly |
| AI features ask for a key | Anexo works offline with heuristic debugging and no key. For model-powered analysis, add your own key (Claude/Gemini/OpenAI/OpenRouter/Ollama/any OpenAI-compatible) — it is stored in your OS keychain |

## Contact

Md Zahid — [zahidmd248@gmail.com](mailto:zahidmd248@gmail.com) ·
[+91 9315102817](tel:+919315102817) ·
[WhatsApp](https://wa.me/919315102817)

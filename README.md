<div align="center">

<img src="docs/assets/hero.svg" alt="Anexo - Debug Agent v1.0 — local-first AI debugging: capture, cluster logs, root-cause, fix and recheck" width="100%">

<img src="docs/branding/anexo-logo-final.webp" alt="Anexo logo — orbit ring around a spark core" width="120">

# Anexo — Debug Agent

**Debug any website, web application or software — locally, with AI agents you control.**

Console &amp; network capture · stack traces · 100k log ring buffer · Drain clustering ·
EWMA anomaly detection · root-cause DAG · evidence timeline · reproduction steps ·
human-approved fix packs · recheck proof.

[![CI](https://github.com/infy-z/debug-agent-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/infy-z/debug-agent-ai/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/infy-z/debug-agent-ai?label=release&color=4f46e5)](https://github.com/infy-z/debug-agent-ai/releases/latest)
[![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20Silicon%20%7C%20macOS%20Intel%20%7C%20Linux-16a34a)](#-download--4-platforms)
[![Tauri](https://img.shields.io/badge/Tauri-2-24c8db)](https://tauri.app)
[![React](https://img.shields.io/badge/React-19-61dafb)](https://react.dev)
[![Rust](https://img.shields.io/badge/Rust-core-orange)](https://www.rust-lang.org)
[![Licence](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

🤖 **BYOK — bring your own key, any model:** Claude · Gemini · OpenAI · OpenRouter ·
Ollama / local models · any OpenAI-compatible endpoint.
Keys stay in your **OS keychain**; every payload is **secret-redacted and previewed**
before it leaves your machine. Offline heuristic debugging works with **no key at all**.

Built by **Md Zahid** (Fyntirix) — QA automation + AI evaluation — with Doom.
Contact: [zahidmd248@gmail.com](mailto:zahidmd248@gmail.com) · [+91 9315102817](tel:+919315102817)

**[⬇️ Download v1.0.0](https://github.com/infy-z/debug-agent-ai/releases/latest)** ·
[📋 Release notes](docs/RELEASE-v1.0.0.md) ·
[🧾 Changelog](CHANGELOG.md) ·
[🛠️ Install guide](docs/INSTALL.md)

</div>

---

## ⬇️ Download — 4 platforms

One native package per platform. Every version stays downloadable from
[Releases](https://github.com/infy-z/debug-agent-ai/releases) — old versions are never removed.

| Platform | Package | How to run |
|---|---|---|
| 🪟 **Windows x64** | `…_x64-setup.exe` (NSIS installer; `.msi` also attached) | Run the installer. SmartScreen warning? **More info → Run anyway** (see signing note below) |
| 🍎 **macOS — Apple Silicon** (M1/M2/M3/M4) | `…_aarch64.dmg` | Open the DMG, drag **Anexo - Debug Agent** to Applications |
| 🍎 **macOS — Intel** | `…_x64.dmg` | Open the DMG, drag **Anexo - Debug Agent** to Applications |
| 🐧 **Linux x64** | `…_amd64.AppImage` — **single file, nothing else** | `chmod +x Anexo*.AppImage && ./Anexo*.AppImage` |

> 🍎 **Which Mac file?** Apple menu → **About This Mac** → **Chip**:
> **Apple M1/M2/M3/M4** = `aarch64` file, **Intel** = `x64` file.
> The two macOS packages are built and architecture-verified separately —
> never a single "universal" guess.
>
> 🐧 **Linux is one AppImage on purpose.** No `.deb`, no `.rpm`, no tarball,
> no install step, no root. One file runs on Ubuntu 22.04 and newer
> distributions; delete the file and Anexo is gone.
>
> 🔏 **Signing, honestly:** release builds are code-signed only when the
> signing secrets are configured in CI. If your download is unsigned,
> Windows SmartScreen (**More info → Run anyway**) and macOS Gatekeeper
> (**right-click → Open**, or **System Settings → Privacy &amp; Security →
> Open Anyway**) may ask once. Anexo never asks for your password.
>
> ⏳ GitHub's hosted Mac builders are capacity-constrained, so a macOS
> package can land on the release shortly after Windows/Linux. The
> release is only called complete when **all four** platforms are attached.

Full per-platform steps and troubleshooting: **[docs/INSTALL.md](docs/INSTALL.md)**.

---

## ✨ What's new in v1.0.0

Anexo is the v1.0 identity of the product previously shipped as
**DebugAgent** (v0.9) and **AI QA Agent** (≤ v0.8) — same debugging core,
upgraded in place, with your existing projects, history and keys migrated.

| | v0.9 DebugAgent | **v1.0 Anexo — Debug Agent** |
|---|---|---|
| Identity | DebugAgent | **Anexo — Debug Agent** (`com.fyntirix.anexo`), final orbit-ring logo + icons |
| Scope | Websites / web apps | **3 domains:** websites · web applications · software (desktop apps, CLIs, APIs, daemons) |
| Shell | Tauri 2 + React 19 + Rust | Tauri 2 + React 19 + Rust, OS-native window chrome per platform |
| Linux | Oversized tarball (~228 MB) | **Single AppImage** (`--bundles appimage`, Ubuntu 22.04 baseline) |
| Capture | Console/network/stack | + live browser attach, process/PID monitor, log-file watcher, API probe, OTLP + MCP local endpoints |
| AI | BYOK any model | BYOK any model + redacted payload preview + human-approved fix sandbox |
| Reports | MD/HTML/JSON export | + PDF, standalone HTML, `.debugpack`, opt-in Slack/Teams/Linear/GitHub delivery |

Marketing-audit positioning (SEO/GEO/font scoring) is **not** part of Anexo.
Performance is kept only as a debugging signal — slowest things, EWMA
regressions — never a marketing score. That idea will live in a separate
later product.

Detailed notes: **[docs/RELEASE-v1.0.0.md](docs/RELEASE-v1.0.0.md)** ·
History: **[CHANGELOG.md](CHANGELOG.md)**.

---

## 🧩 What Anexo debugs

### 🌐 Websites
Console errors · network/resource failures · broken links, anchors and assets ·
mixed content · form failures · stack traces with source-map symbolication ·
evidence timeline with screenshots.

### 🖥️ Web applications
Live browser attach (CDP) · DOM/page state inspection · API probe ·
auth-profile-aware sessions · slowest-things waterfall · recheck proof —
a finding is **resolved only after a comparable recheck**, never assumed.

### ⚙️ Software
Desktop apps, CLIs, backend APIs, microservices and daemons · process/PID
monitoring · universal log-file watching · 100,000-entry ring buffer with
Drain-style clustering · severity/regex filters · secret/PII redaction.

### 🧠 The debugging core (all three domains)
- **EWMA anomaly detection** — z-score regressions across runs ("load time doubled")
- **Root-cause DAG** — heuristic causal links (heavy images → slow page → timeouts)
- **Fix packs** — template fixes with steps, snippets and effort, per finding
- **Tool sandbox** — read-only tools auto-allowed; `apply_fix` / `apply_patch`
  and checkpoints always need **human approval**
- **Coverage honesty** — checked / passed / failed / **skipped** / inconclusive;
  skipped checks are listed with reasons and never counted as passed
- **Local-first storage** — SQLite (WAL + FTS5) on your machine; no mandatory
  cloud backend, no signup, deterministic mode with no AI key

---

## ▶️ Quick start

1. **Download** your platform package above and open Anexo.
2. **Pick a target** — paste a URL, attach to a live browser, point at a
   running process, or tail a log file.
3. **Run** — capture streams live; logs cluster as they arrive.
4. **Read the root cause** — expand any finding for exact location, code,
   evidence, why it matters, reproduction steps and the fix pack.
5. **Fix + recheck** — apply a fix (with your approval) and re-run;
   Anexo proves the fix or shows what regressed.
6. **Export** — PDF / standalone HTML / Markdown / JSON / `.debugpack`,
   or deliver opt-in to Slack, Teams, Linear or GitHub Issues.

### 🔌 Local endpoints (loopback only)

Anexo exposes two local interfaces for your own tooling. Both bind strictly
to `127.0.0.1` — never `0.0.0.0` — so nothing is reachable from your network.

```text
OTLP receiver   http://127.0.0.1:4318        # point your app's OTLP exporter here
MCP server      http://127.0.0.1:4319/mcp    # streamable-HTTP MCP for coding agents
MCP (stdio)     anexo-cli                    # headless CLI + MCP bridge
```

```bash
# Send your service's traces/logs to Anexo instead of a cloud collector:
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 ./your-service
```

---

## 🏗️ Architecture

```text
React 19 UI ──Tauri IPC── Rust core
                            ├─ SQLite WAL/FTS5 · 100k ring buffer · Drain clustering
                            ├─ EWMA anomaly math · stack parser + JS source maps
                            ├─ process monitor · log watcher · API probe
                            ├─ OTLP :4318 · MCP :4319 + stdio · .debugpack
                            └─ BYOK + PII redaction · sidecar supervisor
Python sidecar (headless Playwright/CDP) ──NDJSON──▶ Rust core
```

- **Rust** owns state, math, storage and every network call.
- **Python sidecar** owns browser capture only, streaming NDJSON over stdout.
- **React** renders; it never calls external APIs directly.
- TLS is pure-Rust `rustls` everywhere — no OpenSSL linkage, on any platform.

The PySide6 Qt v0.8 build remains available in older releases as the
shipped fallback until Tauri parity is verified on all four platforms.

---

## 🧑‍💻 Build from source

Prerequisites: Node 22, Rust (stable), Python 3.12.

```bash
npm --prefix tauri-app ci
python3 tauri-app/scripts/generate-icons.py   # Anexo icons from the final logo
npm --prefix tauri-app run tauri dev          # run the desktop app
```

Checks (the same gates CI runs):

```bash
npm --prefix tauri-app run typecheck --if-present
npm --prefix tauri-app test
cargo test --workspace --manifest-path tauri-app/src-tauri/Cargo.toml
```

Release builds for all four platforms run in GitHub Actions
([`release-desktop.yml`](.github/workflows/release-desktop.yml)) on a
`v*.*.*` tag; Linux is built on Ubuntu 22.04 with `--bundles appimage`
so the single AppImage runs on the widest range of distributions.
See [CONTRIBUTING.md](CONTRIBUTING.md).

---

## 📬 Get bugs fixed — contact Md

<div align="center">

### Md Zahid — Anexo / Fyntirix

📧 **[zahidmd248@gmail.com](mailto:zahidmd248@gmail.com)** ·
📞 **[+91 9315102817](tel:+919315102817)** ·
💬 **[WhatsApp](https://wa.me/919315102817)**

**Done-for-you debugging/fix from ₹4,999 · Monitoring ₹2,999/month**

</div>

Inside the app, **Email Md / Call / WhatsApp** opens pre-filled with your
target, score and top findings — just press send.

---

## 📚 Docs

- [Install guide — 4 platforms](docs/INSTALL.md)
- [Release notes v1.0.0](docs/RELEASE-v1.0.0.md) · [v0.9.0](docs/RELEASE-v0.9.0.md) · [v0.8.0](docs/RELEASE-v0.8.0.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)
- [Tauri migration notes](docs/TAURI-MIGRATION.md) · [macOS build research](docs/MACOS-BUILD-RESEARCH.md)

## ⚖️ Licence

[MIT](LICENSE) © Md Zahid. Third-party components keep their own licences;
the Qt fallback's LGPLv3 compliance note is in
[docs/QT-LGPL-COMPLIANCE.md](docs/QT-LGPL-COMPLIANCE.md).

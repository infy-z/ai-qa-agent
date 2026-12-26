<div align="center">

<img src="assets/hero.svg" alt="Anexo Debug Agent v1.0 debugging pipeline" width="100%">

<img src="branding/anexo-logo-final.webp" alt="Anexo logo — orbit ring around a spark core" width="120">

# Anexo Debug Agent v1.0.0 — Agentic Debugging Workspace

### Local-first AI debugging for websites, web applications &amp; software

[![Tauri](https://img.shields.io/badge/Tauri-2-24c8db)](https://tauri.app)
[![React](https://img.shields.io/badge/React-19-61dafb)](https://react.dev)
[![Rust](https://img.shields.io/badge/Rust-core-orange)](https://www.rust-lang.org)
[![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20Silicon%20%7C%20macOS%20Intel%20%7C%20Linux-16a34a)](#-downloads--4-platforms)

</div>

## ✨ The v1.0 update

**Anexo Debug Agent** is the biggest update in this product's history:
the v1.0 identity of **DebugAgent** (v0.9), formerly **AI QA Agent** (≤ v0.8).
It is an **in-place upgrade, not a rewrite** — your projects, history and
BYOK keys migrate automatically (with a `.bak` backup before any database
migration), and every older release stays downloadable.

- 🎨 **New identity** — Anexo name, `com.fyntirix.anexo` bundle ID, final
  orbit-ring + spark logo across app icons (Windows ICO, macOS ICNS,
  Linux PNG), README and release art
- 🧭 **3-domain debugging** — websites · web applications · software
  (native/desktop apps, CLIs, backend APIs, microservices, daemons)
- 🐧 **Linux, fixed** — the oversized v0.9 Linux tarball (~228 MB) is gone.
  Linux is now a **single AppImage** built on Ubuntu 22.04
  (`--bundles appimage`): no `.deb`, no `.rpm`, no tarball, no install step
- 🍎 **Both Macs, native** — Apple Silicon (`aarch64`) and Intel (`x64`)
  DMGs built on separate native runners, architecture-verified in CI
- 🔌 **Local endpoints** — OTLP receiver on `127.0.0.1:4318` and MCP server
  on `127.0.0.1:4319/mcp` (+ `anexo-cli` stdio bridge), loopback only
- 📦 **Report Studio** — PDF, standalone HTML, Markdown, JSON and
  `.debugpack` exports, plus opt-in delivery to Slack, Teams, Linear
  and GitHub Issues

Marketing-audit positioning (SEO/GEO/font scoring) is not part of Anexo;
performance remains only as a debugging signal.

## 📥 Downloads — 4 platforms

| Platform | Package | Run |
|---|---|---|
| Windows x64 | `Anexo-Debug-Agent-Windows.zip` | Unzip, run installer/app; SmartScreen → **More info → Run anyway** if unsigned |
| macOS Apple Silicon (M1–M4) | `Anexo-Debug-Agent-macOS-AppleSilicon.zip` | Unzip, drag app to Applications; right-click → **Open** if Gatekeeper asks |
| macOS Intel | `Anexo-Debug-Agent-macOS-Intel.zip` | Unzip, drag app to Applications; right-click → **Open** if Gatekeeper asks |
| Linux x64 | `Anexo-Debug-Agent-Linux.AppImage` (**single file**) | `chmod +x Anexo-Debug-Agent-Linux.AppImage && ./Anexo-Debug-Agent-Linux.AppImage` |

> 🍎 About This Mac → Chip: **Apple M1/M2/M3/M4** = `aarch64`,
> **Intel** = `x64`.
>
> 🔏 Builds are code-signed only when CI signing secrets are configured;
> an unsigned build may trigger one SmartScreen/Gatekeeper prompt.
> Anexo never asks for your password.
>
> ⏳ A macOS package can land shortly after Windows/Linux when GitHub's
> Mac builders are at capacity. This release is complete only when
> **all four** platform packages are attached — check the asset list,
> not just the headline.

Full steps: [INSTALL.md](INSTALL.md).

## 🤖 Agentic AI — bring your own key, any model

Claude · Gemini · OpenAI · OpenRouter · Ollama / local · any
OpenAI-compatible endpoint. Keys live in the OS keychain; payloads are
secret/PII-redacted and previewed before anything leaves the machine.
Offline heuristic debugging needs no key at all. Read-only agent tools
run automatically; `apply_fix` / `apply_patch` always need your approval.

## 🐞 Debugging superpowers

Console &amp; network capture · live browser attach · stack traces with
source-map symbolication · 100k log ring buffer + Drain clustering ·
EWMA anomaly/regression detection · root-cause DAG · evidence timeline ·
process/PID monitoring · log-file watching · API probe · state inspection ·
slowest-things waterfall · reproduction steps · fix packs ·
recheck proof (resolved only when verified, never assumed) ·
coverage reporting (skipped checks listed, never counted as passed).

## 🏗️ Under the hood

Tauri 2 + React 19 shell · Rust core (SQLite WAL/FTS5, ring buffer,
clustering, EWMA, stack parsing, OTLP/MCP, `.debugpack`, sidecar
supervisor) · Python Playwright/CDP capture sidecar streaming NDJSON ·
pure-Rust `rustls` TLS on every platform (no OpenSSL linkage) ·
OS-native window chrome per platform. The Qt v0.8 build remains in
older releases as fallback until Tauri parity is verified everywhere.

## 📬 Contact

Md Zahid (Fyntirix) — [zahidmd248@gmail.com](mailto:zahidmd248@gmail.com) ·
[+91 9315102817](tel:+919315102817) ·
[WhatsApp](https://wa.me/919315102817) — Email / Call / WhatsApp inside the app.

*Previous releases: [v0.9.0](RELEASE-v0.9.0.md) · [v0.8.0](RELEASE-v0.8.0.md) ·
full history in [CHANGELOG.md](../CHANGELOG.md).*

<div align="center">

<img src="docs/assets/banner.png" alt="Anexo Debug Agent" width="100%">

**Anexo captures the failure evidence and groups it into findings you can act on — locally, offline, with no account.**

[Download](https://github.com/infy-z/anexo-debug-agent/releases) ·
[Release notes v1.1.1](docs/RELEASE-NOTES-v1.1.1.md) ·
[Install guide](docs/INSTALL.md) ·
[Changelog](CHANGELOG.md)

[![Release](https://img.shields.io/github/v/release/infy-z/anexo-debug-agent?label=release&color=8a7d5a)](https://github.com/infy-z/anexo-debug-agent/releases)
[![Platforms](https://img.shields.io/badge/Windows%20·%20macOS%20Silicon%20·%20macOS%20Intel%20·%20Linux-2a2f37)](#download)
[![Stack](https://img.shields.io/badge/Tauri%202%20·%20React%2019%20·%20Rust-2a2f37)](#architecture)
[![Licence](https://img.shields.io/badge/MIT-2a2f37)](LICENSE)
[![Downloads](https://img.shields.io/github/downloads/infy-z/anexo-debug-agent/total?label=downloads&color=2a2f37)](https://github.com/infy-z/anexo-debug-agent/releases)

</div>

---

## What's new in v1.1.1 — Windows Fixes & Faster Boot

A focused fix release from real Windows testing of v1.1.0:

- **Fixed: `[WinError 5] Access is denied: 'reports'`** — audits no
  longer write into the install folder. Reports, exports and the
  workspace database now live in your per-user app-data folder
  (Windows: `%APPDATA%\com.fyntirix.anexo\`), so a website session
  works on a clean install with no admin rights. Existing reports
  are migrated copy-only; nothing is deleted.
- **Fixed: broken, slow boot logo** — the final logo now ships as a
  small preloaded PNG, the splash paints instantly, and startup
  checks run in the background instead of blocking the first screen.
- **Fixed: missing window buttons** — minimize, maximize and
  close are back on Windows (native title bar); macOS traffic
  lights and Linux native controls verified in the same pass.
- **Windows signing, prepared** — CI signing hooks and a full
  [signing guide](docs/SIGNING.md) are in place. Builds are still
  unsigned in v1.1.1, so SmartScreen may show "Windows protected
  your PC" once: choose **More info → Run anyway**. Anexo never
  asks for your Windows password.

Full notes: [docs/RELEASE-NOTES-v1.1.1.md](docs/RELEASE-NOTES-v1.1.1.md) ·
History: [CHANGELOG.md](CHANGELOG.md). The banner above is the static
final logo, unchanged.

<details>
<summary>What's new in v1.1.0 — Packaging &amp; Reliability Update</summary>

v1.1.0 fixed clean-machine packaging, removed legacy marketing-audit
(SEO/GEO/font) findings at the source, applied one redactor to
exports, and marked capabilities scheduled for v1.2 as
**Preview — coming in v1.2**. Full notes:
[docs/RELEASE-NOTES-v1.1.0.md](docs/RELEASE-NOTES-v1.1.0.md).

</details>

## Why Anexo

Anexo is a local-first debugging workspace for **websites, web
applications, and software**. Point it at a URL and it runs a headless
browser session with your installed Chrome/Edge/Brave/Arc (never
downloaded, never bundled), captures console and network failures,
screenshots and stack traces, groups repetitive errors by fingerprint,
links findings with heuristic root-cause rules, and exports an
evidence report — Markdown, HTML, or JSON — that stays on your machine.

It runs **standalone and offline**: no account, no mandatory cloud, no
API key required. In v1.1.1 nothing is sent anywhere: BYOK model sending
and team delivery are Preview (see Known limits). You can already store
a provider key in your OS keychain and preview the exact redacted
payload that v1.2 will send.

**Coverage reporting** — checked, passed, failed, skipped and inconclusive
are reported separately. Skipped checks carry reasons and are never
counted as passed.

## Capabilities — what works in v1.1.1

| Capture | Analyse | Report |
|---|---|---|
| Console & network failures (headless browser session) | Fingerprint grouping of session errors | Markdown / HTML / JSON export |
| Screenshots, stack-trace parsing (user vs runtime frames) | Heuristic root-cause links, fix suggestions | Secret redaction in log reads, command output, BYOK preview |
| Run a command (30s, output captured) or one-shot PID snapshot | Slowest-things waterfall, timing signals | Local session history (SQLite) |
| Read last 500 lines of a log file (redacted) | Coverage counts (checked/passed/failed/skipped) | BYOK key store (OS keychain) + redacted payload preview |
| Local OTLP listener `:4318`, MCP server `:4319/mcp` (loopback) | — | — |

### Preview — coming in v1.2 (not in v1.1.1)

Live Browser Attach (CDP rolling capture) · BYOK sending to
Claude/Gemini/OpenAI/OpenRouter/Ollama · Slack/Teams/Linear/GitHub
delivery · PDF and `.debugpack` export · source-map symbolication of
minified frames · EWMA regression and Drain clustering on live/tailed
logs · live PID CPU/memory monitoring · bundled `anexo-cli` ·
OTLP lines and MCP findings shown/populated in the app.
Library code for several of these already exists in the repo; v1.2
will wire it into the shipped app.

## Modes

| Mode | Target | What it does in v1.1.1 |
|---|---|---|
| **Web** | A URL | Headless browser session: console, network, stack traces, evidence |
| **Live Attach (Preview)** | Your running browser | Not wired yet — coming in v1.2; use a Web session today |
| **Software / PID** | A command or PID | Run a command with captured, redacted output (30s), or a one-shot PID snapshot |
| **Logs / OTLP** | A log file or service | Read the last 500 log lines; local OTLP/MCP listeners on loopback |

## Quick start

1. Download your platform package from [Releases](https://github.com/infy-z/anexo-debug-agent/releases).
2. Open Anexo and pick a target — URL, command/PID, or log file.
   (Live Attach is Preview in v1.1.1.)
3. Run. Findings, evidence and heuristic root-cause links land in
   Diagnostics; session events and clusters in Telemetry.
4. Open a finding for location, evidence, likely cause and fix steps.
5. Export a Markdown/HTML/JSON report from Report Studio and share the
   file. Team delivery arrives in v1.2.

### Local endpoints

Both bind strictly to `127.0.0.1` — nothing is reachable from your
network. They start with a Logs/Software session.

```text
OTLP receiver   http://127.0.0.1:4318        accepts OTLP JSON (lines not shown in Telemetry yet)
MCP server      http://127.0.0.1:4319/mcp    query_logs / get_findings (findings not populated yet)
```

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 ./your-service
```

`anexo-cli` (headless CLI + MCP stdio bridge) exists in
`tauri-app/crates/anexo-cli` but is **not in the installer yet** —
build it from source, or wait for the bundled CLI in v1.2.

## Known limits (v1.1.1)

- **Unsigned builds.** SmartScreen (Windows) / Gatekeeper (macOS)
  may warn once — Windows: **More info → Run anyway**; macOS:
  right-click → **Open**. See the [install guide](docs/INSTALL.md)
  and [signing guide](docs/SIGNING.md). Signing hooks are ready in
  CI; the certificate application is in progress.
- **Your browser is required for web capture.** Anexo uses your
  installed Chrome/Edge/Brave/Arc/Chromium and never downloads one;
  the app checks this at startup and tells you if none is found.
- **Preview features do not work yet** (list above). In particular:
  no live attach, nothing is sent to any AI model or team tool, no
  PDF/`.debugpack`, minified stack frames are not source-mapped,
  EWMA/Drain do not run on live logs, PID is a snapshot not a monitor,
  and OTLP/MCP buffers are not surfaced in the UI.
- **Web capture is a homepage-plus-same-domain-pages session**, not
  authenticated journeys, session replay, or production monitoring.
  Anexo complements Sentry/PostHog-style tools; it does not replace
  always-on production alerting.
- Large download (Tauri shell + bundled Python sidecar); no
  auto-updater yet — new versions are new release downloads, and old
  releases stay available.

## Architecture

<img src="docs/assets/architecture.svg" alt="Anexo architecture: React interface, Rust core, Python capture sidecar, local OTLP and MCP endpoints." width="100%">

- **Rust** owns state, storage, math and every network call.
- **Python sidecar** owns browser capture only, streaming NDJSON over stdout.
- **React** renders; it never calls external APIs directly.
- Local-first storage on your machine; deterministic heuristics with no key.
- Debugging-only scope: SEO/GEO/font marketing-audit checks are not
  part of Anexo (removed at the source in v1.1).

## Download

| Platform | Package | Install |
|---|---|---|
| Windows x64 | `Anexo-Debug-Agent-Windows.zip` | Unzip, run the NSIS `*-setup.exe` (per-user, no admin). SmartScreen: **More info → Run anyway** until signing lands. MSI inside the zip is for enterprise deployment. |
| macOS — Apple Silicon (M1–M4) | `Anexo-Debug-Agent-macOS-AppleSilicon.zip` | Unzip, drag to Applications. First launch: right-click → **Open**. |
| macOS — Intel | `Anexo-Debug-Agent-macOS-Intel.zip` | Unzip, drag to Applications. First launch: right-click → **Open**. |
| Linux x64 | `Anexo-Debug-Agent-Linux.AppImage` | Single file: `chmod +x` and run. No install, no root. |

Your data (reports, exports, workspace) is stored per-user —
Windows `%APPDATA%\com.fyntirix.anexo\`, macOS
`~/Library/Application Support/com.fyntirix.anexo/`, Linux
`~/.local/share/com.fyntirix.anexo/` — never in the install folder.


Every version stays downloadable; old releases are never removed. Builds are
unsigned unless signing secrets are configured in CI, so SmartScreen or
Gatekeeper may ask once — see the [install guide](docs/INSTALL.md). A release
is only called complete when all four platform packages are attached.

## Build from source

Prerequisites: Node 22, Rust (stable), Python 3.12.

```bash
npm --prefix tauri-app ci
npm --prefix tauri-app run tauri dev
```

Verification gates:

```bash
npm --prefix tauri-app run typecheck
npm --prefix tauri-app test            # frontend
cargo test --workspace --manifest-path tauri-app/src-tauri/Cargo.toml
python3 -m pytest tests -q             # sidecar / core logic
```

## What's new in v1.0.0 (previous release)

Anexo is the v1.0 identity of the product previously shipped as DebugAgent
(v0.9) and AI QA Agent (≤ v0.8) — upgraded in place, with existing projects
and history preserved. v1.0 introduced the three-domain scope, the Obsidian
workspace, local OTLP/MCP listeners and the single-AppImage Linux package.
Some v1.0 capability claims were ahead of the wiring; v1.1.0 corrects them
(see above). Full v1.0 notes: [docs/RELEASE-v1.0.0.md](docs/RELEASE-v1.0.0.md)

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io),
certificate by [SignPath Foundation](https://signpath.org).

- Committers and reviewers: Md Zahid ([@infy-z](https://github.com/infy-z))
- Approvers: Md Zahid ([@infy-z](https://github.com/infy-z))
- Privacy policy: This program will not transfer any information to
  other networked systems unless specifically requested by the user
  or the person installing or operating it.

Until the certificate is issued, release builds are unsigned and
Windows SmartScreen / macOS Gatekeeper may warn on first launch —
see [docs/SIGNING.md](docs/SIGNING.md) for the full plan.

## Creator

**Md Zahid** — Fyntirix. QA automation and AI evaluation.

[zahidmd248@gmail.com](mailto:zahidmd248@gmail.com) ·
[+91 9315102817](tel:+919315102817) ·
[WhatsApp](https://wa.me/919315102817)

Done-for-you debugging from ₹4,999 · Monitoring ₹2,999/month.

## Licence

[MIT](LICENSE) © Md Zahid.

<div align="center">

<img src="docs/assets/banner.png" alt="Anexo Debug Agent" width="100%">

**Anexo finds the failure, proves the root cause, and verifies the fix — locally.**

[Download](https://github.com/infy-z/anexo-debug-agent/releases) ·
[Release notes](docs/RELEASE-v1.0.0.md) ·
[Install guide](docs/INSTALL.md) ·
[Changelog](CHANGELOG.md)

[![Release](https://img.shields.io/github/v/release/infy-z/anexo-debug-agent?label=release&color=8a7d5a)](https://github.com/infy-z/anexo-debug-agent/releases)
[![Platforms](https://img.shields.io/badge/Windows%20·%20macOS%20Silicon%20·%20macOS%20Intel%20·%20Linux-2a2f37)](#download)
[![Stack](https://img.shields.io/badge/Tauri%202%20·%20React%2019%20·%20Rust-2a2f37)](#architecture)
[![Licence](https://img.shields.io/badge/MIT-2a2f37)](LICENSE)

</div>

---

## Why Anexo

Most debugging tools show you errors. Anexo connects them: captured evidence is
clustered, regressions are measured against previous runs, causes are ranked,
and a finding is only marked resolved after a comparable recheck proves it.

It runs **100% standalone and offline** — no account, no mandatory cloud, no
API key required. When you want a model, bring your own: Claude, Gemini,
OpenAI, OpenRouter, Ollama, or any OpenAI-compatible endpoint. Keys stay in
your OS keychain, and every outbound payload is secret-redacted and previewed
before it leaves your machine.

## Capabilities

| Capture | Analyse | Resolve |
|---|---|---|
| Console, network and resource failures | 100,000-entry log ring buffer | Human-approved fix packs |
| Live browser attach (CDP), DOM state | Drain log clustering | Read-only tools auto-allowed; writes gated |
| Process / PID monitoring, log tailing | EWMA anomaly & regression detection | Reproduction: cURL, Playwright spec, HAR |
| API probe, OTLP receiver | Multi-language stack parser + source maps | Recheck proof before "resolved" |
| Screenshots and evidence timeline | Root-cause ranking, git blame | PDF, HTML, Markdown, `.debugpack` export |

**Coverage honesty** — checked, passed, failed, skipped and inconclusive are
reported separately. Skipped checks carry reasons and are never counted as
passed. **Delivery is opt-in** — Slack, Teams, Linear and GitHub Issues, from
Rust only, after redaction.

## Modes

| Mode | Target | What it does |
|---|---|---|
| **Web** | A URL | Headless Playwright/CDP audit: console, network, stack traces, evidence |
| **Live Attach** | Your running browser | Inspect the session you already have open, with its auth state |
| **Software** | A process or command | PID monitoring, output capture, timeout and process-tree cleanup |
| **Logs / OTLP** | A log file or service | Tail and cluster logs; receive traces and logs on `:4318` |

Three domains, one core: **websites**, **web applications**, and **software**
— desktop apps, CLIs, backend APIs, microservices and daemons.

## Quick start

1. Download your platform package from [Releases](https://github.com/infy-z/anexo-debug-agent/releases).
2. Open Anexo and pick a target — URL, live browser, process, or log file.
3. Run. Capture streams live; logs cluster as they arrive.
4. Open a finding for exact location, evidence, cause and the fix pack.
5. Apply the fix with your approval, then recheck. Anexo proves it or shows
   what regressed.
6. Export a report, or deliver it to your team tool of choice.

### Local endpoints

Both bind strictly to `127.0.0.1` — nothing is reachable from your network.

```text
OTLP receiver   http://127.0.0.1:4318        point your app's exporter here
MCP server      http://127.0.0.1:4319/mcp    for coding agents
MCP (stdio)     anexo-cli                    headless CLI + MCP bridge
```

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 ./your-service
anexo-cli --healthcheck
```

## Architecture

<img src="docs/assets/architecture.svg" alt="Anexo architecture: React interface, Rust core, Python capture sidecar, local OTLP and MCP endpoints." width="100%">

- **Rust** owns state, storage, math and every network call.
- **Python sidecar** owns browser capture only, streaming NDJSON over stdout.
- **React** renders; it never calls external APIs directly.
- Local-first storage on your machine; deterministic heuristics with no key.

## Download

| Platform | Package |
|---|---|
| Windows x64 | `Anexo-Debug-Agent-Windows.zip` |
| macOS — Apple Silicon | `Anexo-Debug-Agent-macOS-AppleSilicon.zip` |
| macOS — Intel | `Anexo-Debug-Agent-macOS-Intel.zip` |
| Linux x64 | `Anexo-Debug-Agent-Linux.AppImage` — single file, no install, no root |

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

Current verified state: **Rust 51/51 · frontend 6/6 · Python 89 passed**
(3 skipped), typecheck and production build clean.

## What's new in v1.0.0

Anexo is the v1.0 identity of the product previously shipped as DebugAgent
(v0.9) and AI QA Agent (≤ v0.8) — upgraded in place, with existing projects
and history preserved. New in v1.0: three-domain scope, Obsidian workspace
(Boot, Launchpad, Diagnostics, Telemetry, Report Studio, Capabilities,
About), local OTLP and MCP endpoints, PID and log modes, BYOK with redacted
payload preview, `.debugpack` reports, and a single-AppImage Linux package
replacing the oversized v0.9 tarball. Marketing-audit positioning
(SEO/GEO/font scoring) is not part of Anexo.

Full notes: [docs/RELEASE-v1.0.0.md](docs/RELEASE-v1.0.0.md)

## Creator

**Md Zahid** — Fyntirix. QA automation and AI evaluation.

[zahidmd248@gmail.com](mailto:zahidmd248@gmail.com) ·
[+91 9315102817](tel:+919315102817) ·
[WhatsApp](https://wa.me/919315102817)

Done-for-you debugging from ₹4,999 · Monitoring ₹2,999/month.

## Licence

[MIT](LICENSE) © Md Zahid.

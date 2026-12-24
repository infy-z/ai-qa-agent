# AGENTS.md — Anexo - Debug Agent (Machine Execution Contract)

> **AUDIENCE:** AI Coding Agents (Claude Code, Cursor, Codex, Windsurf, Antigravity).
> **RULES:** RFC-2119 (`MUST` / `NEVER`). Zero guesswork. Read `anexo-state.json` FIRST, then load ONLY the section of `anexo-contracts.yaml` needed for the active milestone.

## 1. Product Identity & 3-Domain Scope
- **Name:** `Anexo - Debug Agent` | **Bundle ID:** `com.fyntirix.anexo` | **Creator:** Md Zahid (Fyntirix)
- **Mission:** Local-first AI debugging software for **Websites**, **Web Applications**, and **Softwares** (native/desktop apps, CLIs, backend APIs, microservices, daemons).
- **Binaries:** Desktop (`anexo`), Headless CLI + MCP bridge (`anexo-cli`), Python Capture Sidecar (`anexo-sidecar-<target-triple>[.exe]`).
- **Targets:** Windows x64, macOS Apple Silicon (ARM64), macOS Intel (x64), Linux x64 (Ubuntu 22.04).
- **Architecture Split:**
  - **Rust (`crates/anexo-core`):** Single-writer SQLite WAL/FTS5, 100k ring buffer (`VecDeque`), Drain clustering, EWMA anomaly math, multi-language stack parser + JS `sourcemap`, process/PID monitor (`sysinfo 0.40`), universal log file watcher (`notify 8`), direct API probe, OTLP `:4318`, MCP `:4319` + `stdio`, BYOK + PII redaction, `.debugpack`, sidecar supervisor.
  - **Python (`sidecar/`):** Headless Playwright/CDP URL audits, Live Browser Attach, DOM/page state, visual error screenshots, legacy heuristic migration ONLY. Streams NDJSON v1 over `stdout`.
- **In-Place Upgrade Mode (MANDATORY):** This is an **update of the existing application**, NOT a greenfield rewrite. Audit existing modules first, reuse/refactor working debugging logic, remove only deprecated SEO/GEO/font modules, bump SemVer monotonically above the existing repo version, and migrate existing SQLite data & Keychain entries with automatic `.bak` backup.
- **Legacy Fallback Guard:** Preserve any existing PySide6 Qt `v0.8` fallback directory untouched until Tauri parity is verified in `M7`.

## 2. Anti-Loop & Anti-Glitch Protocol (MANDATORY)
1. **Check State First:** Open `anexo-state.json`. Work ONLY on the single milestone marked `in_progress` (or the next `pending` milestone). NEVER redo `verified` milestones.
2. **One Milestone Per Pass:** Complete deliverables -> run Gate Commands -> update `anexo-state.json` (`status: "verified"`).
3. **3-Strike Circuit Breaker:** If the same compile/lint/test error fails **3 consecutive attempts**, **STOP IMMEDIATELY**. Do NOT downgrade dependencies, disable warnings, rewrite unrelated files, or guess APIs. Record the exact error in `anexo-state.json` (`blocked_reason`) and ask the user.
4. **No Hallucinated Fallbacks:** Never replace banned libraries (`openssl-sys`, `monaco-editor`, `chrono`) or invent fake mocks to make tests pass.

## 3. Verified Gate Commands
```bash
# Frontend (Node 22, React >=19.3.1, Tailwind v4)
npm ci && npm run typecheck && npm run lint && npm run test && npm run build
# Python Sidecar (Python 3.12)
ruff check sidecar && ruff format --check sidecar && pytest sidecar/tests -q
# Rust Workspace (Rust >=1.95.0)
cargo fmt --all --manifest-path src-tauri/Cargo.toml -- --check
cargo clippy --workspace --all-targets --manifest-path src-tauri/Cargo.toml -- -D warnings
cargo test --workspace --manifest-path src-tauri/Cargo.toml
```

## 4. Anti-Hallucination Trap Table (DEC 2026 VERIFIED)
| Subsystem | MUST DO | NEVER DO |
| :--- | :--- | :--- |
| **Rust Toolchain** | Require Rust `>=1.95.0` (`tauri 2.13.1` needs `>=1.92`, `sysinfo 0.40.5` needs `>=1.95`). Use `rusqlite 0.44.0`. | NEVER target older MSRV or outdated `rusqlite 0.32`. |
| **Window Chrome (OS)** | Configure OS window chrome in Rust (`src-tauri/src/window_chrome.rs` called in `setup()`) via `#[cfg(target_os = "macos")]` (`TitleBarStyle::Overlay`, `decorations(true)`) vs `#[cfg(target_os = "windows")]` (`decorations(false)`). | NEVER put partial `app.windows` arrays in `tauri.windows.conf.json` / `tauri.macos.conf.json` (RFC 7396 JSON Merge Patch wipes out base window fields). |
| **Tauri Sidecar** | Config `externalBin: ["binaries/anexo-sidecar"]`. Spawn ONLY from Rust via `app.shell().sidecar("anexo-sidecar")` (filename ONLY). | NEVER pass `"binaries/anexo-sidecar"` to `sidecar()`. NEVER expose `shell:allow-execute` to JS WebView. |
| **GUI `$PATH` Fix** | `fix-path-env = { git = "https://github.com/tauri-apps/fix-path-env-rs" }`. Call `let _ = fix_path_env::fix();` first in `main()`. | NEVER install `fix-path-env` from crates.io (not published there). |
| **TLS / OpenSSL** | Pure-Rust `rustls` everywhere (`reqwest` with `rustls-tls`). | NEVER link `native-tls` or `openssl-sys` (breaks between `macos-26` OpenSSL 3.6 and `macos-15-intel` OpenSSL 1.1). |
| **MCP SDK (`rmcp` v3)** | `rmcp = { version = "3", default-features = false, features = ["base64", "macros", "server", "schemars", "transport-io", "transport-streamable-http-server"] }`. Use `#[tool_router(server_handler)]`. Return `Ok(CallToolResult::error(...))` for tool errors. | NEVER copy legacy `rmcp 0.3` code, enable `chrono` (`RUSTSEC-2026-0543`), build deprecated HTTP+SSE, or print logs to `stdout` in `stdio` MCP mode. |
| **Resizable Panels v4** | Pin `react-resizable-panels >=4.27.0`. Import `{ Group, Panel, Separator }`. | NEVER import legacy v2/v3 `<PanelGroup>` or `<PanelResizeHandle>`. |
| **Command Palette** | Pin `cmdk >=1.1.1`. Wrap inline `<Command>` inside Base UI `<Dialog>`. | NEVER use `<Command.Dialog>` (pulls conflicting `@radix-ui/react-dialog`). |
| **UI & Theme** | `shadcn/ui` (Base UI) + Tailwind v4 `@theme inline` + `tw-animate-css` + `Geist` / `JetBrains Mono` (`tabular-nums`). | NEVER use `forwardRef`, `tailwind.config.js`, `#000000`, `#FFFFFF`, purple AI gradients, Monaco Editor, or `dangerouslySetInnerHTML`. |
| **Localhost Servers** | Bind OTLP (`127.0.0.1:4318`) & MCP (`127.0.0.1:4319/mcp`) strictly to `127.0.0.1`. | NEVER bind `0.0.0.0` (triggers OS firewall/network popups). |
| **Process Cleanup** | Windows: Win32 Job Object (`KILL_ON_JOB_CLOSE`) + `CREATE_NO_WINDOW`. macOS/Linux: `setsid`/`setpgid` + `SIGTERM` -> `SIGKILL`. | NEVER leak orphan Python, Chromium, or target software child processes. |
| **`.debugpack` Security** | Reject `..` / absolute paths (Zip-Slip), cap uncompressed size at `250 MB` / `5000` files (Zip-Bomb), sanitize all rendered HTML/Markdown. | NEVER use `dangerouslySetInnerHTML` on captured payloads or reports. |
| **CI/CD & Signing** | `Azure/artifact-signing-action@v2` (`signing-account-name` + exact `files:` path). Import Apple `.p12` into runner keychain BEFORE PyInstaller `--codesign-identity`. Pass `--bundles appimage,deb,rpm` on Ubuntu 22.04. | NEVER use `azure/trusted-signing-action`, bundle Chromium (`PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1`), or allow `openssl-sys` / `chrono` into `Cargo.lock`. |
| **App Update & Migration** | Merge into existing configs, bump version monotonically above current repo version, auto-backup legacy SQLite DB (`.bak`) before running `rusqlite_migration`, and check legacy `app_data_dir` + Keychain service on first boot. | NEVER wipe existing working code, reset version numbers backwards, drop user SQLite tables without migration, or break in-place OS installer/updater upgrades. |
| **Opt-In Delivery** | Keep all local exports AND opt-in Rust-only delivery: Slack Block Kit; Teams Workflows Adaptive Card (`<=28 KB`, Markdown-only, 4 req/s backoff); Linear GraphQL `issueCreate` (`Authorization: lin_api_...` with NO `Bearer` prefix, `teamId`, check `errors` on HTTP 200); GitHub REST (`Issues: write` PAT, `X-GitHub-Api-Version: 2026-03-10`). Store secrets in OS Keychain & enforce PII redaction. | NEVER use retired Office 365 Teams Connectors, HTML in Adaptive Cards, `Bearer` on Linear Personal API keys, plain webhooks for Linear/GitHub, or external HTTP calls from JS WebView. |

## 5. Forbidden Scope (Do Not Implement)
SEO, GEO, font/marketing audits, DAP, DWARF, heap-diff dominators, Tantivy, Electron, floating chatbot bubbles, mandatory cloud backend.

## 6. Context Routing
- **Full Machine Spec & Schemas:** `anexo-contracts.yaml`
- **Persistent Progress Ledger:** `anexo-state.json`
- **8-Screen UI & Obsidian Tokens:** `DESIGN_SYSTEM.md`
- **CI/CD Pipelines:** `.github/workflows/ci.yml`, `.github/workflows/release-desktop.yml`

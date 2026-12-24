# `ANEXO_BOOTSTRAP.md` — Single-File Self-Unpacking Master Package

> **Product:** `Anexo - Debug Agent` (`com.fyntirix.anexo`) — by **Md Zahid / Fyntirix**  
> **Scope:** Complete 3-Domain Architecture (**Websites**, **Web Applications**, **Softwares**), Engineering Contracts, 8-Screen Obsidian Precision Design System, Verified Dec 2026 Dependency Pins, All Research & Security Fixes, Platform Configs, and CI/CD Pipelines.  
> **DO NOT rename this file to `AGENTS.md`.** It is a one-time bootstrapper designed to unpack cleanly into a lean, hallucination-proof repository structure.

---

## STEP 0 — AI AGENT IN-PLACE UPGRADE & UNPACK PROTOCOL (EXECUTE ONCE, IN ORDER)

> **CRITICAL MODE: IN-PLACE APPLICATION UPDATE (NOT A GREENFIELD REWRITE).**
> You are upgrading an **existing** application repository into **Anexo - Debug Agent**. NEVER delete working debugging code, user tests, git history, or PySide6 `v0.8` fallback files blindly.

When the user hands you `ANEXO_BOOTSTRAP.md`, perform these exact steps **before** writing application logic:

0. **Pre-Upgrade Safety & Inventory (MANDATORY FIRST):**
   - Inspect existing repository structure (`git status`, existing `package.json`, `Cargo.toml`, `src-tauri/tauri.conf.json`, Python/PySide6 files, SQLite schemas, and current version).
   - Create a safety tag & upgrade branch so rollback is always 1 command away:
     ```bash
     git tag -f pre-anexo-upgrade
     git checkout -b upgrade/anexo-debug-agent
     ```
   - Write a short inventory to `docs/upgrade-inventory.md` listing: (a) reusable debugging/capture modules to **upgrade in place**, (b) legacy SEO/GEO/font modules to **remove cleanly**, (c) PySide6 `v0.8` files to **preserve until M7**, and (d) existing SQLite tables/paths & app version to **migrate without data loss**.
1. **Create Missing Directories (Non-Destructive `mkdir -p`):**
   ```bash
   mkdir -p .github/workflows docs/assets \
     crates/anexo-core/src/{supervisor,otlp,process_runner,pid_monitor,log_watcher,stack_parser,symbolicate,repro,git_corr,ai,mcp,debugpack} \
     crates/anexo-cli/src \
     sidecar/{capture,tests} \
     src-tauri/{binaries,capabilities,src} \
     src/{assets/fonts,styles,lib,screens,components/{ui,layout,diagnostics,telemetry}}
   ```
2. **If Migrating an Existing Repo (`debug-agent-ai` -> `Anexo - Debug Agent`):**
   - Replace legacy strings across repo files (excluding `.git/`, `node_modules/`, `target/`):
     - `debug-agent-ai` -> `anexo-debug-agent`
     - `debug-sidecar` -> `anexo-sidecar`
     - `debug-core` -> `anexo-core`
     - `debug-agent-cli` -> `anexo-cli`
     - `com.debug-agent-ai` -> `com.fyntirix.anexo`
   - Rename `sidecar-python/` to `sidecar/` if present.
3. **Unpack / Merge All 11 Embedded Files Below** to their exact relative paths listed in the Manifest Table:
   - For **new files** (`AGENTS.md`, `anexo-contracts.yaml`, `anexo-state.json`, `DESIGN_SYSTEM.md`, `src-tauri/src/window_chrome.rs`, `src-tauri/Entitlements.plist`), write verbatim.
   - For **existing files** (`src-tauri/tauri.conf.json`, `src-tauri/capabilities/default.json`, `src/styles/tokens.css`, `.github/workflows/*.yml`), **merge non-destructively**: keep any existing valid updater `pubkey`, repo owner URL, custom icons, and bump version monotonically above the current repo version (never downgrade version).
4. **Archive/Remove This Bootstrapper:** Move `ANEXO_BOOTSTRAP.md` to `docs/archive/ANEXO_BOOTSTRAP.md` (or delete it) so coding agents never auto-load the giant bundle alongside `AGENTS.md`.
5. **Begin Milestone Execution:** Open `AGENTS.md` and `anexo-state.json`, execute **ONLY `M0`** using `anexo-contracts.yaml`, run `M0`'s `gate_cmd`, mark `M0` as `"verified"` in `anexo-state.json` ONLY after exit code `0`, and report before moving to `M1`.

---

## Embedded File Manifest (11 Complete Files)

| # | Target Path | Purpose |
| :---: | :--- | :--- |
| 1 | `AGENTS.md` | Lean root AI contract, 3-Strike Circuit Breaker & Dec 2026 Anti-Hallucination Trap Table |
| 2 | `anexo-contracts.yaml` | Full machine-readable 3-Domain engineering spec, crate/npm pins, IPC, SQLite DDL, security & Milestones `M0`-`M7` |
| 3 | `anexo-state.json` | Persistent milestone checkpoint ledger (prevents agent repetition & loops) |
| 4 | `DESIGN_SYSTEM.md` | Complete 8-Screen Obsidian Precision UI/UX architecture, typography, React 19 stack & `src/` map |
| 5 | `src-tauri/tauri.conf.json` | Tauri 2.13 app config (`#0B0D10` dark startup, `anexo-sidecar`, macOS Entitlements, updater) |
| 6 | `src-tauri/capabilities/default.json` | Least-privilege Tauri v2 permissions (sidecar restricted to Rust-only) |
| 7 | `src-tauri/Entitlements.plist` | Validated macOS Hardened Runtime entitlements for WKWebView + PyInstaller + local servers |
| 8 | `src-tauri/src/window_chrome.rs` | Rust `#[cfg]` OS window chrome helper (avoids Tauri JSON Merge Patch array wipeout) |
| 9 | `src/styles/tokens.css` | Tailwind CSS v4 `@theme inline` Obsidian Precision color & motion tokens |
| 10 | `.github/workflows/ci.yml` | Fast Ubuntu 22.04 push/PR CI + `openssl-sys` / `chrono` graph guard |
| 11 | `.github/workflows/release-desktop.yml` | Tag-only 4-platform release pipeline (Windows x64, macOS Silicon, macOS Intel, Linux x64) |

---

## FILE 1: `AGENTS.md`

````markdown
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
````

---

## FILE 2: `anexo-contracts.yaml`

````yaml
# anexo-contracts.yaml — Deterministic Machine Contract for AI Build Agents
# Schema Version: 2.1 (Verified Dec 2026) | Product: Anexo - Debug Agent

meta:
  product_name: "Anexo - Debug Agent"
  short_name: "Anexo"
  repo_name: "anexo-debug-agent"
  bundle_id: "com.fyntirix.anexo"
  rust_msrv: "1.95.0" # required by tauri 2.13.1 (>=1.92) + sysinfo 0.40.5 (>=1.95)
  creator:
    name: "Md Zahid"
    organization: "Fyntirix"
  binaries:
    desktop: "anexo"
    cli: "anexo-cli"
    sidecar_base: "anexo-sidecar"
    sidecar_external_bin_config: "binaries/anexo-sidecar"
    sidecar_rust_call_name: "anexo-sidecar" # filename ONLY in app.shell().sidecar()

# ==============================================================================
# 3-DOMAIN DEBUGGING CAPABILITIES (Websites + Web Apps + Softwares)
# ==============================================================================
debugging_domains:
  websites:
    engine: python_sidecar_cdp_playwright
    capabilities:
      - url_audit_with_presets
      - console_error_and_unhandled_rejection_capture
      - network_4xx_5xx_cors_timeout_capture
      - slowest_things_waterfall_and_large_asset_detection
      - visual_error_screenshots_on_exception
      - multi_run_regression_detection

  web_applications:
    engine: python_sidecar_plus_rust_core
    capabilities:
      - live_browser_attach_cdp_rolling_60s_buffer
      - encrypted_local_auth_and_session_profiles
      - framework_heuristics: [react_nextjs_hydration, unhandled_promises, cors_misconfig, n_plus_1_waterfalls, stale_closures]
      - local_sourcemap_symbolication_via_rust_sourcemap_crate
      - page_state_inspection_dom_storage_cookies_globals
      - js_heap_and_dom_node_memory_delta
      - traceparent_correlation_to_backend_otlp

  softwares:
    note: "Debugs ANY desktop app, CLI tool, backend API, daemon, or microservice WITHOUT heavy DAP/DWARF."
    engine: pure_rust_anexo_core
    capabilities:
      - local_process_runner:
          desc: "Spawn any command (npm, python, cargo, go, java, dotnet, php, binary) with merged stdout/stderr, env overrides, exit code & crash signal capture (SIGSEGV/SIGABRT/Win32 status)."
      - running_process_pid_attach:
          desc: "Attach to any running local software PID via Rust sysinfo (0.40.5) using refresh_specifics() for low overhead."
          metrics: [cpu_percent, rss_memory_bytes, virtual_memory_bytes, memory_growth_slope_leak_alert, thread_count, open_fds_or_handles, exit_status]
      - universal_log_file_watcher:
          desc: "Tail (-f) or bulk-import rotating .log / .jsonl / crash files from any desktop or server software via notify 8 into the 100k ring buffer, Drain clusterer, and EWMA anomaly detector."
      - local_otlp_receiver:
          bind: "127.0.0.1:4318"
          routes: ["/v1/logs", "/v1/traces"]
          desc: "Zero-SDK standard OpenTelemetry ingestion for Node, Python, Rust, Go, Java, C#, PHP backends."
      - direct_api_endpoint_probe:
          desc: "Direct REST/GraphQL/HTTP probe & redacted cURL replay without launching a browser."
      - multi_language_stack_parser:
          languages: [javascript_typescript, python, rust, go, java_kotlin, csharp_dotnet, php]
          desc: "Parses file:line frames from stdout/stderr/logs/OTLP and maps directly to local repo_root for read_source, git_blame_recent, and AI patch diffs."

# ==============================================================================
# TARGET PLATFORMS & OS ABSTRACTIONS
# ==============================================================================
platforms:
  - id: windows_x64
    rust_target: x86_64-pc-windows-msvc
    runner: windows-latest
    sidecar_file: src-tauri/binaries/anexo-sidecar-x86_64-pc-windows-msvc.exe
    installers: [nsis, msi]
    webview: WebView2
    window_chrome_in_rust_setup:
      cfg: 'target_os = "windows"'
      decorations: false
      background_color: "#0B0D10"
      custom_caption_controls: right
      shortcut_modifier: Ctrl
    process_supervisor:
      spawn_flags: [CREATE_NO_WINDOW]
      cleanup: win32_job_object_kill_on_close
    browser_discovery:
      - "Registry App Paths: chrome.exe, msedge.exe, brave.exe"
      - "%ProgramFiles%, %ProgramFiles(x86)%, %LocalAppData%"

  - id: macos_arm64
    rust_target: aarch64-apple-darwin
    runner: macos-latest # macos-26 ARM64
    sidecar_file: src-tauri/binaries/anexo-sidecar-aarch64-apple-darwin
    installers: [dmg, app_tar_gz]
    webview: WKWebView
    window_chrome_in_rust_setup:
      cfg: 'target_os = "macos"'
      decorations: true
      title_bar_style: Overlay
      hidden_title: true
      traffic_light_position: { x: 16, y: 18 }
      titlebar_left_inset_px: 76
      background_color: "#0B0D10"
      shortcut_modifier: Cmd
    process_supervisor:
      cleanup: process_group_sigterm_then_sigkill
    browser_discovery:
      - "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
      - "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
      - "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
      - "/Applications/Arc.app/Contents/MacOS/Arc"

  - id: macos_x64
    rust_target: x86_64-apple-darwin
    runner: macos-15-intel # supported through Nov 2027
    sidecar_file: src-tauri/binaries/anexo-sidecar-x86_64-apple-darwin
    installers: [dmg, app_tar_gz]
    webview: WKWebView
    window_chrome_in_rust_setup: inherit_macos_arm64
    process_supervisor: inherit_macos_arm64
    browser_discovery: inherit_macos_arm64

  - id: linux_x64
    rust_target: x86_64-unknown-linux-gnu
    runner: ubuntu-22.04 # glibc compatibility for AppImage
    sidecar_file: src-tauri/binaries/anexo-sidecar-x86_64-unknown-linux-gnu
    installers: [appimage, deb, rpm] # pass --bundles appimage,deb,rpm to exclude pacman
    webview: WebKitGTK-4.1
    window_chrome_in_rust_setup:
      cfg: 'target_os = "linux"'
      decorations: true
      background_color: "#0B0D10"
      shortcut_modifier: Ctrl
    process_supervisor:
      cleanup: process_group_sigterm_then_sigkill

# ==============================================================================
# VERIFIED DEPENDENCY PINS (DEC 2026)
# ==============================================================================
dependencies:
  frontend_npm:
    react: ">=19.3.1"
    react-dom: ">=19.3.1"
    "@tauri-apps/api": "^2.13.0"
    "@tauri-apps/cli": "^2.13.1"
    vite: "^6.0.0"
    typescript: "^5.7.0"
    tailwindcss: "^4.0.0"
    tw-animate-css: "latest"
    react-resizable-panels: ">=4.27.0" # v4 API ONLY: { Group, Panel, Separator }
    cmdk: ">=1.1.1"                    # inline <Command> inside Base UI Dialog
    "@tanstack/react-virtual": "^3.11.0"
    "@tanstack/react-table": "^8.20.0"
    shiki: "^3.0.0"
    "@codemirror/view": "^6.0.0"
    "@codemirror/merge": "^6.0.0"
    lucide-react: "latest"
    sonner: "latest"
    zod: "^3.24.0"
    forbidden:
      - monaco-editor
      - "@radix-ui/react-dialog"

  rust_cargo:
    tauri: "2.13.1"
    tauri-build: "2.8.1"
    tauri-plugin-shell: "2.6.0"
    tauri-plugin-updater: "2.14.1"
    tauri-plugin-dialog: "2.9.0"
    tauri-plugin-fs: "2.8.0"
    tokio: { version: "1", features: ["full"] }
    rusqlite: { version: "0.44.0", features: ["bundled", "bundled-full"] }
    rusqlite_migration: "2.9.0"
    sysinfo: "0.40.5" # reuse single System instance + refresh_specifics()
    notify: "8"       # universal log file watcher
    reqwest: { version: "0.12", default_features: false, features: ["rustls-tls", "json", "stream"] }
    sourcemap: "9"
    keyring: "3"
    regex: "1"
    zip: "2"
    axum: "0.8" # hosts OTLP :4318 + MCP Streamable HTTP :4319
    rmcp:
      version: "3"
      default_features: false # disables chrono (RUSTSEC-2026-0543)
      features: ["base64", "macros", "server", "schemars", "transport-io", "transport-streamable-http-server"]
    fix-path-env:
      git: "https://github.com/tauri-apps/fix-path-env-rs"
      note: "NOT on crates.io; call let _ = fix_path_env::fix(); first in main()"
    forbidden:
      - native-tls
      - openssl-sys
      - tantivy
      - chrono

  python_sidecar:
    python_version: "3.12"
    packages: ["playwright", "pydantic>=2.9"]
    dev_packages: ["ruff", "pytest", "pyinstaller>=6.11"]
    env_required:
      PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD: "1"
    pyinstaller_flags_common: ["--onefile", "--clean", "--noconfirm", "--collect-all", "playwright"]
    pyinstaller_flags_windows: ["--noconsole"]
    pyinstaller_flags_macos_signed: ["--codesign-identity", "$APPLE_SIGNING_IDENTITY", "--osx-entitlements-file", "src-tauri/Entitlements.plist"]
    zero_browser_fallback_ux:
      desc: "If browser auto-discovery finds zero installed Chromium browsers, show calm inline banner in BootLoadingScreen & CapabilitiesScreen: 'No Chromium browser detected — [Install Managed Browser (~140 MB)] or [Select Browser Path]'."

# ==============================================================================
# IPC, STORAGE, SERVERS & AI SECURITY CONTRACTS
# ==============================================================================
ipc_contract:
  transport: "NDJSON over stdin (Rust->Python commands) and stdout (Python->Rust events)"
  stderr_policy: "Internal sidecar logs ONLY; never parsed as protocol frames"
  envelope_v1:
    required_fields:
      v: { type: integer, const: 1 }
      id: { type: string, format: uuid }
      type: { enum: [ready, progress, log, network, exception, screenshot, page_state, memory_delta, error, done] }
      ts: { type: integer, unit: unix_ms }
      run_id: { type: string }
      payload: { type: object }
  commands_rust_to_python:
    - { cmd: healthcheck, args: [] }
    - { cmd: discover_browsers, args: [] }
    - { cmd: start_url_run, args: [run_id, url, auth_profile_path, browser_path, viewport] }
    - { cmd: attach_live_browser, args: [run_id, cdp_endpoint, ring_seconds] }
    - { cmd: inspect_page_state, args: [run_id, selector_or_expr] }
    - { cmd: capture_memory_delta, args: [run_id, label] }
    - { cmd: cancel_run, args: [run_id] }
    - { cmd: shutdown, args: [] }
  backpressure:
    rust_ring_buffer_max_entries: 100000
    sqlite_flush_interval_ms: 300
    sqlite_flush_batch_size: 500
    ui_emit_throttle_ms: 100 # max 10 FPS batched push to React 19
    cli_healthcheck_flag: "--healthcheck" # exits 0 with {"status":"ok","v":1}

storage_sqlite:
  owner: "crates/anexo-core ONLY (single-writer)"
  path_resolver: "app.path().app_data_dir()/anexo.db"
  artifacts_dir: "app.path().app_data_dir()/artifacts/<run_id>/" # PNG/HAR/.debugpack on disk; NEVER SQLite BLOBs
  pragmas_on_open:
    - "PRAGMA journal_mode = WAL;"
    - "PRAGMA synchronous = NORMAL;"
    - "PRAGMA foreign_keys = ON;"
    - "PRAGMA busy_timeout = 5000;"
  pragmas_on_shutdown:
    - "PRAGMA optimize;"
  retention_policy:
    default_raw_log_days: 30
    configurable_in_settings: true
    prune_on_startup: true
  tables:
    projects: "id TEXT PK, name TEXT, domain_type TEXT, repo_root TEXT, sourcemap_map_json TEXT, redaction_rules_json TEXT, created_at INT"
    runs: "id TEXT PK, project_id TEXT FK, domain_type TEXT, mode TEXT, target TEXT, status TEXT, started_at INT, finished_at INT, summary_json TEXT"
    logs: "id INT PK, run_id TEXT FK, ts INT, level TEXT, source TEXT, cluster_id TEXT, trace_id TEXT, message TEXT, meta_json TEXT"
    logs_fts: "VIRTUAL TABLE USING fts5(message, content='logs', content_rowid='id')"
    clusters: "id TEXT PK, run_id TEXT FK, template TEXT, count INT, first_ts INT, last_ts INT, anomaly_score REAL"
    process_metrics: "id INT PK, run_id TEXT FK, ts INT, pid INT, cpu_pct REAL, rss_bytes INT, threads INT, open_fds INT"
    findings: "id TEXT PK, run_id TEXT FK, severity TEXT, category TEXT, title TEXT, summary TEXT, location TEXT, cluster_id TEXT, evidence_json TEXT, screenshot_path TEXT, is_regression INT, git_commit TEXT"
    ai_audit_log: "id TEXT PK, ts INT, provider TEXT, model TEXT, redacted_payload_sha256 TEXT, action_type TEXT, approval_status TEXT, checkpoint_ref TEXT"

local_servers:
  otlp_http:
    bind: "127.0.0.1:4318"
    routes: ["/v1/logs", "/v1/traces"]
    correlation_header: "traceparent"
  mcp_server:
    streamable_http_bind: "127.0.0.1:4319"
    streamable_http_path: "/mcp"
    stdio_bridge_cmd: "anexo-cli mcp" # stdout strictly JSON-RPC; logs to stderr ONLY
    exposed_read_only_tools:
      - query_logs
      - get_stack_trace
      - get_findings
      - get_process_metrics
      - measure_memory_delta
      - inspect_page_state
      - read_source
      - git_blame_recent
      - get_root_cause_chain

ai_sandbox_and_security:
  offline_default: true # zero-key heuristic fix packs for web + native software errors
  byok_providers: [anthropic, gemini, openai, openrouter, ollama, openai_compatible]
  secret_storage: "OS Keychain via Rust keyring crate (Windows Credential Manager / macOS Keychain)"
  pii_redaction:
    mandatory_before_egress: true
    ui_payload_preview_required: true
    builtin_patterns: [jwt, bearer, api_keys, aws_keys, email, ipv4, credit_card, cookies, auth_headers, db_connection_strings]
    custom_project_regex_supported: true
  tool_permissions:
    auto_allowed_read_only:
      - query_logs
      - get_stack_trace
      - get_process_metrics
      - measure_memory_delta
      - inspect_page_state
      - read_source
      - git_blame_recent
    human_approval_required_write:
      - create_workspace_checkpoint
      - apply_patch_diff
      - send_incident_webhook
  repro_and_remote_handoff:
    local_exports_always_available: [redacted_curl, playwright_spec_ts, har, github_linear_issue_md, pdf_report, standalone_html, debugpack_zip]
    opt_in_incident_delivery:
      mode: "dormant_by_default_rust_only_egress" # strictly user-triggered + PII redacted; credentials stored in OS Keychain via keyring
      adapters:
        slack:
          protocol: "incoming_webhook_post"
          payload: "block_kit_json"
          secret_store: "keyring"
        microsoft_teams:
          protocol: "teams_workflows_webhook_post" # Power Automate Workflows app (Office 365 Connectors retired May 2026)
          payload: "adaptive_card_json"
          max_payload_bytes: 28672 # 28 KB hard Teams Workflows limit; auto-truncate/summarize before POST
          formatting: "markdown_only_no_html" # TextBlock / Fact.Title / Fact.Value Markdown only
          rate_limit: "4_req_per_sec_exponential_backoff_on_429"
          secret_store: "keyring"
        linear:
          protocol: "graphql_api_issueCreate"
          endpoint: "https://api.linear.app/graphql"
          method: "POST"
          auth_header: "Authorization: <lin_api_key>" # CRITICAL: Personal API Key uses NO 'Bearer ' prefix
          required_inputs: ["teamId (discover via teams { nodes { id name } })", "title", "description"]
          error_handling: "inspect_graphql_errors_array_even_on_http_200"
          secret_store: "keyring"
        github_issues:
          protocol: "rest_api_create_issue"
          endpoint: "https://api.github.com/repos/{owner}/{repo}/issues"
          headers: ["Authorization: Bearer <fine_grained_pat>", "Accept: application/vnd.github+json", "X-GitHub-Api-Version: 2026-03-10"]
          required_permission: "Issues repository permission (write)"
          secret_store: "keyring"
    debugpack_import_limits:
      reject_path_traversal: true
      max_uncompressed_bytes: 262144000 # 250 MB
      max_files: 5000
      sanitize_html_markdown: true
      forbid_dangerously_set_inner_html: true

# ==============================================================================
# 8-SCREEN UI ARCHITECTURE (Obsidian Precision — See DESIGN_SYSTEM.md)
# ==============================================================================
ui_architecture:
  theme_name: "Obsidian Precision"
  startup_window_bg: "#0B0D10"
  fonts_bundled_offline: { sans: "Geist", mono: "JetBrains Mono" }
  omni_target_modes: [web_url, live_browser_attach, software_process_or_pid, log_file_or_otlp]
  screens:
    - { id: screen_0, file: src/screens/BootLoadingScreen.tsx, role: "Real startup handshake + zero-browser guided fallback + sidecar retry/Rust-only mode" }
    - { id: screen_1, file: src/screens/LaunchpadScreen.tsx, role: "Broad Home Hub: 4-mode Omni Runner (Web/Attach/Software/Logs), Quick Workflows, Start Report, Recent Sessions" }
    - { id: screen_2, file: src/components/layout/AppShell.tsx, role: "44px OS-aware TitleBar + 56px IconRail + 26px StatusBar + Live 4-Stage Capture Banner" }
    - { id: screen_3, file: src/screens/DiagnosticsScreen.tsx, role: "Resizable Findings Feed + Slide-in Inspector (Overview, Evidence/Stack, AI Fix & Diff, Export)" }
    - { id: screen_4, file: src/screens/TelemetryScreen.tsx, role: "100k Virtual Logs + EWMA Sparkline, Drain Clusters, Waterfall, Software CPU/RAM Monitor, Regression Diff" }
    - { id: screen_5, file: src/screens/ReportStudioScreen.tsx, role: "Start Report 2-col Builder + Live Preview + Local Exports (PDF/HTML/MD/Issues/.debugpack) + Opt-in Delivery (Slack Block Kit, Teams Workflows Adaptive Card <=28KB, Linear GraphQL issueCreate, GitHub Issues REST)" }
    - { id: screen_6, file: src/screens/CapabilitiesScreen.tsx, role: "Broad Bento Hub: MCP, Live Attach, Software PID/Process, Log Watcher, OTLP, Heuristics, BYOK, PII, CLI" }
    - { id: screen_7, file: src/screens/AboutCreatorScreen.tsx, role: "Anexo - Debug Agent, Md Zahid / Fyntirix, Host Arch Pill, Copy Diagnostics, Signed Updater" }

# ==============================================================================
# EXECUTION MILESTONES (Strict Sequential Order — Tracked in anexo-state.json)
# ==============================================================================
milestones:
  - id: M0
    name: "Repo Rebrand, Workspace Scaffold, Rust OS Window Chrome & CI/CD Workflows"
    deliverables: [AGENTS.md, anexo-contracts.yaml, anexo-state.json, src-tauri/tauri.conf.json, src-tauri/capabilities/default.json, src-tauri/Entitlements.plist, src-tauri/src/window_chrome.rs, .github/workflows/ci.yml, .github/workflows/release-desktop.yml]
    gate_cmd: "npm run typecheck && cargo check --workspace --manifest-path src-tauri/Cargo.toml"
  - id: M1
    name: "Rust Core Engine (Ring Buffer, Drain, EWMA, SQLite 0.44 WAL/FTS5, Keyring, fix-path-env)"
    deliverables: [crates/anexo-core, crates/anexo-cli]
    gate_cmd: "cargo test --workspace --manifest-path src-tauri/Cargo.toml"
  - id: M2
    name: "Python Sidecar + NDJSON v1 Supervisor + Win32/POSIX Process-Tree Cleanup + Browser Discovery"
    deliverables: [sidecar/main.py, crates/anexo-core/src/supervisor]
    gate_cmd: "pytest sidecar/tests -q && cargo test --workspace --manifest-path src-tauri/Cargo.toml"
  - id: M3
    name: "3-Domain Capture (URL Audit, Auth Profiles, Live Browser Attach, Software Process/PID sysinfo, Log File Watcher, OTLP :4318, API Probe)"
    deliverables: [sidecar/capture, crates/anexo-core/src/otlp, crates/anexo-core/src/process_runner, crates/anexo-core/src/pid_monitor, crates/anexo-core/src/log_watcher]
    gate_cmd: "pytest sidecar/tests -q && cargo test --workspace --manifest-path src-tauri/Cargo.toml"
  - id: M4
    name: "Multi-Language Stack Parser, JS Sourcemap Symbolication, Framework/Software Heuristics, Git Blame & Repro Exports"
    deliverables: [crates/anexo-core/src/stack_parser, crates/anexo-core/src/symbolicate, crates/anexo-core/src/repro, crates/anexo-core/src/git_corr]
    gate_cmd: "cargo test --workspace --manifest-path src-tauri/Cargo.toml"
  - id: M5
    name: "Agentic AI Sandbox, Redaction Gate, BYOK Streaming, Checkpoints & MCP Server (rmcp v3 Streamable HTTP + stdio)"
    deliverables: [crates/anexo-core/src/ai, crates/anexo-core/src/mcp]
    gate_cmd: "cargo clippy --workspace --all-targets --manifest-path src-tauri/Cargo.toml -- -D warnings && cargo test --workspace --manifest-path src-tauri/Cargo.toml"
  - id: M6
    name: "Obsidian Precision Frontend (Screens 0-7, Tailwind v4, Base UI, Resizable v4, Virtualizer, CodeMirror Diff)"
    deliverables: [src/styles/tokens.css, src/screens/*, src/components/*]
    gate_cmd: "npm run typecheck && npm run lint && npm run test && npm run build"
  - id: M7
    name: "Report Studio, Safe .debugpack Import/Export, GitHub README & 4-Platform Release Readiness"
    deliverables: [crates/anexo-core/src/debugpack, src/screens/ReportStudioScreen.tsx, README.md, docs/assets/hero.svg]
    gate_cmd: "npm run build && pytest sidecar/tests -q && cargo test --workspace --manifest-path src-tauri/Cargo.toml"

upgrade_migration:
  mode: "in_place_update" # NEVER greenfield wipe
  git_safety:
    pre_upgrade_tag: "pre-anexo-upgrade"
    upgrade_branch: "upgrade/anexo-debug-agent"
    inventory_doc: "docs/upgrade-inventory.md"
  versioning:
    rule: "Read current version from existing repo (e.g., 0.8.x) and bump monotonically (e.g., 0.9.0 or 1.0.0) across package.json, src-tauri/tauri.conf.json, and src-tauri/Cargo.toml."
  existing_code_policy:
    reuse_and_refactor: "Keep and upgrade working capture, diagnostics, and test modules in place."
    remove_deprecated: "Cleanly remove SEO, GEO, font, and marketing audit modules/routes/UI tabs (separate repo later)."
    preserve_fallback: "Keep PySide6 Qt v0.8 directory untouched until M7 Tauri parity is verified."
  user_data_and_updater_continuity:
    sqlite_migration:
      backup_before_migrate: true # copy existing DB to <db>.pre-anexo.bak before ALTER/CREATE
      engine: "rusqlite_migration 2.9.0"
      preserve_existing_data: [projects, runs, findings, settings]
    legacy_app_data_dir_import:
      desc: "On first boot, if com.fyntirix.anexo DB is absent but legacy debug-agent-ai app_data_dir exists, copy & migrate DB/artifacts/auth profiles non-destructively."
    legacy_keychain_fallback:
      desc: "If BYOK key is absent under com.fyntirix.anexo, check legacy debug-agent-ai Keychain service and migrate transparently."
    installer_upgrade_note:
      desc: "If prior Tauri releases were already distributed to users under an existing bundle identifier, verify whether to keep that identifier for seamless NSIS/DMG/updater replacement or ship a guided migration notice."

legacy_and_presentation:
  pyside6_v08_fallback:
    preserve_until_milestone: "M7"
    rule: "Do NOT delete or overwrite existing PySide6 Qt v0.8 fallback files until M6/M7 achieves verified Tauri 2 feature parity."
  github_readme:
    style: "Big-company minimalist showcase (animated SVG hero banner, dark/light safe, concise above-the-fold layout)"
    assets: ["docs/assets/hero.svg"]
    badges: ["CI status", "Latest Release", "Platforms (Windows | macOS Silicon & Intel | Linux)", "License"]
    sections: ["Animated Hero + One-Line Value Prop", "Download Matrix (4 Platforms)", "3-Domain Capabilities (Websites, Web Apps, Softwares)", "Quick Start & MCP/OTLP Snippets", "Prominent Release Notes Link"]
````

---

## FILE 3: `anexo-state.json`

````json
{
  "schema_version": 1,
  "product": "Anexo - Debug Agent",
  "mode": "in_place_upgrade",
  "pre_upgrade_inventory_complete": false,
  "active_milestone": "M0",
  "consecutive_failures": 0,
  "max_retries_before_stop": 3,
  "blocked_reason": null,
  "milestones": {
    "M0": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M1": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M2": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M3": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M4": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M5": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M6": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    },
    "M7": {
      "status": "pending",
      "verified_at": null,
      "notes": ""
    }
  }
}
````

---

## FILE 4: `DESIGN_SYSTEM.md`

````markdown
# `Anexo - Debug Agent` — Complete UI/UX Architecture & Design System

> **Target Stack:** Tauri 2 (`2.13+`) + React `>=19.3.1` + TypeScript + Vite + Tailwind CSS v4 + shadcn/ui (Base UI)
> **Platforms:** Windows (x64, WebView2), macOS Apple Silicon (ARM64, WKWebView), macOS Intel (x64, WKWebView), Linux (x64)
> **Visual Identity:** **Obsidian Precision** — calm, broad, spacious dark-mode craftsmanship inspired by Linear, Zed, Raycast, and Proxyman.

---

## 1. Design Philosophy: Broad, Calm & Non-Programmatic

1. **Broad & Breathing Canvas:** Generous spacing (`20px-28px` outer canvas padding, `16px-20px` card interiors, `12px` minimum gaps). Never stack four sidebars side-by-side. Keep the active surface wide and open; reveal deep technical details progressively when clicked.
2. **Human-First Language, Engineer-Grade Proof:** Every finding leads with a clear, readable title and plain-English impact summary before revealing raw stack traces, headers, or JSON payloads.
3. **Calm Dark Luminance (No `#000000`, No `#FFFFFF`, No Neon):** Depth comes from stepped dark obsidian surfaces (`#0B0D10` -> `#111419` -> `#171B22` -> `#1D222B`) and hairline `1px` borders.
4. **Trust-First Agentic UX (No Floating Chatbots):** AI lives directly inside Findings, Stack Traces, and Report Studio with visible step plans, inspectable redacted payload previews, inline diffs, 1-click workspace checkpoints/undo, and an always-visible **Stop** control.

---

## 2. Application Architecture: 8-Screen Flow

```text
[Screen 0: Boot & Loading Panel]  (Real startup handshake, zero artificial timer)
        |
        v
[Screen 1: Launchpad / Home Hub]  (4-Mode Omni Runner: Website, Live Attach, Software/PID, Logs/OTLP + Start Report)
        |
        +--> [Screen 2: Persistent Desktop Shell & Live Run Canvas] (TitleBar + IconRail + StatusBar + 4-Stage Capture)
        |           |
        |           +--> [Screen 3: Main Diagnostic Panel]  (Resizable Findings Feed + Slide-in Root-Cause Inspector)
        |           +--> [Screen 4: Telemetry Studio]       (100k Virtual Logs, Drain Clusters, Waterfall, CPU/RAM PID Monitor)
        |
        +--> [Screen 5: Report Studio ("Start Report")]     (2-Col Visual Builder + Live Preview + PDF/HTML/MD/.debugpack)
        +--> [Screen 6: Capabilities & Integrations Hub]    (Broad Bento Cards: MCP, Live Attach, Software PID, OTLP, BYOK, PII)
        +--> [Screen 7: About & Creator Panel]              (Anexo - Debug Agent, Md Zahid / Fyntirix, Host Arch, Updates)
```

### Screen 0 — Boot & Loading Panel (`src/screens/BootLoadingScreen.tsx`)
- Seamless `#0B0D10` background matching `tauri.conf.json` and `index.html` (zero white flash).
- Geometric `Anexo` mark (`44px`), title `Anexo - Debug Agent`, sleek `240px x 2px` progress bar, and honest live Rust startup status lines (`Rust core -> SQLite WAL/FTS5 -> Python sidecar -> OTLP :4318 & MCP :4319`).
- Inline recovery card if Python sidecar fails (`[Retry Sidecar]` / `[Continue in Rust-Only Software & Log Mode]`).
- Guided zero-browser banner if no Chromium browser is installed (`[Install Managed Browser (~140 MB)]` or `[Select Browser Path]`).
- Respects `prefers-reduced-motion: reduce`.

### Screen 1 — First Screen: Workspace Launchpad (`src/screens/LaunchpadScreen.tsx`)
- Centered Hero Command Card (`max-w-[880px]`): workspace selector + **4-Mode Omni Target Bar**:
  1. `Web URL` (Website / Web App audit + Auth Profile picker)
  2. `Live Browser Attach` (CDP rolling 60s capture on Chrome/Edge/Brave/Arc)
  3. `Software / PID` (Launch local command or attach to any running software PID)
  4. `Logs / OTLP` (Tail `.log`/`.jsonl` files or listen on `127.0.0.1:4318`)
- Primary steel-blue **`Start Session`** (`Cmd+Enter` / `Ctrl+Enter`) + prominent **`Start Report`** button.
- 4 Broad Quick-Workflow Cards (`Full Web App Audit`, `Live Interactive Attach`, `Debug Local Software / PID`, `Start an Engineering Report`).
- Recent Sessions strip (max 4 clean horizontal cards with severity pills, regression badge, `[Open]`, `[Report]`).

### Screen 2 — Second Screen: Persistent Desktop Shell & Live Run (`src/components/layout/AppShell.tsx`)
- **44px Integrated TitleBar:** macOS native traffic lights (`Overlay`, `76px` left inset) vs Windows custom right-aligned Minimize/Maximize/Close controls (`data-tauri-drag-region`). Center Omni Target Pill + live `[Stop]` button; right `[Start Report]` + `Cmd+K`/`Ctrl+K`.
- **56px Collapsible Icon Rail:** `Home`, `Diagnostics`, `Telemetry`, `Reports` | divider | `Capabilities` | bottom anchor `Settings`, `About`.
- **26px Precision Status Bar:** Engine dot (`Rust + Python Ready`), `OTLP :4318`, `MCP :4319`, Ring Buffer (`18.4k/100k`), active AI engine, shortcut hint.
- **Active Run Banner:** 4-stage pipeline (`Connect & Capture -> Drain Cluster -> EWMA Anomaly -> Root-Cause Link`), 4 `tabular-nums` live counters, and immediate **`Stop & Inspect Partial Results`**.

### Screen 3 — Main Diagnostic Panel (`src/screens/DiagnosticsScreen.tsx`)
- Built with `react-resizable-panels` v4 (`<Group>`, `<Panel>`, `<Separator>`).
- **Left Pane (Prioritized Findings Feed):** Single-row severity filter pills + instant FTS5 search + spacious Finding Cards (`14px 16px` padding, `2px` left semantic bar, human-readable title, exact `file:line` or route in `JetBrains Mono`, interactive root-cause chain `EWMA Spike -> Drain Cluster -> Stack Frame -> Screenshot`).
- **Right Pane (Contextual Diagnostic Inspector — Progressive Disclosure):** Hidden until a finding is clicked; slides open (`42%-48%` width) with 4 tabs:
  1. `Overview`: Plain-English summary, Visual Error Screenshot lightbox (web) or CPU/RAM crash chart (software), Shiki syntax-highlighted code snippet, Page/Process State snapshot, recent Git commit correlation (`Likely introduced in commit...`).
  2. `Evidence & Stack`: Multi-language or source-mapped stack trace (app frames highlighted, vendor frames collapsed) + linked timeline events.
  3. `AI Fix & Diff`: Offline Heuristic Fix Pack (zero API key) + BYOK Deep Analysis toggle, mandatory expandable **`Preview Redacted Payload`** privacy gate, inline CodeMirror 6 unified diff, `[Create Checkpoint]` -> `[Approve & Apply Patch]` -> 1-click `[Rollback]`.
  4. `Export` (also pinned at footer): `[Copy cURL]` · `[Playwright .spec.ts]` · `[Download HAR]` · `[Copy Issue MD]`.

### Screen 4 — Telemetry Studio (`src/screens/TelemetryScreen.tsx`)
- Tabs: `Log Stream (100k Buffer)` · `Drain Pattern Clusters` · `Slowest-Things Waterfall` · `Software CPU & Memory (PID)` · `Regression Compare`.
- Virtualized at 60 FPS with `@tanstack/react-virtual`; clickable EWMA anomaly sparkline jumps directly to anomaly timestamps.

### Screen 5 — Report Studio (`src/screens/ReportStudioScreen.tsx`)
- Broad 2-column visual report builder (`380px` config left + fluid live sanitized preview right).
- Toggle findings, screenshots, code snippets, fix diffs, and strict PII redaction (ON by default).
- **Always-Available Local Exports:** **PDF**, **Standalone HTML**, **Markdown (`.md`)**, **GitHub/Linear Issue Pack**, and **Re-importable `.debugpack` bundle**.
- **Opt-In Remote Delivery Drawer (Dormant by Default, Rust-Only Egress, PII-Redacted, Keychain-Backed):**
  - **Slack:** Incoming Webhook URL -> Block Kit JSON summary.
  - **Microsoft Teams:** Teams Workflows Webhook URL -> Adaptive Card JSON with live `<= 28 KB` payload meter & Markdown-only formatting (never retired Office 365 Connectors).
  - **Linear:** Personal API Key (`Authorization: lin_api_...`, no `Bearer` prefix) + cached Team selector (`teamId`) -> GraphQL `issueCreate` mutation.
  - **GitHub Issues:** Fine-Grained PAT (`Issues: write`) + `owner/repo` input -> REST API (`X-GitHub-Api-Version: 2026-03-10`).

### Screen 6 — Capabilities & Feature Center (`src/screens/CapabilitiesScreen.tsx`)
- Broad bento-card gallery with live status dots and 1-click actions:
  - **Local MCP Server (`127.0.0.1:4319/mcp` + `anexo-cli mcp`):** 1-click Cursor / Claude Code JSON config copy.
  - **Live Browser Attach:** Auto-detected Chrome/Edge/Brave/Arc + launch button.
  - **Software Process & PID Debugger:** Attach to running apps or configure local command presets.
  - **Universal Log File Watcher & Local OTLP (`:4318`):** Copyable `OTEL_EXPORTER_OTLP_ENDPOINT` snippet + drag-drop `.log`/`.jsonl` watcher.
  - **Offline Heuristic Engine & BYOK Keychain Vault:** Manage models via OS Keychain.
  - **Privacy & PII Shield:** Custom project regex rules + Local AI Audit Log viewer.
  - **Auth & Session Profiles** and **Headless CI CLI (`anexo-cli`)**.

### Screen 7 — About & Creator Panel (`src/screens/AboutCreatorScreen.tsx`)
- Centered `720px` Hero Card: `Anexo - Debug Agent` mark, version pill, live host architecture badge (`macOS Apple Silicon`, `macOS Intel`, `Windows x64`, `Linux x64`).
- Creator Card: **Created by Md Zahid** · **Fyntirix**, mission statement, GitHub / Release Notes / Bug Report links.
- System Transparency Card: Tauri, Rust Core, Python Sidecar, SQLite WAL/FTS5, and WebView versions + **`Copy Diagnostic Info`**.
- Footer: **`Check for Updates`** (signed `latest.json` updater) + Open-Source Licenses.

---

## 3. Typography & Component Stack Rules
- **Offline Bundled Fonts (`src/assets/fonts/`):** `Geist` (UI chrome: `13px` body, `13.5px` card titles, `15px` headings, `24px` hero) + `JetBrains Mono` (`12px-12.5px` logs, stack traces, diffs, commands).
- **Mandatory CSS:** `font-variant-numeric: tabular-nums` on every timestamp, HTTP status, latency, CPU/RAM readout, and counter.
- **UI Packages:** Tailwind CSS v4 (`src/styles/tokens.css`), `shadcn/ui` (Base UI), `react-resizable-panels >=4.27.0` (`Group`, `Panel`, `Separator`), `cmdk >=1.1.1` (inline `<Command>` inside Base UI `<Dialog>`), `@tanstack/react-virtual`, `@tanstack/react-table`, `shiki`, `@codemirror/view`, `@codemirror/merge`, `lucide-react` (`strokeWidth={1.5}`), `sonner`.
- **Cross-Platform Polish:** Unified `6px` transparent-track dark scrollbars (`src/styles/scrollbars.css`), OS-aware `Cmd` vs `Ctrl` helper (`src/lib/platform.ts`), `-webkit-font-smoothing: antialiased` on macOS only.

---

## 4. Frontend Directory Map (`src/`)
```text
src/
├── assets/fonts/                   # Geist.woff2 & JetBrainsMono.woff2 (offline-safe)
├── styles/
│   ├── tokens.css                  # Obsidian Precision Tailwind v4 @theme inline
│   └── scrollbars.css              # Unified thin dark scrollbars (WebView2 & WKWebView)
├── lib/
│   ├── backend.ts                  # Typed Tauri invoke() & throttled event listeners (Zod)
│   ├── platform.ts                 # macOS vs Windows detection & Cmd/Ctrl formatter
│   └── actions.ts                  # Unified shortcut & Cmd+K registry
├── components/
│   ├── ui/                         # shadcn/ui (Base UI) primitives (React 19 native refs)
│   ├── layout/                     # AppShell, TitleBar, IconRail, StatusBar, CommandPalette
│   ├── diagnostics/                # FindingCard, DiagnosticInspector, RootCauseChain, AiFixTrustCard, ReproExportBar
│   └── telemetry/                  # VirtualLogViewer, DrainClusterGrid, WaterfallTimeline, ProcessMetricsChart
└── screens/
    ├── BootLoadingScreen.tsx       # Screen 0
    ├── LaunchpadScreen.tsx         # Screen 1
    ├── ActiveRunBanner.tsx         # Screen 2 overlay
    ├── DiagnosticsScreen.tsx       # Screen 3
    ├── TelemetryScreen.tsx         # Screen 4
    ├── ReportStudioScreen.tsx      # Screen 5
    ├── CapabilitiesScreen.tsx      # Screen 6
    └── AboutCreatorScreen.tsx      # Screen 7
```
````

---

## FILE 5: `src-tauri/tauri.conf.json`

````json
{
  "$schema": "https://schema.tauri.app/config/2",
  "productName": "Anexo - Debug Agent",
  "version": "1.0.0",
  "identifier": "com.fyntirix.anexo",
  "build": {
    "beforeDevCommand": "npm run dev",
    "devUrl": "http://localhost:1420",
    "beforeBuildCommand": "npm run build",
    "frontendDist": "../dist"
  },
  "app": {
    "windows": [
      {
        "label": "main",
        "title": "Anexo - Debug Agent",
        "width": 1360,
        "height": 860,
        "minWidth": 1024,
        "minHeight": 680,
        "center": true,
        "resizable": true,
        "backgroundColor": "#0B0D10"
      }
    ],
    "security": {
      "csp": "default-src 'self'; img-src 'self' asset: https://asset.localhost data:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; connect-src 'self' http://127.0.0.1:4318 http://127.0.0.1:4319"
    }
  },
  "bundle": {
    "active": true,
    "targets": "all",
    "createUpdaterArtifacts": true,
    "externalBin": [
      "binaries/anexo-sidecar"
    ],
    "icon": [
      "icons/32x32.png",
      "icons/128x128.png",
      "icons/128x128@2x.png",
      "icons/icon.icns",
      "icons/icon.ico"
    ],
    "macOS": {
      "entitlements": "Entitlements.plist",
      "minimumSystemVersion": "12.0"
    },
    "windows": {
      "webviewInstallMode": {
        "type": "downloadBootstrapper"
      }
    }
  },
  "plugins": {
    "updater": {
      "pubkey": "REPLACE_WITH_TAURI_SIGNING_PUBLIC_KEY",
      "endpoints": [
        "https://github.com/OWNER/anexo-debug-agent/releases/latest/download/latest.json"
      ]
    }
  }
}
````

---

## FILE 6: `src-tauri/capabilities/default.json`

````json
{
  "$schema": "../gen/schemas/desktop-schema.json",
  "identifier": "default",
  "description": "Least-privilege capabilities for Anexo - Debug Agent (sidecar is Rust-only, NEVER exposed to WebView)",
  "windows": [
    "main"
  ],
  "permissions": [
    "core:default",
    "core:window:allow-start-dragging",
    "core:window:allow-minimize",
    "core:window:allow-toggle-maximize",
    "core:window:allow-close",
    "core:window:allow-is-maximized",
    "dialog:allow-open",
    "dialog:allow-save",
    "updater:default"
  ]
}
````

---

## FILE 7: `src-tauri/Entitlements.plist`

````xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <!-- Required by WKWebView JavaScriptCore JIT and bundled Python runtime -->
  <key>com.apple.security.cs.allow-jit</key>
  <true/>

  <!-- Required for PyInstaller onefile bootstrap & native Python extensions under Hardened Runtime -->
  <key>com.apple.security.cs.allow-unsigned-executable-memory</key>
  <true/>

  <!-- Allows loading bundled third-party Python C-extension libraries inside the notarized .app -->
  <key>com.apple.security.cs.disable-library-validation</key>
  <true/>

  <!-- Outbound traffic: target apps, CDP browser attach, BYOK LLM APIs, Ollama, updater -->
  <key>com.apple.security.network.client</key>
  <true/>

  <!-- Localhost servers: OTLP receiver (127.0.0.1:4318) & Local MCP server (127.0.0.1:4319) -->
  <key>com.apple.security.network.server</key>
  <true/>
</dict>
</plist>
````

---

## FILE 8: `src-tauri/src/window_chrome.rs`

````rust
//! OS-specific window chrome configured in Rust setup() to avoid RFC 7396
//! `app.windows` array wipeouts across Tauri platform JSON config files.

use tauri::{App, Manager};

pub fn apply_platform_window_chrome(app: &App) -> tauri::Result<()> {
    let Some(window) = app.get_webview_window("main") else {
        return Ok(());
    };

    #[cfg(target_os = "macos")]
    {
        use tauri::{LogicalPosition, TitleBarStyle};
        window.set_decorations(true)?;
        window.set_title_bar_style(TitleBarStyle::Overlay)?;
        window.set_title("")?;
        let _ = window.set_traffic_light_position(LogicalPosition::new(16.0, 18.0));
    }

    #[cfg(target_os = "windows")]
    {
        window.set_decorations(false)?;
    }

    #[cfg(target_os = "linux")]
    {
        window.set_decorations(true)?;
    }

    Ok(())
}
````

---

## FILE 9: `src/styles/tokens.css`

````css
@import "tailwindcss";
@import "tw-animate-css";

:root {
  color-scheme: dark;

  /* Surface Elevation Ladder (Obsidian Neutral-Cool) */
  --bg-canvas:         #0B0D10;
  --bg-surface:        #111419;
  --bg-elevated:       #171B22;
  --bg-overlay:        #1D222B;
  --bg-hover:          rgba(255, 255, 255, 0.045);
  --bg-selected:       rgba(94, 158, 255, 0.12);

  /* Hairline Borders */
  --border-subtle:     rgba(255, 255, 255, 0.06);
  --border-default:    rgba(255, 255, 255, 0.10);
  --border-strong:     rgba(255, 255, 255, 0.18);

  /* Text Hierarchy (No harsh #FFFFFF glare) */
  --text-primary:      #E6E9EF;
  --text-secondary:    #9BA3B0;
  --text-muted:        #636B78;

  /* Calm Technical Steel-Blue Accent */
  --accent-primary:    #5E9EFF;
  --accent-hover:      #7AB0FF;
  --accent-muted:      rgba(94, 158, 255, 0.14);
  --accent-foreground: #08111F;

  /* Desaturated Semantic Status Colors */
  --sev-critical:      #F2727D;
  --sev-critical-bg:   rgba(242, 114, 125, 0.12);
  --sev-warn:          #E5B567;
  --sev-warn-bg:       rgba(229, 181, 103, 0.12);
  --sev-ok:            #6BC99A;
  --sev-ok-bg:         rgba(107, 201, 154, 0.12);
  --sev-info:          #78B7F5;
  --sev-info-bg:       rgba(120, 183, 245, 0.12);

  /* Restrained AI Accent (NO neon gradients) */
  --ai-accent:         #A594F9;
  --ai-bg:             rgba(165, 148, 249, 0.09);

  /* Radius & Elevation */
  --radius-sm:         6px;
  --radius-md:         10px;
  --radius-lg:         14px;
  --shadow-overlay:    0 16px 40px rgba(0, 0, 0, 0.55), 0 0 0 1px var(--border-default);
}

@theme inline {
  --color-canvas:          var(--bg-canvas);
  --color-surface:         var(--bg-surface);
  --color-elevated:        var(--bg-elevated);
  --color-overlay:         var(--bg-overlay);
  --color-border-subtle:   var(--border-subtle);
  --color-border-default:  var(--border-default);
  --color-border-strong:   var(--border-strong);
  --color-text-primary:    var(--text-primary);
  --color-text-secondary:  var(--text-secondary);
  --color-text-muted:      var(--text-muted);
  --color-accent:          var(--accent-primary);
  --color-accent-hover:    var(--accent-hover);
  --color-critical:        var(--sev-critical);
  --color-warn:            var(--sev-warn);
  --color-ok:              var(--sev-ok);
  --color-info:            var(--sev-info);
  --color-ai:              var(--ai-accent);

  --font-sans: "Geist", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: "JetBrains Mono", "Geist Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
````

---

## FILE 10: `.github/workflows/ci.yml`

````yaml
# Fast CI pipeline for Anexo - Debug Agent (Runs on every push & PR on Ubuntu 22.04)
name: CI (Lint, Typecheck, Security Graph & Tests)

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

concurrency:
  group: ci-anexo-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

env:
  NODE_VERSION: '22'
  PYTHON_VERSION: '3.12'
  CARGO_TERM_COLOR: always
  PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD: '1'

jobs:
  frontend:
    name: Frontend (React 19 + TS + Vite)
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: npm
      - run: npm ci
      - run: npm run typecheck --if-present
      - run: npm run lint --if-present
      - run: npm run test --if-present
      - run: npm run build

  python-sidecar:
    name: Python Sidecar (Ruff + Pytest)
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: pip
          cache-dependency-path: sidecar/requirements*.txt
      - run: |
          python -m pip install --upgrade pip
          if [ -f sidecar/requirements.txt ]; then pip install -r sidecar/requirements.txt; fi
          if [ -f sidecar/requirements-dev.txt ]; then pip install -r sidecar/requirements-dev.txt; fi
          pip install ruff pytest
      - run: |
          if [ -d sidecar ]; then
            ruff check sidecar
            ruff format --check sidecar
          fi
      - run: |
          if [ -d sidecar/tests ]; then pytest sidecar/tests -q; fi

  rust-core:
    name: Rust Core & Tauri (fmt, clippy, rustls/chrono audit, test)
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - run: |
          sudo apt-get update
          sudo apt-get install -y \
            libwebkit2gtk-4.1-dev \
            libappindicator3-dev \
            librsvg2-dev \
            patchelf \
            pkg-config
      - uses: dtolnay/rust-toolchain@stable
        with:
          components: rustfmt, clippy
      - uses: swatinem/rust-cache@v2
        with:
          workspaces: |
            . -> target
            src-tauri -> target
      - name: Enforce rustls-only & chrono-free graph
        shell: bash
        run: |
          if cargo tree --manifest-path src-tauri/Cargo.toml -i openssl-sys >/dev/null 2>&1; then
            echo "::error::openssl-sys detected! Use pure-Rust rustls everywhere."
            exit 1
          fi
          if cargo tree --manifest-path src-tauri/Cargo.toml -i chrono >/dev/null 2>&1; then
            echo "::error::chrono detected! Keep rmcp default-features = false (RUSTSEC-2026-0543)."
            exit 1
          fi
      - run: cargo fmt --all --manifest-path src-tauri/Cargo.toml -- --check
      - run: cargo clippy --workspace --all-targets --manifest-path src-tauri/Cargo.toml -- -D warnings
      - run: cargo test --workspace --manifest-path src-tauri/Cargo.toml
````

---

## FILE 11: `.github/workflows/release-desktop.yml`

````yaml
# Verified Release Workflow (Dec 2026) for: Anexo - Debug Agent
# Targets: Windows x64, macOS Apple Silicon (ARM64), macOS Intel (x64), Linux x64 (Ubuntu 22.04)

name: Release Anexo - Debug Agent (Windows, macOS Silicon & Intel, Linux)

on:
  push:
    tags:
      - 'v*.*.*'
  workflow_dispatch:
    inputs:
      release_draft:
        description: 'Create/target Draft release (set false when re-uploading to an already-published release)'
        required: false
        default: true
        type: boolean
      prerelease:
        description: 'Mark GitHub Release as Pre-release'
        required: false
        default: false
        type: boolean

concurrency:
  group: release-anexo-${{ github.ref }}
  cancel-in-progress: false

permissions:
  contents: write

env:
  PYTHON_VERSION: '3.12'
  NODE_VERSION: '22'
  CARGO_TERM_COLOR: always
  PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD: '1'

jobs:
  preflight:
    name: Pre-flight Checks, Version Sync & Security Audit
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      - name: Verify version consistency on tag push
        if: startsWith(github.ref, 'refs/tags/v')
        shell: bash
        run: |
          set -euo pipefail
          TAG_VERSION="${GITHUB_REF_NAME#v}"
          PKG_VERSION="$(node -p "require('./package.json').version")"
          TAURI_VERSION="$(node -p "require('./src-tauri/tauri.conf.json').version")"
          CARGO_VERSION="$(awk -F'"' '/^version *=/{print $2; exit}' src-tauri/Cargo.toml)"
          if [[ "$TAG_VERSION" != "$PKG_VERSION" || "$TAG_VERSION" != "$TAURI_VERSION" || "$TAG_VERSION" != "$CARGO_VERSION" ]]; then
            echo "::error::Version mismatch across tag, package.json, tauri.conf.json, and Cargo.toml."
            exit 1
          fi
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: npm
      - run: |
          npm ci
          npm run typecheck --if-present
          npm run lint --if-present
          npm run test --if-present
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: pip
          cache-dependency-path: sidecar/requirements*.txt
      - run: |
          python -m pip install --upgrade pip
          if [ -f sidecar/requirements.txt ]; then pip install -r sidecar/requirements.txt; fi
          if [ -f sidecar/requirements-dev.txt ]; then pip install -r sidecar/requirements-dev.txt; fi
          pip install ruff pytest
          if [ -d sidecar ]; then ruff check sidecar; fi
          if [ -d sidecar/tests ]; then pytest sidecar/tests -q; fi
      - uses: dtolnay/rust-toolchain@stable
        with:
          components: clippy
      - uses: swatinem/rust-cache@v2
        with:
          workspaces: |
            . -> target
            src-tauri -> target
      - run: |
          sudo apt-get update
          sudo apt-get install -y libwebkit2gtk-4.1-dev libappindicator3-dev librsvg2-dev patchelf pkg-config
      - name: Enforce rustls-only & chrono-free graph
        shell: bash
        run: |
          if cargo tree --manifest-path src-tauri/Cargo.toml -i openssl-sys >/dev/null 2>&1; then
            echo "::error::openssl-sys detected! Use pure-Rust rustls everywhere."
            exit 1
          fi
          if cargo tree --manifest-path src-tauri/Cargo.toml -i chrono >/dev/null 2>&1; then
            echo "::error::chrono detected! Keep rmcp default-features = false (RUSTSEC-2026-0543)."
            exit 1
          fi
      - run: |
          cargo clippy --workspace --all-targets --manifest-path src-tauri/Cargo.toml -- -D warnings
          cargo test --workspace --manifest-path src-tauri/Cargo.toml

  build-desktop:
    name: Build (${{ matrix.label }})
    needs: preflight
    runs-on: ${{ matrix.runner }}
    env:
      HAS_AZURE_SIGNING: ${{ secrets.AZURE_SIGNING_ENDPOINT != '' }}
      HAS_APPLE_SIGNING: ${{ secrets.APPLE_CERTIFICATE != '' && secrets.APPLE_SIGNING_IDENTITY != '' }}
    strategy:
      fail-fast: false
      matrix:
        include:
          - label: 'Windows x64'
            runner: windows-latest
            target: x86_64-pc-windows-msvc
            sidecar_ext: '.exe'
            args: '--target x86_64-pc-windows-msvc'
          - label: 'macOS Apple Silicon (ARM64)'
            runner: macos-latest
            target: aarch64-apple-darwin
            sidecar_ext: ''
            args: '--target aarch64-apple-darwin'
          - label: 'macOS Intel (x64)'
            runner: macos-15-intel
            target: x86_64-apple-darwin
            sidecar_ext: ''
            args: '--target x86_64-apple-darwin'
          - label: 'Linux x64 (Ubuntu 22.04)'
            runner: ubuntu-22.04
            target: x86_64-unknown-linux-gnu
            sidecar_ext: ''
            args: '--target x86_64-unknown-linux-gnu --bundles appimage,deb,rpm'

    steps:
      - uses: actions/checkout@v4
      - if: matrix.runner == 'ubuntu-22.04'
        run: |
          sudo apt-get update
          sudo apt-get install -y libwebkit2gtk-4.1-dev libappindicator3-dev librsvg2-dev patchelf xdg-utils pkg-config
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: npm
      - run: npm ci
      - uses: dtolnay/rust-toolchain@stable
        with:
          targets: ${{ matrix.target }}
      - uses: swatinem/rust-cache@v2
        with:
          workspaces: |
            . -> target
            src-tauri -> target
          prefix-key: v2-anexo-rust-${{ matrix.target }}
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: pip
          cache-dependency-path: sidecar/requirements*.txt
      - run: |
          python -m pip install --upgrade pip
          pip install -r sidecar/requirements.txt "pyinstaller>=6.11"

      - name: Import Apple Signing Certificate for PyInstaller (macOS only)
        if: runner.os == 'macOS' && env.HAS_APPLE_SIGNING == 'true'
        shell: bash
        env:
          APPLE_CERTIFICATE: ${{ secrets.APPLE_CERTIFICATE }}
          APPLE_CERTIFICATE_PASSWORD: ${{ secrets.APPLE_CERTIFICATE_PASSWORD }}
        run: |
          set -euo pipefail
          KEYCHAIN_PATH="$RUNNER_TEMP/anexo-signing.keychain-db"
          KEYCHAIN_PASS="$(openssl rand -base64 24)"
          CERT_PATH="$RUNNER_TEMP/cert.p12"
          echo "$APPLE_CERTIFICATE" | base64 --decode > "$CERT_PATH"
          security create-keychain -p "$KEYCHAIN_PASS" "$KEYCHAIN_PATH"
          security set-keychain-settings -lut 21600 "$KEYCHAIN_PATH"
          security unlock-keychain -p "$KEYCHAIN_PASS" "$KEYCHAIN_PATH"
          security import "$CERT_PATH" -P "$APPLE_CERTIFICATE_PASSWORD" -A -t cert -f pkcs12 -k "$KEYCHAIN_PATH"
          security set-key-partition-list -S apple-tool:,apple: -k "$KEYCHAIN_PASS" "$KEYCHAIN_PATH"
          security list-keychains -d user -s "$KEYCHAIN_PATH" login.keychain-db
          rm -f "$CERT_PATH"

      - name: Build native Python sidecar (macOS & Linux)
        if: runner.os != 'Windows'
        shell: bash
        env:
          APPLE_SIGNING_IDENTITY: ${{ secrets.APPLE_SIGNING_IDENTITY }}
        run: |
          set -euo pipefail
          mkdir -p src-tauri/binaries
          EXTRA_ARGS=()
          if [[ "${{ runner.os }}" == "macOS" && "${{ env.HAS_APPLE_SIGNING }}" == "true" ]]; then
            EXTRA_ARGS+=(--codesign-identity "$APPLE_SIGNING_IDENTITY" --osx-entitlements-file src-tauri/Entitlements.plist)
          fi
          pyinstaller \
            --onefile \
            --clean \
            --noconfirm \
            --collect-all playwright \
            --name "anexo-sidecar-${{ matrix.target }}" \
            --distpath src-tauri/binaries \
            --workpath build/pyinstaller \
            --specpath build/pyinstaller \
            "${EXTRA_ARGS[@]}" \
            sidecar/main.py
          chmod +x "src-tauri/binaries/anexo-sidecar-${{ matrix.target }}"

      - name: Build native Python sidecar (Windows)
        if: runner.os == 'Windows'
        shell: pwsh
        run: |
          New-Item -ItemType Directory -Force -Path "src-tauri/binaries" | Out-Null
          pyinstaller `
            --onefile `
            --clean `
            --noconfirm `
            --noconsole `
            --collect-all playwright `
            --name "anexo-sidecar-${{ matrix.target }}" `
            --distpath "src-tauri/binaries" `
            --workpath "build/pyinstaller" `
            --specpath "build/pyinstaller" `
            sidecar/main.py

      - name: Sign Windows Python sidecar (Azure Artifact Signing v2 - optional)
        if: runner.os == 'Windows' && env.HAS_AZURE_SIGNING == 'true'
        uses: Azure/artifact-signing-action@v2
        with:
          azure-tenant-id: ${{ secrets.AZURE_TENANT_ID }}
          azure-client-id: ${{ secrets.AZURE_CLIENT_ID }}
          azure-client-secret: ${{ secrets.AZURE_CLIENT_SECRET }}
          endpoint: ${{ secrets.AZURE_SIGNING_ENDPOINT }}
          signing-account-name: ${{ secrets.AZURE_SIGNING_ACCOUNT }}
          certificate-profile-name: ${{ secrets.AZURE_SIGNING_CERT_PROFILE }}
          files: ${{ github.workspace }}\src-tauri\binaries\anexo-sidecar-${{ matrix.target }}.exe
          file-digest: SHA256
          timestamp-rfc3161: http://timestamp.acs.microsoft.com
          timestamp-digest: SHA256

      - name: Smoke test packaged sidecar binary
        shell: bash
        run: ./src-tauri/binaries/anexo-sidecar-${{ matrix.target }}${{ matrix.sidecar_ext }} --healthcheck

      - name: Build & Package Anexo Desktop App
        uses: tauri-apps/tauri-action@v1
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          TAURI_SIGNING_PRIVATE_KEY: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY }}
          TAURI_SIGNING_PRIVATE_KEY_PASSWORD: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY_PASSWORD }}
          APPLE_CERTIFICATE: ${{ secrets.APPLE_CERTIFICATE }}
          APPLE_CERTIFICATE_PASSWORD: ${{ secrets.APPLE_CERTIFICATE_PASSWORD }}
          APPLE_SIGNING_IDENTITY: ${{ secrets.APPLE_SIGNING_IDENTITY }}
          APPLE_ID: ${{ secrets.APPLE_ID }}
          APPLE_PASSWORD: ${{ secrets.APPLE_PASSWORD }}
          APPLE_TEAM_ID: ${{ secrets.APPLE_TEAM_ID }}
          AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
          AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
          AZURE_CLIENT_SECRET: ${{ secrets.AZURE_CLIENT_SECRET }}
          AZURE_SIGNING_ENDPOINT: ${{ secrets.AZURE_SIGNING_ENDPOINT }}
          AZURE_SIGNING_ACCOUNT: ${{ secrets.AZURE_SIGNING_ACCOUNT }}
          AZURE_SIGNING_CERT_PROFILE: ${{ secrets.AZURE_SIGNING_CERT_PROFILE }}
        with:
          tagName: v__VERSION__
          releaseName: 'Anexo - Debug Agent v__VERSION__'
          releaseBody: |
            ## Anexo - Debug Agent v__VERSION__

            ### Downloads
            - **Windows (x64):** `.exe` (NSIS) or `.msi`
            - **macOS (Apple Silicon — M1/M2/M3/M4):** `aarch64.dmg`
            - **macOS (Intel):** `x64.dmg`
            - **Linux (x64):** `.AppImage`, `.deb`, or `.rpm`

            > Local-first AI debugging software for websites, web apps, and native/backend softwares by Md Zahid / Fyntirix.
            > Signed updater manifests (`latest.json`) are attached below.
          releaseDraft: ${{ github.event_name != 'workflow_dispatch' || inputs.release_draft }}
          prerelease: ${{ github.event_name == 'workflow_dispatch' && inputs.prerelease }}
          args: ${{ matrix.args }}
````

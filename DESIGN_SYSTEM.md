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

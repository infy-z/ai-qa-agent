# Anexo v1.1.1 — Windows Fixes & Faster Boot

Local-first AI debugging for websites, web applications & software —
by Md Zahid / Fyntirix. Static banner and final logo unchanged.

A focused fix release from real Windows testing of v1.1.0. If you
hit any of the three problems below, this is the update for you.

## Fixed

- **`[WinError 5] Access is denied: 'reports'`** — website sessions
  no longer write into the install folder (read-only under
  Program Files). Reports, exports and the workspace database now
  live in your per-user app-data folder:
  - Windows: `%APPDATA%\com.fyntirix.anexo\`
  - macOS: `~/Library/Application Support/com.fyntirix.anexo/`
  - Linux: `~/.local/share/com.fyntirix.anexo/`

  Audits work on a clean install with no admin rights. Existing
  reports are migrated copy-only; nothing is deleted.
- **Broken, slow boot logo** — the final logo now ships as a small
  preloaded PNG, the splash paints instantly, and startup
  dependency/provider checks run in the background instead of
  blocking the first screen.
- **Missing minimize / maximize / close buttons** — Windows now
  uses the native title bar with all three controls; macOS
  traffic lights and Linux native controls checked in the same
  pass (window chrome, logo, reports path and boot audited on
  all platforms, not only Windows).
- **Windows install experience** — the NSIS installer is now the
  promoted path (per-user, no admin prompt); the MSI remains in
  the zip for enterprise deployment.

## Windows SmartScreen — what to expect

Builds are still **unsigned** in v1.1.1, so SmartScreen may show
"Windows protected your PC / Unknown publisher" on first install.
Choose **More info → Run anyway**. Anexo never asks for your
Windows password.

Code-signing hooks are now wired in CI and the full plan is in
[docs/SIGNING.md](SIGNING.md): free SignPath Foundation signing for
open-source projects first, paid fallback documented. Once the
certificate is issued, signed builds will show a verified
publisher instead of "Unknown publisher", and reputation will
carry across releases.

## What works in v1.1.1

Headless web sessions (console/network failures, screenshots,
stack-trace parsing), fingerprint grouping of session errors,
heuristic root-cause links and fix suggestions, Markdown/HTML/JSON
export with secret redaction, run-a-command capture (30s,
redacted), one-shot PID snapshots, last-500-lines log reads
(redacted), local OTLP (`:4318`) and MCP (`:4319/mcp`) loopback
listeners, BYOK key storage in the OS keychain with redacted
payload preview, and local SQLite history. Nothing is sent to any
AI model or team tool in v1.1.1. Your installed
Chrome/Edge/Brave/Arc/Chromium is used for web capture; no browser
and no system Python are bundled or downloaded.

## Preview — coming in v1.2 (not in this release)

Live Browser Attach · BYOK sending · Slack/Teams/Linear/GitHub
delivery · PDF / `.debugpack` export · source-map symbolication ·
EWMA/Drain on live logs · live PID monitoring · bundled
`anexo-cli` · OTLP/MCP data surfaced in the UI · signed builds and
auto-updater.

## Downloads — 4 platforms

| Platform | Package | Install |
|---|---|---|
| Windows x64 | `Anexo-Debug-Agent-Windows.zip` | Unzip → NSIS `*-setup.exe`; SmartScreen: **More info → Run anyway** |
| macOS — Apple Silicon | `Anexo-Debug-Agent-macOS-AppleSilicon.zip` | Unzip → drag to Applications; first launch right-click → **Open** |
| macOS — Intel | `Anexo-Debug-Agent-macOS-Intel.zip` | Unzip → drag to Applications; first launch right-click → **Open** |
| Linux x64 | `Anexo-Debug-Agent-Linux.AppImage` | Single file: `chmod +x` and run; no install, no root |

Old releases stay downloadable. This release is complete only
when all four platform packages are attached.

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io),
certificate by [SignPath Foundation](https://signpath.org).

- Committers and reviewers: Md Zahid ([@infy-z](https://github.com/infy-z))
- Approvers: Md Zahid ([@infy-z](https://github.com/infy-z))
- Privacy policy: This program will not transfer any information to
  other networked systems unless specifically requested by the user
  or the person installing or operating it.

## Creator

**Md Zahid** — Fyntirix · zahidmd248@gmail.com · +91 9315102817
Done-for-you debugging from ₹4,999 · Monitoring ₹2,999/month.
Licence: MIT.

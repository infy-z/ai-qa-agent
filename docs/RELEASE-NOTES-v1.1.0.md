# Anexo v1.1.0 — Packaging & Reliability Update

> **Draft — do not publish until the maintainer checklist at the bottom
> is verified.** Suggested GitHub release title (following the v1.0.0
> pattern "Anexo v1.0.0 — Agentic Debugging Workspace"):
> **Anexo v1.1.0 — Packaging & Reliability Update**

Local-first AI debugging for websites, web applications & software —
by Md Zahid / Fyntirix. Static banner and final logo unchanged.

## Why this release exists

Following an effectiveness review of v1.0.0 (2026-12-26), v1.1.0
fixes packaging issues that could affect clean-machine use, removes
legacy scope at the source, and marks capabilities scheduled for the
next release as **Preview — coming in v1.2**.

## Fixed

- **Packaging / clean-machine use** — bundled Python sidecar paths for
  project listing and audits, CI sidecar build completeness, and
  browser discovery aligned with the startup dependency check (your
  installed Chrome/Edge/Brave/Arc; Chromium is never bundled or
  downloaded, and no system Python is required).
- **Debugging-only, enforced** — legacy SEO/GEO/font marketing-audit
  findings are removed at the source, before persistence or export,
  instead of being relabelled as bugs.
- **Redaction** — one redactor applied to exports as well as log
  reads, command output and the BYOK payload preview.
- **Updated UI/README** — capabilities scheduled for v1.2 are badged
  "Preview · coming in v1.2" in the app; README gains a Known Limits
  section and an updated capabilities table.

## What works in v1.1.0

Headless web sessions (console/network failures, screenshots,
stack-trace parsing), fingerprint grouping of session errors,
heuristic root-cause links and fix suggestions, Markdown/HTML/JSON
export, run-a-command capture (30s, redacted), one-shot PID
snapshots, last-500-lines log reads (redacted), local OTLP (`:4318`)
and MCP (`:4319/mcp`) loopback listeners, BYOK key storage in the OS
keychain with redacted payload preview, and local SQLite history.
Nothing is sent to any AI model or team tool in v1.1.

## Preview — coming in v1.2 (not in this release)

Live Browser Attach · BYOK sending · Slack/Teams/Linear/GitHub
delivery (TLS sender + UI) · PDF / `.debugpack` export · source-map
symbolication · EWMA/Drain on live logs · live PID monitoring ·
bundled `anexo-cli` · OTLP/MCP data surfaced in the UI · signed
builds and auto-updater.

## Downloads — 4 platforms (asset naming unchanged)

| Platform | Package |
|---|---|
| Windows x64 | `Anexo-Debug-Agent-Windows.zip` |
| macOS — Apple Silicon | `Anexo-Debug-Agent-macOS-AppleSilicon.zip` |
| macOS — Intel | `Anexo-Debug-Agent-macOS-Intel.zip` |
| Linux x64 | `Anexo-Debug-Agent-Linux.AppImage` — single file, no install, no root |

> ⚠️ **Unsigned builds:** SmartScreen (Windows) or Gatekeeper (macOS)
> may warn on first launch — use "More info → Run anyway" / right-click
> → Open, per the install guide. Anexo never asks for your password.
> Old releases stay downloadable; this release is complete only when
> all four platform packages are attached.

## Creator

**Md Zahid** — Fyntirix · zahidmd248@gmail.com · +91 9315102817
Done-for-you debugging from ₹4,999 · Monitoring ₹2,999/month.
Licence: MIT.

---
### Maintainer checklist before publishing (delete before release)
- [ ] Packaging fixes verified on a clean machine / packaged smoke test
- [ ] SEO/GEO/font removal + export redaction verified in code and tests
- [ ] Version 1.1.0 in every version file (incl. crates, sidecar, workflow defaults)
- [ ] All four platform assets attached with the exact names above
- [ ] SHA256 checksums added; screenshot/demo added if ready (not required)

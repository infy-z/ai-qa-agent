# Tauri + React + Rust Migration — DebugAgent v0.9

Decision (Md, 2026-12-23): **Tauri + React + Rust now. Electron skipped.**
Qt v0.8 stays shipped fallback until Tauri parity on Windows, Linux,
macOS Intel, macOS Apple Silicon. No push/release without Md approval.

## Debugging pivot (2026-12-23)
Product focuses **totally on debugging any software, website or web
application**. Marketing-audit positioning removed from UI, categories,
README and release draft. Python engine marketing checks are
deprecated/hidden by the sidecar filter (`debug_focus`), not deleted —
tests stay green, migration is reversible, separate later product can
reuse them. Performance kept only as debugging signal (slowest things,
EWMA regressions). Repo discoverability work is later, not now.

## Architecture
```
tauri-app/
  src/ React 19 + TS Liquid Glass (Audit/Projects/Findings/Debug/Reports/Settings)
    components/ Logs · Waterfall · Performance · AICopilot · Debug
  src-tauri/ Tauri 2 shell, deny-by-default capabilities, IPC commands
  crates/ core · telemetry · ai-agent · symbolicator   (blueprint-inspired)
  sidecar/audit_sidecar.py  Python engine (auditor.py) = source of truth
```
Internal `x-ai/*` / `x-telemetry/*` events over Tauri IPC — not DAP wire protocol.

## Blueprint verdicts applied
Adopted/translated: log ring buffer (100k) + Drain clustering, secret/PII
redaction, EWMA anomaly/regression, root-cause DAG, fix templates/fix packs,
BYOK LLM (Claude, Gemini, OpenAI, OpenRouter, Ollama/local, any
OpenAI-compatible/open model) + OS keychain + redacted payload preview,
read-only vs human-approved tool sandbox (`apply_fix`/`apply_patch`/
checkpoint approval), slowest-things waterfall, source-map-ready stack view,
console/network capture, evidence timeline, reproduction steps, state inspection.
Rejected (documented in WEB-DEBUGGER-BLUEPRINT-REVIEW.md): DAP/WebSocket/
MessagePack (no debuggee; CDP/Playwright is correct), Tokio/Axum localhost
server (attack surface), Tantivy (SQLite FTS5), heap-diff/petgraph
dominators, DWARF, Electron (size/RAM/maintenance).

## Parity checklist vs Qt v0.8
- [x] Audit view: URL + preset Quick/Standard/Deep/Custom + pages + Run + progress
- [x] Score ring, category cards (debugging categories), findings list + detail
      (page, why, code snippet, fix steps, reproduction, copy detail)
- [x] Contact card Md Zahid zahidmd248@gmail.com +91 9315102817 (Email/Call/WhatsApp)
- [x] Debug view, Logs, Waterfall, Performance/state, AI Copilot BYOK + sandbox
- [x] Projects/history table wired to SQLite (sidecar list_projects, click loads URL)
- [x] Open/export report buttons (MD/HTML/JSON), cancel button (kills sidecar)
- [x] PyInstaller sidecar spec + build-sidecar.sh + build-debugagent.yml workflow (binary built in CI per platform; dev uses python3 + script)
- [ ] Signed/notarized packages; auto-update

## 4-platform workflow plan
Matrix: windows-latest, ubuntu-latest, macos-15 (Apple Silicon),
macos-15-intel (Intel; runner ends Aug 2027). Each: setup Rust + Node,
build Python sidecar (PyInstaller) with target-triple suffix, `tauri build`,
verify arch (`file`/`uname -m`), upload distinctly named assets to release,
auto-retry macOS runner-capacity cancellations (existing pattern).
Workflow files need Md's Chrome commit (GitHub App lacks workflows permission).

## Build locally
```bash
cd tauri-app && npm install && npm test && npm run build
cargo test --manifest-path crates/telemetry/Cargo.toml # etc per crate
npm run tauri build   # needs Rust + platform WebView libs
```
Ubuntu prerequisites: libwebkit2gtk-4.1-dev libgtk-3-dev
libayatana-appindicator3-dev librsvg2-dev libsoup-3.0-dev patchelf.

Repo target name: `infy-z/debug-agent-ai` (GitHub redirects old `ai-qa-agent` URL; rename via Md Chrome/API after build proof).

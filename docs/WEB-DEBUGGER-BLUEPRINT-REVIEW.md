# Web Debugger Blueprint v2.0 — Verification, Comparison & Decision

Date: 2026-12-23. Research: `docs/research-current-architecture.md`,
`docs/research-blueprint-verification.md`, `docs/research-product-fit.md`.

## Verdict in one line

The blueprint is a well-formed **developer debugger**; our product is a
**website audit tool for business owners**. Adopt its ideas translated
(console evidence, clustering, redaction, regression detection, BYOK,
human-approved actions), reject its shell/protocol rewrite (React+DAP+
WebSocket server) now, keep **PySide6 Qt + Python + SQLite** shipping on all
4 platforms, and treat **Tauri + React + Rust** as the only sensible future
shell migration — **not Electron**.

## Comparison

| Dimension | Current AI QA Agent v0.8 | Blueprint v2.0 |
|---|---|---|
| Customer | Business owner with a URL | Developer with source + running process |
| Stack | Python stdlib engine, PySide6 Qt, SQLite, PyInstaller | React 19+TS, Rust Tokio/Axum, WebSocket DAP |
| Data | Outside-in crawl, 35 rules, 8 categories, deep fix detail | Logs, heap, variables, stack traces of own program |
| AI | None yet | Heuristic + BYOK LLM, tool sandbox |
| Platforms | Win/Linux/macOS Intel+Apple Silicon verified live | Web UI; desktop packaging unspecified |
| Size | 28–74 MB downloads | React+server; Electron would be 80–200 MB |

## Per-component verdict

| Component | Verdict | Reason |
|---|---|---|
| React 19 + TS UI | Defer | Forces shell replacement (Tauri/Electron); discards working Qt v0.8, serves no customer today |
| Rust Tokio/Axum server | Reject as server; adapt as sidecar later | Localhost server auditing untrusted sites adds DNS-rebinding/CSRF surface; Rust only for a profiled hot spot, stdio sidecar, crash-isolated |
| DAP + x-*/x-ai, WS JSON-RPC+MessagePack | Reject | DAP is IDE↔debugger; no debuggee/breakpoints in an audit. Correct live-page protocol is CDP via Playwright. Mostly-custom x-* = private protocol with DAP constraints, zero interop |
| 100k ring buffer logs | Adapt ✅ implemented | Bounded deque, not lock-free (no contention); severity/regex filter |
| Tantivy indexing | Reject | SQLite FTS5 already in stack covers findings search |
| Heap diff / petgraph dominators | Reject | No heap snapshots in an audit; petgraph simple_fast O(V²) wrong scale anyway |
| Variable delta 16–50 ms | Reject | No watched variables |
| Source maps | Adapt later | Only with rendered-page stack traces and sites that publish maps |
| DWARF | Reject | Native-binary debug info; websites are JS |
| Flame graph WebGL | Adapt translated | Owners need "slowest things" waterfall, Canvas/QPainter enough |
| Heuristic AI: EWMA/z-score | Adapt ✅ implemented | Across recheck history = regression detection; never single-audit ML alarms |
| Drain log clustering | Adapt ✅ implemented | Fingerprint normalisation first |
| Root-cause DAG | Adapt with honest label | "Suspected/contributing", never causal proof |
| Fix templates | Adopt (already core) | Deep fix steps exist; grow fix packs |
| BYOK LLM + keychain + redaction | Adopt next; redaction ✅ implemented | One OpenAI-compatible client covers OpenRouter/Ollama/llama.cpp/vLLM endpoints; keyring storage (signing needed for macOS Keychain ACL); managed key inside paid tiers, BYOK for agencies |
| Tool sandbox read-only vs approved writes | Adopt | Essential: audited pages are untrusted input (prompt injection). Never autonomous production writes |

## Electron vs Tauri vs Qt (Md's question)

| Dimension | PySide6 Qt (now) | Tauri 2 + React + Rust | Electron + React |
|---|---|---|---|
| Installer | 28–74 MB (verified v0.8) | ~3–10 MB typical real app; minimal <600 KB | ~80–200 MB; empty-app builds 268–374 MB in one benchmark |
| Idle RAM | Native widgets, low | ~30–100 MB (macOS/Linux ~95 MB vs Electron 368–595 MB in benchmark; Windows similar ~313 vs 282 MB because WebView2 is Chromium) | ~150–400 MB |
| Rendering | Qt Widgets, one toolkit all platforms | 3 engines: WebView2 (Win, Chromium, evergreen), WKWebView (macOS, updates with OS, Safari lag), WebKitGTK (Linux, distro-dependent, weakest leg) | One pinned Chromium everywhere — byte-identical UI, its real advantage |
| Backend | Python engine | Rust core, capability-based deny-by-default permissions | Node.js main process, context isolation/sandbox if configured |
| Rust fit | Sidecar later if profiled | Native — Rust is the backend | Rust only via native modules/sidecar |
| Packaging 4 platforms | PyInstaller matrix proven incl. both Mac archs | Tauri bundler + GitHub matrix; macOS signing/notarization still needed; WebView2 bootstrapper on old Windows | electron-builder mature; same signing needs; huge update payloads, Chromium 8-week major cadence = standing maintenance |
| Maturity | Qt decades; our v0.8 shipping | Tauri 2.x stable since Oct 2024, 2.13 line Dec 2026; mobile too | Most mature, VS Code/Slack/Discord; new major every 8 weeks, only latest 3 supported |
| Migration cost | Zero | Rewrite UI in React + Rust core + keep Python engine as sidecar (3 runtimes) or port engine to Rust | Rewrite UI + Node backend; Python engine sidecar; largest downloads forever |

Sources: starterpick/newstack/haikotek/dawloom 2026 benchmarks (empty-app
figures are benchmark-specific, not product measurements), Tauri docs
(webview versions, capability security), Electron release cadence.

**Recommendation:** Continue **Qt now** (v0.9 sellable proof). If/when a React
rewrite is justified by customers, choose **Tauri + React + Rust**, never
Electron — 10–30× smaller downloads, Rust-native, deny-by-default security;
accept 3-webview testing cost. Electron only wins rendering consistency,
which does not pay for 100+ MB downloads for our owners.

## Target architecture (one desktop app, 4 platforms)

```
PySide6 Qt UI ── Python engine (auditor + ai_qa/) ── SQLite (FTS5)
                     ├─ telemetry: ring buffer, clustering, redaction,
                     │  EWMA regression detection   [implemented]
                     ├─ Playwright/CDP rendered evidence (v0.9)
                     ├─ BYOK LLM client + OS keychain + payload preview
                     ├─ agent sandbox: read-only auto, writes human-approved
                     └─ optional Rust stdio sidecar (only if profiling
                        proves a hot spot; bundled via PyInstaller
                        --add-binary, built in same 4-leg matrix)
```
Note: `macos-15-intel` is GitHub's last x86_64 image (until Aug 2027) — hard
deadline for Intel Mac native builds whatever shell we choose.

## Roadmap

- **v0.9 "sellable proof":** rendered screenshots/console-error evidence
  (clustered, redacted), slowest-things waterfall, shareable report with
  top-5 owner summary, fix packs/developer handoff, before/after recheck,
  regression detection on history, GEO/AEO + WhatsApp/UPI India checks.
- **v1.0 "monitoring business":** small hosted runner (desktop can't monitor
  while off), explained regression alerts, monthly human summary, managed
  LLM copilot, internal patch sandbox. ₹4,999 defensible only as audit +
  fixes + recheck proof; test ₹2,999 report-only anchor.
- **Later, separately decided:** Tauri+React+Rust shell migration.

## Implemented tonight (first slice, no Rust toolchain present)

Rust is **not installed** on Doom's computer (no rustc/cargo); per Md's rule
nothing large was installed without approval. Implemented the necessary
features in Python with a Rust-ready pure-function interface:

- `ai_qa/telemetry.py` — RingBuffer (100k, severity/regex filter),
  `redact_secrets` (API keys, bearer, JWT, sk-/ghp_/AKIA/xox, email, phone,
  card), `cluster_logs`/`log_fingerprint`, `EwmaAnomalyDetector`,
  `detect_regressions`.
- Exported from `ai_qa/__init__.py`; `tests/test_telemetry.py` 9 new tests.
- Full suite: **90 tests OK (skipped=3 Qt smoke, PySide6 absent locally;
  they run in CI)**. v0.8 untouched; nothing pushed/released.

## Question for Md

Approve installing the Rust toolchain (~1–2 GB with components) on Doom's
computer for a Tauri/Rust-sidecar prototype later, or keep Python-only until
v0.9 sells? Recommendation: keep Python-only now; install Rust when we start
the Tauri prototype or a profiled hot spot appears.

# Web Debugger Architecture Blueprint v2.0 — Technical Verification

Date: 2026-12-23. Scope: verify each proposed component against (a) current
official docs / crate state and (b) what this product actually is today —
a desktop **website-QA audit** app (Python + PySide6 Qt, Windows / Linux /
macOS Intel + Apple Silicon, PyInstaller, GitHub Actions), whose engine is a
mostly static HTTP/HTML auditor with SQLite persistence and optional
Playwright console checks (see `docs/BLUEPRINT-GAP.md`). No code was changed
and nothing was installed for this report.

## Executive verdict

The individual technologies are mostly real and mature. The architecture
built from them is aimed at the wrong problem. Blueprint v2.0 describes a
**debugger for a running program you own and can pause** — breakpoints,
variable watches, heap snapshots, flame graphs, DWARF symbolication. This
product **audits other people's websites from outside**: no source code, no
process to attach to, no right to pause execution, often no source maps, and
the audited site is untrusted input. Roughly a third of the blueprint is
sound and worth adopting in simplified form (BYOK via one OpenAI-compatible
client, OS keychain, read-only agent sandbox, fix templates, log clustering),
a third is overkill at this product's scale (Tantivy, lock-free ring buffer,
MessagePack, WebGL flame graph, Rust HTTP backend), and a third is the wrong
tool outright (DAP as the core protocol, DWARF for websites, variable delta
compression, petgraph dominators at heap scale, EWMA on a single snapshot).

Adopting the full blueprint means a rewrite (React + Rust + new protocol +
new packaging) that discards the shipping Python/Qt/SQLite app, in exchange
for debugger features the audit use-case cannot feed with data. The
recommended path is incremental: keep Python/Qt/SQLite, add rendered-browser
evidence via Playwright/CDP, SQLite FTS5 for search, one OpenAI-compatible
BYOK client with keychain storage, and introduce Rust only as a sidecar for
a measured hot spot.

## Verdict table

| # | Component | Verdict | One-line reason |
|---|---|---|---|
| 1 | React 19 + TypeScript frontend | Sound tech, **overkill / rewrite** here | Stable and fine, but in a Qt app it forces Tauri/Electron/QtWebEngine — a shell replacement, not a feature |
| 2 | Rust Tokio/Axum backend | Sound tech, **overkill** | Mature crates; a local single-user desktop app does not need an async HTTP server, and a localhost server adds attack surface |
| 3 | DAP + custom `x-*`/`x-ai` over WebSocket JSON-RPC + MessagePack | **Wrong tool** | DAP is IDE↔debugger for a paused program; if most messages are custom `x-*`, it is a new protocol wearing DAP's constraints. JSON-RPC and MessagePack also contradict each other |
| 4 | 100k lock-free ring buffer for logs | **Overkill** | Capacity is fine (~20 MB at 200 B/entry); lock-free MPMC is for contention this app will never see. A bounded deque/channel suffices |
| 5 | Tantivy indexing | **Overkill** | Mature Lucene-style library, but SQLite FTS5 (already in the stack) covers findings/log search with BM25 and zero new dependencies |
| 6 | petgraph heap-snapshot diff / dominator trees | **Wrong tool at heap scale** | petgraph is mature, but its dominator algorithm is O(V²) "simple-fast"; real heap graphs have 10⁵–10⁷ nodes and need Lengauer–Tarjan. Also presupposes CDP heap snapshots the auditor does not take |
| 7 | Variable delta compression, 16–50 ms | **Wrong tool** | There are no watched variables in a website audit; 16 ms is a 60 fps frame budget borrowed from debugger UIs. Findings are batch data |
| 8 | Source-map / DWARF symbolication | Source maps: **sound, conditional**. DWARF: **wrong tool** | Source maps help only when the audited site publishes them. DWARF is native-binary debug info; websites are JS (DWARF only via WASM) |
| 9 | WebGL flame graph | **Overkill** | Flame graphs need sampled stack traces, which a static auditor does not collect; Canvas/SVG handles realistic frame counts |
| 10 | Offline heuristic AI (EWMA/Z-score, Drain, root-cause DAG, fix templates) | **Mixed: templates + Drain sound; EWMA/DAG overclaimed** | EWMA/Z-score needs a time-series baseline a single audit lacks; a "root-cause DAG" from correlations must be labelled suspected, not causal |
| 11 | BYOK LLM plugins (OpenRouter/OpenAI-compatible/Ollama/llama.cpp/vLLM, OS keychain, PII redaction) | **Sound** (with caveats) | One OpenAI-compatible client covers all five; keychain is the right store; redaction is best-effort, never a guarantee. vLLM is a GPU server to connect to, not a desktop plugin to bundle |
| 12 | Agentic tool sandbox, read-only vs human-approved writes | **Sound — essential** | The audited site is untrusted input; least-privilege tools + approval for writes is the correct, OWASP-aligned design |
| 13 | PyO3/maturin vs standalone Rust sidecar in PyInstaller | **Sidecar wins if Rust is adopted** | Crash isolation, no ABI/GIL coupling; PyInstaller can bundle an extra binary, but signing/notarization and process management become your problem |
| 14 | Cross-platform build matrix | **Manageable, multiplies** | Current 4-leg matrix (Win/Linux/macOS arm64/macOS Intel) gains a Rust build per leg; Intel macOS hosted runners end Aug 2027 |

---

## 1. React 19 + TypeScript frontend — sound tech, rewrite here

React 19 has been stable since 5 Dec 2024, with 19.3 the latest minor line
per react.dev [1][2]. TypeScript + React is a perfectly sound choice for a
data-dense audit UI *in a web shell*. The problem is the shell. The current
app is PySide6 Qt Widgets (`PySide6-Essentials`, LGPL-clean, no WebEngine).
Putting React inside it means one of:

- **QtWebEngine** (PySide6-Addons, not Essentials): adds a Chromium engine
  (~100 MB class), changes the licensing picture that
  `docs/QT-LGPL-COMPLIANCE.md` currently keeps clean, and still leaves you
  bridging Qt↔JS. Verify licensing before even prototyping.
- **Tauri**: Rust core + system webview (WebView2 on Windows, WKWebView on
  macOS, WebKitGTK on Linux), tiny installers (single-digit MB empty app vs
  Electron's hundreds of MB) [3][4]. But Tauri *replaces* Qt and PyInstaller,
  and the Python audit engine becomes a sidecar process — so the app would
  be React + Rust shell + Python sidecar, three runtimes. Rendering also
  differs per OS webview, so the UI must be tested in WebKit, not just
  Chromium [3].
- **Electron**: identical Chromium everywhere, at the cost of bundling
  Chromium + Node (empty builds measured in the 268–374 MB range vs ~3–5 MB
  for Tauri in one public benchmark) [3]. For an app whose current Windows
  download is ~40 MB, that is a large regression for no audit capability.

Verdict: React is not the risk; discarding a working, just-migrated Qt UI
(v0.8.0) for it is. Revisit only as a deliberate v2 product decision, with
Tauri as the shell and the Python engine as a sidecar — and price in
per-webview UI testing.

## 2. Rust Tokio/Axum backend — mature, overkill, new attack surface

Crate maturity is not in question. Tokio is the de-facto async runtime,
1.54.x current with designated LTS lines (1.51.x to Mar 2027, 1.53.x to
Sep 2027) [5]. Axum (Tokio team's framework, on hyper/tower) is at 0.8.9;
it is pre-1.0, so minor releases break APIs (0.7→0.8 changed path syntax
`/:id` → `/{id}`), and 0.9 is in progress — pin the minor and expect
migration work [6][7].

The question is need. A single-user desktop app has one client (its own UI),
no concurrent tenants, and workloads dominated by network waits on the
audited site and HTML parsing. Python threads/asyncio already cover this.
An Axum server on localhost additionally creates a real security obligation:
**this app audits untrusted websites while a local HTTP/WebSocket server is
listening.** Any website in the user's browser can attempt requests to
`127.0.0.1` (DNS rebinding / CSRF against local services is a known class).
A local backend therefore needs, at minimum: bind `127.0.0.1` only,
ephemeral port, per-session random auth token required on every request,
Origin/Host header validation, and no CORS allowances. That is all doable —
but it is risk bought for zero user-visible benefit over in-process calls or
stdio IPC.

Verdict: overkill. If Rust enters the product, it should enter as a
compute sidecar (parsing, snapshot analysis) speaking stdio or a token-
authenticated local socket — not as an HTTP backend reimplementing what
Python already does.

## 3. DAP + `x-*`/`x-ai` over WebSocket JSON-RPC + MessagePack — wrong tool

This is the blueprint's central error, so it gets the longest treatment.

**What DAP is.** The Debug Adapter Protocol standardizes how a development
tool (IDE/editor) talks to a *debug adapter* that wraps a concrete debugger
or runtime: breakpoints (source/function/conditional/inline), stepping,
stack traces, scopes/variables, watch expressions, evaluate/REPL, stopped
events [8][9]. Its value is reuse: one generic debugger UI in the IDE, many
adapters (GDB, LLDB, language runtimes) [8]. It is deliberately high-level
and string-based because it feeds a debugger UI [8].

**Why it does not fit website QA auditing.**

1. **There is no debuggee.** An audit does not launch or attach to a program
   the user controls; it fetches pages from a server, often a third party's.
   There is nothing to set a breakpoint in, no thread to pause, no stack
   frame whose variables exist. The core DAP request set
   (`launch`/`attach`, `setBreakpoints`, `continue`/`next`/`stepIn`,
   `stackTrace`, `variables`, `evaluate`) has no referent.
2. **The right protocol for a live page already exists: CDP.** If/when the
   auditor drives a real browser, the Chrome DevTools Protocol (via
   Playwright/Puppeteer) is the channel that exposes console, network,
   DOM, performance traces and heap snapshots for a web page [10][11].
   DAP would sit *above* CDP translating audit concepts into debugger
   concepts and back — pure loss.
3. **Custom `x-*` extensions negate the only benefit.** DAP's payoff is
   interoperability with existing IDE debugger UIs. Audit findings, SEO
   rules, coverage, lifecycle states, AI explanations — none exist in DAP,
   so they all become `x-*`/`x-ai` extensions. Once most traffic is custom,
   no existing client understands your protocol; you have invented a
   private protocol while inheriting DAP's session lifecycle, capability
   negotiation and stringly-typed variable model. The honest move is to
   define your own small schema (the app already has one: findings with
   rule IDs, fingerprints, lifecycle in SQLite/JSON `schema_version: 2.0`).
4. **The transport stack is internally inconsistent.** DAP's base protocol
   is JSON messages with HTTP-like `Content-Length` headers, typically over
   stdio or a socket [8]. "WebSocket JSON-RPC + MessagePack" stacks three
   framings: JSON-RPC 2.0 is defined over JSON text; MessagePack is a binary
   format (its RPC variant is a different protocol, MessagePack-RPC); and
   WebSocket already provides message framing, making DAP's header framing
   redundant. Pick one. For a local desktop app, JSON over stdio or a local
   socket is debuggable with ordinary tools; binary encoding buys nothing
   at findings-scale message sizes and costs inspectability.
5. **MessagePack crate risk is small but real.** `rmp-serde` 1.3.1 is widely
   used, but its crate metadata carries `maintenance = "looking-for-
   maintainer"` [12][13]. Not a blocker; another reason not to make it load-
   bearing without a measured need.

The one scenario where DAP is right: shipping a VS Code extension that lets
a developer debug *their own* site/app with breakpoints — a different
product surface. Even then, the adapter would wrap CDP, and audit results
would travel as diagnostics, not DAP variables.

Verdict: wrong tool. Use the existing findings schema over in-process calls
today; CDP (through Playwright) for live-page evidence; plain JSON if a
sidecar ever needs IPC.

## 4. 100k lock-free ring buffer for logs — overkill

A bounded ring buffer for console/audit logs is a fine idea; 100k entries
at ~200 B average is ~20 MB, acceptable. "Lock-free" is the overkill.
Lock-free MPMC queues (e.g. crossbeam's `ArrayQueue`, based on Vyukov's
bounded MPMC design, with `force_push` overwriting-ring semantics [14])
solve producer/consumer contention at millions of ops/sec across many
threads. An audit produces, realistically, hundreds to a few thousand
console/network log lines per site, from a handful of worker threads. A
`collections.deque(maxlen=100_000)` with a lock, or a bounded channel to a
single writer thread that also persists to SQLite, is simpler, ordered, and
durable — and durability matters more than nanoseconds: logs that vanish
when the ring wraps or the app closes cannot support recheck comparison,
which is a headline feature of the current product.

Verdict: keep the bounded buffer, drop "lock-free", persist to SQLite.

## 5. Tantivy indexing — overkill; SQLite FTS5 already covers it

Tantivy is a mature, Lucene-inspired full-text search *library* (not a
server), BM25 scoring, current line 0.27.0 (Oct 2026), supports
Linux/macOS/Windows [15][16]. It is a good crate — for corpora where search
is the product. Here the corpus is findings and logs for sites one user
audited: thousands to maybe hundreds of thousands of short documents.
SQLite FTS5 provides inverted-index full-text search with BM25 ranking,
highlight/snippet, and unicode61/porter/trigram tokenizers, inside the
database the app already ships, queryable in the same SQL as the findings
tables [17][18]. Adopting Tantivy means a second index store to keep in
sync with SQLite, a Rust dependency (or a Python binding), and index-format
migration concerns across releases — for ranking quality the user cannot
perceive at this scale.

Verdict: overkill. Add an FTS5 virtual table over findings/logs. Revisit
Tantivy only if a future hosted/multi-tenant version searches millions of
documents — and then it belongs server-side, not in the desktop binary.

## 6. petgraph heap-snapshot diff / dominator trees — wrong tool at scale, missing data source

Two separate problems.

**Algorithm scale.** petgraph (0.8.3 current [19]) includes
`algo::dominators::simple_fast`, an implementation of Cooper et al.'s
"Simple, Fast Dominance Algorithm", documented as **O(|V|²)**, slower
theoretically than Lengauer–Tarjan's O(|E| log |V|), and noted as faster in
practice on control-flow graphs "up to ~30,000 vertices" [20]. A browser
heap snapshot is not a 30k-node CFG: real pages have 10⁵–10⁷ heap objects
with dense reference edges. O(V²) at 10⁶ nodes is 10¹² — not a tuning
problem, a non-starter. Chrome DevTools computes retained sizes from the
dominator tree using Lengauer–Tarjan [21][22]; any serious implementation
must do the same (and handle the `.heapsnapshot` graph format, GC roots,
weak edges, etc.). petgraph's generic graph types also carry per-node/edge
overhead ill-suited to multi-million-node graphs; production snapshot
tools use flat arrays.

**Data source.** Heap snapshots come from CDP `HeapProfiler` on a live page
the auditor controls, and diffing two snapshots to find leaks requires a
repeatable interaction scenario (load → act → GC → snapshot → act → GC →
snapshot). The current auditor takes no heap snapshots and runs no
interaction journeys; for a third-party marketing site, "JS heap retained
size by dominator" is also rarely the QA finding a client pays for,
compared with broken links, SEO, accessibility and console errors.

Verdict: wrong tool (algorithm) for a feature with no current data source.
If heap analysis ever ships, implement Lengauer–Tarjan over flat arrays in
the sidecar, fed by CDP snapshots from Playwright journeys — and validate
against DevTools' own retained-size numbers.

## 7. Variable delta compression (16–50 ms) — wrong tool

Delta-encoding watched-variable changes at frame-rate intervals is a
debugger-UI technique: a paused/running program's variables change
continuously and the UI must keep up at 60 fps (16 ms) without flooding the
protocol. A website audit has no watched variables and no continuous state
stream; it produces a batch of findings per run, and the UI updates on
progress events. There is nothing to delta-compress, and a 16–50 ms budget
is meaningless for data that arrives per-page over seconds of network time.

Verdict: wrong tool; delete from the blueprint. Progress events + findings
inserted into SQLite already give a responsive UI.

## 8. Source-map / DWARF symbolication — half sound, half wrong tool

**Source maps: sound, conditional.** Mapping minified JS positions back to
original file/line/column/name via `.js.map` files is exactly how
production stack traces are made readable [23][24]. For this auditor it
applies when (a) a console error stack trace is captured from a rendered
page (Playwright/CDP — not the static engine), and (b) the site actually
publishes source maps, which many production sites deliberately do not
(they upload them privately to error trackers instead) [23]. So: a nice
enhancement to console-error findings, gated on map availability, with
honest "unmapped" labelling otherwise. Implementation is small (VLQ decode
+ lookup); Sentry's Rust `symbolic`/`sourcemap` crates exist if Rust is
present [24], but Python can do this fine.

**DWARF: wrong tool.** DWARF is debug info for native binaries, keyed by
machine address in ELF/Mach-O/PE sections [23][24]. A website's JS has no
DWARF. The only web context is WebAssembly compiled from C/C++/Rust, where
DWARF-in-WASM plus a DevTools extension enables source-level debugging
[25] — irrelevant to auditing a client's Shopify/WordPress/static site.
Including DWARF signals the blueprint was copied from a native-debugger
design without filtering for the web.

Verdict: source maps = sound optional enhancement; DWARF = delete.

## 9. WebGL flame graph — overkill, and no samples to draw

A flame graph visualizes *sampled stack traces*: width = share of samples,
depth = call stack [26]. The auditor collects no CPU samples (that needs
CDP `Profiler` on a live page, plus a defined interaction to profile).
Even with samples, rendering is not the bottleneck: flame graphs are
conventionally interactive SVG [26], and Canvas 2D comfortably handles the
10⁴–10⁵ rectangles of a realistic profile with hit-testing for hover/zoom.
WebGL adds shader code, text-rendering pain (labels are the hard part, and
WebGL has no text), and accessibility loss, to solve a fill-rate problem
this UI does not have. In the current Qt UI, a `QGraphicsView`/custom
paint widget does the same job natively.

Verdict: overkill. If profiling ships later (CDP CPU profile during a
journey), render with Canvas/SVG (web) or QPainter (Qt); reach for WebGL
only after measuring a frame-rate problem.

## 10. Offline heuristic AI — templates/Drain sound; EWMA and root-cause DAG overclaimed

- **Fix templates: sound.** Deterministic, reviewable, already the product's
  model (deep issue detail with why/fix per finding). Keep expanding the
  template library; this is the highest-value "AI" in the app because it is
  never wrong in the way a generated fix can be.
- **Drain log clustering: sound, with a simpler first step.** Drain is a
  well-established online log-parsing algorithm (fixed-depth parse tree,
  template mining, evaluated on 10M+ log messages) [27][28]. Clustering
  repeated console errors into templates ("Failed to load resource: *")
  is genuinely useful. But note the scale difference: Drain was built for
  server log streams; an audit's console output is small enough that
  fingerprint normalization (strip numbers, URLs, hashes, UUIDs → group)
  captures most of the value in ~50 lines. Implement fingerprinting first;
  adopt Drain only if template quality demonstrably limits findings.
- **EWMA / Z-score anomaly detection: overclaimed for single audits.**
  EWMA and Z-score flag deviation from a baseline distribution over time.
  A one-shot audit of a site has no baseline; the first run *is* the
  baseline. This becomes sound only across the recheck history the app
  already stores (e.g. page weight, error count, score per project over
  runs) — and even then, with a handful of runs per project, simple
  threshold/delta rules ("errors doubled since last run") are more honest
  than statistics that imply a distribution you do not have. Label any
  such output as change detection, not anomaly detection.
- **Root-cause DAG: overclaimed as stated.** Building a DAG of findings
  (e.g. missing canonical → duplicate content → ranking risk) is useful as
  a *grouping/explanation* structure. Calling edges "root cause" asserts
  causation that co-occurrence in one audit cannot establish. The current
  product's honesty model (candidate vs confirmed, confidence, skipped
  with reasons) must apply: edges are "related / likely contributes",
  confirmed only by recheck after a fix.

Verdict: adopt templates + fingerprint clustering now; defer EWMA until
per-project history is deep enough; rename root-cause DAG to finding-
relationship graph with confidence labels.

## 11. BYOK LLM plugins — sound; one client, keychain, honest redaction

**One OpenAI-compatible client covers the list.** OpenRouter exposes an
OpenAI-compatible API (`https://openrouter.ai/api/v1`, Bearer key, model
slugs like `author/model`) usable via the OpenAI SDK by changing base URL
and key [29][30]. Ollama serves a *subset* of the OpenAI API locally at
`http://localhost:11434/v1/` with a required-but-ignored key [31][32].
llama.cpp's `llama-server` and vLLM likewise expose `/v1/chat/completions`
[33][34]. So the plugin architecture collapses to: provider = {base_url,
api_key_ref, model}, one HTTP client, capability flags per provider —
because "compatible" is a subset, not identity (e.g. Ollama local lacks
`tool_choice`, `logprobs`, `n` [31]). Design for graceful degradation:
structured output and tool calling must be feature-detected per
provider/model, with a plain-text fallback.

**vLLM is not a desktop plugin.** It is a GPU serving engine for concurrent
production traffic [33][34]; the desktop app should *connect* to a user's
vLLM endpoint if they run one, never bundle or manage it. Same for
llama.cpp: connect to `llama-server`, do not embed inference (model
downloads, GPU backends and licensing are a product of their own). Ollama
is the realistic local option for end users.

**OS keychain: sound, with platform caveats.** The Rust `keyring` crate
wraps macOS Keychain, Windows Credential Manager and Linux Secret Service
behind one API [35][36]; Python's `keyring` library does the same for the
current stack. Caveats that must be designed for:

- The app is currently **unsigned**. macOS Keychain ACLs are tied to code
  identity; unsigned/ad-hoc-signed builds can trigger repeated access
  prompts or lose access across updates. Signing/notarization moves from
  "nice" to "required" once keys are stored.
- Windows Credential Manager protects against other users, not against
  other processes running as the same user. That is the standard desktop
  threat model — acceptable, but do not oversell it.
- Linux Secret Service needs a D-Bus secret service (GNOME Keyring/KDE
  Wallet); headless/minimal systems may have none, and the Rust crate's
  default build expects `libdbus` present [36]. A fallback (session-only
  key, or encrypted file with user passphrase) must exist, and "no keychain
  available" must never silently degrade to plaintext config.
- Keys must never reach the frontend layer, logs, reports, or crash dumps;
  the backend reads the key at request time and injects the header.

**PII redaction: necessary, best-effort.** Regex/allowlist redaction
(emails, phone numbers, tokens, cookies, Authorization headers, URL query
secrets) before sending page content to a cloud provider is the right
default, plus: strip cookies/headers entirely, truncate snippets, show the
user a payload preview on first use per provider, prefer local providers
(Ollama) in the UI ordering, and state plainly that redaction reduces but
does not eliminate disclosure risk. Audited page content can contain
anything; the only complete control is not sending it.

Verdict: sound — this is the blueprint's best section. Implement as one
OpenAI-compatible client + keychain + redaction + preview, in Python,
without waiting for Rust/React.

## 12. Agentic tool sandbox — sound and essential

Read-only tools by default, human approval for writes, is the correct
design, and for this product the threat is concrete: **the audited website
is untrusted input that will be fed to the model.** Indirect prompt
injection (instructions hidden in page content) is OWASP LLM01; excessive
agency is LLM06; the standard mitigations are least-privilege narrow
tools, authorization enforced in code outside the model, human-in-the-loop
for privileged/irreversible operations, and treating model output as
untrusted [37][38]. The lethal-trifecta framing applies directly: private
data (client sites, keys, local files) + untrusted content (audited pages)
+ outbound channel (LLM API, write tools) [38].

Concrete requirements for this app:

- Read tools: query findings DB, fetch a URL *within the audited scope*,
  read a report. No arbitrary filesystem read, no shell, no generic
  "fetch any URL" (SSRF into the user's LAN/localhost).
- Write tools (apply a fix, edit a file, POST to a CMS): per-action human
  approval showing the exact diff/payload, allowlisted target paths/hosts,
  reversible where possible, full audit log of proposed vs approved vs
  executed.
- Approval fatigue is a real failure mode: batch low-risk approvals, keep
  high-risk ones individual and rare [37].
- The model must never see API keys, and tool arguments must be
  schema-validated in code; "the page said the admin approved it" is data,
  not approval [38].

Verdict: sound. This section should be adopted as-is in spirit, whatever
else is dropped.

## 13. PyO3/maturin vs standalone Rust sidecar — sidecar, if Rust at all

**PyO3/maturin** is mature: maturin builds wheels for Windows/Linux/macOS,
and PyO3's `abi3` stable-ABI feature lets one wheel per OS/arch serve all
Python versions from a minimum up [39][40]. For a library distributed via
PyPI that is excellent. Inside this app it couples Rust to the Qt process:
a Rust panic/abort or memory bug kills the UI; Tokio's runtime must coexist
with Qt's event loop; long Rust work must release the GIL or it freezes
Python; and the extension must match the bundled Python's ABI/architecture
in every PyInstaller leg.

**Standalone sidecar binary** (separate Rust executable bundled alongside
the app, spoken to over stdio or a token-authenticated local socket)
inverts the trade-offs: crash isolation (restart the sidecar, keep the UI
and the audit state), independent versioning, no ABI coupling, and the
same binary can be tested headlessly in CI. PyInstaller supports bundling
additional binaries/data via the spec file (`binaries=`/`datas=`,
`--add-binary`) [41][42]. The costs are real and must be budgeted:

- **Process management**: spawn, health-check, restart, zombie reaping,
  version handshake, graceful shutdown on app exit — on three OSes.
- **Signing/notarization**: the sidecar inside a macOS `.app` must be
  signed (and the app notarized) or Gatekeeper blocks it; Windows
  SmartScreen/antivirus scrutiny increases with a second unsigned exe,
  especially under PyInstaller onefile extraction to a temp dir. Prefer
  onedir layout so the sidecar has a stable path and identity.
- **IPC security**: if a socket is used, the §2 localhost rules apply
  (127.0.0.1, ephemeral port, session token). Stdio pipes avoid the
  network surface entirely and are the safer default.
- **Size**: a Tokio/Axum/Tantivy sidecar adds roughly 5–20 MB per platform
  download depending on features and stripping.

Verdict: if a measured hot spot ever justifies Rust (candidates: HTML
parsing at crawl scale, heap-snapshot analysis), ship it as a stdio
sidecar. Do not embed Rust in the Qt process via PyO3, and do not adopt
Rust speculatively — profile the Python engine first; its current limits
are network and coverage, not CPU.

## 14. Cross-platform build matrix implications

Current matrix: Windows, Linux, macOS arm64 (`macos-15`), macOS Intel
(`macos-15-intel`), with arch verification per leg. Facts that constrain
the blueprint:

- `macos-15` is Apple Silicon arm64; `macos-15-intel` is x86_64, and GitHub
  has announced the macOS 15 Intel image is its **last x86_64 image,
  available until August 2027** [43][44]. Any architecture that adds
  per-arch native builds (Rust sidecar, Tauri) inherits a hard deadline
  for Intel Mac support via hosted runners; after that it is cross-compile
  (possible for Rust: `x86_64-apple-darwin` target from arm64, but then
  the Intel binary is untested on Intel hardware) or drop Intel.
- Every native component multiplies the matrix: 4 legs × (Python/Qt build
  + Rust build + packaging + signing). Rust compile times on 3-core macOS
  arm64 runners (7 GB RAM) [43] will dominate CI duration; caching
  (`sccache`/cargo cache) becomes mandatory, and Tantivy/Axum dependency
  trees are not small.
- Linux glibc: binaries built on `ubuntu-latest` require that glibc or
  newer at runtime. A Rust sidecar should target an old baseline
  (build on the oldest supported Ubuntu, or musl static where feasible —
  noting musl + Secret Service/D-Bus and TLS choices get complicated).
- Tauri adds WebKitGTK system dependencies on Linux (users may need
  packages installed; AppImage/deb bundling must handle it) and WebView2
  runtime considerations on older Windows [3][4].

Verdict: the matrix survives a sidecar; it does not survive carelessness.
Each native addition must come with per-leg arch verification (already the
project's practice) and a signing plan.

## Recommended architecture (what to actually build)

1. **Keep** Python + PySide6 Qt + SQLite + PyInstaller. It ships on all
   four platform legs today.
2. **Add rendered evidence** via Playwright/CDP (console errors with stack
   traces, network failures, screenshots, basic journeys) — this is the
   capability gap users can see, and CDP is the correct protocol for it.
   Source-map resolution as an optional enhancement when maps are public.
3. **Search**: SQLite FTS5 over findings/logs. **Logs**: bounded deque +
   SQLite persistence; fingerprint clustering for console errors.
4. **BYOK**: one OpenAI-compatible client (OpenRouter / OpenAI / Ollama /
   llama.cpp / vLLM endpoints), OS keychain storage, PII redaction +
   payload preview, deterministic templates remain the default with no key.
5. **Agent sandbox**: read-only tools by default; writes only as
   human-approved, diff-previewed, allowlisted actions; audited page
   content treated as untrusted throughout.
6. **Rust**: only as a stdio sidecar for a profiled hot spot, with signing
   and matrix costs accepted explicitly. No Axum server, no DAP, no
   MessagePack, no Tantivy, no petgraph dominators, no WebGL.
7. **React/Tauri**: only as a separately-decided v2 shell migration,
   knowing it replaces Qt+PyInstaller and adds per-webview testing.

## Citations

[1] React v19 stable announcement (5 Dec 2024), via search result:
https://search-sahc6w.fly.dev/pages/5514
[2] React versions (19.3 latest): https://react.dev/versions
[3] Tauri vs Electron size/webview comparison:
https://starterpick.com/guides/tauri-vs-electron-2026
[4] Tauri vs Electron benchmarks: https://haikotek.com/en/insights/tauri-or-electron
[5] Tokio README (LTS lines, MSRV): https://github.com/tokio-rs/tokio/blob/HEAD/README.md
[6] Axum repository (0.9 in progress, breaking changes):
https://github.com/tokio-rs/axum
[7] Axum vs Actix, versions checked Dec 2026 (axum 0.8.9, tokio 1.54.2):
https://www.bloomsynth.com/steelhook/blog/axum-vs-actix-web/
[8] Debug Adapter Protocol overview (official):
https://microsoft.github.io/debug-adapter-protocol//overview.html
[9] DAP background, VS Code blog:
https://code.visualstudio.com/blogs/2018/08/07/debug-adapter-protocol-website#_why-the-need-for-decoupling-with-protocols
[10] Chrome DevTools MCP / CDP for network, console, Lighthouse audits:
https://www.trackingplan.com/blog/chrome-devtools-mcp-vs-playwright-mcp-digital-analysts
[11] CDP as JSON-over-WebSocket browser control channel:
https://proxymint.com/cdp-detection/
[12] rmp-serde crate metadata (maintenance: looking-for-maintainer):
https://docs.rs/crate/rmp-serde/latest/source/Cargo.toml
[13] rmp-serde 1.3.1 / ecosystem status:
https://github.com/pixhaus-app/pixhaus/blob/HEAD/docs/planning/ecosystem/01-foundations.md
[14] crossbeam-queue ArrayQueue source (Vyukov MPMC, force_push ring):
https://docs.rs/crate/crossbeam-queue/latest/source/src/array_queue.rs
[15] Tantivy versions (0.27.0, Oct 2026): https://zairalabs.ai/guide/libraries/tantivy/
[16] Tantivy crate (Lucene-like library, Win/macOS/Linux): https://lib.rs/crates/tantivy
[17] SQLite FTS5 (BM25, tokenizers, MATCH):
https://topolearnapp.com/learn/sqlite/fts5
[18] SQLite FTS5 tutorial (external-content tables, rank):
https://sqldocs.org/sqlite-full-text-search/
[19] petgraph releases (0.8.3, Sep 2025): https://lib.rs/crates/petgraph
[20] petgraph dominators source (O(V²) simple-fast, ~30k vertices):
https://docs.rs/crate/yuuang_petgraph/0.6.3/source/src/algo/dominators.rs
[21] Chrome DevTools memory terminology (dominators, retained size):
https://developer.chrome.com/docs/devtools/memory-problems/get-started
[22] Retained size / Lengauer–Tarjan in DevTools:
https://www.xettri.com/courses/frontend-engineering/memory-profiling-and-debugging/retained-size-vs-shallow-size
[23] Source maps vs DWARF (line table vs machine-address debug info):
https://www.engineer-atlas.dev/compilers/learn/source-maps
[24] Sentry symbolic (Rust symbolication, sourcemaps + DWARF/PDB):
https://@github.com/getsentry/symbolic
[25] Emscripten debugging (DWARF/source maps for WASM):
https://emscripten.org/docs/porting/Debugging.html
[26] Flame graphs (sampled stacks, interactive SVG):
https://eng-atlas.dev/articles/6140
[27] Drain paper (ICWS 2017, fixed-depth tree):
https://www.cse.cuhk.edu.hk/lyu/_media/conference/phe_icws2017_drain.pdf?id=students%3Aphd&
[28] Drain DAG variant (arXiv): https://arxiv.org/pdf/1806.04356
[29] OpenRouter OpenAI-compatible endpoints:
https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide
[30] OpenRouter BYOK documentation:
https://openrouter.ai/docs/client-sdks/go/sdks/byok/README
[31] Ollama OpenAI compatibility (subset, localhost:11434/v1):
https://www.tellworld.net/practice/practice-ollama-openai-compatibility
[32] Ollama OpenAI-compatible API summary:
https://biegao.ai/en/ollama-openai-compatible-interface-call-minimal-example/
[33] Self-hosted OpenAI-compatible servers (vLLM/llama.cpp/Ollama):
https://ai.roibest.com/blog/openai-compatible-api-self-hosted
[34] Ollama vs llama.cpp vs vLLM positioning:
https://dayfing.com/writing/local-llm-inference-servers/
[35] keyring crate platforms (Keychain/Credential Manager/Secret Service):
https://docs.rs/crate/keyring/3.2.1/source/README.md
[36] keyring crate docs (features, libdbus expectation, caveats):
https://docs.rs/keyring/4.0.0-beta.1/x86_64-pc-windows-msvc/keyring/
[37] AI agent security: prompt injection & tool abuse (OWASP LLM01/LLM06):
https://codeloopsoftware.com/blog/ai-agent-security-prompt-injection/
[38] Prompt injection and tool authorization for AI agents:
https://mojoauth.com/blog/prompt-injection-and-tool-authorization-for-ai-agents
[39] PyO3 building/distribution, abi3 stable ABI:
https://pyo3.rs/v0.20.0/building_and_distribution.html
[40] Maturin user guide (wheels Win/Linux/macOS):
https://www.maturin.rs/print
[41] PyInstaller spec files (binaries/datas):
https://pyinstaller.org/en/v6.5.0/spec-files.html
[42] PyInstaller usage (--add-binary/--add-data):
https://pyinstaller.org/en/v6.11.1/usage.html
[43] GitHub Actions runner labels/architectures:
https://github.com/pymodel/claude-architect/blob/HEAD/docs/research/2026-07-27-github-actions-runner-design.md
[44] macos-15-intel last x86_64 image, until Aug 2027:
https://github.com/d-oit/do-sift/issues/312

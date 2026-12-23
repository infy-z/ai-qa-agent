# AI QA Agent — Current Architecture Audit (for blueprint comparison)

Audited 2026-12-23 against the working tree in `~/workspace/ai-qa-agent`
(v0.8.0: `README.md`, `CHANGELOG.md`, `docs/RELEASE-v0.8.0.md`, code,
specs, workflows). No code was modified. Line counts are as audited.

## 1. Stack at a glance

| Layer | Choice |
|---|---|
| Language | Python (README badge 3.9+; CI builds/tests on 3.12; no `pyproject.toml`/`setup.py`, no lockfile) |
| Audit engine | **Stdlib only** — `urllib.request`, `html.parser.HTMLParser`, `re`, `json`, `gzip`, `sqlite3`. No `requests`/`httpx`/asyncio |
| Default UI (v0.8) | PySide6-Essentials ≥6.7,<6.13 (QtCore/QtGui/QtWidgets only, LGPLv3), Liquid Glass QSS theme in `qt_app.py` |
| Fallback UIs | Flet 1.1.4 (`glass_app.py`, pinned exactly) via `--flet`; Tkinter (`desktop_app.py`) via `--tkinter`, zero-dependency |
| Optional extras | Playwright (Chromium console errors + full-page screenshot; commented out in `requirements.txt`, **not bundled**); Node.js on PATH for inline-JS `node --check` |
| Storage | Local SQLite workspace + flat report files (HTML/MD/JSON) |
| Packaging | PyInstaller onedir (`ai-qa-agent-qt.spec`), GitHub Actions matrix |
| AI/LLM | **None.** Deterministic mode only; result dict hard-codes `deterministic_mode: True` and `ai_connector: "not configured…"` |
| Telemetry/logging | **None** — no analytics, crash reporting, update check, or `logging` module anywhere |

Dependencies are just two files: `requirements.txt` (PySide6-Essentials +
flet) and `requirements-dev.txt` (same + `pyinstaller>=6.0`). The core
auditor and Tkinter UI run with no installs at all.

## 2. Module map

```
auditor.py        2,968 lines — engine + CLI + HTML/MD report renderers (monolith, see §9)
qt_app.py           892 lines — PySide6 workspace UI (default)
glass_app.py        790 lines — Flet Liquid Glass UI (fallback, 1 release)
desktop_app.py      356 lines — launcher/router + Tkinter UI + self-test + report paths/export
ai_qa/            1,092 lines total — blueprint-structure package (v0.7)
  contracts.py      111  presets, lifecycle states, fingerprint, manual-review tasks, SCHEMA_VERSION=2.0
  rules.py          208  35-rule registry + post-hoc classify()
  persistence.py    210  SQLite Store (projects/runs/findings/occurrences)
  platform.py       140  Shopify/WordPress/Static/SPA detection + static packs
  accessibility.py  106  inline contrast, touch-target hints, placeholder-only labels (WCAG-mapped)
  coverage.py        98  checked/passed/failed/skipped/inconclusive per category
  reports.py        116  coverage/changes/manual/platform sections for MD+HTML
  findings.py        49  fingerprint annotation, lifecycle summary, run comparison
  crawl.py           29  allowed-hosts + scope-preview helpers (thin; real crawl is in auditor.py)
  __init__.py        25  re-exports
tests/              952 lines, 5 files (see §8)
site/index.html           static landing page
reports/<domain>/         sample report.html/.md/.json for 7 audited sites, committed to repo
docs/                     RELEASE-v0.8.0.md, BLUEPRINT-GAP.md, MACOS-BUILD-RESEARCH.md,
                          QT-LGPL-COMPLIANCE.md, screenshots, hero.svg
*.spec                    ai-qa-agent-qt.spec (current); ai-qa-agent.spec + AI-QA-Agent.spec (legacy v0.4 onefile)
.github/workflows/        build-desktop.yml, auto-retry-macos.yml
```

Key structural fact: `ai_qa/` is a **thin blueprint layer around the
monolith**, not a decomposition of it. Crawling, fetching, parsing, most
checks, scoring, enrichment and both report renderers still live in
`auditor.py`. `auditor.py` imports `ai_qa` in a try/except with a
single-file fallback (`Store = None`, schema "2.0") so the file still runs
standalone. `qt_app.py` imports helpers from both `desktop_app.py`
(paths/export/self-test) and `glass_app.py` (`filter_issues`,
`category_status`, score colour/label) — the Flet module is imported even
in the Qt build (safe only because `glass_app.py` imports `flet` lazily).

## 3. Audit capabilities (checks)

Marketing says "100+ checks"; the formal registry is **35 rules**
(`ai_qa/rules.py`: NAV×2, BUG×7, SEO×13, GEO×2, FONT×1, PERF×5, MOB×2,
A11Y×5, SEC×2, PLAT×1), each with ID, version (`RULES_VERSION="1"`),
severity rationale, applicability, message patterns, optional WCAG ref.
Individual assertions inside those rules number well over 100. Eight
categories: Bugs, SEO, GEO/AEO, Fonts, Performance, Mobile,
Accessibility, Security. Scoring: severity weights critical 20 / major 5
/ minor 1 / info 0, summed with per-category caps (Bugs 25, SEO 12,
GEO/AEO 8, Fonts 6, Performance 12, Mobile 10, Accessibility 10,
Security 12) → health score /100.

- **Bugs:** homepage/inner-page HTTP status, broken links (sampled,
  HEAD with GET fallback on 405/501), broken JS/CSS/IMG/FONT assets,
  broken `#anchor` targets, duplicate IDs, mixed content, missing
  `lang`/charset, forms (no submit, unlabelled inputs), inline JS syntax
  (Node), unbalanced CSS braces, console errors (Playwright only).
  401/403/429 that look like bot-protection/login walls (auth-path hints,
  Cloudflare headers/body hints) are downgraded to `info`, never
  "broken" — a deliberate false-positive guard.
- **Technical SEO:** title/meta presence+length+cross-page duplicates,
  canonical presence/mismatch/self-reference, per-page robots
  `noindex`/`nofollow`, robots.txt group-aware directive parsing
  (blocking Disallows, missing Sitemap line), sitemap.xml URL count +
  sampled status, redirect chains (manual hop-by-hop, sampled internal
  links), www/non-www + http→https host-variant consistency, URL
  structure, heading order skips, internal-link depth/orphans,
  trailing-slash duplicates, generic anchor text, image
  filenames/alt/dimensions, Open Graph/Twitter, hreflang (+x-default),
  favicon.
- **GEO/AEO:** JSON-LD parse + required-field validation
  (Organization/Product/FAQPage/BreadcrumbList/Article…), entity/FAQ
  schema presence, question-style headings, `llms.txt`.
- **Fonts:** service detection (Google/Adobe/Bunny/Font Awesome),
  `font-display`/FOIT risk, families/weights, woff2 vs ttf/otf/eot,
  large font files, preload.
- **Performance (static only):** sampled page weight, request count,
  oversized images/assets, render-blocking CSS/JS (exact tags),
  gzip/Brotli presence, cache headers, TTFB/load per page, large DOM,
  unminified assets. **No Core Web Vitals** — explicitly skipped in
  coverage with reason.
- **Mobile (markup/CSS only):** viewport, fixed widths (exact inline
  style), tiny fonts, `@media` presence, pinch-zoom blocking. No
  rendered viewport testing.
- **Accessibility:** alt text, labels, empty buttons/links, H1
  structure, inline-style contrast ratio (WCAG 1.4.3), touch-target
  hints (<24px inline, 2.5.8), placeholder-only labels; 6 manual-review
  tasks (keyboard, screen reader, rendered contrast, journeys, CWV,
  visual baselines) shipped in every report.
- **Security:** HTTPS, password-over-HTTP, HSTS/CSP/X-Content-Type-Options
  presence with recommended values (X-Frame-Options recorded only).
- **Platform packs:** deterministic Shopify/WordPress/Static/SPA
  detection (markup/header scoring with evidence + confidence) and
  static checks per platform (product schema/cart link/variant hint;
  PHP warnings/generator/permalinks; relative assets/favicon; SPA
  empty-HTML warning).

Every issue is enriched (`enrich_issue`) into a structured record:
`QA-###` id, severity, category, title, page URL, exact location
(element/selector/attribute/value), code snippet (≤320 chars), measured
evidence, why-it-matters, fix steps, effort/impact — the why/fix text
comes from a ~50-entry keyword table (`_WHY_FIX`), not from the check
itself. `ai_qa.rules.classify()` then attaches ruleId/version, status
(candidate for info/heuristic, else confirmed), confidence
(low/medium/high by heuristic keywords), expected/observed, reproduction
steps, browser/viewport labels, WCAG where mapped.

**Coverage honesty** is a real design feature: per-category
checked/passed/failed/skipped/inconclusive derived from rule counts;
7–8 skipped checks always listed with reasons (journeys, CWV, keyboard,
rendered contrast, visual baselines, AI explanations, GSC/Ahrefs, plus
Playwright when absent) and excluded from denominators.

## 4. Data flow

```
CLI (auditor.py main) ─┐
Qt AuditWorker (QThreadPool QRunnable, progress Signal, threading.Event cancel) ─┤
Flet thread / Tkinter queue thread ─┘
        │  auditor.run_audit(url, max_pages, max_links, out_dir,
        │                    progress_callback, preset, project, store_path, cancel_event)
        ▼
_normalize_url (adds https://, allows localhost + file:// local HTML, rejects other schemes)
fetch_full homepage (urllib GET, UA "AI-QA-Agent/0.8.0", gzip, 2 MB body cap, TTFB/load timing)
PageParser (HTMLParser subclass: links/images/forms/headings/meta/JSON-LD/
            scripts/styles/ids/inline styles, each with raw-tag snippets)
homepage checks → bug/platform/accessibility checks → link probes (sequential)
→ redirect chains + host variants → CSS fetch (≤5) → mobile_checks
→ deep_checks (assets, fonts, performance, Node JS check, JSON-LD,
               robots/sitemap/llms.txt, security headers)
→ crawl_pages BFS same-host inner pages (sequential) → cross_page_checks
→ playwright_extras (optional) → score_issues → enrich_issue ×N
→ rules.classify → findings.annotate (fingerprints) → build_coverage
→ result dict (schema_version 2.0; old severity/category/message keys kept)
→ Store.record_run (if project) → changes/lifecycle vs previous run
→ write report.json + report.md + report.html into out_dir
        ▼
UI renders result dict (score ring, 8 category cards, findings table+detail);
contact_links() builds pre-filled mailto:/tel:/wa.me URLs (top-5 issues)
```

Presets (`ai_qa/contracts.py`): Quick 3 pages/10 links, Standard
10/25 (default), Deep 25/50, Custom. Cancel is cooperative: the
`cancel_event` is only checked inside `progress()` calls, so a long
single fetch/probe cannot be interrupted mid-request. History failures
never break an audit (`history_error` recorded in the result).

## 5. Storage

- **SQLite workspace:** `~/AI-QA-Agent-Reports/workspace.db`
  (`ai_qa/persistence.py:Store`). Four tables, created with
  `CREATE TABLE IF NOT EXISTS`, **no migrations, no `user_version`, no
  foreign keys, no indexes beyond UNIQUE constraints, no WAL**:
  - `projects(id, name, url, allowed_hosts JSON, preset, max_pages, created_at, UNIQUE(url,name))`
  - `runs(id, project_id, started_at, score, final_url, pages_crawled, comparable_pages JSON)`
  - `findings(id, project_id, fingerprint, rule_id, category, severity, status, title, page_url, first_seen, last_seen, last_verified, occurrence_count, affected_pages JSON, detail JSON, UNIQUE(project_id,fingerprint))`
  - `occurrences(id, run_id, fingerprint, page_url, status)`
- **Lifecycle:** fingerprint = SHA-256[:20] of ruleId + normalized route
  (host+path, tracking params stripped) + element identity (or
  number/URL-stripped message fallback). On re-run: new / still-present /
  intermittent (was resolved, reappeared) / accepted (preserved) /
  **resolved only if the finding's page was comparable** (homepage or a
  crawled page with status <400) and the assertion no longer fires;
  otherwise inconclusive. Manual status API exists
  (`set_finding_status`: accepted/candidate/confirmed) but **no UI exposes
  it** in v0.8.
- **Reports:** `~/AI-QA-Agent-Reports/<domain>/report.{html,md,json}`
  from the desktop UIs; CLI defaults to `reports/<domain>/` relative to
  CWD. Each run overwrites the same three filenames (history lives only
  in SQLite, and only as finding subsets — full result JSON is not
  archived per run). Optional Playwright `screenshot.png` beside them.
- No settings persistence at all: no QSettings/config file; preset/pages
  reset every launch. Settings view is a static text page.

## 6. UI

- **Qt (default):** sidebar nav (Audit · Projects · Findings · Reports ·
  Journeys (roadmap) · Integrations (roadmap) · Settings) over a
  `QStackedWidget`. Only **Audit and Projects are real views**; Findings
  is a hint page pointing back to Audit, Reports/Journeys/Integrations/
  Settings are static text cards. Audit view: URL + preset + pages +
  scope preview, Run/Cancel, progress bar, score ring (custom
  `QPainter` widget), 8 category glass cards, coverage/changes line,
  sortable findings `QTableWidget` (rule/severity/category/finding/
  status) + detail pane, search + category/severity/status filters,
  copy-detail, open/export report, contact-Md card (Email/Call/WhatsApp).
  Projects view: SQLite table (project/URL/last score/open findings/last
  run), double-click loads URL. Audits run on `QThreadPool`; UI never
  blocks. `--self-test`, `--screenshot`, `--run-url` modes for
  verification.
- **Flet fallback:** same workspace concept in Flutter-rendered glass UI;
  **Tkinter fallback:** classic grouped-issues window. Both kept "one
  release" — but note the packaged Qt build excludes `flet` and
  `tkinter`, so the fallbacks only work from a source install.
- Launcher `desktop_app.py:main` routes Qt → (ImportError) Tkinter;
  `--flet`/`--tkinter` explicit. Only `ImportError` is caught — a broken
  PySide6 install that raises differently crashes the launcher.

## 7. Packaging & CI

- `ai-qa-agent-qt.spec`: PyInstaller **onedir, windowed**
  (`console=False`), entry `desktop_app.py`, hiddenimports
  auditor/qt_app/glass_app/ai_qa, bundles `docs/QT-LGPL-COMPLIANCE.md`,
  **excludes** all GPL-only/unused Qt modules (QtCharts, QtWebEngine,
  QtQuick/Qml, QtMultimedia, QtSql, …) plus `flet`, `playwright`,
  `tkinter`; UPX off (Qt libs stay replaceable for LGPL); macOS
  `BUNDLE` → `AI-QA-Agent.app`, bundle id `com.infy-z.ai-qa-agent`, no
  icon, **unsigned on every platform** (`codesign_identity=None`, no
  entitlements, no notarization, no Windows signing).
- `.github/workflows/build-desktop.yml` (205 lines): triggers on
  workflow_dispatch, push to `main`, tags `v*`; `contents: write`;
  concurrency group cancels superseded non-tag runs.
  - `test` job (ubuntu, Python 3.12, Qt system libs, `QT_QPA_PLATFORM=offscreen`):
    full unittest suite + desktop/qt/glass self-tests.
  - `build` job (needs test, fail-fast off): `windows-latest` →
    `AI-QA-Agent-Windows.zip` (zipped onedir folder), `ubuntu-latest` →
    `AI-QA-Agent-Linux.tar.gz`.
  - `build-macos` job (needs test, fail-fast off): **two always-on
    arch jobs** — `macos-15` (arm64) → `AI-QA-Agent-macOS-AppleSilicon.zip`,
    `macos-15-intel` (x86_64) → `AI-QA-Agent-macOS-Intel.zip`; each
    verifies runner arch (`uname -m`) and built binary arch (`file`),
    packages the `.app` with `ditto`. No universal2 binary.
  - Release attach: on tag push, or a `main` commit message containing
    the literal `v0.8.0` (hard-coded per release), assets attach via
    `softprops/action-gh-release@v2`; macOS jobs append without touching
    notes. Windows/Linux never wait for Mac runners.
- `.github/workflows/auto-retry-macos.yml`: on Build Desktop completion
  with failure and attempt <6, inspects job annotations for
  runner-capacity cancellation ("not acquired by Runner" or cancelled
  macOS job with no runner), sleeps 5 min, `gh run rerun --failed`.
  Genuine failures are not retried.
- Legacy specs (`ai-qa-agent.spec`, `AI-QA-Agent.spec`) are v0.4-era
  onefile/UPX builds, unused by CI but still in the repo root — a
  confusion risk for contributors.
- Verified v0.8.0 release sizes (per project records): Windows 40.4 MB,
  Linux 73.8 MB, macOS Apple Silicon 28.0 MB, macOS Intel 30.5 MB.

## 8. Tests

**81 tests** (`python -m unittest discover -s tests`), all offline,
~0.1 s. Verified this audit: `Ran 81 tests … OK (skipped=3)` — the 3
skips are Qt window smoke tests (`PySide6 not installed` in this
environment; they run in CI offscreen).

| File | Tests | Covers |
|---|---|---|
| `tests/test_auditor.py` | 42 | title parsing, bot-protection, fonts, performance, bugs, SEO, scoring/engine |
| `tests/test_blueprint_workspace.py` | 12 | presets/rules, persistence lifecycle, coverage/platform/a11y, seeded-defect fixture recheck |
| `tests/test_deep_detail.py` | 13 | deep detail, contact links, filtering |
| `tests/test_qt_ui.py` | 8 | Qt helpers + offscreen window smoke (3 need PySide6) |
| `tests/test_glass_ui.py` | 6 | Flet helpers, glass report |

Plus three `--self-test` offline fixture audits (desktop/qt/glass).
No coverage measurement, no lint/type-check config, no network/integration
tests, no UI tests for Flet/Tkinter windows, no packaging smoke test
beyond CI self-tests. Test style is unit-level on pure check functions
with synthetic parsers — the check functions were designed
"pure/offline-testable", which is a genuine strength.

## 9. Extension points

Usable today:
- **Engine API:** `auditor.run_audit(...)` with progress callback, preset,
  project, store path, cancel event; backward-compatible `audit()` and
  `Issue` tuple (severity, category, message) + `.detail` dict.
- **Check functions** are pure-ish `(parser, final_url, …) -> issues`;
  new static checks slot into `run_audit`/`deep_checks` and inner-page
  subset in `crawl_pages`.
- **`ai_qa` seams:** `platform_checks` (new platform pack = detection
  scoring + branch), `accessibility_checks`, `coverage.skipped_checks`
  (honest roadmap placeholders), `reports.py` section builders,
  `contracts.PRESETS`/`MANUAL_REVIEW_TASKS`, `Store` API.
- **Rule registry:** adding a rule = one tuple in `_RULE_DEFS`; coverage
  counts derive automatically.
- **Optional capabilities** degrade gracefully: Playwright, Node,
  `ai_qa` package itself.
- **UI:** three interchangeable windows over one engine/result dict;
  result JSON is schema-versioned (2.0) with old keys retained.

Missing/friction:
- **No plugin system** — no entry points, registry of executable checks,
  or config-driven rules. Rules are **post-hoc message-pattern
  classification**, not check objects: adding one real check means
  editing `auditor.py` (logic) + `_WHY_FIX` (copy) + `rules.py`
  (patterns) + possibly `coverage.py`, and a message reword can silently
  reclassify findings to the category fallback rule.
- No connector interface (AI providers, GSC, PageSpeed, Ahrefs are
  roadmap strings), no scheduler/notifications, no journey/test-config
  model, no auth/session handling for audited sites, no API/server mode.

## 10. Weaknesses & limits

**Architecture**
- `auditor.py` monolith (2,968 lines): fetch, parse, ~15 check
  functions, enrichment copy-table, scoring, CLI, and both report
  renderers in one file; `ai_qa/` wraps rather than decomposes it.
  `crawl.py` (29 lines) is helpers only — actual crawl logic, scope
  enforcement and robots handling are not where the blueprint structure
  implies. Allowed-hosts is recorded on projects but the crawler itself
  hard-codes same-`netloc` BFS; `in_scope()` is unused by the crawl.
- Broad `except Exception` swallowing (22 sites across engine/UI/ai_qa),
  including progress callbacks, CSS fetch, Node check, history, and
  project refresh — failures become silent absence.
- No `pyproject.toml`, lockfile, lint/type config; Python floor (3.9+)
  vs CI (3.12) untested at the floor; PySide6 range is wide.

**Performance / crawl behaviour**
- **Fully sequential networking**: link probes, asset probes, redirect
  chains, CSS fetches and inner-page crawls run one at a time on the
  single audit thread (UI thread is protected, engine is not parallel).
  Timeouts 8 s (probes) / 15 s (pages) mean a slow site at Deep preset
  (25 pages + 50 links + ~43 asset probes + chains) can take minutes;
  no per-host rate limiting, retry, or connection reuse (fresh
  `urlopen` per request, no keep-alive/session).
- Sampling caps everywhere (links per preset; assets 15 JS/10 CSS/10
  IMG/8 FONT; CSS sources 5; redirect chains 6 links; sitemap URLs 5;
  inline scripts 10) — findings are homepage-weighted; inner pages get
  only a subset of checks (title/H1/viewport/alt/anchors/dup-IDs/heading
  order/image filenames/robots meta), not fonts/perf/security/schema.
- Homepage body truncated at 2 MB (500 KB on HTTP error) with no
  "truncated" flag in coverage; gzip decoded, Brotli not requested
  (`Accept-Encoding: gzip` only).
- Crawler does not consult robots.txt disallows for its own crawl, does
  not use sitemap discovery, no JS rendering by default (SPA content
  largely invisible; Playwright path is homepage-only, console+screenshot
  only, `networkidle` 30 s).
- Cancel only takes effect at progress checkpoints.

**Logging / telemetry / observability**
- No logging framework, log file, crash handler, telemetry, analytics,
  or update check. Windowed packaged builds (`console=False`) have
  nowhere for tracebacks to go; user-facing errors are generic
  ("Something went wrong (Type: msg)"). Support/debugging relies on
  `--self-test` and screenshots. (Privacy upside: nothing leaves the
  machine except audit GETs and user-clicked contact links.)

**AI features**
- None implemented despite the product name: no LLM calls, embeddings,
  AI explanations, or provider connectors; "AI" surface is GEO/AEO
  readiness checks + roadmap labels. Any blueprint phase-7 work starts
  from zero (no key storage, prompt layer, or result-annotation seam
  beyond the `ai_connector` string).

**Secret handling / safety**
- Nothing to leak by design today: no API keys, env vars, keyring, or
  credential storage anywhere; SQLite and reports are plaintext local
  files; contact email/mobile are hard-coded public constants (approved
  for in-app display).
- But: report snippets/evidence copy raw HTML/attribute values from the
  audited site with **no redaction** — tokens embedded in page markup
  would land in shareable HTML/JSON reports. `_normalize_url` allows
  `localhost` and `file://` targets and there is no private-IP/SSRF
  guard — fine for a local desktop tool, unsafe if the engine is ever
  hosted as a service. Audited-site input is escaped in HTML reports
  (`html.escape` in section builders/renderers), and the audit itself is
  read-only GET/HEAD (no form submission, no login).
- Unsigned binaries on all platforms (SmartScreen/Gatekeeper
  click-through), no auto-update, hard-coded release version string in
  the workflow attach condition.

**Data**
- SQLite schema has no migration path — any column change breaks
  existing `workspace.db` files silently (`IF NOT EXISTS` only).
  Findings store only a detail subset (ruleId/message/location/snippet/
  evidence); runs store no full result, so historical reports cannot be
  regenerated. Report files overwrite per domain. No backup/export of
  the workspace; no multi-user/sync.

## 11. One-paragraph summary for blueprint comparison

v0.8.0 is a **local-first, deterministic, static-HTTP website auditor**:
a stdlib-only Python engine (2,968-line `auditor.py`) wrapped by a thin
blueprint package (`ai_qa/`, 1,092 lines: contracts/rules/findings/
persistence/platform/accessibility/coverage/reports), presented through
a PySide6 Qt Widgets workspace (Flet + Tkinter fallbacks from source),
persisting projects/runs/findings with fingerprint lifecycle in local
SQLite, emitting HTML/MD/JSON reports (schema 2.0), and shipping
unsigned PyInstaller onedir bundles for Windows, Linux, macOS Apple
Silicon and macOS Intel via GitHub Actions with capped Mac-runner
auto-retry. It implements blueprint Phases 0–1, 3 (recheck/lifecycle),
5 (static packs) and 6 (distribution), with Phase 2 foundations;
journeys (4), scheduling/notifications, search/AI connectors (7), any
LLM feature, logging/telemetry, and rendered-browser QA beyond optional
Playwright console/screenshot remain unbuilt and are honestly labelled
skipped/roadmap in-app and in reports. 81 offline unit tests pass
(3 Qt smoke tests skip without PySide6).

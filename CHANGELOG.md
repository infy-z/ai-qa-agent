# Changelog

All notable versions. Older versions stay downloadable from GitHub Releases/tags.

## v1.1.1 — 2026-12-26
**Anexo v1.1.1 — Windows Fixes & Faster Boot.** Fix release from real
Windows testing of v1.1.0. Release notes:
[docs/RELEASE-NOTES-v1.1.1.md](docs/RELEASE-NOTES-v1.1.1.md).
- **Fixed `[WinError 5] Access is denied: 'reports'`:** reports,
  exports and workspace DB now write to per-user app data
  (`%APPDATA%\com.fyntirix.anexo\` on Windows), never the install
  folder; legacy reports migrated copy-only
- **Fixed missing window buttons:** native minimize/maximize/
  close on Windows; macOS/Linux controls verified same pass
- **Fixed boot logo:** final logo as small preloaded PNG, instant
  splash, startup checks in background
- **Windows signing prepared:** CI signing hooks (SignPath first,
  paid fallback documented) + [docs/SIGNING.md](docs/SIGNING.md);
  builds remain unsigned until certificate is issued —
  SmartScreen: **More info → Run anyway**
- **README:** v1.1.1 highlights, download/install table, data
  locations, code signing policy; static banner/final logo unchanged

## v1.1.0 — 2026-12-26
**Anexo v1.1.0 — Packaging & Reliability Update.** Packaging and
reliability release following the 2026-12-26 effectiveness review of
v1.0.0. Release notes:
[docs/RELEASE-NOTES-v1.1.0.md](docs/RELEASE-NOTES-v1.1.0.md).
- **Packaging:** clean-machine fixes for the bundled Python sidecar
  (project listing, CI sidecar build, browser discovery) so the shipped
  package does not depend on a system Python or a downloaded Chromium
- **Debugging-only, enforced at the source:** legacy SEO/GEO/font
  marketing-audit findings are removed before anything is persisted or
  exported, instead of being relabelled; one redactor covers exports
- **Capability status (Preview — coming in v1.2):** Live Browser Attach,
  BYOK sending (v1.1 stores the key in the OS keychain and previews the
  redacted payload; nothing is sent), Slack/Teams/Linear/GitHub delivery
  (no TLS sender wired), PDF and `.debugpack` export (Markdown/HTML/JSON
  work), source-map symbolication (stack parsing works), EWMA/Drain on
  live logs (fingerprint grouping of session errors works), live PID
  monitoring (one-shot snapshot + 30s command capture work), bundled
  `anexo-cli` (build from source), OTLP lines / MCP findings in the UI
- **README:** prominent v1.1.0 section, capabilities table limited to
  wired behaviour, Known Limits section; static banner/final logo
  unchanged; asset naming unchanged; builds still unsigned

## v1.0.0 — 2026-12-24
**Anexo — Debug Agent** (formerly DebugAgent v0.9, AI QA Agent ≤ v0.8).
Biggest/final v1.0 upgrade, in place — existing projects, history and
BYOK keys migrate with automatic `.bak` backup; no version is removed.
Release notes: [docs/RELEASE-v1.0.0.md](docs/RELEASE-v1.0.0.md).
- **Identity:** Anexo — Debug Agent, bundle ID `com.fyntirix.anexo`,
  final orbit-ring + spark logo (`docs/branding/anexo-logo-final.webp`)
  across app icons (ICO/ICNS/PNG), animated README hero
  (`docs/assets/hero.svg`), README and release art
- **3-domain scope:** websites, web applications and software
  (desktop apps, CLIs, backend APIs, microservices, daemons);
  SEO/GEO/font marketing-audit positioning stays removed
- **4 platforms, one package each:** Windows x64 NSIS `.exe` (+ `.msi`),
  macOS Apple Silicon `aarch64.dmg`, macOS Intel `x64.dmg` (separate
  native runners, architecture-verified), Linux x64 **single AppImage**
  built on Ubuntu 22.04 with `--bundles appimage` — no `.deb`, `.rpm`
  or tarball; fixes the oversized (~228 MB) v0.9 Linux package
- **Capture:** console/network, live browser attach, stack traces with
  source maps, process/PID monitor, log-file watcher, API probe,
  100k ring buffer + Drain clustering, EWMA anomaly/regression,
  root-cause DAG, evidence timeline, reproduction steps, fix packs,
  human-approved apply sandbox, recheck proof
- **Local endpoints:** OTLP `127.0.0.1:4318`, MCP `127.0.0.1:4319/mcp`
  + `anexo-cli` stdio bridge (loopback only, never `0.0.0.0`)
- **Reports:** PDF, standalone HTML, Markdown, JSON, `.debugpack`
  export/import; opt-in Slack/Teams/Linear/GitHub delivery;
  secrets in OS keychain, PII redaction before any delivery
- **AI:** BYOK any model (Claude, Gemini, OpenAI, OpenRouter,
  Ollama/local, any OpenAI-compatible); redacted payload preview;
  offline heuristic debugging with no key
- **Docs/CI:** big-company README with animated hero + download matrix,
  install guide (`docs/INSTALL.md`), CI on `master`/`upgrade/**`/
  `anexo/**`, legacy v0.8/v0.9 workflows fenced to their tags so they
  cannot overwrite v1.0 release assets or notes, macOS capacity
  auto-retry extended to the Anexo release workflow

## v0.9.0 — 2026-12-24
**DebugAgent — AI Debugging Workspace** (formerly AI QA Agent; repo
`infy-z/debug-agent-ai`). Biggest update yet:
- **Tauri 2 + React 19 + Rust** shell (Electron skipped); Qt v0.8 fallback kept
- **Total debugging pivot:** SEO/GEO/font marketing-audit removed from
  product surface; debug any software, website or web application
- **Agentic BYOK any model:** Claude, Gemini, OpenAI, OpenRouter,
  Ollama/local, any OpenAI-compatible/open model; OS keychain,
  secret-redacted payload preview, offline heuristic AI
- **Debugging core:** console/network capture, stack symbolication,
  100k log ring buffer + Drain clustering, EWMA anomaly/regression,
  root-cause DAG, slowest-things waterfall, evidence timeline,
  reproduction steps, fix packs, human-approved apply_fix sandbox
- **Parity:** Projects/SQLite history wired, open/export report
  (MD/HTML/JSON), cancel running scan, Python sidecar bundling
  (PyInstaller spec + build script + 4-platform workflow)
- Platforms: Windows, Linux, macOS Intel, macOS Apple Silicon

## v0.8.0 — 2026-12-23
PySide6 Qt Workspace release (framework migration Md asked for;
prototype comparison recommended Qt Widgets over wxPython/Flet for
the professional workspace roadmap):
- **New default UI (`qt_app.py`, PySide6 Qt Widgets + Liquid Glass
  QSS):** sidebar navigation Audit/Projects/Findings/Reports/
  Journeys (roadmap)/Integrations (roadmap)/Settings, URL + preset +
  pages + Run/Cancel, live progress, score ring, 8 category cards,
  coverage/changes line, sortable findings table with detail pane
  (exact page/element, code snippet, evidence, why, fix steps,
  rule/WCAG/fingerprint, expected/observed, reproduction steps),
  search + category/severity/status filters, copy issue detail,
  open/export reports, projects/history table from SQLite
  (double-click loads URL), contact Md card/footer
  (zahidmd248@gmail.com · +91 9315102817, Email/Call/WhatsApp)
- **Threading:** audits run on QThreadPool workers with progress
  signals + cancel; UI never freezes
- **Fallbacks kept one release:** Flet UI via `--flet`, Tkinter via
  `--tkinter`; audit engine/SQLite/reports unchanged
- **Packaging:** PyInstaller onedir spec `ai-qa-agent-qt.spec`
  (faster startup; Qt libs separate/replaceable); Windows asset is
  now a zip of the bundle, Linux a tar.gz, macOS zipped .app
- **Licence:** PySide6-Essentials only (QtCore/QtGui/QtWidgets,
  LGPLv3); GPL-only Qt modules explicitly excluded in the spec;
  attribution/compliance note bundled
  (docs/QT-LGPL-COMPLIANCE.md)
- **macOS Intel + Apple Silicon packages (workflow):** root cause
  of missing Mac downloads was GitHub hosted Mac runner shortage —
  job cancelled before starting, not upload/size/auth
  (docs/MACOS-BUILD-RESEARCH.md). Per Md's clarification, workflow
  now ALWAYS builds both architectures as separate packages:
  `macos-15` (arm64) → `AI-QA-Agent-macOS-AppleSilicon.zip` and
  `macos-15-intel` (x86_64) → `AI-QA-Agent-macOS-Intel.zip`, each
  architecture-verified (`uname -m` + `file`, job fails on wrong
  arch), fail-fast off so one Mac pool never blocks the other,
  full tests on Linux only, pip cache, concurrency guard, capped
  auto-retry for capacity cancellations of either/both Mac jobs,
  each asset appended to the Release without overwriting notes.
  Release/README clearly tell users which file their Mac needs
  (About This Mac → Chip). NOTE: workflow files need Md's Chrome
  commit (GitHub App lacks workflows permission); macOS downloads
  are verified only when a real run attaches both zips to the
  release
- **GitHub presentation:** README v0.8 section with Qt screenshots,
  animated hero updated, complete features/what-changed, release
  notes in docs/RELEASE-v0.8.0.md
- 81 offline tests (73 + 8 Qt), Qt offscreen smoke tests; verified
  example.com audit through Qt UI: 69/100, 20 issues

## v0.7.0 — 2026-12-22
Blueprint Workspace release (from Md's AI-QA-Product-Blueprint.md;
gap analysis in docs/BLUEPRINT-GAP.md — Python/Flet retained per
blueprint §3/§14, structure implemented as ai_qa/ modules):
- **Projects + history:** SQLite workspace (~/AI-QA-Agent-Reports/
  workspace.db) — projects, audit runs, findings, occurrences;
  Quick/Standard/Deep/Custom presets, scope preview, cancel
- **Finding lifecycle:** fingerprint (rule + route + element),
  candidate/confirmed/intermittent/resolved/accepted/inconclusive;
  resolved only after a comparable recheck, inconclusive when the
  page was not comparable; changes-since-last-run summary
- **Rule registry:** NAV/BUG/SEO/GEO/FONT/PERF/MOB/A11Y/SEC/PLAT
  rule IDs + version, severity rationale, applicability; findings
  carry status/confidence/expected/observed/reproduction steps/WCAG
- **Coverage reporting:** per-category checked/passed/failed/skipped/
  inconclusive; skipped checks listed with reasons and excluded from
  denominators (never passed); browsers/viewports actually used;
  severe confirmed failures shown independently
- **Platform packs:** deterministic Shopify/WordPress/static/SPA
  detection + static checks (product schema/cart/variant hints, PHP
  warnings/generator/permalinks, relative assets/favicon, SPA
  empty-HTML warning); journeys/cart/checkout = roadmap
- **Accessibility expansion:** WCAG mapping, inline contrast ratio,
  touch-target hints, placeholder-only labels, manual-review tasks
- **Workspace UI:** left navigation Projects/Audit/Findings/Reports/
  Journeys (roadmap)/Integrations (roadmap)/Settings, status filter,
  coverage & changes card; deterministic mode, no AI key needed
- **Reports:** project/run/coverage/changes/manual tasks/platform in
  HTML/Markdown; JSON schema_version 2.0 (old keys kept)
- **GitHub presentation:** animated coding hero (typing audit
  pipeline + lifecycle), complete features list, blueprint roadmap
  table (implemented vs planned), detailed release notes
- 73 offline tests (61 + 12 blueprint workspace, incl. seeded-defect
  fixture recheck)

## v0.6.0 — 2026-12-22
Deep Technical Detail + Contact release:
- **Deep issue framework:** every issue is now a structured record
  (id `QA-001`…, severity, category, title, page URL, exact location
  {element, selector, attribute, value}, code snippet of the offending
  HTML/CSS/JS, measured evidence, why it matters, step-by-step fix,
  effort/impact) in the app, HTML report (expandable detail blocks),
  Markdown report and JSON (`contact` object added; old
  severity/category/message keys kept for compatibility)
- **New technical SEO checks:** canonical mismatch/self-reference,
  per-page robots noindex/nofollow, robots.txt group-aware directive
  parsing (blocking Disallow rules, missing Sitemap line), sitemap.xml
  URL count + sampled URL status, redirect chains (hop-by-hop),
  www/non-www + http→https host consistency, URL structure (length,
  underscores, uppercase, parameters), generic anchor text, structured
  data required-field validation (Organization/Product/FAQPage/
  BreadcrumbList/Article…), crawl depth + orphan hints, trailing-slash
  duplicate URLs, hreflang x-default
- **Contact Md in the app + every report:** "Get these bugs fixed"
  glass card — Md Zahid, AI QA & Technical SEO,
  zahidmd248@gmail.com, +91 9315102817 — with Email (mailto pre-filled
  with site, score, top 5 issues), Call (tel:) and WhatsApp (wa.me)
  buttons; pricing audit/fix from ₹4,999, monitoring ₹2,999/month;
  contact footer on the home screen
- **Search & filter** issues by keyword/category/severity in the glass
  UI; copy any issue's full detail to clipboard
- **Animated README hero** (`docs/hero.svg`, CSS/SMIL animation),
  badges, download table, sample issue detail, version history, FAQ;
  detailed release notes as standing repo style
- Parser now records exact element snippets (links, images, forms,
  headings, meta, ids, inline styles) for precise locations
- 61 offline unit tests (48 + 13 deep-detail/contact/filter)

## v0.5.0 — 2026-12-22
Liquid Glass UI release:
- **New desktop UI** (`glass_app.py`, built with
  [Flet](https://github.com/flet-dev/flet) 1.1.4, Apache-2.0 — Flutter
  rendering in pure Python): futuristic iOS-style frosted-glass design —
  translucent blurred cards over a soft cream/blue gradient, large
  rounded corners, pill URL field, glowing Run Audit button, progress
  bar, big circular score ring, severity chips, and a category glass-card
  grid (Bugs, SEO, GEO/AEO, Fonts, Performance, Mobile, Accessibility,
  Security) with status pills; expand a card to see issues with
  plain-English fix hints. Open/export HTML/Markdown/JSON reports as
  before; reports save to `~/AI-QA-Agent-Reports/<domain>/`
- **HTML report redesigned** to match: glass cards (backdrop blur), SVG
  score ring, category grid at a glance, fact pills, pages-crawled table
  — same information as before; Markdown/JSON formats unchanged
- Classic Tkinter UI kept as a zero-dependency fallback
  (`python3 desktop_app.py --tkinter`); `desktop_app.py` now opens the
  Liquid Glass UI by default when Flet is installed
- Packaging: `flet pack` (PyInstaller under the hood) in GitHub Actions
  for Windows/macOS/Linux; the app is larger than v0.4 (~108 MB on Linux)
  because it bundles the Flutter runtime. Still unsigned (SmartScreen /
  Gatekeeper click-through as in v0.4)
- Audit engine, checks and scoring unchanged from v0.4.0
- 48 offline unit tests (42 engine + 6 glass UI/report)

## v0.4.0 — 2026-12-22
Desktop App release:
- **Desktop app** (`desktop_app.py`, Tkinter, zero dependencies): paste a
  URL, one-click audit with progress, score + issues grouped by category
  (Bugs, SEO, Fonts, Performance, Mobile, Accessibility, Security, GEO/AEO)
  in-app, open/export HTML/Markdown/JSON reports. Windows/macOS/Linux
  binaries built by GitHub Actions and attached to each release
  (`AI-QA-Agent-Windows.exe`, `AI-QA-Agent-macOS.zip`, `AI-QA-Agent-Linux`).
  Apps are unsigned: Windows SmartScreen "More info → Run anyway";
  macOS "System Settings → Privacy & Security → Open Anyway"
- **Fonts checks:** Google Fonts/Adobe/Bunny/Font Awesome detection,
  font-display / FOIT risk, family + weight counts, woff2 vs ttf/otf/eot,
  large font files, font preload
- **Performance checks:** sampled page weight, request count, oversized
  images, render-blocking CSS/JS, gzip compression, cache headers,
  TTFB/load time per page, large DOM, unminified assets
- **Bug checks:** broken anchors, mixed content, duplicate IDs,
  missing lang/charset
- **SEO checks:** duplicate title/meta across crawled pages, heading-order
  skips, internal-link counts / orphan hints, generic image filenames
- **Fix:** bot-protected / login-required 403s (e.g. Shopify
  customer_authentication, Cloudflare) are now reported as info, not
  broken links
- **Fix:** title extraction false positive (page text grabbed as a
  2486-char title) — only the first <title> in <head> is used, capped
- Engine is importable (`run_audit(...)` with progress callback) and
  shared by CLI + desktop app; CLI interface unchanged
- Scoring recalibrated for the larger check set (per-category caps kept);
  scores are not directly comparable with v0.3
- 42 offline unit tests (`python3 -m unittest discover -s tests`)
- Packaging research in DESKTOP-RESEARCH.md

## v0.3.0 — 2026-12-19
Deep audit release:
- Asset debugging: JS/CSS/image asset availability (broken asset detection),
  inline JavaScript syntax checking (Node), inline CSS brace-balance check
- Structured data: JSON-LD parsing/validation, schema type inventory
  (Organization, FAQPage, BreadcrumbList checks)
- SEO: canonical, lang, favicon, robots noindex, title/meta lengths,
  Open Graph + Twitter card, robots.txt + sitemap.xml presence
- GEO (generative engine optimization): llms.txt, entity schema readiness
- AEO (answer engine optimization): FAQPage schema, question-style headings
- Security headers: HSTS, CSP, X-Content-Type-Options

## v0.2.0 — 2026-12-19
- Multi-page same-domain crawl (`--max-pages`)
- Mobile checks: viewport, fixed widths, tiny fonts, @media presence
- Fairer scoring (per-category cap), URL entity bug fix

## v0.1.0 — 2026-12-19
- First MVP: homepage audit, broken links, forms, accessibility,
  health score, HTML/Markdown/JSON reports, optional Playwright
  console errors + screenshot

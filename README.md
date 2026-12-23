<div align="center">

<img src="docs/hero.svg" alt="AI QA Agent Qt Workspace — animated coding pipeline: project, crawl, rules, findings, recheck, resolved" width="100%">

# ✨ AI QA Agent

**Audit any website like a QA engineer — bugs, technical SEO, fonts & performance,
with the exact code location of every issue, project history and verified rechecks.
Free desktop app, no command line, no AI key needed.**

[![Version](https://img.shields.io/badge/version-v0.8.0-4f46e5)](https://github.com/infy-z/ai-qa-agent/releases)
[![Download](https://img.shields.io/badge/download-Windows%20%7C%20macOS%20%7C%20Linux-16a34a)](https://github.com/infy-z/ai-qa-agent/releases/latest)
[![Licence](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab)](https://www.python.org/)
[![UI: PySide6](https://img.shields.io/badge/UI-PySide6%20Qt%20Widgets-41cd52)](https://doc.qt.io/qtforpython-6/)

Built by **Md Zahid** (QA automation + AI evaluation) with Doom.

</div>

---

## 🚀 What it does — at a glance

Point it at any website. It crawls the homepage + inner pages, runs **100+ automatic
checks**, and shows a **health score /100** with category glass cards
(🐞 Bugs · 🔎 SEO · ✨ GEO/AEO · 🔤 Fonts · ⚡ Performance · 📱 Mobile ·
♿ Accessibility · 🛡️ Security).

Every single issue opens to **deep technical detail**:

- 📍 **Exact location** — page URL, element, selector, attribute and value
- 💻 **The exact code** — the offending HTML/CSS/JS snippet, highlighted
- 🧾 **Evidence** — measured status codes, sizes, lengths, counts, headers
- ❓ **Why it matters** — plain-English + technical SEO impact
- 🛠️ **Fix steps** — exactly what to change, with effort/impact rating

Then export a client-ready **HTML / Markdown / JSON** report — or press
**Email Md / Call / WhatsApp** inside the app and get the bugs fixed for you.

## 🧩 Complete features list

**Workspace (v0.7.0, Qt UI in v0.8.0)**
- 🗂️ **Projects + history** — every audit saved to a local SQLite workspace; recent runs, last score, open findings per project
- 🎛️ **Presets** — Quick / Standard / Deep / Custom with scope preview and cancel
- 🔁 **Finding lifecycle** — candidate → confirmed → intermittent / resolved / accepted / inconclusive; **resolved only after a comparable recheck**, never assumed
- 📊 **Changes since last run** — new / still present / resolved / intermittent / inconclusive, grouped by fingerprint (rule + route + element)
- 🧾 **Rule registry** — every finding carries rule ID (`SEO-002`, `NAV-001`, `A11Y-004`…), version, status, confidence, expected vs observed, reproduction steps, WCAG criterion where applicable
- 🎯 **Coverage honesty** — per-category checked / passed / failed / **skipped** / inconclusive; skipped checks listed with reasons and excluded from denominators — *never counted as passed*; browsers/viewports actually used; severe confirmed failures shown independently
- 🏪 **Platform packs** — deterministic Shopify / WordPress / static HTML / SPA detection with platform checks (product schema, cart link, variant hints · PHP warnings, generator, permalinks · relative assets, favicon · SPA empty-HTML warning)
- ♿ **Accessibility expansion** — WCAG mapping, inline contrast ratios, touch-target hints, placeholder-only labels, manual-review task list
- 🧭 **Left navigation** — Projects · Audit · Findings · Reports · Journeys *(roadmap)* · Integrations *(roadmap)* · Settings; filter findings by keyword/category/severity/status
- 🔒 **Deterministic mode** — full audit with **no AI key**, read-only GET browsing, nothing uploaded, no secrets in reports

**Audit engine (v0.4–v0.6, still included)**
- 🐞 Bugs, 🔎 technical SEO, ✨ GEO/AEO, 🔤 fonts, ⚡ performance, 📱 mobile, ♿ accessibility, 🛡️ security — 100+ automatic checks
- 📍 Exact location + exact code snippet + measured evidence + why it matters + fix steps for every issue
- 🌐 Multi-page same-host crawl, broken links/anchors/assets, redirect chains, robots/sitemap, schema required fields, host-variant consistency
- 📄 Client-ready HTML / Markdown / JSON reports (JSON `schema_version: 2.0`, old keys kept)
- 📬 **Contact Md inside the app + reports** — pre-filled Email / Call / WhatsApp

## 🗺️ Blueprint roadmap — implemented vs planned (honest)

Built from Md's product blueprint; full gap analysis:
[docs/BLUEPRINT-GAP.md](docs/BLUEPRINT-GAP.md)

| Phase | Status |
|---|---|
| 0 Inventory + gap table | ✅ Done (v0.7.0) |
| 1 Reliable audit (projects, crawl, rules, evidence, findings UI) | ✅ Done |
| 2 Breadth (responsive/a11y/SEO/performance + coverage) | ✅ Foundations done; browser-rendered checks partial |
| 3 Continuous QA (rechecks, lifecycle, trends) | ✅ Recheck/lifecycle done · ⏳ scheduling + opt-in notifications planned |
| 4 Application journeys (login/cart/visual baselines) | ⏳ Planned — needs test config/data; shown as roadmap in app, never faked |
| 5 Platform modules (Shopify/WordPress/static) | ✅ Static packs done · ⏳ journey tests planned |
| 6 Distribution (Win/Mac/Linux desktop) | ✅ Done since v0.4.0 |
| 7 AI search insights + AI connectors (OpenAI/Anthropic/Gemini/Ollama) | ⏳ Planned optional — deterministic mode needs no key |
| Search connectors (Search Console / PageSpeed field / Ahrefs) | ⏳ Planned optional — built-in crawler works without them |


## ⬇️ Download

| Your system | File | How to run |
|---|---|---|
| 🪟 **Windows** | `AI-QA-Agent-Windows.zip` | Unzip, open the folder, double-click `AI-QA-Agent.exe`. SmartScreen warning? **More info → Run anyway** (app is unsigned) |
| 🍎 **macOS — Apple Silicon** (M1/M2/M3/M4) | `AI-QA-Agent-macOS-AppleSilicon.zip` | Unzip, open `AI-QA-Agent.app`. Blocked? **System Settings → Privacy & Security → Open Anyway** |
| 🍎 **macOS — Intel** | `AI-QA-Agent-macOS-Intel.zip` | Unzip, open `AI-QA-Agent.app`. Blocked? **System Settings → Privacy & Security → Open Anyway** |
| 🐧 **Linux** | `AI-QA-Agent-Linux.tar.gz` | Extract, then run `AI-QA-Agent/AI-QA-Agent` |

👉 **[Download the latest release](https://github.com/infy-z/ai-qa-agent/releases/latest)**
· All versions stay downloadable: [Releases](https://github.com/infy-z/ai-qa-agent/releases)

> The Qt runtime travels inside the download (onedir bundle: executable +
> replaceable Qt libraries, LGPLv3). No Python, no command line, no signup.
> 🍎 **Two macOS packages:** `AI-QA-Agent-macOS-AppleSilicon.zip`
> (arm64) and `AI-QA-Agent-macOS-Intel.zip` (x86_64) — pick by
> Apple menu  → **About This Mac** → **Chip**: **Apple M1/M2/M3/M4**
> = Apple Silicon file, **Intel** = Intel file. (Intel build also
> runs on Apple Silicon via Rosetta, but native is faster.)
> GitHub currently has a shortage of hosted Mac build machines, so
> the macOS files may appear on the release shortly after
> Windows/Linux — our build auto-retries capacity cancellations for
> either/both Mac jobs
> (see [docs/MACOS-BUILD-RESEARCH.md](docs/MACOS-BUILD-RESEARCH.md)).

## ▶️ How to use — 3 steps

1. **Paste** a website address (e.g. `https://your-website.com`)
2. **Press Run Audit** — fully automatic, progress shown live
3. **Read** the score ring and category cards; expand any issue for exact
   location, code & fix. Search/filter by keyword, category or severity.
   **Open Full Report** or **Export Report** (HTML/Markdown/JSON) anytime.
   Reports save under `~/AI-QA-Agent-Reports/<domain>/`.

## 🔍 What it checks

### 🐞 Bugs — every detail, exact code
Broken links & assets (URL, HTTP status, anchor text, page) · broken anchors
(`href="#pricing"` with no matching `id`) · mixed content · duplicate IDs ·
missing `lang`/charset · form problems (no submit, unlabelled inputs,
password over HTTP) · inline JS syntax errors · unbalanced CSS braces ·
console errors + screenshot (with Playwright) · bot-protected/login 403s
reported as *info*, never false "broken".

### 🔎 Technical SEO — in depth
Title/meta per page (actual text + length, duplicates with page lists) ·
canonical mismatch/self-reference · robots meta `noindex`/`nofollow` per page ·
robots.txt directives parsed per crawler group (blocking rules, missing
Sitemap line) · sitemap.xml URL count + sampled URL status · redirect chains
(exact hop-by-hop) · www/non-www + http→https consistency · URL structure
(length, underscores, uppercase, parameters) · heading outline & order skips ·
internal-link depth, orphan pages, trailing-slash duplicates · generic anchor
text ("click here") · image filenames/alt/dimensions · Open Graph/Twitter ·
hreflang completeness · favicon.

### ✨ GEO / AEO — AI-search readiness
JSON-LD parsing + **required-field validation** (Organization, Product,
FAQPage, BreadcrumbList, Article…) with the exact missing field ·
entity/FAQ schema presence · question-style headings · `llms.txt`.

### 🔤 Fonts · ⚡ Performance · 📱 Mobile · ♿ Accessibility · 🛡️ Security
Font services, `font-display`/FOIT risk, families/weights, woff2 vs ttf/otf,
large font files, preload · sampled page weight, request count, oversized
images, render-blocking CSS/JS (exact tags), gzip/Brotli, cache headers,
TTFB/load time per page, large DOM, unminified assets · viewport, fixed
widths with the exact inline style, tiny fonts, `@media` queries, pinch-zoom ·
alt text, labels, empty buttons/links, H1 structure · HTTPS, HSTS/CSP/
X-Content-Type-Options with the recommended header value.

> Static HTTP/HTML audit: it flags speed/font risks precisely but does not
> measure Core Web Vitals (LCP/CLS/INP need real-browser/field data —
> use PageSpeed Insights alongside). Location = page + element + code
> snippet; a static audit cannot know your server's source line numbers.

## 🧾 Sample issue detail

```text
[QA-014] MINOR · Bugs — Broken anchor #pricing - no element with id="pricing" on this page
Page: https://your-website.com/
Exact location: a a[href="#pricing"] href=#pricing
Code: <a href="#pricing">Pricing</a>
Why it matters: The in-page jump link points at an id that does not exist,
so clicking it does nothing.
Fix 1: Add id="pricing" to the target section, or change the href to an existing id.
Effort: Low · Impact: Medium
```

## 📬 Get these bugs fixed — contact Md

<div align="center">

### Md Zahid — AI QA & Technical SEO

📧 **[zahidmd248@gmail.com](mailto:zahidmd248@gmail.com)** ·
📞 **[+91 9315102817](tel:+919315102817)** ·
💬 **[WhatsApp](https://wa.me/919315102817)**

**Done-for-you audit/fix from ₹4,999 · Monitoring ₹2,999/month**

</div>

Inside the app and every report, the **Email Md** button opens your mail app
with the subject, your website, score and top 5 issues already filled in —
just press send. Call and WhatsApp buttons work the same way.

## 🆕 What's new in v0.8.0 — PySide6 Qt Workspace

**The desktop UI moved from Flet to PySide6 (Qt Widgets)** — Md's framework
call, proven by prototype comparison (Qt Designer drag-and-drop, richest
tables/workbench, battle-tested HiDPI/accessibility, faster startup).
Same audit engine, same SQLite workspace, same reports — a stronger,
more professional window around them, keeping the Liquid Glass look.

> 📸 Qt workspace screenshots (home + example.com results, 69/100)
> are generated by `python3 qt_app.py --screenshot out.png
> --run-url https://example.com` and kept with the release assets.

- 🧭 **Qt Widgets workbench** — sidebar navigation (Audit · Projects ·
  Findings · Reports · Journeys roadmap · Integrations roadmap ·
  Settings), score ring, 8 category glass cards, coverage/changes line
- 🔎 **Findings table + detail pane** — sortable table (rule, severity,
  category, finding, status); select any row for exact page/element,
  code snippet, evidence, why it matters, fix steps, rule/WCAG/fingerprint;
  search + category/severity/status filters; copy issue detail
- ⚡ **Never freezes** — audits run on a QThreadPool worker with live
  progress + cancel; UI stays responsive
- 🗂️ **Projects/history in-app** — SQLite projects table (last score,
  open findings, last run); double-click to load a project URL
- 📬 **Contact Md** card + footer kept (Email / Call / WhatsApp,
  pre-filled with your site, score and top issues)
- ↩️ **Fallbacks kept for one release** — Flet UI via `--flet`,
  Tkinter via `--tkinter`; engine unchanged
- 📦 **PyInstaller onedir packaging** (`ai-qa-agent-qt.spec`) — faster
  startup than onefile; Qt libraries stay separate/replaceable
- ⚖️ **LGPL compliance** — PySide6-Essentials only (QtCore/QtGui/
  QtWidgets), no GPL-only Qt modules bundled, attribution shipped:
  [docs/QT-LGPL-COMPLIANCE.md](docs/QT-LGPL-COMPLIANCE.md)
- 🍎 **macOS Intel + Apple Silicon packages** — root cause of the
  missing Mac downloads was GitHub's hosted Mac runner shortage
  (job cancelled before starting, not upload/size/auth). Workflow
  now always builds **both** architectures as separate packages:
  `macos-15` (arm64) → `AI-QA-Agent-macOS-AppleSilicon.zip` and
  `macos-15-intel` (x86_64) → `AI-QA-Agent-macOS-Intel.zip`, each
  architecture-verified, auto-retrying capacity cancellations
  (capped), full tests on Linux only, pip cache:
  [docs/MACOS-BUILD-RESEARCH.md](docs/MACOS-BUILD-RESEARCH.md)
- ✅ **81 offline tests** (73 + 8 Qt UI/helper tests, incl. offscreen
  window smoke tests); verified live audit of example.com through the
  Qt UI: **69/100, 20 issues**

## 🕘 What's new in v0.7.0 — Blueprint Workspace

- **Projects, presets, history:** Quick/Standard/Deep/Custom, scope
  preview, cancel; runs + findings saved in local SQLite
- **Lifecycle + recheck:** fingerprint grouping; new / still present /
  resolved (comparable recheck only) / intermittent / inconclusive;
  changes-since-last-run in app and reports
- **Rule registry + coverage:** rule IDs/versions, status/confidence/
  expected/observed/reproduction steps; checked/passed/failed/skipped
  counts — skipped never counted as passed
- **Platform packs:** Shopify/WordPress/static/SPA detection + checks
- **Accessibility:** WCAG mapping, contrast, touch targets, manual tasks
- **Workspace UI:** left navigation, status filter, coverage card;
  Journeys/Integrations honestly labelled roadmap
- **Animated coding hero** (above): typing audit pipeline
  Project → Crawl → Rules → Findings → Recheck → Resolved ✓
- 73 offline tests (incl. seeded-defect fixture recheck)

## 🕘 What's new in v0.6.0 — Deep Technical Detail + Contact

- **Deep issue framework:** every issue is a structured record — id, page,
  exact element/selector, code snippet, measured evidence, why it matters,
  step-by-step fix, effort/impact (app, HTML, Markdown and JSON; old JSON
  keys kept for compatibility)
- **New technical SEO checks:** canonical mismatch, per-page
  noindex/nofollow, robots.txt group-aware directive parsing, sitemap
  sampling, redirect chains, host-variant consistency, URL structure,
  generic anchor text, schema required fields, crawl depth/orphans,
  trailing-slash duplicates
- **Contact everywhere:** "Get these bugs fixed" card in the app + reports
  with pre-filled Email/Call/WhatsApp; contact footer on the home screen
- **Search & filter** issues by keyword, category and severity; copy any
  issue's full detail with one click
- **Animated README hero** (above) and detailed release notes
- 61 offline unit tests

## 🕘 Version history

| Version | What changed | Download |
|---|---|---|
| **v0.8.0** | PySide6 Qt Workspace UI, findings table/detail workbench, onedir packaging, macOS Intel + Apple Silicon packages | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.8.0) |
| v0.7.0 | Blueprint Workspace: projects, lifecycle/recheck, rule registry, coverage honesty, platform packs, animated coding hero | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.7.0) |
| v0.6.0 | Deep technical detail + contact Md + new technical SEO checks + animated README | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.6.0) |
| v0.5.0 | Liquid Glass UI (Flet/Flutter), glass HTML report | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.5.0) |
| v0.4.0 | Desktop app (Windows/macOS/Linux), Fonts + Performance checks, 403/title fixes | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.4.0) |
| v0.3.0 | Deep asset debugging, SEO/GEO/AEO, security headers | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.3.0) |
| v0.2.0 | Multi-page crawl, mobile checks | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.2.0) |
| v0.1.0 | First MVP: homepage audit, health score, reports | [Release](https://github.com/infy-z/ai-qa-agent/releases/tag/v0.1.0) |

Full details: [CHANGELOG.md](CHANGELOG.md). Every improvement ships as a new
versioned release; old releases stay downloadable forever.

## ❓ FAQ

**Windows says "Windows protected your PC"?**
The app is unsigned (no paid code-signing certificate yet). Click
**More info → Run anyway**. Same on macOS: **Privacy & Security → Open Anyway**.

**Why is the download large?**
The Qt runtime is bundled inside the app so it runs anywhere with zero
installation. The classic Tkinter UI (`--tkinter`) and CLI remain
dependency-free.

**Does it need my password / signup?**
No. It only reads public web pages, like a browser. Nothing is uploaded.

**Can it fix the bugs for me?**
The app finds and explains every issue with exact code locations. For
done-for-you fixing, contact Md (above) — audit/fix from ₹4,999.

**Scores changed between versions?**
Scoring was recalibrated in v0.4 for the larger check set; compare scores
within the same major check set.

## 💻 For developers

```bash
git clone https://github.com/infy-z/ai-qa-agent.git
cd ai-qa-agent
python3 auditor.py https://your-website.com --preset Quick --project mysite  # CLI + history
pip install -r requirements.txt                    # PySide6 Qt UI (+ Flet fallback)
python3 desktop_app.py                             # desktop app (Qt workspace)
python3 desktop_app.py --flet                      # Flet Liquid Glass fallback
python3 desktop_app.py --tkinter                   # classic UI, no deps
python3 -m unittest discover -s tests -v           # 81 offline tests
pip install -r requirements-dev.txt
pyinstaller ai-qa-agent-qt.spec --noconfirm        # build Qt desktop bundle (onedir)
```

Optional console-error/screenshot checks: `pip install playwright &&
playwright install chromium`. Engine is importable:
`run_audit(url, max_pages=10, progress_callback=...)` returns structured
issues with full deep detail + a `contact` object.

## 🛠️ Tech stack

Python 3 · [PySide6](https://doc.qt.io/qtforpython-6/) (Qt Widgets,
LGPLv3, Liquid Glass QSS theme) as the default workspace UI ·
[Flet](https://github.com/flet-dev/flet) 1.1.4 (Apache-2.0) fallback ·
PyInstaller onedir packaging · GitHub Actions Windows/macOS/Linux
builds (macOS Apple Silicon arm64 + Intel x86_64 + capped auto-retry) · stdlib-only
audit engine · SQLite workspace · optional Playwright. Research:
[DESKTOP-RESEARCH.md](DESKTOP-RESEARCH.md) ·
[docs/MACOS-BUILD-RESEARCH.md](docs/MACOS-BUILD-RESEARCH.md) ·
[docs/QT-LGPL-COMPLIANCE.md](docs/QT-LGPL-COMPLIANCE.md).

## 💼 Business model (service-first, then product)

1. **Paid audit/fix:** ₹4,999+ per site — contact Md above.
2. **Monthly monitoring:** ₹2,999/month per site, weekly audits + alerts.
3. **SaaS:** self-serve dashboard once 10+ paying clients ask for it.

## 📄 Licence

MIT for AI QA Agent's own code — free to use, modify, and share.
See [LICENSE](LICENSE). The bundled Qt/PySide6 libraries are LGPLv3
(see [docs/QT-LGPL-COMPLIANCE.md](docs/QT-LGPL-COMPLIANCE.md)).
Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

<div align="center">

**AI QA Agent v0.8.0** · Built by Md Zahid with Doom ·
📧 zahidmd248@gmail.com · 📞 +91 9315102817

</div>

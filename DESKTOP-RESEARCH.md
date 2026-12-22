# AI QA Agent v0.4.0 — Desktop App Research

Date: 2026-12-22. Context: v0.3.0 is a Python stdlib website auditor. Goal for
v0.4.0: a non-technical user downloads a package, installs/opens it, pastes a
URL, clicks **Run Audit**, and sees bugs / SEO / fonts / performance findings.
Development is on Linux with no Windows build machine, so per-OS builds must
come from CI. Prices below were checked in Dec 2026 sources; re-verify before
quoting them to customers.

## 1. Desktop packaging options

Key constraint for every Python option: **no cross-compiling**. PyInstaller
bundles the host Python interpreter, so a Windows `.exe` must be built on
Windows, a macOS `.app` on macOS, a Linux binary on Linux [1][2]. Briefcase
and Flet have the same native-host requirement [3][4]. That is exactly what a
GitHub Actions matrix (`windows-latest`, `macos-latest`, `ubuntu-latest`)
solves; the common pattern is build-on-tag (`v*`), upload per-OS artifacts,
then a release job attaches them to the GitHub Release [5].

| Option | Pros | Cons | Approx. size | Updates |
|---|---|---|---|---|
| **Tkinter (stdlib) + PyInstaller** | Zero GUI dependency; auditor code reused as-is; smallest bundle; PSF licence; simplest CI | Dated look unless `ttk` themed carefully; basic widgets (no rich tables/charts natively) | ~12 MB bundle for a typical Tkinter app [6] | None built in — manual / check-for-update link |
| **PySide6 (Qt) + PyInstaller** | Professional native widgets, tables, threading signals; LGPL | Large Qt runtime; LGPL obligations (dynamic linking, notices); more code | ~80–150 MB GUI layer; ~110 MB typical bundle [6][7] | None built in |
| **Flet** (Flutter UI, Python logic) | Modern polished UI from pure Python; `flet pack` wraps PyInstaller [4] | Extra runtime + dependency, desktop quirks, higher RAM (~238 MB in one test) [8]; breaks "stdlib only" story | ~67 MB folder / ~38 MB compressed in one measured test [8] | None built in |
| **Briefcase (BeeWare)** | Real native installers: MSI (Windows), DMG/PKG (macOS), deb/rpm/Flatpak/AppImage (Linux); signing/notarization support built into packaging [3][9] | Heavier project restructure (`pyproject.toml` layout, templates); pre-1.0; still needs native runners + paid certs to remove warnings | Python runtime + GUI toolkit; comparable to PyInstaller, installer overhead extra | Not an updater [9] |
| **Electron + Python sidecar** | Best-looking web UI, mature `electron-updater`, installers via electron-builder | Bundles Chromium+Node; Python still needs PyInstaller sidecar + IPC; two runtimes to debug | ~80–150 MB+ before app code [7][10] | Built-in options; macOS auto-update requires code signing [11] |
| **Tauri + Python sidecar** | Tiny Rust shell using OS WebView; signed updater plugin (signature mandatory) [11] | Rust + web frontend + PyInstaller sidecar = three stacks; highest build complexity for this team today | Shell ~8–15 MB, but + Python sidecar ≈ 15–30 MB total [10] | Updater plugin, own signing key required [11] |

### PyInstaller: one-file vs one-folder

- `--onefile`: single shareable file, but it self-extracts to a temp folder on
  **every launch** — slower start (one test: 619 ms vs 93 ms, 9.2 MB vs
  20.4 MB total) and the unpack-and-run pattern is what antivirus heuristics
  flag, so false positives are more likely [1][2].
- `--onedir` (default): folder with launcher + `_internal/`; faster start,
  fewer AV flags, easier debugging; ship it zipped (or in an installer later).
  On macOS, `--onedir --windowed` is the recommended way to make a `.app`;
  PyInstaller explicitly discourages onefile app bundles (unpack + rescan on
  each run, breaks under sandbox signing) [12].
- Either way the bundle is not source protection; bytecode can be extracted.

### Signing, SmartScreen, Gatekeeper (the honest part)

No packaging tool removes OS warnings by itself — only paid identity does:

- **Windows SmartScreen**: unsigned/new files show "Windows protected your
  PC"; user clicks *More info → Run anyway*. Unsigned builds start from zero
  reputation **every release**; signing with a consistent identity lets
  reputation carry across versions. EV certificates no longer bypass
  SmartScreen (removed 2024), so do not pay the EV premium (~$400+/yr) for
  that; OV certs run ~$150–300/yr, and Microsoft's Azure Artifact Signing
  (~$9.99/mo) is geographically limited (organisations: US/Canada/EU/UK;
  individuals: US/Canada only) — likely unavailable to an India-based
  individual [13][14]. Windows 11 Smart App Control may block some unsigned
  apps outright with no click-through.
- **macOS Gatekeeper**: unsigned/un-notarized apps are blocked as
  "developer cannot be verified". Since macOS Sequoia there is no
  Control-click override; the user must go to *System Settings → Privacy &
  Security → Open Anyway* [15]. The proper fix is Developer ID signing +
  notarization, which requires Apple Developer Program membership at
  99 USD/year [16][17].
- **Linux**: no equivalent gatekeeper; ship a tarball/AppImage-style binary,
  user may need `chmod +x`. Build on an older Ubuntu runner for glibc
  compatibility with older distros.

### Update mechanism

PyInstaller/Briefcase/Flet/Tkinter/PySide6 provide no auto-updater [9].
Electron and Tauri do, but both effectively require signing discipline
(macOS code signing for Electron; mandatory update signatures for Tauri)
[11]. For v0.4.0 the pragmatic update path is: version shown in-app, a
"Check for updates" button that queries the GitHub Releases API (or simply
opens the releases page), and manual re-download. That matches the existing
"every improvement is a new versioned release, old releases stay
downloadable" policy.

## 2. How comparable tools do it

| Tool | Distribution | Price / free tier | Emphasis |
|---|---|---|---|
| **Screaming Frog SEO Spider** | Desktop app, Win/macOS/Linux, runs locally (Java + bundled runtime) | Free forever up to **500 URLs/crawl**, no sign-up; licence **$279 / £199 per user/year** for unlimited crawl, JS rendering, config, integrations [18][19] | Technical SEO crawl: broken links, redirects, titles/meta, duplicates, robots, sitemaps; dense pro tables |
| **Sitebulb** | Desktop (Win/macOS) Lite/Pro + Cloud | **No free plan**; 14-day Pro trial, no card. Lite $18/mo ($180/yr, 10k URLs/audit), Pro $42/mo ($425/yr, 500k URLs) [20][21] | Prioritised plain-English "Hints" (100+ Lite / 300+ Pro) with fix guidance, visual reports, Chromium JS rendering |
| **Google Lighthouse / PageSpeed Insights** | Free, open source (Apache-2.0); in Chrome DevTools, CLI/Node, and PSI web UI — no install needed for PSI [22][23] | Free | One-page lab audit: Performance, Accessibility, Best Practices, SEO (0–100 each); PSI adds CrUX field data |

Lessons for us: (a) desktop-local auditing is a proven model — users accept
installing a crawler; (b) Screaming Frog's generous free tier is the
acquisition engine, paid unlocks scale/features; (c) Sitebulb wins
non-experts with prioritised, explained findings — copy that presentation,
not the crawl depth; (d) Lighthouse/PSI is free and authoritative for
rendered performance, so we should complement it (multi-page, bugs, fonts,
plain-English fixes) rather than claim to replace it.

## 3. Which checks matter most

### Core Web Vitals context — and what we cannot claim

Google's CWV are field metrics from real Chrome users (CrUX, 75th percentile,
28 days): **LCP ≤ 2.5 s** (loading), **INP ≤ 200 ms** (interactivity),
**CLS ≤ 0.1** (visual stability) [24][25]. Lighthouse is a single lab run in
real Chrome; even it cannot measure INP (no interaction) and reports Total
Blocking Time as a proxy [23][25]. A stdlib HTTP auditor has no browser, no
layout, no JS execution — so it **cannot measure LCP, CLS, INP, FCP or TBT**,
and must never label its numbers as Core Web Vitals. What it can do honestly
is measure the *causes* that are visible over HTTP and label them as risk
indicators, then deep-link the user to PageSpeed Insights for the real
lab/field numbers.

### Fonts (high value, fully static-checkable)

Web fonts commonly hurt both LCP (invisible text) and CLS (swap reflow)
[26][27]. From HTML/CSS/headers alone we can check:

- Every `@font-face` has `font-display: swap` or `optional`; missing/`auto`/
  `block` risks FOIT (flash of invisible text, ~3 s block period) [26][27].
  Also check the `display=swap` parameter on Google Fonts CSS URLs.
- Format: WOFF2 served (best compression, universal support); flag
  TTF/OTF/WOFF-only delivery [26].
- Count font families/weights/styles and total font bytes; flag >2 families,
  many weights, or large unsubsetted files (subset/`unicode-range` advice).
- Critical font preloaded (`<link rel="preload" as="font" crossorigin>`) and
  `preconnect` to font origins (e.g. `fonts.gstatic.com`) [27].
- Font files return 200, correct content type, long cache headers; broken
  font URLs are a real bug class.
- Note honestly: actual FOIT/FOUT/CLS impact needs a browser; we report the
  configuration risk, not the shift.

### Performance (static causes, honestly labelled)

- TTFB and total HTML time (DNS/TCP/TLS timings are measurable with stdlib
  sockets); redirect chains before first byte.
- Page weight: total discovered asset bytes + request count, broken down by
  JS/CSS/images/fonts/third-party; Lighthouse flags enormous payloads
  (`total-byte-weight`) and render-blocking resources as core audits [28].
- Render-blocking: CSS/JS in `<head>` without `defer`/`async`/media
  conditions; count + bytes [28].
- Compression (gzip/brotli) on text assets; cache headers (`Cache-Control`,
  `ETag`) on static assets.
- Images: missing `width`/`height` (CLS risk), no lazy-loading below fold,
  oversized/unmodern formats (no WebP/AVIF), missing alt (also a11y/SEO).
- Third-party script count/domains; HTTP (non-HTTPS) mixed content.
- Cannot do without a browser: unused CSS/JS coverage, main-thread blocking,
  real render timing, JS console errors, JS-rendered content. Say so in-app.

### Bugs + SEO (where a crawler beats one-page tools)

- Broken links/assets (4xx/5xx), redirect chains/loops, mixed content,
  missing favicon, invalid/missing JSON-LD, console-visible asset failures.
  Treat bot-protection 403s as "could not verify", never as Critical bugs.
- Title/meta description presence + length, single H1 + heading order,
  canonical, robots meta/`robots.txt`, sitemap presence + validity,
  `lang`, viewport, Open Graph/Twitter cards, structured data (already in
  v0.3), duplicate titles/descriptions across crawled pages, orphan-ish
  pages (no internal links found), image alt coverage.
- Present like Sitebulb: severity + plain-English "why it matters" + "how to
  fix" + affected URLs, grouped Bugs / SEO / Fonts / Performance.

## 4. Recommendation for v0.4.0

**Ship: Tkinter (`ttk`) GUI + PyInstaller + GitHub Actions matrix build on
tag, artifacts attached to the GitHub Release.**

- GUI: one window — URL field, **Run Audit** button, progress/status line,
  results grouped in tabs or a tree (Bugs / SEO / Fonts / Performance) with
  severity colours, "Open HTML report" and "Check PageSpeed Insights"
  buttons. Run the audit on a worker thread so the window never freezes.
  Keep `auditor.py` logic shared between CLI and GUI; stdlib only.
- Builds (on `v*` tag): `windows-latest` → `--onedir --windowed` zip;
  `macos-latest` → `--onedir --windowed` `.app` zip; `ubuntu-latest`
  (older LTS) → `--onedir` tar.gz [5][12]. One-file only if user testing
  shows unzip-then-open confuses people — accept slower start + more AV
  false positives if so [1][2].
- Why not the others now: PySide6/Flet triple the download for looks we can
  mostly get from careful `ttk` styling; Electron/Tauri add a second/third
  runtime and IPC for a form-and-results UI; Briefcase is the right *later*
  step when we want MSI/DMG installers, but it does not remove warnings
  without paid certs either [3][9][13][16].
- Updates: in-app version + "Check for updates" → GitHub Releases; manual
  download of the new versioned package. No silent auto-update in v0.4.0.
- Release notes must include click-through steps, with screenshots:
  Windows — *More info → Run anyway*; macOS — try to open once, then
  *System Settings → Privacy & Security → Open Anyway* [13][15]; Linux —
  extract, `chmod +x`, run. State plainly: "unsigned open-source build;
  warnings are expected; source and build logs are public on GitHub."
- Honest limits to print in the app/report: static HTTP audit, no JS
  rendering, no true LCP/CLS/INP — performance section shows causes
  (weight, blocking files, TTFB, fonts) and links to PageSpeed Insights for
  measured CWV [24][25].
- Upgrade triggers: paying customers / pitch friction from warnings →
  buy Apple membership (99 USD/yr) + notarize, and a Windows OV cert
  (~$150–300/yr) and sign every release with the same identity [13][14][16];
  demand for a prettier UI or installers → Briefcase packaging or
  PySide6/Flet GUI; demand for rendered metrics → optional PSI API
  integration or a bundled headless-Chrome mode (big size jump, decide then).

## Sources

1. PyInstaller one-file AV/startup analysis — https://pyobfuscate.dev/blog/pyinstaller-exe-flagged-as-virus
2. PyInstaller onefile vs onedir measured — https://pyobfuscate.dev/blog/python-to-exe
3. Briefcase FAQ (platforms/formats) — https://briefcase.beeware.org/en/stable/about/faq/
4. Flet packaging with `flet pack` — https://flet.dev/docs/publish/using-pyinstaller/
5. GitHub Actions matrix + PyInstaller release pattern — https://deepwiki.com/rambros3d/disco-reaper/8.2-cicd-release-workflow
6. Tkinter vs PySide6 bundle sizes — https://www.edgepedia.org/tkinter
7. GUI framework comparison (sizes, sidecars) — https://github.com/liochandayo/rgpdpseudonymizer/blob/HEAD/docs/architecture/gui-framework-decision.md
8. Flet measured size/RAM — https://reposquare.com/python-electron-alternative/
9. Briefcase external-app packaging/signing — https://briefcase.beeware.org/en/stable/how-to/building/external-apps/
10. Tauri vs Electron size/sidecar — https://moklabs-research.pages.dev/reports/technology/2026-03-20-tauri-vs-electron-desktop-framework-decision/
11. Electron/Tauri auto-update + signing — https://dawloom.com/blog/desktop-auto-update-strategies/
12. PyInstaller usage docs (macOS bundles) — https://pyinstaller.org/en/stable/usage.html
13. Microsoft SmartScreen reputation — https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation
14. Microsoft code-signing options/costs — https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options
15. Apple Gatekeeper change in Sequoia — https://developer.apple.com/news/?id=saqachfa
16. Apple notarization requirements — https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution
17. Apple Developer Program price — https://developer.apple.com/programs/enroll/
18. Screaming Frog guide/pricing — https://shila.so/blog/screaming-frog
19. Screaming Frog review/pricing — https://fruitpunch.ai/review/screaming-frog-seo-spider
20. Sitebulb pricing — https://www.mediasby.com/tools/sitebulb
21. Sitebulb pricing/plans — https://gtmfolio.com/software/sitebulb
22. Lighthouse overview/categories — https://www.lighthouse-aimetrics.com/what-is-lighthouse
23. PageSpeed Insights field vs lab — https://devhq.co/en/guides/pagespeed-insights
24. web.dev Web Vitals thresholds — https://web.dev/articles/vitals
25. Core Web Vitals field vs lab, INP/TBT — https://seorecheck.com/blog/core-web-vitals-guide
26. Web font CLS/LCP, font-display, WOFF2 — https://codebumble.net/insights/web-fonts-cls-lcp-font-display-size-adjust-2026
27. Font loading strategy (FOIT/FOUT/preload) — https://sumitsingh4411.github.io/frontend-interview-questions/sections/09-performance/topics/font-loading-strategy/
28. Lighthouse audit list (render-blocking, byte weight) — https://github.com/workleap/azure-pipelines-lighthouse/

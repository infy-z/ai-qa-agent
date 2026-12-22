# Changelog

All notable versions. Older versions stay downloadable from GitHub Releases/tags.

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

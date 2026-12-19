# Changelog

All notable versions. Older versions stay downloadable from GitHub Releases/tags.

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

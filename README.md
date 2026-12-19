# AI QA Agent — v0.3

**Pitch:** Point it at any website. It tests the site like a QA engineer and
produces a client-ready report with a health score, broken links, form and
accessibility issues, JavaScript console errors, and a screenshot.

Built by Md Zahid (QA automation + AI evaluation) with Doom.

## Quick start (free, no signup)

```bash
git clone https://github.com/infy-z/ai-qa-agent.git
cd ai-qa-agent
python3 auditor.py https://your-website.com
```

No dependencies needed for the core audit — just Python 3.9+.
Customize it freely: add your own checks in `auditor.py`, change the
scoring weights, or restyle the HTML report. It's MIT licensed.

## Run it

```bash
python3 auditor.py https://example.com --max-pages 10 --max-links 25
# -> reports/example.com/report.html  (open in browser)
# -> reports/example.com/report.md    (send to client)
# -> reports/example.com/report.json  (for integrations)
```

Optional, for console errors + screenshot:

```bash
python3 -m venv .venv && .venv/bin/pip install playwright
.venv/bin/playwright install chromium
.venv/bin/python auditor.py https://example.com
```

Without Playwright it still runs all HTTP/HTML checks (graceful fallback).

## What v0.3 checks

- Availability, HTTPS, HTML load time, title, meta description
- Broken links (sampled, configurable with `--max-links`)
- Images missing alt text, links/buttons with no text
- Forms: no submit button, unlabelled inputs, password over HTTP
- Heading structure (H1 missing/multiple)
- JS console errors + full-page screenshot (with Playwright)
- **Multi-page crawl:** same-domain pages (`--max-pages`, default 10) — status,
  load time, title, H1, viewport, alt text per page
- **Mobile checks:** viewport meta, width=device-width, pinch-zoom blocking,
  fixed widths >480px (horizontal scroll risk), fonts under 12px,
  @media queries present in CSS

## Business model (service-first, then product)

1. **Paid audit:** ₹4,999–₹14,999 per site, report in 48 hours.
2. **Monthly monitoring:** ₹2,999–₹9,999/month per site, weekly audits + alerts.
3. **SaaS:** self-serve dashboard once 10+ paying clients ask for it.

- **Deep asset debugging (v0.3):** broken JS/CSS/image assets, inline JS
  syntax errors, CSS brace balance, invalid JSON-LD
- **SEO:** canonical, Open Graph/Twitter, title/meta lengths, robots.txt,
  sitemap.xml, noindex detection
- **GEO/AEO:** structured-data types, FAQPage schema, llms.txt,
  question-style headings — readiness for Google AI Overviews & ChatGPT
- **Security headers:** HSTS, CSP, X-Content-Type-Options

## Versions

Every release is tagged (`v0.1.0`, `v0.2.0`, `v0.3.0`, …) — download any older
version from GitHub Releases. See [CHANGELOG.md](CHANGELOG.md).

## Roadmap

- v0.2.1: login-flow test
- v0.3: AI-written bug explanations + fix suggestions (LLM)
- v0.4: scheduled runs, email/Slack alerts, client dashboard
- v1.0: checkout-flow testing, visual regression, API checks

## License

MIT — free to use, modify, and share. See [LICENSE](LICENSE).
Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

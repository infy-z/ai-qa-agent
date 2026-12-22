# AI QA Agent — v0.5

**Pitch:** Point it at any website. It tests the site like a QA engineer and
produces a client-ready report with a health score, broken links, form and
accessibility issues, JavaScript console errors, and a screenshot.

Built by Md Zahid (QA automation + AI evaluation) with Doom.

## Desktop app (v0.5, Liquid Glass UI) — no command line, no Python needed

A futuristic iOS-style frosted-glass interface built with
[Flet](https://github.com/flet-dev/flet) (Apache-2.0): translucent blurred
cards over a soft gradient, a big score ring, and category glass cards
(Bugs, SEO, GEO/AEO, Fonts, Performance, Mobile, Accessibility, Security)
you can expand for issues with plain-English fix hints. The HTML report
uses the same glass design.

Download for your system from the
[latest GitHub Release](https://github.com/infy-z/ai-qa-agent/releases/latest):

1. **Windows:** download `AI-QA-Agent-Windows.exe`, double-click to run.
   If Windows SmartScreen warns (the app is unsigned), click
   **More info → Run anyway**.
2. **macOS:** download `AI-QA-Agent-macOS.zip`, unzip, open
   `AI-QA-Agent.app`. If Gatekeeper blocks it (unsigned), go to
   **System Settings → Privacy & Security → Open Anyway**.
3. **Linux:** download `AI-QA-Agent-Linux`, then
   `chmod +x AI-QA-Agent-Linux` and run it.

Then: paste a website address, press **Run Audit**, and read the score and
issues (Bugs, SEO, Fonts, Performance, Mobile, Accessibility, Security,
GEO/AEO) in the window. **Open Full Report** shows the full HTML report;
**Save / Export Report** copies HTML/Markdown/JSON wherever you choose.
Reports are saved under `~/AI-QA-Agent-Reports/`.

Run the desktop app from source instead:

```bash
pip install -r requirements.txt     # Flet, for the Liquid Glass UI
python3 desktop_app.py              # Liquid Glass UI (default)
python3 desktop_app.py --tkinter    # classic UI, no dependencies
python3 desktop_app.py --self-test  # offline engine check
```

Build the desktop binaries yourself (on each OS):

```bash
pip install -r requirements-dev.txt
flet pack desktop_app.py -n AI-QA-Agent -y   # -> dist/AI-QA-Agent(.exe)
```

Windows/macOS/Linux binaries for each release are built automatically by
GitHub Actions (`.github/workflows/build-desktop.yml`) and attached to the
GitHub Release. Design/packaging research: [DESKTOP-RESEARCH.md](DESKTOP-RESEARCH.md).

## Quick start — command line (free, no signup)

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

## What it checks (v0.4 engine, unchanged in v0.5)

- **Fonts:** Google Fonts/Adobe/Bunny/Font Awesome detection, missing
  `font-display: swap` (invisible-text/FOIT risk), too many families/weights,
  ttf/otf/eot instead of woff2, large font files, missing font preload
- **Performance (speed):** sampled page weight, request count, oversized
  images, images without dimensions/lazy-loading, render-blocking CSS/JS,
  gzip compression, cache headers, TTFB/load time per page, large DOM,
  unminified large JS/CSS
- **Bugs:** broken anchors, mixed content (http assets on https), duplicate
  IDs, missing lang/charset; bot-protected/login 403s (Shopify, Cloudflare)
  are reported as info, not broken links
- **SEO additions:** duplicate title/meta across pages, heading-order skips,
  internal-link counts / orphan hints, generic image filenames
- Plus everything from v0.3 below. Note: this is a static HTTP/HTML audit —
  it flags speed/font risks but does not measure Core Web Vitals
  (LCP/CLS/INP need a real browser/field data; use PageSpeed Insights too).
  Scores were recalibrated in v0.4 and are not directly comparable with v0.3.

### Carried over from v0.3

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

Every release is tagged (`v0.1.0`, …, `v0.5.0`, …) — download any older
version from GitHub Releases. See [CHANGELOG.md](CHANGELOG.md).

## Roadmap

- v0.6: scheduled runs, email/Slack alerts, client dashboard
- AI-written bug explanations + fix suggestions (LLM)
- Login-flow and checkout-flow testing, visual regression, API checks (v1.0)

## License

MIT — free to use, modify, and share. See [LICENSE](LICENSE).
Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

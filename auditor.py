#!/usr/bin/env python3
"""
AI QA Agent - v0.3 (deep asset audit + SEO/GEO/AEO)
Audits a website and generates a client-ready QA report.

Checks (MVP):
- Page loads, status code, load time, title, meta description
- Broken internal/external links (sampled)
- Images missing alt text / broken image sources
- Forms: missing labels, password fields over http, submit buttons
- Buttons/links with no accessible text
- Heading structure (missing/multiple h1)
- Console errors + screenshot (when Playwright browser is available)

Usage:
    python auditor.py https://example.com
    python auditor.py https://example.com --out reports/example
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

UA = {"User-Agent": "AI-QA-Agent/0.3 (+website audit)"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self.meta_description = ""
        self.links = []          # (href, text)
        self.images = []         # dict src/alt
        self.forms = []          # dict action/method/inputs
        self.buttons = []        # text
        self.headings = []       # (level, text)
        self._cur_link = None
        self._cur_button = None
        self._cur_heading = None
        self._cur_form = None
        self.labels_for = set()
        self.input_ids = []
        self.viewport = ""
        self.stylesheets = []
        self.inline_styles = []
        self.style_blocks = []
        self._in_style = False
        self.scripts = []        # external JS srcs
        self.inline_scripts = [] # inline JS bodies
        self.jsonld_blocks = []
        self._script_type = None
        self._script_buf = None
        self.canonical = ""
        self.og = {}
        self.twitter_card = ""
        self.robots_meta = ""
        self.html_lang = ""
        self.favicon = False
        self.hreflang = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("style"):
            self.inline_styles.append(a["style"])
        for k in ("href", "src", "action"):
            if a.get(k):
                a[k] = a[k].replace("\u00ae", "&reg")
        if tag == "title":
            self._in_title = True
        elif tag == "meta" and a.get("name", "").lower() == "description":
            self.meta_description = a.get("content", "")
        elif tag == "meta" and a.get("name", "").lower() == "viewport":
            self.viewport = a.get("content", "")
        elif tag == "link" and "stylesheet" in a.get("rel", "").lower() and a.get("href"):
            self.stylesheets.append(a["href"])
        elif tag == "style":
            self._in_style = True
        elif tag == "html":
            self.html_lang = a.get("lang", "")
        elif tag == "script":
            self._script_type = (a.get("type") or "").lower()
            self._script_buf = ""
            if a.get("src"):
                self.scripts.append(a["src"])
        elif tag == "link" and "canonical" in a.get("rel", "").lower():
            self.canonical = a.get("href", "")
        elif tag == "link" and "icon" in a.get("rel", "").lower():
            self.favicon = True
        elif tag == "link" and a.get("hreflang"):
            self.hreflang += 1
        elif tag == "meta" and a.get("property", "").lower().startswith("og:"):
            self.og[a["property"].lower()] = a.get("content", "")
        elif tag == "meta" and a.get("name", "").lower() == "twitter:card":
            self.twitter_card = a.get("content", "")
        elif tag == "meta" and a.get("name", "").lower() == "robots":
            self.robots_meta = a.get("content", "")
        elif tag == "a" and a.get("href"):
            self._cur_link = [a["href"], ""]
        elif tag == "img":
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt")})
        elif tag == "form":
            self._cur_form = {"action": a.get("action", ""), "method": a.get("method", "get"),
                              "inputs": [], "has_submit": False}
            self.forms.append(self._cur_form)
        elif tag == "input":
            if a.get("id"):
                self.input_ids.append(a["id"])
            if self._cur_form is not None:
                self._cur_form["inputs"].append(
                    {"type": a.get("type", "text"), "name": a.get("name", ""), "id": a.get("id", "")})
                if a.get("type") in ("submit", "image"):
                    self._cur_form["has_submit"] = True
        elif tag == "button":
            self._cur_button = ""
            if self._cur_form is not None and a.get("type", "submit") == "submit":
                self._cur_form["has_submit"] = True
        elif tag == "label" and a.get("for"):
            self.labels_for.add(a["for"])
        elif re.fullmatch(r"h[1-6]", tag):
            self._cur_heading = [int(tag[1]), ""]

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "a" and self._cur_link:
            self.links.append((self._cur_link[0], self._cur_link[1].strip()))
            self._cur_link = None
        elif tag == "button" and self._cur_button is not None:
            self.buttons.append(self._cur_button.strip())
            self._cur_button = None
        elif tag == "form":
            self._cur_form = None
        elif tag == "style":
            self._in_style = False
        elif tag == "script" and self._script_buf is not None:
            if "ld+json" in (self._script_type or ""):
                self.jsonld_blocks.append(self._script_buf)
            elif self._script_buf.strip():
                self.inline_scripts.append(self._script_buf)
            self._script_buf = None; self._script_type = None
        elif re.fullmatch(r"h[1-6]", tag) and self._cur_heading:
            self.headings.append((self._cur_heading[0], self._cur_heading[1].strip()))
            self._cur_heading = None

    def handle_data(self, data):
        if self._in_style:
            self.style_blocks.append(data)
        if self._script_buf is not None:
            self._script_buf += data
        if self._in_title:
            self.title += data
        if self._cur_link:
            self._cur_link[1] += data
        if self._cur_button is not None:
            self._cur_button += data
        if self._cur_heading:
            self._cur_heading[1] += data


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(2_000_000)
            return r.status, r.geturl(), body, round((time.time() - start) * 1000)
    except urllib.error.HTTPError as e:
        return e.code, url, e.read(500_000) if hasattr(e, "read") else b"", round((time.time() - start) * 1000)


def check_link(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status
    except urllib.error.HTTPError as e:
        if e.code in (405, 403):  # HEAD not allowed -> try GET
            try:
                s, _, _, _ = fetch(url, timeout=8)
                return s
            except Exception:
                return e.code
        return e.code
    except Exception:
        return 0


def playwright_extras(url, out_dir):
    """Console errors + screenshot. Returns dict or None if browser unavailable."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, wait_until="networkidle", timeout=30000)
            shot = Path(out_dir) / "screenshot.png"
            page.screenshot(path=str(shot), full_page=True)
            browser.close()
        return {"console_errors": errors[:20], "screenshot": str(shot)}
    except Exception as e:
        return {"console_errors": [], "screenshot": None, "browser_error": str(e)[:200]}


def mobile_checks(parser, final_url, issues, prefix=""):
    """Mobile-readiness checks that work without a browser."""
    tag = f"{prefix} " if prefix else ""
    if not parser.viewport:
        issues.append(("critical", "Mobile", f"{tag}Missing viewport meta tag - page will not scale on phones"))
    else:
        v = parser.viewport.lower().replace(" ", "")
        if "width=device-width" not in v:
            issues.append(("major", "Mobile", f"{tag}Viewport does not use width=device-width ({parser.viewport})"))
        if "user-scalable=no" in v or "maximum-scale=1" in v:
            issues.append(("minor", "Mobile/Accessibility", f"{tag}Viewport blocks pinch-zoom (user-scalable/maximum-scale)"))
    # Fixed pixel widths wider than a phone screen
    wide = []
    for style in parser.inline_styles:
        for m in re.finditer(r"(?:^|;)\s*(?:min-)?width\s*:\s*(\d{3,})px", style):
            if int(m.group(1)) > 480:
                wide.append(int(m.group(1)))
    if wide:
        issues.append(("major", "Mobile",
                       f"{tag}{len(wide)} element(s) with fixed width up to {max(wide)}px - likely horizontal scroll on mobile"))
    small_fonts = [int(m.group(1)) for st in parser.inline_styles
                   for m in re.finditer(r"font-size\s*:\s*(\d+)px", st) if int(m.group(1)) < 12]
    if small_fonts:
        issues.append(("minor", "Mobile", f"{tag}{len(small_fonts)} element(s) with font-size under 12px"))
    # Responsive CSS present?
    css_text = "\n".join(parser.style_blocks)
    for href in parser.stylesheets[:3]:
        try:
            code, _, body, _ = fetch(urljoin(final_url, href), timeout=8)
            if code == 200:
                css_text += body.decode("utf-8", errors="ignore")[:300_000]
        except Exception:
            pass
    if css_text and "@media" not in css_text:
        issues.append(("major", "Mobile", f"{tag}No @media queries found in CSS - layout may not adapt to phones"))
    return {"viewport": parser.viewport or None, "media_queries": css_text.count("@media"),
            "fixed_wide_elements": len(wide)}


def crawl_pages(start_url, homepage_parser, max_pages):
    """BFS crawl of same-domain pages. Returns (pages, issues)."""
    domain = urlparse(start_url).netloc
    seen = {start_url.rstrip("/")}
    queue = []
    for href, _ in homepage_parser.links:
        full = urljoin(start_url, href).split("#")[0]
        if urlparse(full).netloc == domain and urlparse(full).scheme in ("http", "https"):
            if not re.search(r"\.(pdf|zip|jpg|jpeg|png|gif|svg|mp4|css|js)$", urlparse(full).path, re.I):
                queue.append(full)
    pages, issues = [], []
    for url in queue:
        if len(pages) >= max_pages:
            break
        if url.rstrip("/") in seen:
            continue
        seen.add(url.rstrip("/"))
        try:
            status, final_url, body, load_ms = fetch(url, timeout=12)
        except Exception as e:
            issues.append(("major", "Crawl", f"{url} failed to load ({type(e).__name__})"))
            continue
        parser = PageParser(); parser.feed(body.decode("utf-8", errors="ignore"))
        path = urlparse(final_url).path or "/"
        page_issues = []
        if status >= 400:
            page_issues.append(("critical", "Availability", f"{path} returned HTTP {status}"))
        if load_ms > 3000:
            page_issues.append(("major", "Performance", f"{path} HTML took {load_ms} ms"))
        if not parser.title.strip():
            page_issues.append(("major", "SEO/UX", f"{path} missing <title>"))
        h1s = [h for lvl, h in parser.headings if lvl == 1]
        if len(h1s) == 0:
            page_issues.append(("minor", "Accessibility/SEO", f"{path} has no H1"))
        if not parser.viewport:
            page_issues.append(("major", "Mobile", f"{path} missing viewport meta tag"))
        no_alt = [i for i in parser.images if not i["alt"]]
        if no_alt:
            page_issues.append(("minor", "Accessibility", f"{path}: {len(no_alt)} image(s) missing alt text"))
        issues.extend(page_issues)
        pages.append({"url": final_url, "path": path, "status": status, "load_ms": load_ms,
                      "title": parser.title.strip()[:80], "issues": len(page_issues)})
        # discover deeper links one level
        for href, _ in parser.links:
            full = urljoin(final_url, href).split("#")[0]
            if urlparse(full).netloc == domain and full.rstrip("/") not in seen:
                queue.append(full)
    return pages, issues


def _fetch_headers(url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}
    except Exception:
        return 0, {}


def deep_checks(parser, final_url, issues):
    """v0.3: asset debugging (JS/CSS/JSON/HTML) + SEO / GEO / AEO."""
    import subprocess, tempfile, os
    origin = f"{urlparse(final_url).scheme}://{urlparse(final_url).netloc}"
    info = {"scripts": len(parser.scripts), "stylesheets": len(parser.stylesheets),
            "inline_scripts": len(parser.inline_scripts), "jsonld_types": []}

    # --- Asset availability + size (JS/CSS/images sampled) ---
    assets = ([("JS", urljoin(final_url, s)) for s in parser.scripts[:15]] +
              [("CSS", urljoin(final_url, s)) for s in parser.stylesheets[:10]] +
              [("IMG", urljoin(final_url, i["src"])) for i in parser.images[:10] if i["src"]])
    total_kb = 0
    for kind, asset in assets:
        if urlparse(asset).scheme not in ("http", "https"):
            continue
        code = check_link(asset)
        if code >= 400 or code == 0:
            issues.append(("major", "Broken assets", f"{kind} asset unreachable (HTTP {code or 'timeout'}): {asset[:120]}"))
    if len(parser.scripts) > 25:
        issues.append(("minor", "Performance", f"{len(parser.scripts)} external JS files - consider bundling/defer"))
    if len(parser.inline_scripts) > 10:
        issues.append(("minor", "Performance", f"{len(parser.inline_scripts)} inline script blocks on homepage"))

    # --- Inline JS syntax check with Node (if available) ---
    try:
        for i, code_js in enumerate(parser.inline_scripts[:10], 1):
            if len(code_js) < 20:
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
                f.write(code_js); tmp = f.name
            r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True, timeout=10)
            os.unlink(tmp)
            if r.returncode != 0:
                err = (r.stderr or "").strip().splitlines()
                issues.append(("major", "JavaScript bugs",
                               f"Inline script #{i} has a syntax error: {err[0][:120] if err else 'parse failed'}"))
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # --- Inline CSS sanity: unbalanced braces ---
    for i, css in enumerate(parser.style_blocks, 1):
        if css.count("{") != css.count("}"):
            issues.append(("major", "CSS bugs", f"Style block #{i} has unbalanced braces "
                           f"({css.count('{')} open / {css.count('}')} close)"))

    # --- JSON-LD structured data (SEO + GEO + AEO foundation) ---
    schema_types = []
    for i, block in enumerate(parser.jsonld_blocks, 1):
        try:
            data = json.loads(block)
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict):
                    t = item.get("@type")
                    if t:
                        schema_types.extend(t if isinstance(t, list) else [t])
                    for sub in item.get("@graph", []) or []:
                        if isinstance(sub, dict) and sub.get("@type"):
                            schema_types.append(sub["@type"])
        except json.JSONDecodeError as e:
            issues.append(("major", "Structured data",
                           f"JSON-LD block #{i} is invalid JSON ({e.msg} at line {e.lineno}) - search/AI engines will ignore it"))
    info["jsonld_types"] = sorted(set(schema_types))
    if not parser.jsonld_blocks:
        issues.append(("major", "SEO/GEO", "No JSON-LD structured data - search engines and AI assistants "
                       "cannot reliably understand the business/products"))
    else:
        if not any(t in schema_types for t in ("Organization", "LocalBusiness", "WebSite", "Store")):
            issues.append(("minor", "GEO", "JSON-LD has no Organization/WebSite entity schema"))
        if "FAQPage" not in schema_types:
            issues.append(("minor", "AEO", "No FAQPage schema - missing answer-engine (Google AI Overview / ChatGPT) visibility"))
        if "BreadcrumbList" not in schema_types:
            issues.append(("minor", "SEO", "No BreadcrumbList schema"))

    # --- SEO basics ---
    if not parser.canonical:
        issues.append(("minor", "SEO", "Missing canonical URL tag"))
    if not parser.html_lang:
        issues.append(("minor", "SEO/Accessibility", "Missing lang attribute on <html>"))
    if not parser.favicon:
        issues.append(("minor", "SEO/UX", "No favicon declared"))
    if "noindex" in parser.robots_meta.lower():
        issues.append(("critical", "SEO", "Homepage has robots noindex - it will be removed from Google"))
    title_len = len(parser.title.strip())
    if title_len and not (30 <= title_len <= 65):
        issues.append(("minor", "SEO", f"Title length {title_len} chars (ideal 30-65)"))
    desc_len = len(parser.meta_description)
    if desc_len and not (70 <= desc_len <= 165):
        issues.append(("minor", "SEO", f"Meta description length {desc_len} chars (ideal 70-165)"))
    for prop in ("og:title", "og:description", "og:image"):
        if prop not in parser.og:
            issues.append(("minor", "SEO/Social", f"Missing {prop} - shared links will look broken"))
    if not parser.twitter_card:
        issues.append(("minor", "SEO/Social", "Missing twitter:card meta"))

    # --- GEO/AEO: AI-crawler readiness ---
    for path, label, sev in [("/robots.txt", "robots.txt", "major"),
                             ("/sitemap.xml", "sitemap.xml", "major"),
                             ("/llms.txt", "llms.txt (AI crawler guide)", "minor")]:
        code = check_link(origin + path)
        info[label] = code
        if code >= 400 or code == 0:
            issues.append((sev, "SEO/GEO", f"Missing {label} at {origin}{path}"))
    question_headings = [h for _, h in parser.headings if h.strip().endswith("?")]
    info["question_headings"] = len(question_headings)
    if not question_headings:
        issues.append(("minor", "AEO", "No question-style headings - answer engines prefer Q&A formatted content"))

    # --- Security headers ---
    _, headers = _fetch_headers(final_url)
    for header, label in [("strict-transport-security", "HSTS"),
                          ("content-security-policy", "Content-Security-Policy"),
                          ("x-content-type-options", "X-Content-Type-Options")]:
        if header not in headers:
            issues.append(("minor", "Security headers", f"Missing {label} header"))
    info["security_headers"] = [h for h in ("strict-transport-security", "content-security-policy",
                                            "x-content-type-options", "x-frame-options") if h in headers]
    return info


def audit(url, out_dir, max_links=25, max_pages=10):
    if not urlparse(url).scheme:
        url = "https://" + url
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    issues = []  # (severity, category, message)

    status, final_url, body, load_ms = fetch(url)
    text = body.decode("utf-8", errors="ignore")
    parser = PageParser()
    parser.feed(text)

    if status >= 400 or status == 0:
        issues.append(("critical", "Availability", f"Homepage returned HTTP {status}"))
    if load_ms > 3000:
        issues.append(("major", "Performance", f"Homepage HTML took {load_ms} ms to load (>3000 ms)"))
    elif load_ms > 1500:
        issues.append(("minor", "Performance", f"Homepage HTML took {load_ms} ms to load"))
    if not parser.title.strip():
        issues.append(("major", "SEO/UX", "Missing <title>"))
    if not parser.meta_description:
        issues.append(("minor", "SEO", "Missing meta description"))
    if urlparse(final_url).scheme != "https":
        issues.append(("critical", "Security", "Site is not served over HTTPS"))

    h1s = [h for lvl, h in parser.headings if lvl == 1]
    if len(h1s) == 0:
        issues.append(("major", "Accessibility/SEO", "No H1 heading found"))
    elif len(h1s) > 1:
        issues.append(("minor", "Accessibility/SEO", f"{len(h1s)} H1 headings found (expected 1)"))

    no_alt = [i for i in parser.images if not i["alt"]]
    if no_alt:
        issues.append(("minor", "Accessibility", f"{len(no_alt)}/{len(parser.images)} images missing alt text"))

    empty_buttons = [b for b in parser.buttons if not b]
    if empty_buttons:
        issues.append(("major", "Accessibility/UX", f"{len(empty_buttons)} button(s) with no visible text"))
    empty_links = [href for href, t in parser.links if not t]
    if empty_links:
        issues.append(("minor", "Accessibility", f"{len(empty_links)} link(s) with no text"))

    for i, form in enumerate(parser.forms, 1):
        if not form["has_submit"]:
            issues.append(("major", "Forms", f"Form #{i} has no submit button"))
        for inp in form["inputs"]:
            if inp["type"] == "password" and urlparse(final_url).scheme != "https":
                issues.append(("critical", "Security", f"Form #{i} collects a password over HTTP"))
            if inp["id"] and inp["id"] not in parser.labels_for and inp["type"] not in ("hidden", "submit"):
                issues.append(("minor", "Forms/Accessibility",
                               f"Input '{inp['name'] or inp['id']}' has no associated label"))

    # Link check (dedupe, skip anchors/mailto/tel/javascript)
    seen, to_check = set(), []
    for href, _ in parser.links:
        full = urljoin(final_url, href)
        if urlparse(full).scheme in ("http", "https") and full not in seen:
            seen.add(full)
            to_check.append(full)
    broken = []
    for link in to_check[:max_links]:
        code = check_link(link)
        if code >= 400 or code == 0:
            broken.append((link, code))
    for link, code in broken:
        issues.append(("major", "Broken links", f"{link} -> HTTP {code or 'unreachable'}"))

    mobile = mobile_checks(parser, final_url, issues)
    deep = deep_checks(parser, final_url, issues)
    pages, crawl_issues = crawl_pages(final_url, parser, max_pages)
    issues.extend(crawl_issues)

    extras = playwright_extras(final_url, out_dir)
    if extras and extras.get("console_errors"):
        for e in extras["console_errors"][:5]:
            issues.append(("major", "JavaScript", f"Console error: {e[:160]}"))

    weights = {"critical": 20, "major": 6, "minor": 2}
    per_category = {}
    for sev, cat, _ in issues:
        per_category[cat] = min(15, per_category.get(cat, 0) + weights[sev])
    score = max(0, round(100 - sum(per_category.values())))

    result = {
        "url": url, "final_url": final_url, "status": status, "load_ms": load_ms,
        "title": parser.title.strip(), "score": score,
        "counts": {"links": len(parser.links), "images": len(parser.images),
                   "forms": len(parser.forms), "buttons": len(parser.buttons),
                   "links_checked": min(len(to_check), max_links), "broken_links": len(broken)},
        "issues": [{"severity": s, "category": c, "message": m} for s, c, m in issues],
        "browser": extras, "mobile": mobile, "pages_crawled": pages, "deep": deep,
        "audited_at": datetime.now(timezone.utc).isoformat(),
    }
    Path(out_dir, "report.json").write_text(json.dumps(result, indent=2))
    Path(out_dir, "report.md").write_text(render_md(result))
    Path(out_dir, "report.html").write_text(render_html(result))
    return result


def render_md(r):
    lines = [f"# QA Audit Report — {r['final_url']}", "",
             f"**Health score: {r['score']}/100**  |  HTTP {r['status']}  |  HTML load {r['load_ms']} ms",
             f"Title: {r['title'] or '(none)'}", "",
             f"Links: {r['counts']['links']} (checked {r['counts']['links_checked']}, broken {r['counts']['broken_links']}) · "
             f"Images: {r['counts']['images']} · Forms: {r['counts']['forms']} · Buttons: {r['counts']['buttons']}", ""]
    if not r["issues"]:
        lines.append("✅ No issues found in this pass.")
    for sev in ("critical", "major", "minor"):
        group = [i for i in r["issues"] if i["severity"] == sev]
        if group:
            lines.append(f"## {sev.capitalize()} ({len(group)})")
            lines += [f"- **[{i['category']}]** {i['message']}" for i in group]
            lines.append("")
    if r.get("pages_crawled"):
        lines.append("## Pages crawled")
        lines += [f"- {p['path']} — HTTP {p['status']}, {p['load_ms']} ms, {p['issues']} issue(s)"
                  for p in r["pages_crawled"]]
        lines.append("")
    if r.get("mobile"):
        m = r["mobile"]
        lines.append(f"Mobile: viewport={m['viewport'] or 'MISSING'} · @media rules={m['media_queries']} · "
                     f"fixed-wide elements={m['fixed_wide_elements']}")
        lines.append("")
    lines.append("_Generated by AI QA Agent v0.3_")
    return "\n".join(lines)


def render_html(r):
    rows = "".join(
        f"<tr><td class='{i['severity']}'>{i['severity'].upper()}</td>"
        f"<td>{html.escape(i['category'])}</td><td>{html.escape(i['message'])}</td></tr>"
        for i in r["issues"]) or "<tr><td colspan='3'>✅ No issues found in this pass.</td></tr>"
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>QA Audit — {html.escape(r['final_url'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:860px;margin:40px auto;padding:0 20px;color:#111}}
.score{{font-size:56px;font-weight:800}} table{{width:100%;border-collapse:collapse;margin-top:20px}}
td,th{{border-bottom:1px solid #ddd;padding:10px;text-align:left}} .critical{{color:#c00;font-weight:700}}
.major{{color:#d97706;font-weight:700}} .minor{{color:#666}}</style></head><body>
<h1>QA Audit Report</h1><p>{html.escape(r['final_url'])}</p>
<div class="score">{r['score']}/100</div>
<p>HTTP {r['status']} · HTML load {r['load_ms']} ms · Links checked {r['counts']['links_checked']} ·
Broken {r['counts']['broken_links']} · Forms {r['counts']['forms']} · Images {r['counts']['images']}</p>
<table><tr><th>Severity</th><th>Category</th><th>Issue</th></tr>{rows}</table>
<p style="color:#888">Generated by AI QA Agent v0.3</p></body></html>"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="AI QA Agent MVP — audit a website")
    ap.add_argument("url")
    ap.add_argument("--out", default=None, help="Output folder (default: reports/<domain>)")
    ap.add_argument("--max-links", type=int, default=25)
    ap.add_argument("--max-pages", type=int, default=10, help="Same-domain pages to crawl (0 = homepage only)")
    args = ap.parse_args()
    domain = urlparse(args.url if "://" in args.url else "https://" + args.url).netloc
    out = args.out or f"reports/{domain}"
    r = audit(args.url, out, args.max_links, args.max_pages)
    print(f"Score: {r['score']}/100 | Issues: {len(r['issues'])} | Pages crawled: {len(r.get('pages_crawled', []))} | Report: {out}/report.html")
    for i in r["issues"]:
        print(f"  [{i['severity'].upper()}] {i['category']}: {i['message']}")
    sys.exit(0)

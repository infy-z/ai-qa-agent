#!/usr/bin/env python3
"""
AI QA Agent - v0.8 (PySide6 Qt Workspace: projects, lifecycle, coverage)
Audits a website and generates a client-ready QA report.

Checks:
- Page loads, status code, TTFB/load time, title, meta description
- Broken internal/external links (sampled); bot-protected / auth 403s are
  reported as info, not as broken links
- Broken anchors, mixed content, duplicate IDs, missing lang/charset
- Images: alt text, broken sources, oversized files, poor filenames
- Forms: missing labels, password fields over http, submit buttons
- Buttons/links with no accessible text; heading structure + order
- Fonts: services, font-display / FOIT risk, families/weights, formats,
  large font files, preload
- Performance: page weight, request count, render-blocking CSS/JS,
  gzip/br compression, cache headers, large DOM, unminified assets
- Mobile, deep asset debugging (JS/CSS/JSON), SEO / GEO / AEO,
  security headers
- Console errors + screenshot (when Playwright browser is available)

The engine is importable: ``run_audit(url, ...)`` returns a structured
result dict and is used by both the CLI below and desktop_app.py.
Core runs on the Python standard library alone.

Usage:
    python auditor.py https://example.com
    python auditor.py https://example.com --out reports/example
"""
import argparse
import gzip
import html
import json
import re
import sys
import time
import urllib.request
import urllib.error
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse

try:  # modular blueprint package; engine stays stdlib-only
    from ai_qa import (MANUAL_REVIEW_TASKS, SCHEMA_VERSION, Store,
                       accessibility_checks, annotate, build_coverage,
                       classify, default_store_path, detect_platform,
                       lifecycle_summary, platform_checks,
                       resolve_preset, scope_preview)
    from ai_qa import reports as _qa_reports
except Exception:  # pragma: no cover - single-file fallback
    MANUAL_REVIEW_TASKS, SCHEMA_VERSION = [], "2.0"
    Store = None

VERSION = "0.9.0"

# Public contact shown in the app + every report (approved by Md
# 2026-12-22) so customers can ask him to fix the bugs / SEO found.
CONTACT = {
    "name": "Md Zahid",
    "role": "AI QA & Technical SEO",
    "email": "zahidmd248@gmail.com",
    "mobile": "+91 9315102817",
    "mobile_e164": "+919315102817",
    "whatsapp": "919315102817",
    "pricing": "Done-for-you audit/fix from ₹4,999 · "
               "Monitoring ₹2,999/month",
    "audit_price_inr": 4999,
    "monitoring_price_inr_month": 2999,
}
UA = {"User-Agent": f"AI-QA-Agent/{VERSION} (+website audit)",
      "Accept-Encoding": "gzip"}

# Canonical issue groups (GUI + reports group by these).
CATEGORIES = ("Bugs", "Bugs", "GEO/AEO", "Accessibility", "Performance",
              "Mobile", "Accessibility", "Security")
SEVERITY_WEIGHTS = {"critical": 20, "major": 5, "minor": 1, "info": 0}
# Per-category caps keep one noisy area from tanking the whole score.
# (Recalibrated in v0.4: many more checks, so minors weigh less.)
CATEGORY_CAPS = {"Bugs": 25, "Bugs": 12, "GEO/AEO": 8, "Accessibility": 6,
                 "Performance": 12, "Mobile": 10, "Accessibility": 10,
                 "Security": 12}
TITLE_MAX_CHARS = 200


class AuditError(Exception):
    """Friendly, user-facing audit failure (bad URL, unreachable site)."""


class Issue(tuple):
    """An issue as a backward-compatible (severity, category, message)
    tuple that also carries a structured ``detail`` dict (v0.6).

    Old code/tests unpacking three values keep working; new code reads
    ``issue.detail`` for exact location / snippet / evidence / why / fix.
    """

    def __new__(cls, severity, category, message, detail=None):
        self = super().__new__(cls, (severity, category, message))
        self.severity = severity
        self.category = category
        self.message = message
        self.detail = dict(detail or {})
        return self


def issue(severity, category, message, **detail):
    """Build an Issue; detail kwargs: page_url, location, code_snippet,
    evidence, why_it_matters, fix_steps, effort, impact, title."""
    return Issue(severity, category, message, detail)


def _snippet(text, limit=320):
    """One-line, length-capped code excerpt for reports/UI."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def _loc(page_url="", element="", attribute="", value="", selector=""):
    return {"page_url": page_url or "", "element": element,
            "attribute": attribute, "value": _snippet(value, 300),
            "selector": selector}


def clean_title(raw):
    """Strip tags/entities, collapse whitespace, cap length. Never raises."""
    if not raw:
        return ""
    text = re.sub(r"<[^>]*>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:TITLE_MAX_CHARS].strip()


def extract_title(html_text):
    """Robust <title> extraction: only the first <title> inside <head>.

    Guards against the v0.3 false positive where an unclosed/malformed
    title (or an SVG <title> in the body) swallowed thousands of chars
    of page text.
    """
    if not html_text:
        return ""
    head = re.search(r"<head\b[^>]*>(.*?)</head\s*>", html_text,
                     re.I | re.S)
    scope = head.group(1) if head else html_text[:20000]
    m = re.search(r"<title\b[^>]*>(.*?)</title\s*>", scope, re.I | re.S)
    if not m:
        return ""
    return clean_title(m.group(1))


# ---------------------------------------------------------------- parser
class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self._title_done = False
        self._in_head = False
        self.meta_description = ""
        self.links = []          # (href, text)
        self.images = []         # dict src/alt/width/height/loading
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
        self.stylesheet_records = []   # {href, in_head}
        self.inline_styles = []
        self.style_blocks = []
        self._in_style = False
        self.scripts = []              # external JS srcs
        self.script_records = []       # {src, in_head, async, defer, type}
        self.inline_scripts = []
        self.jsonld_blocks = []
        self._script_type = None
        self._script_buf = None
        self.canonical = ""
        self.og = {}
        self.twitter_card = ""
        self.robots_meta = ""
        self.html_lang = ""
        self.charset = ""
        self.favicon = False
        self.hreflang = 0
        self.ids = []                  # every id="" in document order
        self.element_count = 0
        self.resource_urls = []        # (tag, url) subresources
        self.preloads = []             # {href, as}
        self.font_links = []           # stylesheet hrefs that load fonts
        self.iframes = 0
        # v0.6 deep-detail records: exact element + raw tag snippet.
        self.link_records = []         # {href, text, rel, snippet}
        self.id_records = []           # {id, tag, snippet}
        self.inline_style_records = []  # {tag, id, class, style, snippet}
        self.meta_records = []         # {name/property, content, snippet}
        self.hreflang_links = []       # {hreflang, href, snippet}
        self.canonical_snippet = ""
        self.html_snippet = ""
        self.viewport_snippet = ""
        self.title_snippet = ""
        self.heading_records = []      # {level, text, snippet}
        self._cur_heading_snippet = ""

    # -- helpers ------------------------------------------------------
    def _record_resource(self, tag, url):
        if url:
            self.resource_urls.append((tag, url))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.element_count += 1
        try:
            raw_tag = self.get_starttag_text() or f"<{tag}>"
        except Exception:
            raw_tag = f"<{tag}>"
        if a.get("id"):
            self.ids.append(a["id"])
            self.id_records.append({"id": a["id"], "tag": tag,
                                    "snippet": _snippet(raw_tag)})
        if a.get("style"):
            self.inline_styles.append(a["style"])
            self.inline_style_records.append(
                {"tag": tag, "id": a.get("id", ""),
                 "class": a.get("class", ""), "style": a["style"],
                 "snippet": _snippet(raw_tag)})
        for k in ("href", "src", "action"):
            if a.get(k):
                a[k] = a[k].replace("\u00ae", "&reg")
        # An unclosed <title> must not swallow the rest of the page:
        # any new tag ends title capture (the v0.3 2486-char bug).
        if self._in_title and tag != "title":
            self._in_title = False
            self._title_done = True
        if tag == "head":
            self._in_head = True
        elif tag == "body":
            self._in_head = False
        elif tag == "title":
            # Only the first <title> inside <head> counts (SVG titles in
            # the body are not the page title).
            if self._in_head and not self._title_done:
                self._in_title = True
        elif tag == "meta":
            name = a.get("name", "").lower()
            self.meta_records.append(
                {"name": name or (a.get("property", "").lower()),
                 "content": a.get("content", ""),
                 "snippet": _snippet(raw_tag)})
            if name == "viewport":
                self.viewport_snippet = _snippet(raw_tag)
            if a.get("charset"):
                self.charset = a["charset"]
            elif a.get("http-equiv", "").lower() == "content-type" \
                    and "charset=" in a.get("content", "").lower():
                self.charset = a["content"].lower().split("charset=")[-1].strip()
            elif name == "description":
                self.meta_description = a.get("content", "")
            elif name == "viewport":
                self.viewport = a.get("content", "")
            elif a.get("property", "").lower().startswith("og:"):
                self.og[a["property"].lower()] = a.get("content", "")
            elif name == "twitter:card":
                self.twitter_card = a.get("content", "")
            elif name == "robots":
                self.robots_meta = a.get("content", "")
        elif tag == "link" and a.get("href"):
            rel = a.get("rel", "").lower()
            self._record_resource("link", a["href"])
            if "stylesheet" in rel:
                self.stylesheets.append(a["href"])
                self.stylesheet_records.append(
                    {"href": a["href"], "in_head": self._in_head,
                     "snippet": _snippet(raw_tag)})
                if is_font_service_url(a["href"]):
                    self.font_links.append(a["href"])
            elif "preload" in rel:
                self.preloads.append({"href": a["href"],
                                      "as": (a.get("as") or "").lower()})
            elif "canonical" in rel:
                self.canonical = a["href"]
                self.canonical_snippet = _snippet(raw_tag)
            elif "icon" in rel:
                self.favicon = True
            if a.get("hreflang"):
                self.hreflang += 1
                self.hreflang_links.append(
                    {"hreflang": a["hreflang"], "href": a["href"],
                     "snippet": _snippet(raw_tag)})
        elif tag == "style":
            self._in_style = True
        elif tag == "html":
            self.html_lang = a.get("lang", "")
            self.html_snippet = _snippet(raw_tag)
        elif tag == "script":
            self._script_type = (a.get("type") or "").lower()
            self._script_buf = ""
            if a.get("src"):
                self.scripts.append(a["src"])
                self.script_records.append({
                    "src": a["src"], "in_head": self._in_head,
                    "async": "async" in a, "defer": "defer" in a,
                    "type": self._script_type,
                    "snippet": _snippet(raw_tag)})
                self._record_resource("script", a["src"])
        elif tag == "a" and a.get("href"):
            self._cur_link = [a["href"], ""]
            self.link_records.append(
                {"href": a["href"], "text": "", "rel": a.get("rel", ""),
                 "snippet": _snippet(raw_tag)})
        elif tag == "img":
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt"),
                                "width": a.get("width"),
                                "height": a.get("height"),
                                "loading": (a.get("loading") or "").lower(),
                                "snippet": _snippet(raw_tag)})
            self._record_resource("img", a.get("src", ""))
        elif tag in ("iframe", "video", "audio", "source", "embed", "track"):
            if tag == "iframe":
                self.iframes += 1
            self._record_resource(tag, a.get("src", ""))
        elif tag == "form":
            self._cur_form = {"action": a.get("action", ""),
                              "method": a.get("method", "get"),
                              "id": a.get("id", ""),
                              "snippet": _snippet(raw_tag),
                              "inputs": [], "has_submit": False}
            self.forms.append(self._cur_form)
        elif tag == "input":
            if a.get("id"):
                self.input_ids.append(a["id"])
            if self._cur_form is not None:
                self._cur_form["inputs"].append(
                    {"type": a.get("type", "text"), "name": a.get("name", ""),
                     "id": a.get("id", ""),
                     "placeholder": a.get("placeholder", ""),
                     "aria_label": a.get("aria-label", ""),
                     "snippet": _snippet(raw_tag)})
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
            self._cur_heading_snippet = _snippet(raw_tag)

    def handle_endtag(self, tag):
        if tag == "head":
            self._in_head = False
            if self._in_title:
                self._in_title = False
                self._title_done = True
        elif tag == "title":
            if self._in_title:
                self._in_title = False
                self._title_done = True
        elif tag == "a" and self._cur_link:
            text = self._cur_link[1].strip()
            self.links.append((self._cur_link[0], text))
            for rec in reversed(self.link_records):
                if rec["href"] == self._cur_link[0] and not rec["text"]:
                    rec["text"] = text
                    break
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
            self._script_buf = None
            self._script_type = None
        elif re.fullmatch(r"h[1-6]", tag) and self._cur_heading:
            text = self._cur_heading[1].strip()
            self.headings.append((self._cur_heading[0], text))
            self.heading_records.append(
                {"level": self._cur_heading[0], "text": text,
                 "snippet": self._cur_heading_snippet})
            self._cur_heading = None

    def handle_data(self, data):
        if self._in_style:
            self.style_blocks.append(data)
        if self._script_buf is not None:
            self._script_buf += data
        if self._in_title and len(self.title) < TITLE_MAX_CHARS:
            self.title += data
        if self._cur_link:
            self._cur_link[1] += data
        if self._cur_button is not None:
            self._cur_button += data
        if self._cur_heading:
            self._cur_heading[1] += data

    @property
    def clean_title(self):
        return clean_title(self.title)


def parse_html(text):
    parser = PageParser()
    parser.feed(text or "")
    parser.close()
    # Belt and braces: the regex extractor only trusts <head><title>.
    extracted = extract_title(text or "")
    if extracted:
        parser.title = extracted
    elif parser._title_done or parser.title:
        parser.title = parser.clean_title
    return parser


# ------------------------------------------------------- HTTP + classify
_AUTH_PATH_HINTS = ("customer_authentication", "/login", "sign-in",
                    "signin", "/account", "/checkout", "wp-login",
                    "/challenge", "cdn-cgi", "/auth", "password")
_BOT_BODY_HINTS = ("just a moment", "attention required",
                   "verify you are human", "are you a robot", "captcha",
                   "bot detection", "cloudflare", "access denied",
                   "please enable javascript and cookies")


def is_bot_or_auth_block(url, status, headers=None, body_text=""):
    """True when a 401/403/429 looks like bot protection or a login wall
    rather than a genuinely broken link (Shopify auth redirects,
    Cloudflare challenges, checkout/account pages...)."""
    if status not in (401, 403, 429):
        return False
    path = (urlparse(url).path or "").lower()
    if any(h in path for h in _AUTH_PATH_HINTS):
        return True
    headers = {k.lower(): str(v).lower() for k, v in (headers or {}).items()}
    if "cf-ray" in headers or "cloudflare" in headers.get("server", ""):
        return True
    if status in (401, 429):  # auth required / rate limited: not "broken"
        return True
    body = (body_text or "").lower()[:20000]
    return any(h in body for h in _BOT_BODY_HINTS)


def classify_link_status(url, status, headers=None, body_text=""):
    """-> (severity, message) for a checked link, or None if OK."""
    if 200 <= status < 400:
        return None
    if is_bot_or_auth_block(url, status, headers, body_text):
        return ("info",
                f"Bot-protected / login-required page returned HTTP {status} "
                f"(not counted as broken; verify manually in a browser): {url}")
    if status == 0:
        return ("major", f"Broken link (unreachable / timeout): {url}")
    return ("major", f"Broken link: {url} -> HTTP {status}")


def _decode_body(body, headers):
    if (headers.get("content-encoding", "").lower() == "gzip" and body):
        try:
            return gzip.decompress(body)
        except Exception:
            return body
    return body


def fetch_full(url, timeout=15):
    """GET with timing + headers. Raises urllib errors for network failure
    (HTTP error statuses are returned, not raised)."""
    req = urllib.request.Request(url, headers=UA)
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ttfb_ms = round((time.time() - start) * 1000)
            headers = {k.lower(): v for k, v in r.headers.items()}
            body = _decode_body(r.read(2_000_000), headers)
            return {"status": r.status or 200,  # file:// has no status
                    "final_url": r.geturl(), "body": body,
                    "load_ms": round((time.time() - start) * 1000),
                    "ttfb_ms": ttfb_ms, "headers": headers}
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in (e.headers.items()
                                             if e.headers else [])}
        raw = e.read(500_000) if hasattr(e, "read") else b""
        return {"status": e.code, "final_url": url,
                "body": _decode_body(raw, headers),
                "load_ms": round((time.time() - start) * 1000),
                "ttfb_ms": round((time.time() - start) * 1000),
                "headers": headers}


def fetch(url, timeout=15):
    """Backward-compatible 4-tuple fetch."""
    r = fetch_full(url, timeout=timeout)
    return r["status"], r["final_url"], r["body"], r["load_ms"]


def probe_url(url, timeout=8):
    """HEAD (GET fallback) -> {status, headers, size}. size may be None."""
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            headers = {k.lower(): v for k, v in r.headers.items()}
            size = headers.get("content-length")
            return {"status": r.status, "headers": headers,
                    "size": int(size) if size and size.isdigit() else None}
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in (e.headers.items()
                                             if e.headers else [])}
        if e.code in (405, 501):  # HEAD unsupported -> GET
            try:
                r = fetch_full(url, timeout=timeout)
                return {"status": r["status"], "headers": r["headers"],
                        "size": len(r["body"])}
            except Exception:
                pass
        return {"status": e.code, "headers": headers, "size": None}
    except Exception:
        return {"status": 0, "headers": {}, "size": None}


def check_link(url):
    """Backward-compatible status-only link check."""
    return probe_url(url)["status"]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def probe_redirects(url, max_hops=5, timeout=8):
    """Follow redirects manually -> [{url, status, location}, ...].

    Lets the audit report exact redirect chains (a technical-SEO cost)
    instead of only the final status. Never raises.
    """
    chain, current = [], url
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(max_hops + 1):
        try:
            req = urllib.request.Request(current, headers=UA, method="HEAD")
            try:
                with opener.open(req, timeout=timeout) as r:
                    status, headers = r.status, r.headers
            except urllib.error.HTTPError as e:
                status, headers = e.code, e.headers
                if status in (405, 501):  # HEAD unsupported -> GET
                    req = urllib.request.Request(current, headers=UA)
                    try:
                        with opener.open(req, timeout=timeout) as r:
                            status, headers = r.status, r.headers
                            r.read(4096)
                    except urllib.error.HTTPError as e2:
                        status, headers = e2.code, e2.headers
            location = headers.get("Location", "") if headers else ""
            chain.append({"url": current, "status": status,
                          "location": urljoin(current, location)
                          if location else ""})
            if status in (301, 302, 303, 307, 308) and location:
                current = urljoin(current, location)
                continue
            break
        except Exception:
            chain.append({"url": current, "status": 0, "location": ""})
            break
    return chain


def playwright_extras(url, out_dir):
    """Console errors + screenshot. Returns dict or None if unavailable."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.on("console",
                    lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url, wait_until="networkidle", timeout=30000)
            shot = Path(out_dir) / "screenshot.png"
            page.screenshot(path=str(shot), full_page=True)
            browser.close()
        return {"console_errors": errors[:20], "screenshot": str(shot)}
    except Exception as e:
        return {"console_errors": [], "screenshot": None,
                "browser_error": str(e)[:200]}


# ------------------------------------------------------------------ fonts
_FONT_SERVICE_HOSTS = {
    "fonts.googleapis.com": "Google Fonts",
    "fonts.gstatic.com": "Google Fonts",
    "use.typekit.net": "Adobe Fonts (Typekit)",
    "p.typekit.net": "Adobe Fonts (Typekit)",
    "fonts.bunny.net": "Bunny Fonts",
    "use.fontawesome.com": "Font Awesome",
    "kit.fontawesome.com": "Font Awesome",
    "cdn.jsdelivr.net": None,  # only if path mentions fonts, handled below
}


def is_font_service_url(url):
    host = urlparse(url or "").netloc.lower()
    if host in _FONT_SERVICE_HOSTS and _FONT_SERVICE_HOSTS[host]:
        return True
    path = (url or "").lower()
    return bool(re.search(r"(font-?awesome|google-?fonts|typekit)", path)) \
        and ("css" in path or "font" in path)


def font_service_name(url):
    host = urlparse(url or "").netloc.lower()
    if _FONT_SERVICE_HOSTS.get(host):
        return _FONT_SERVICE_HOSTS[host]
    if "fontawesome" in (url or "").lower():
        return "Font Awesome"
    return None


def parse_google_fonts_url(url):
    """-> {families: [...], weights: int, display: str|None}"""
    qs = parse_qs(urlparse(url).query)
    families, weights = [], 0
    for raw in qs.get("family", []):
        for part in raw.split("|"):  # old API: family=A|B:400,700
            name = part.split(":")[0].replace("+", " ").strip()
            if name:
                families.append(name)
            spec = part.split(":", 1)[1] if ":" in part else ""
            if "@" in spec:  # css2: wght@400;700 or ital,wght@0,400;1,700
                weights += len([s for s in spec.split("@", 1)[1].split(";")
                                if s.strip()])
            elif spec:
                weights += len([s for s in spec.split(",") if s.strip()])
            else:
                weights += 1
    display = (qs.get("display") or [None])[0]
    return {"families": families, "weights": weights, "display": display}


_FONT_FACE_RE = re.compile(r"@font-face\s*\{(.*?)\}", re.I | re.S)


def parse_font_faces(css_text):
    faces = []
    for block in _FONT_FACE_RE.findall(css_text or ""):
        fam = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", block, re.I)
        disp = re.search(r"font-display\s*:\s*([a-z-]+)", block, re.I)
        srcs = re.findall(r"url\(\s*['\"]?([^'\")]+)", block, re.I)
        faces.append({"family": fam.group(1).strip() if fam else "",
                      "display": disp.group(1).lower() if disp else None,
                      "srcs": srcs})
    return faces


def normalize_font_family(name):
    """'Flux-BoldItalic' / 'SourceSansProRegular' -> base family, so legacy
    per-weight family names are not counted as separate families."""
    base = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    changed = True
    while changed:
        changed = False
        for suffix in ("regular", "bolditalic", "italic", "bold", "light",
                       "medium", "semibold", "extrabold", "black", "thin",
                       "book", "oblique", "roman"):
            if base.endswith(suffix) and len(base) > len(suffix) + 2:
                base = base[:-len(suffix)]
                changed = True
    return base


def font_checks(parser, css_text="", final_url="", font_assets=None):
    """Pure/offline-testable font checks. font_assets: [{url,size}]."""
    issues = []
    services = sorted({font_service_name(u) for u in parser.font_links
                       if font_service_name(u)})
    families, weights = [], 0
    for link in parser.font_links:
        if "fonts.googleapis.com" in link or "fonts.bunny.net" in link:
            parsed = parse_google_fonts_url(link)
            families += parsed["families"]
            weights += parsed["weights"]
            if parsed["display"] is None:
                issues.append(("minor", "Accessibility",
                               "Google Fonts loaded without display=swap - "
                               "text may stay invisible while fonts load (FOIT)"))
            elif parsed["display"] == "block":
                issues.append(("minor", "Accessibility",
                               "Google Fonts display=block hides text while "
                               "loading (FOIT); prefer display=swap"))
    faces = parse_font_faces(css_text)
    all_families = {normalize_font_family(f) for f in families if f} | \
        {normalize_font_family(f["family"]) for f in faces if f["family"]}
    all_families.discard("")
    if len(all_families) > 5:
        issues.append(("major", "Accessibility",
                       f"{len(all_families)} font families loaded "
                       f"({', '.join(sorted(all_families)[:6])}) - each adds "
                       "download + layout shift; 1-2 is typical"))
    elif len(all_families) > 3:
        issues.append(("minor", "Accessibility",
                       f"{len(all_families)} font families loaded - consider "
                       "trimming to 1-2 families"))
    if weights > 8:
        issues.append(("minor", "Accessibility",
                       f"{weights} font weights/styles requested - every "
                       "weight is a separate file download"))
    # @font-face quality
    if faces:
        no_display = [f for f in faces if not f["display"]]
        blocking = [f for f in faces if f["display"] == "block"]
        if blocking:
            issues.append(("minor", "Accessibility",
                           f"{len(blocking)} @font-face rule(s) use "
                           "font-display: block (invisible text / FOIT risk)"))
        elif no_display and not parser.font_links:
            issues.append(("minor", "Accessibility",
                           f"{len(no_display)}/{len(faces)} @font-face rule(s) "
                           "have no font-display - add font-display: swap to "
                           "avoid invisible text (FOIT)"))
        # Legacy formats are fine as fallbacks; flag only when no modern
        # woff2/woff source exists at all.
        all_srcs = [src for f in faces for src in f["srcs"]]
        has_modern = any(re.search(r"\.woff2?(?:\?|#|$)", s, re.I)
                         for s in all_srcs)
        old_formats = sorted({m.group(1).lower() for src in all_srcs
                              for m in [re.search(r"\.(ttf|otf|eot)(?:\?|#|$)",
                                                  src, re.I)] if m})
        if old_formats and not has_modern:
            issues.append(("minor", "Accessibility",
                           f"Webfonts served as {', '.join(old_formats)} - "
                           "woff2 is ~30% smaller and supported everywhere"))
    # Large font files (sampled sizes)
    for asset in (font_assets or []):
        size = asset.get("size") or 0
        if size > 400_000:
            issues.append(("major", "Accessibility",
                           f"Large font file {size // 1024} KB: {asset['url'][:110]}"))
        elif size > 200_000:
            issues.append(("minor", "Accessibility",
                           f"Font file {size // 1024} KB (consider subsetting): "
                           f"{asset['url'][:110]}"))
    uses_webfonts = bool(parser.font_links or faces)
    font_preloads = [p for p in parser.preloads if p["as"] == "font"]
    if uses_webfonts and not font_preloads:
        issues.append(("minor", "Accessibility",
                       "Webfonts used but none preloaded "
                       "(<link rel=\"preload\" as=\"font\" crossorigin>) - "
                       "first text paint waits on the font CSS"))
    info = {"services": services, "families": sorted(all_families),
            "weights_requested": weights, "font_faces": len(faces),
            "font_preloads": len(font_preloads)}
    return issues, info


# ------------------------------------------------------------- performance
def performance_checks(parser, final_url="", html_size=0, headers=None,
                       load_ms=0, ttfb_ms=None, asset_samples=None,
                       font_file_count=0):
    """Pure/offline-testable performance checks.

    asset_samples: [{kind, url, status, size, headers}] (size may be None).
    """
    issues = []
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    samples = asset_samples or []
    sampled_bytes = sum(s.get("size") or 0 for s in samples)
    page_weight = (html_size or 0) + sampled_bytes
    request_estimate = (len(parser.scripts) + len(parser.stylesheets)
                        + len([i for i in parser.images if i["src"]])
                        + parser.iframes + font_file_count + 1)
    if page_weight > 3_000_000:
        issues.append(("major", "Performance",
                       f"Sampled page weight ~{page_weight / 1e6:.1f} MB "
                       "(HTML + sampled assets) - slow on mobile data"))
    elif page_weight > 1_500_000:
        issues.append(("minor", "Performance",
                       f"Sampled page weight ~{page_weight / 1e6:.1f} MB "
                       "(HTML + sampled assets)"))
    if request_estimate > 100:
        issues.append(("major", "Performance",
                       f"~{request_estimate} requests estimated for the "
                       "homepage (JS/CSS/images/iframes/fonts)"))
    elif request_estimate > 60:
        issues.append(("minor", "Performance",
                       f"~{request_estimate} requests estimated for the homepage"))
    # Oversized images
    big_images = [s for s in samples if s.get("kind") == "IMG"
                  and (s.get("size") or 0) > 500_000]
    for s in sorted(big_images, key=lambda x: -(x.get("size") or 0))[:5]:
        sev = "major" if s["size"] > 1_000_000 else "minor"
        issues.append((sev, "Performance",
                       f"Oversized image {s['size'] // 1024} KB "
                       f"(compress/resize, prefer WebP/AVIF): {s['url'][:110]}"))
    no_dims = [i for i in parser.images if i["src"]
               and not (i.get("width") and i.get("height"))]
    if len(no_dims) >= 3:
        issues.append(("minor", "Performance",
                       f"{len(no_dims)} image(s) without width/height - "
                       "layout shifts while loading (CLS)"))
    if len(parser.images) > 10 and not any(
            i.get("loading") == "lazy" for i in parser.images):
        issues.append(("minor", "Performance",
                       f"{len(parser.images)} images, none loading=\"lazy\""))
    # Render-blocking resources in <head>
    head_css = [s for s in parser.stylesheet_records if s["in_head"]]
    if len(head_css) > 3:
        issues.append(("minor", "Performance",
                       f"{len(head_css)} render-blocking stylesheets in <head> "
                       "- combine / inline critical CSS"))
    blocking_js = [s for s in parser.script_records if s["in_head"]
                   and not s["async"] and not s["defer"]
                   and s["type"] != "module"]
    if len(blocking_js) > 5:
        issues.append(("major", "Performance",
                       f"{len(blocking_js)} render-blocking scripts in <head> "
                       "without async/defer"))
    elif blocking_js:
        issues.append(("minor", "Performance",
                       f"{len(blocking_js)} render-blocking script(s) in "
                       "<head> without async/defer"))
    # Compression + caching (only judge when headers were actually seen)
    if headers:
        encoding = headers.get("content-encoding", "").lower()
        if html_size > 10_240 and encoding not in ("gzip", "br", "deflate"):
            issues.append(("minor", "Performance",
                           "HTML served without gzip/brotli compression"))
        if not any(h in headers for h in ("cache-control", "expires", "etag")):
            issues.append(("minor", "Performance",
                           "HTML has no cache headers "
                           "(Cache-Control / Expires / ETag)"))
    uncached = [s for s in samples if s.get("kind") in ("JS", "CSS", "IMG")
                and s.get("headers")
                and not any(h in s["headers"] for h in
                            ("cache-control", "expires", "etag"))]
    if len(uncached) >= 3:
        issues.append(("minor", "Performance",
                       f"{len(uncached)} sampled asset(s) without cache "
                       "headers - repeat visits re-download them"))
    # Unminified large assets
    for s in samples:
        if s.get("kind") in ("JS", "CSS") and (s.get("size") or 0) > 100_000:
            name = urlparse(s["url"]).path.rsplit("/", 1)[-1].lower()
            hashed = re.search(r"[.\-_][a-f0-9]{8,}[.\-_]", name)
            if not hashed and ".min." not in name \
                    and not name.endswith((".min.js", ".min.css")):
                issues.append(("minor", "Performance",
                               f"Large {s['kind']} file {s['size'] // 1024} KB "
                               f"looks unminified ({name})"))
    # DOM size + timing
    if parser.element_count > 3000:
        issues.append(("major", "Performance",
                       f"Large DOM: {parser.element_count} elements on homepage"))
    elif parser.element_count > 1500:
        issues.append(("minor", "Performance",
                       f"DOM has {parser.element_count} elements (aim < 1500)"))
    if ttfb_ms is not None:
        if ttfb_ms > 1800:
            issues.append(("major", "Performance",
                           f"Slow server response: TTFB {ttfb_ms} ms"))
        elif ttfb_ms > 800:
            issues.append(("minor", "Performance",
                           f"TTFB {ttfb_ms} ms (aim < 800 ms)"))
    if len(parser.scripts) > 25:
        issues.append(("minor", "Performance",
                       f"{len(parser.scripts)} external JS files - consider "
                       "bundling/defer"))
    if len(parser.inline_scripts) > 10:
        issues.append(("minor", "Performance",
                       f"{len(parser.inline_scripts)} inline script blocks "
                       "on homepage"))
    info = {"page_weight_sampled_bytes": page_weight,
            "request_estimate": request_estimate,
            "dom_elements": parser.element_count,
            "render_blocking_css": len(head_css),
            "render_blocking_js": len(blocking_js),
            "ttfb_ms": ttfb_ms, "load_ms": load_ms,
            "compression": headers.get("content-encoding") or None}
    return issues, info


# ------------------------------------------------------------------- bugs
def bug_checks(parser, final_url="", prefix=""):
    """Broken anchors, mixed content, duplicate IDs, lang/charset."""
    issues = []
    tag = f"{prefix} " if prefix else ""
    id_set = set(parser.ids)
    page_path = urlparse(final_url).path or "/"
    broken_anchors = []
    for href, _ in parser.links:
        if href.startswith("#") and len(href) > 1:
            frag = unquote(href[1:])
            if frag.lower() != "top" and frag not in id_set:
                broken_anchors.append(href)
        elif "#" in href:
            parsed = urlparse(urljoin(final_url, href))
            if parsed.netloc == urlparse(final_url).netloc \
                    and (parsed.path or "/") == page_path and parsed.fragment:
                frag = unquote(parsed.fragment)
                if frag.lower() != "top" and frag not in id_set:
                    broken_anchors.append(href)
    for anchor in sorted(set(broken_anchors))[:10]:
        issues.append(("minor", "Bugs",
                       f"{tag}Broken anchor {anchor} - no element with "
                       f"id=\"{unquote(anchor[1:].split('#')[-1])}\" on this page"))
    if urlparse(final_url).scheme == "https":
        mixed = sorted({urljoin(final_url, u) for _, u in parser.resource_urls
                        if urljoin(final_url, u).lower().startswith("http://")})
        for url in mixed[:10]:
            issues.append(("major", "Security",
                           f"{tag}Mixed content: http:// asset on https page "
                           f"(browsers may block it): {url[:120]}"))
    dup_ids = [i for i, n in Counter(parser.ids).items() if n > 1]
    if dup_ids:
        issues.append(("major", "Bugs",
                       f"{tag}Duplicate id attribute(s): "
                       f"{', '.join(sorted(dup_ids)[:8])} - anchors/labels/JS "
                       "targeting them will misbehave"))
    if not parser.html_lang:
        issues.append(("minor", "Accessibility",
                       f"{tag}Missing lang attribute on <html> - screen "
                       "readers / search engines must guess the language"))
    if not parser.charset:
        issues.append(("minor", "Bugs",
                       f"{tag}Missing charset declaration "
                       "(<meta charset=\"utf-8\">) - text may render garbled"))
    return issues


# -------------------------------------------------------------------- SEO
_GENERIC_IMG_RE = re.compile(
    r"^(img|dsc|dscn|pxl|photo|image|picture|pic|screenshot|screen[-_ ]?shot|"
    r"untitled|download|file|wp[-_ ]?\d+)[-_ ]?\d*$|^\d+$|^[a-f0-9]{16,}$",
    re.I)


def image_filename_issues(parser, prefix=""):
    tag = f"{prefix} " if prefix else ""
    bad = []
    for img in parser.images:
        src = img.get("src") or ""
        if not src or src.startswith("data:"):
            continue
        name = unquote(urlparse(src).path.rsplit("/", 1)[-1])
        stem = re.sub(r"\.[a-z0-9]+$", "", name, flags=re.I)
        if stem and (_GENERIC_IMG_RE.match(stem) or len(stem) < 3):
            bad.append(name)
    if not bad:
        return []
    return [("minor", "Bugs",
             f"{tag}{len(bad)} image(s) with generic filenames "
             f"(e.g. {', '.join(bad[:3])}) - descriptive names help "
             "image search")]


def heading_order_issues(parser, prefix=""):
    tag = f"{prefix} " if prefix else ""
    issues, prev = [], 0
    for level, text in parser.headings:
        if prev and level > prev + 1:
            issues.append(("minor", "Bugs",
                           f"{tag}Heading order skips H{prev} -> H{level} "
                           f"(\"{text[:50]}\") - screen readers/search "
                           "engines expect sequential levels"))
        prev = level
    return issues[:5]


def internal_link_count(parser, final_url):
    domain = urlparse(final_url).netloc
    count = 0
    for href, _ in parser.links:
        full = urljoin(final_url, href)
        if urlparse(full).scheme in ("http", "https", "file") \
                and urlparse(full).netloc == domain:
            count += 1
    return count


def seo_checks(parser, final_url=""):
    issues = []
    if not parser.canonical:
        issues.append(("minor", "Bugs", "Missing canonical URL tag"))
    if not parser.favicon:
        issues.append(("minor", "Bugs", "No favicon declared"))
    if "noindex" in parser.robots_meta.lower():
        issues.append(("critical", "Bugs",
                       "Homepage has robots noindex - it will be removed "
                       "from Google"))
    title_len = len(parser.clean_title)
    if title_len and not (30 <= title_len <= 65):
        issues.append(("minor", "Bugs",
                       f"Title length {title_len} chars (ideal 30-65)"))
    desc_len = len(parser.meta_description)
    if desc_len and not (70 <= desc_len <= 165):
        issues.append(("minor", "Bugs",
                       f"Meta description length {desc_len} chars "
                       "(ideal 70-165)"))
    for prop in ("og:title", "og:description", "og:image"):
        if prop not in parser.og:
            issues.append(("minor", "Bugs",
                           f"Missing {prop} - shared links will look broken"))
    if not parser.twitter_card:
        issues.append(("minor", "Bugs", "Missing twitter:card meta"))
    issues += heading_order_issues(parser)
    issues += image_filename_issues(parser)
    internal = internal_link_count(parser, final_url)
    if internal < 3:
        issues.append(("minor", "Bugs",
                       f"Only {internal} internal link(s) on homepage - "
                       "weak internal linking hurts crawling/discovery"))
    return issues


def cross_page_checks(pages):
    """Duplicate title/meta + orphan hints across homepage + crawled pages.
    pages: [{url, path, title, meta_description, internal_links, inbound}]"""
    issues = []
    for field, label in (("title", "title"), ("meta_description",
                                               "meta description")):
        groups = {}
        for p in pages:
            value = re.sub(r"\s+", " ", (p.get(field) or "")).strip().lower()
            if value:
                groups.setdefault(value, []).append(p.get("path") or p["url"])
        for value, paths in groups.items():
            if len(paths) > 1:
                issues.append(("minor", "Bugs",
                               f"Duplicate {label} on {len(paths)} pages "
                               f"({', '.join(paths[:4])}): \"{value[:60]}\""))
    # Trailing-slash duplicate hints: /page and /page/ both crawled.
    slash = {}
    for p in pages:
        path = p.get("path") or "/"
        if path != "/":
            slash.setdefault(path.rstrip("/"), set()).add(path)
    for base, variants in slash.items():
        if len(variants) > 1:
            issues.append(issue(
                "minor", "Bugs",
                f"Trailing-slash duplicate URLs both reachable: "
                f"{' and '.join(sorted(variants))} - pick one form, "
                "301-redirect the other, and canonicalise consistently",
                page_url=base,
                evidence={"variants": sorted(variants)}))
    for p in pages:
        if (p.get("depth") or 0) > 3:
            issues.append(issue(
                "info", "Bugs",
                f"Deep page: {p.get('path')} is {p['depth']} clicks "
                "from the homepage in the crawl graph (aim <= 3)",
                page_url=p.get("url", ""),
                evidence={"depth": p["depth"],
                          "inbound": p.get("inbound")}))
        if (p.get("path") or "/") != "/" and p.get("inbound") == 0:
            issues.append(("info", "Bugs",
                           f"Possible orphan page (no inbound internal links "
                           f"found in crawl): {p.get('path') or p['url']}"))
        if p.get("internal_links") is not None and p["internal_links"] < 2 \
                and (p.get("path") or "/") != "/":
            issues.append(("minor", "Bugs",
                           f"{p.get('path')} has only "
                           f"{p['internal_links']} internal link(s)"))
    return issues


# ----------------------------------------------------------------- mobile
_CHROME_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def fetch_css_sources(parser, final_url, limit=5):
    """Sample external CSS as [(base_url, css_text)] so relative font
    URLs resolve against the stylesheet, not the page. Modern UA so
    Google Fonts returns woff2 sources."""
    sources = [(final_url, "\n".join(parser.style_blocks))]
    if urlparse(final_url).scheme not in ("http", "https"):
        return sources
    for href in parser.stylesheets[:limit]:
        css_url = urljoin(final_url, href)
        try:
            req = urllib.request.Request(
                css_url,
                headers={"User-Agent": _CHROME_UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=8) as r:
                headers = {k.lower(): v for k, v in r.headers.items()}
                body = _decode_body(r.read(300_000), headers)
                if r.status == 200:
                    sources.append((r.geturl(),
                                    body.decode("utf-8", errors="ignore")))
        except Exception:
            pass
    return sources


def fetch_css_text(parser, final_url, limit=5):
    return "\n".join(text for _, text in
                     fetch_css_sources(parser, final_url, limit))


def best_font_src(face, base_url):
    """The one src a modern browser would download for this @font-face
    (woff2 > woff > ttf > otf > eot), resolved against the CSS file.
    Probing every legacy fallback variant creates false 'broken' noise."""
    rank = {"woff2": 0, "woff": 1, "ttf": 2, "otf": 3, "eot": 4}
    candidates = []
    for src in face["srcs"]:
        if src.startswith("data:"):
            continue
        m = re.search(r"\.(woff2|woff|ttf|otf|eot)(?:\?|#|$)", src, re.I)
        candidates.append((rank.get(m.group(1).lower(), 5) if m else 5, src))
    if not candidates:
        return None
    candidates.sort(key=lambda c: c[0])
    return urljoin(base_url, candidates[0][1]).split("#")[0]


def mobile_checks(parser, final_url, issues, prefix="", css_text=None):
    """Mobile-readiness checks that work without a browser."""
    tag = f"{prefix} " if prefix else ""
    if not parser.viewport:
        issues.append(("critical", "Mobile",
                       f"{tag}Missing viewport meta tag - page will not "
                       "scale on phones"))
    else:
        v = parser.viewport.lower().replace(" ", "")
        if "width=device-width" not in v:
            issues.append(("major", "Mobile",
                           f"{tag}Viewport does not use width=device-width "
                           f"({parser.viewport})"))
        if "user-scalable=no" in v or "maximum-scale=1" in v:
            issues.append(("minor", "Accessibility",
                           f"{tag}Viewport blocks pinch-zoom "
                           "(user-scalable/maximum-scale)"))
    wide = []
    for style in parser.inline_styles:
        for m in re.finditer(r"(?:^|;)\s*(?:min-)?width\s*:\s*(\d{3,})px",
                             style):
            if int(m.group(1)) > 480:
                wide.append(int(m.group(1)))
    if wide:
        issues.append(("major", "Mobile",
                       f"{tag}{len(wide)} element(s) with fixed width up to "
                       f"{max(wide)}px - likely horizontal scroll on mobile"))
    small_fonts = [int(m.group(1)) for st in parser.inline_styles
                   for m in re.finditer(r"font-size\s*:\s*(\d+)px", st)
                   if int(m.group(1)) < 12]
    if small_fonts:
        issues.append(("minor", "Mobile",
                       f"{tag}{len(small_fonts)} element(s) with font-size "
                       "under 12px"))
    if css_text is None:
        css_text = fetch_css_text(parser, final_url, limit=3)
    if css_text and "@media" not in css_text:
        issues.append(("major", "Mobile",
                       f"{tag}No @media queries found in CSS - layout may "
                       "not adapt to phones"))
    return {"viewport": parser.viewport or None,
            "media_queries": css_text.count("@media"),
            "fixed_wide_elements": len(wide)}


def parse_robots(text):
    """robots.txt -> {user_agent_lower: [disallow paths]}. Group-aware:
    a Disallow under 'User-agent: HTTrack' does not block Google."""
    groups, agents = {}, []
    for raw in (text or "").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = [x.strip() for x in line.split(":", 1)]
        key = key.lower()
        if key == "user-agent":
            if agents and groups.get(agents[-1]):
                agents = []
            agents.append(value.lower())
            groups.setdefault(value.lower(), [])
        elif key == "disallow" and value:
            for agent in agents or ["*"]:
                groups.setdefault(agent, []).append(value)
    return groups


# ------------------------------------------------------------ deep checks
def deep_checks(parser, final_url, issues, homepage=None, css_text=None,
                css_sources=None, progress=None):
    """Asset debugging + SEO/GEO/AEO + Fonts + Performance + Security."""
    import os
    import subprocess
    import tempfile
    is_web = urlparse(final_url).scheme in ("http", "https")
    origin = f"{urlparse(final_url).scheme}://{urlparse(final_url).netloc}"
    info = {"scripts": len(parser.scripts),
            "stylesheets": len(parser.stylesheets),
            "inline_scripts": len(parser.inline_scripts),
            "jsonld_types": []}
    if css_sources is None:
        css_sources = ([(final_url, css_text)] if css_text is not None
                       else fetch_css_sources(parser, final_url))
    if css_text is None:
        css_text = "\n".join(text for _, text in css_sources)

    # --- Asset availability + size (JS/CSS/images/fonts sampled) ---
    font_urls = []
    for base_url, source_css in css_sources:
        for face in parse_font_faces(source_css):
            full = best_font_src(face, base_url)
            if full and full not in font_urls:
                font_urls.append(full)
    assets = ([("JS", urljoin(final_url, s)) for s in parser.scripts[:15]] +
              [("CSS", urljoin(final_url, s)) for s in parser.stylesheets[:10]] +
              [("IMG", urljoin(final_url, i["src"]))
               for i in parser.images[:10] if i["src"]] +
              [("FONT", u) for u in font_urls[:8]])
    samples = []
    if is_web:
        for kind, asset in assets:
            if urlparse(asset).scheme not in ("http", "https"):
                continue
            probe = probe_url(asset)
            samples.append({"kind": kind, "url": asset,
                            "status": probe["status"], "size": probe["size"],
                            "headers": probe["headers"]})
            classified = classify_link_status(asset, probe["status"],
                                              probe["headers"])
            if classified:
                sev, msg = classified
                if sev == "info":
                    issues.append((sev, "Bugs", msg))
                else:
                    issues.append(("major", "Bugs",
                                   f"Broken {kind} asset (HTTP "
                                   f"{probe['status'] or 'timeout'}): "
                                   f"{asset[:120]}"))
    if progress:
        progress("Checked assets (JS/CSS/images/fonts)", 0.55)

    # --- Fonts + Performance ---
    font_assets = [s for s in samples if s["kind"] == "FONT"]
    font_issues, font_info = font_checks(parser, css_text, final_url,
                                         font_assets)
    issues.extend(font_issues)
    info["fonts"] = font_info
    homepage = homepage or {}
    perf_issues, perf_info = performance_checks(
        parser, final_url,
        html_size=homepage.get("html_size", 0),
        headers=homepage.get("headers"),
        load_ms=homepage.get("load_ms", 0),
        ttfb_ms=homepage.get("ttfb_ms"),
        asset_samples=samples, font_file_count=len(font_urls))
    issues.extend(perf_issues)
    info["performance"] = perf_info
    info["assets_sampled"] = len(samples)

    # --- Inline JS syntax check with Node (if available) ---
    try:
        for i, code_js in enumerate(parser.inline_scripts[:10], 1):
            if len(code_js) < 20:
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js",
                                             delete=False) as f:
                f.write(code_js)
                tmp = f.name
            r = subprocess.run(["node", "--check", tmp],
                               capture_output=True, text=True, timeout=10)
            os.unlink(tmp)
            if r.returncode != 0:
                err = (r.stderr or "").strip().splitlines()
                issues.append(("major", "Bugs",
                               f"Inline script #{i} has a syntax error: "
                               f"{err[0][:120] if err else 'parse failed'}"))
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # --- Inline CSS sanity: unbalanced braces ---
    for i, css in enumerate(parser.style_blocks, 1):
        if css.count("{") != css.count("}"):
            issues.append(("major", "Bugs",
                           f"Style block #{i} has unbalanced braces "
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
            issues.append(("major", "GEO/AEO",
                           f"JSON-LD block #{i} is invalid JSON ({e.msg} at "
                           f"line {e.lineno}) - search/AI engines ignore it"))
    info["jsonld_types"] = sorted(set(schema_types))
    if not parser.jsonld_blocks:
        issues.append(("major", "GEO/AEO",
                       "No JSON-LD structured data - search engines and AI "
                       "assistants cannot reliably understand the "
                       "business/products"))
    else:
        if not any(t in schema_types for t in
                   ("Organization", "LocalBusiness", "WebSite", "Store")):
            issues.append(("minor", "GEO/AEO",
                           "JSON-LD has no Organization/WebSite entity schema"))
        if "FAQPage" not in schema_types:
            issues.append(("minor", "GEO/AEO",
                           "No FAQPage schema - missing answer-engine "
                           "(Google AI Overview / ChatGPT) visibility"))
        if "BreadcrumbList" not in schema_types:
            issues.append(("minor", "Bugs", "No BreadcrumbList schema"))

    # --- SEO basics (incl. heading order, image filenames, internal links)
    issues.extend(seo_checks(parser, final_url))

    # --- Technical SEO detail (canonical/robots/hreflang/anchors/schema)
    issues.extend(technical_seo_checks(parser, final_url))

    # --- GEO/AEO: AI-crawler readiness + security headers (web only) ---
    if is_web:
        # robots.txt: fetch + parse directives (not just existence)
        robots_url = origin + "/robots.txt"
        try:
            rb = fetch_full(robots_url, timeout=8)
            rb_text = rb["body"].decode("utf-8", errors="ignore")
        except Exception:
            rb, rb_text = {"status": 0}, ""
        info["robots.txt"] = rb["status"]
        if rb["status"] >= 400 or rb["status"] == 0:
            issues.append(issue(
                "major", "GEO/AEO", f"Missing robots.txt at {robots_url}",
                page_url=robots_url,
                location=_loc(robots_url, "", "", robots_url),
                evidence={"url": robots_url, "http_status": rb["status"]}))
        else:
            _groups = parse_robots(rb_text)
            disallows = []
            for _agent in ("*", "googlebot", "bingbot"):
                disallows += _groups.get(_agent, [])
            info["robots_groups"] = {k: v[:10] for k, v in
                                     _groups.items()}
            sitemap_lines = re.findall(r"(?im)^\s*Sitemap:\s*(\S+)",
                                       rb_text)
            info["robots_disallow"] = disallows[:20]
            info["robots_sitemaps"] = sitemap_lines
            blocking = [d for d in disallows
                        if d in ("/", "/*") or
                        re.match(r"/(wp-content|assets|static|css|js|img|"
                                 r"images|media)(/|$|\*)", d)]
            for d in blocking[:5]:
                issues.append(issue(
                    "major" if d in ("/", "/*") else "minor", "Bugs",
                    f"robots.txt Disallow: {d} may block important "
                    f"pages/assets from crawlers",
                    page_url=robots_url,
                    location=_loc(robots_url, "", "Disallow", d),
                    code_snippet=f"Disallow: {d}",
                    evidence={"directive": f"Disallow: {d}",
                              "robots_url": robots_url,
                              "all_disallows": disallows[:10]}))
            if not sitemap_lines:
                issues.append(issue(
                    "minor", "Bugs",
                    "robots.txt has no Sitemap: line pointing to the "
                    "sitemap URL",
                    page_url=robots_url,
                    location=_loc(robots_url),
                    code_snippet=_snippet(rb_text, 200),
                    evidence={"robots_url": robots_url,
                              "disallow_count": len(disallows)}))
        # sitemap.xml: fetch + count URLs + sample their status
        sitemap_url = origin + "/sitemap.xml"
        try:
            sm = fetch_full(sitemap_url, timeout=8)
            sm_text = sm["body"].decode("utf-8", errors="ignore")
        except Exception:
            sm, sm_text = {"status": 0}, ""
        info["sitemap.xml"] = sm["status"]
        if sm["status"] >= 400 or sm["status"] == 0:
            issues.append(issue(
                "major", "GEO/AEO",
                f"Missing sitemap.xml at {sitemap_url}",
                page_url=sitemap_url,
                location=_loc(sitemap_url, "", "", sitemap_url),
                evidence={"url": sitemap_url,
                          "http_status": sm["status"]}))
        else:
            locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm_text)
            info["sitemap_url_count"] = len(locs)
            if not locs:
                issues.append(issue(
                    "major", "Bugs",
                    "sitemap.xml contains no <loc> URLs (empty or a "
                    "sitemap index the auditor could not expand)",
                    page_url=sitemap_url,
                    location=_loc(sitemap_url),
                    code_snippet=_snippet(sm_text, 200),
                    evidence={"sitemap_url": sitemap_url,
                              "url_count": 0}))
            for sample in locs[:5]:
                code = check_link(sample)
                if code >= 400 or code == 0:
                    sev = "info" if is_bot_or_auth_block(sample, code) \
                        else "major"
                    issues.append(issue(
                        sev, "Bugs",
                        f"Sitemap URL returns HTTP {code or 'timeout'}: "
                        f"{sample[:120]}",
                        page_url=sitemap_url,
                        location=_loc(sitemap_url, "loc", "", sample),
                        code_snippet=f"<loc>{sample}</loc>",
                        evidence={"sitemap_url": sitemap_url,
                                  "listed_url": sample,
                                  "http_status": code,
                                  "sitemap_url_count": len(locs)}))
        code = check_link(origin + "/llms.txt")
        info["llms.txt (AI crawler guide)"] = code
        if code >= 400 or code == 0:
            issues.append(issue(
                "minor", "GEO/AEO",
                f"Missing llms.txt (AI crawler guide) at "
                f"{origin}/llms.txt",
                page_url=origin + "/llms.txt",
                evidence={"url": origin + "/llms.txt",
                          "http_status": code}))
        headers = homepage.get("headers")
        if headers is None:
            headers = probe_url(final_url)["headers"]
        _recommended = {
            "strict-transport-security":
                "Strict-Transport-Security: max-age=31536000; "
                "includeSubDomains",
            "content-security-policy":
                "Content-Security-Policy: default-src 'self'",
            "x-content-type-options":
                "X-Content-Type-Options: nosniff",
        }
        for header, label in [("strict-transport-security", "HSTS"),
                              ("content-security-policy",
                               "Content-Security-Policy"),
                              ("x-content-type-options",
                               "X-Content-Type-Options")]:
            if header not in headers:
                issues.append(issue(
                    "minor", "Security", f"Missing {label} header",
                    page_url=final_url,
                    location=_loc(final_url, "", header, "(absent)"),
                    code_snippet=f"Recommended: {_recommended[header]}",
                    evidence={"missing_header": header,
                              "recommended_value": _recommended[header],
                              "present_headers": sorted(headers)[:12]}))
        info["security_headers"] = [
            h for h in ("strict-transport-security",
                        "content-security-policy", "x-content-type-options",
                        "x-frame-options") if h in headers]
    question_headings = [h for _, h in parser.headings
                         if h.strip().endswith("?")]
    info["question_headings"] = len(question_headings)
    if not question_headings:
        issues.append(("minor", "GEO/AEO",
                       "No question-style headings - answer engines prefer "
                       "Q&A formatted content"))
    return info



# ------------------------------------------------- v0.6 deep detail layer
# Every issue is enriched into a structured record: exact page, element,
# code snippet, measured evidence, why it matters, exact fix steps.
_WHY_FIX = [
    ("broken link", "Visitors and search-engine crawlers hit a dead end; "
     "link equity is wasted and trust drops.",
     ["Open the page listed and find the link with the anchor text shown.",
      "Correct the href to the live URL, or remove the link if the "
      "target is gone.",
      "If the target moved permanently, add a 301 redirect from the old "
      "URL to the new one."], "Low", "High"),
    ("broken", "A resource the page depends on fails to load, so part of "
     "the page is missing or unstyled for real users.",
     ["Check the asset URL in the browser/network tab.",
      "Restore the file at that path or update the tag to the correct "
      "URL.", "Purge CDN cache and re-test."], "Low", "High"),
    ("anchor", "The in-page jump link points at an id that does not "
     "exist, so clicking it does nothing.",
     ["Add id=\"<fragment>\" to the target section, or change the href "
      "to an existing id."], "Low", "Medium"),
    ("mixed content", "Browsers block or warn about http:// assets on an "
     "https:// page; the asset may not load and the padlock breaks.",
     ["Change the asset URL to https:// (or a protocol-relative URL).",
      "Check the CDN/host serves the file over HTTPS."], "Low", "High"),
    ("duplicate id", "HTML ids must be unique; anchors, labels and "
     "JavaScript getElementById target only the first match, so later "
     "elements misbehave.",
     ["Rename each duplicate id to a unique value and update any "
      "href=\"#…\", label for=\"…\" or JS references."], "Medium", "Medium"),
    ("host variants", "When www, non-www and http versions all serve "
     "the site, Google treats them as duplicate sites and splits "
     "ranking signals.",
     ["Pick one canonical host (e.g. https://www.example.com).",
      "301-redirect every other variant to it at server/CDN level.",
      "Point canonical tags and sitemap URLs at the chosen host."],
     "Medium", "High"),
    ("canonical", "The canonical tag tells Google which URL is the "
     "master copy; a missing/wrong canonical splits ranking signals "
     "across duplicate URLs.",
     ["Add <link rel=\"canonical\" href=\"<this page's clean URL>\"> in "
      "<head> (self-referencing on indexable pages).",
      "Make sure the canonical URL returns HTTP 200 and matches the "
      "preferred www/https/trailing-slash form."], "Low", "High"),
    ("noindex", "noindex instructs search engines to remove the page "
     "from results — catastrophic if unintended on a public page.",
     ["Remove noindex from the robots meta tag / X-Robots-Tag header "
      "unless the page must stay private.",
      "Request re-indexing in Google Search Console."], "Low", "Critical"),
    ("nofollow", "nofollow on a page-level robots meta stops crawlers "
     "following its links, weakening internal linking.",
     ["Remove nofollow from the robots meta tag unless intentional."],
     "Low", "Medium"),
    ("title", "The title tag is the strongest on-page ranking signal "
     "and the headline shown in Google results; missing, duplicate or "
     "over-long titles cut clicks and rankings.",
     ["Write a unique 30–60 character title per page: primary keyword "
      "first, brand last.",
      "In a CMS, edit the SEO title field for this page."],
     "Low", "High"),
    ("meta description", "The meta description is the ad copy under your "
     "Google result; missing/duplicate/over-long text lowers click-through.",
     ["Write a unique 120–160 character description with a benefit and "
      "a call to action for this page."], "Low", "Medium"),
    ("og:", "Open Graph tags control how the page looks when shared on "
     "WhatsApp/Facebook/LinkedIn; missing tags mean broken previews.",
     ["Add og:title, og:description and og:image (1200×630 px) meta "
      "tags in <head>."], "Low", "Medium"),
    ("twitter:card", "Without twitter:card, X/Twitter shares show a "
     "plain link instead of a rich card.",
     ["Add <meta name=\"twitter:card\" content=\"summary_large_image\">."],
     "Low", "Low"),
    ("heading", "Heading hierarchy is how search engines and screen "
     "readers understand page structure; skipped levels confuse both.",
     ["Use one H1, then H2 for sections and H3 inside them — never "
      "skip a level for styling; use CSS for size."], "Low", "Medium"),
    ("h1", "The H1 states the page topic for users and search engines.",
     ["Add exactly one descriptive H1 near the top of the main "
      "content."], "Low", "Medium"),
    ("alt", "Alt text describes images to screen readers and Google "
     "Images; missing alt hurts accessibility and image search.",
     ["Add short descriptive alt=\"…\" to each content image; use "
      "alt=\"\" only for pure decoration."], "Low", "Medium"),
    ("filename", "Descriptive image filenames are an image-search "
     "ranking signal; IMG_1234.jpg says nothing.",
     ["Rename files descriptively with hyphens, e.g. "
      "red-running-shoes.jpg, and update the src."], "Medium", "Low"),
    ("internal link", "Internal links distribute ranking power and help "
     "crawlers discover pages; orphan/thinly-linked pages may never "
     "rank.",
     ["Link to this page from relevant menu/footer/body content with "
      "descriptive anchor text.",
      "Aim for every important page within 3 clicks of the homepage."],
     "Medium", "High"),
    ("orphan", "A page with no inbound internal links is hard for "
     "crawlers to find and receives no internal ranking support.",
     ["Add contextual internal links to this page from related pages."],
     "Low", "Medium"),
    ("anchor text", "Generic anchor text (\"click here\") wastes a "
     "ranking signal and is meaningless to screen-reader users.",
     ["Rewrite the link text to describe the destination, e.g. "
      "\"see our pricing plans\"."], "Low", "Medium"),
    ("redirect", "Each redirect hop adds latency and dilutes ranking "
     "signals; chains/loops can drop pages from the index.",
     ["Update internal links/canonicals to point directly at the final "
      "URL.",
      "Collapse server rules so old URL → final URL in one 301 hop."],
     "Medium", "High"),
    ("url", "Clean, readable URLs rank and get clicked more; long, "
     "parameter-heavy or uppercase URLs look spammy and duplicate easily.",
     ["Use short lowercase hyphenated paths, e.g. /services/web-design.",
      "301-redirect the old URL to the clean one."], "Medium", "Medium"),
    ("robots.txt", "robots.txt controls what crawlers may fetch; a "
     "missing or over-blocking file can hide pages/assets from Google.",
     ["Publish /robots.txt allowing public content and CSS/JS, and "
      "add a Sitemap: line with the full sitemap URL.",
      "Remove Disallow rules covering important pages/assets."],
     "Low", "High"),
    ("sitemap", "The sitemap is the map you hand to search engines; a "
     "missing/broken sitemap slows discovery of new pages.",
     ["Generate /sitemap.xml with only canonical, indexable, HTTP 200 "
      "URLs.", "Reference it in robots.txt and submit in Search "
      "Console."], "Low", "High"),
    ("json-ld", "Structured data lets Google/AI assistants understand "
     "the business and unlock rich results; invalid JSON-LD is ignored.",
     ["Fix the JSON syntax / add the missing required field shown.",
      "Validate with Google's Rich Results Test."], "Medium", "High"),
    ("schema", "Schema markup is how search and AI answer engines "
     "identify your business, products and FAQs.",
     ["Add the missing schema type as JSON-LD in <head> with all "
      "required fields.", "Validate in the Rich Results Test."],
     "Medium", "Medium"),
    ("llms.txt", "llms.txt guides AI crawlers (ChatGPT, Perplexity) to "
     "your key content.",
     ["Publish /llms.txt listing your main pages and a one-line "
      "summary of the business."], "Low", "Low"),
    ("question-style", "Question headings match how people ask Google "
     "AI Overviews and ChatGPT, improving answer-engine visibility.",
     ["Add FAQ-style H2/H3 questions with concise answers, plus "
      "FAQPage schema."], "Medium", "Low"),
    ("font", "Fonts affect readability, layout shift (CLS) and load "
     "speed; invisible text (FOIT) and heavy font files hurt both UX "
     "and Core Web Vitals.",
     ["Use font-display: swap, subset to needed weights, serve woff2, "
      "and preload the main font file."], "Medium", "Medium"),
    ("render-blocking", "CSS/JS in <head> blocks first paint; users "
     "stare at a blank page while files download.",
     ["Add defer/async to scripts, inline critical CSS, and load the "
      "rest asynchronously."], "Medium", "High"),
    ("oversized", "Oversized images are the #1 cause of slow mobile "
     "pages and poor LCP scores.",
     ["Resize to display size, compress, and serve WebP/AVIF with "
      "srcset for responsive sizes."], "Low", "High"),
    ("page weight", "Heavy pages load slowly on mobile data, raising "
     "bounce rate and hurting rankings.",
     ["Compress images, minify/bundle JS+CSS, lazy-load below-fold "
      "media, and remove unused code."], "Medium", "High"),
    ("requests", "Every request adds latency, especially on mobile "
     "networks.",
     ["Bundle files, use CSS sprites/inline SVG icons, and drop "
      "unused third-party scripts."], "Medium", "Medium"),
    ("compression", "Uncompressed HTML/CSS/JS transfers far more bytes "
     "than needed.",
     ["Enable gzip or Brotli in the server/CDN for text assets."],
     "Low", "Medium"),
    ("cache", "Without cache headers, repeat visitors re-download "
     "everything, wasting time and bandwidth.",
     ["Set Cache-Control: public, max-age=31536000, immutable for "
      "fingerprinted static assets; shorter for HTML."], "Low", "Medium"),
    ("unminified", "Unminified JS/CSS ships comments/whitespace to "
     "every visitor.",
     ["Minify in the build step (terser/cssnano) and serve the .min "
      "file."], "Low", "Low"),
    ("dom", "Huge DOMs slow rendering, memory and interaction (INP).",
     ["Trim wrapper divs, paginate/virtualise long lists, lazy-load "
      "off-screen sections."], "High", "Medium"),
    ("ttfb", "Slow time-to-first-byte means the server itself is the "
     "bottleneck before anything can render.",
     ["Enable page caching/CDN, optimise database queries, upgrade "
     "hosting if needed."], "High", "High"),
    ("viewport", "Without a correct viewport meta, phones render the "
     "desktop layout zoomed out — unreadable and penalised in mobile "
     "rankings.",
     ["Add <meta name=\"viewport\" content=\"width=device-width, "
      "initial-scale=1\"> in <head>."], "Low", "Critical"),
    ("fixed width", "Fixed pixel widths wider than phone screens cause "
     "horizontal scrolling on mobile.",
     ["Replace fixed widths with max-width:100% / responsive units "
      "and media queries."], "Medium", "High"),
    ("@media", "Without media queries the layout cannot adapt to "
     "phones/tablets.",
     ["Add responsive breakpoints (e.g. max-width:768px) adjusting "
      "layout, font sizes and navigation."], "High", "High"),
    ("pinch-zoom", "Blocking zoom fails accessibility guidelines and "
     "frustrates low-vision users.",
     ["Remove user-scalable=no / maximum-scale=1 from the viewport "
      "meta."], "Low", "Medium"),
    ("lang", "The lang attribute tells screen readers and search "
     "engines the page language.",
     ["Set <html lang=\"en\"> (or the correct language code)."],
     "Low", "Low"),
    ("charset", "Without a charset declaration, browsers may render "
     "text garbled (mojibake).",
     ["Add <meta charset=\"utf-8\"> as the first tag in <head>."],
     "Low", "Medium"),
    ("hreflang", "hreflang tags tell Google which language/region "
     "version to show; incomplete sets cause wrong-language results.",
     ["Add reciprocal hreflang links for every language version plus "
      "hreflang=\"x-default\"."], "Medium", "Medium"),
    ("favicon", "A missing favicon shows a blank icon in tabs/search "
     "results and logs 404s.",
     ["Add <link rel=\"icon\" href=\"/favicon.ico\"> (and a 180×180 "
      "apple-touch-icon)."], "Low", "Low"),
    ("header", "Security headers protect visitors from clickjacking, "
     "MIME-sniffing and protocol-downgrade attacks.",
     ["Add the header shown in the evidence at server/CDN level."],
     "Low", "Medium"),
    ("https", "Non-HTTPS sites are marked \"Not secure\", rank lower, "
     "and browsers block powerful features.",
     ["Install a TLS certificate (e.g. Let's Encrypt) and 301-redirect "
      "all http:// traffic to https://."], "Medium", "Critical"),
    ("password", "Collecting passwords over HTTP exposes credentials "
     "to anyone on the network path.",
     ["Serve the form and its action over HTTPS only."], "Low",
     "Critical"),
    ("form", "A form without a working submit path loses leads/sales "
     "silently.",
     ["Add a submit button and verify the form action endpoint "
      "accepts the submission."], "Low", "High"),
    ("label", "Unlabelled inputs are unusable with screen readers and "
     "harder to tap on mobile.",
     ["Add <label for=\"<input id>\">…</label> for each field."],
     "Low", "Medium"),
    ("button", "Buttons/links with no text have no accessible name — "
     "screen readers announce just \"button\".",
     ["Add visible text or aria-label to the control."], "Low", "Medium"),
    ("console error", "JavaScript errors can break interactive "
     "features for real users.",
     ["Reproduce in browser DevTools → Console, fix the failing "
      "script at the line shown."], "Medium", "High"),
    ("syntax error", "A JS/CSS syntax error stops that whole block "
     "from running/applying.",
     ["Fix the syntax at the location shown and re-test in the "
      "browser console."], "Low", "High"),
    ("bot-protected", "This URL returned a bot/login wall to the "
     "auditor; it is probably fine for humans but could not be "
     "verified automatically.",
     ["Open the URL in a normal browser to confirm it loads; "
      "whitelist the auditor if you want automated checks."],
     "Low", "Low"),
]


def _why_fix(message, category):
    msg = (message or "").lower()
    for key, why, fix, effort, impact in _WHY_FIX:
        if key in msg:
            return why, fix, effort, impact
    return (f"This {category} issue can affect user experience, "
            "search visibility or conversions if left unfixed.",
            ["Review the exact location and evidence shown, fix the "
             "underlying code/content, then re-run the audit to verify."],
            "Medium", "Medium")


def _evidence_from_message(message):
    ev = {}
    urls = re.findall(r"https?://[^\s\"'<>)\]]+", message or "")
    if urls:
        ev["urls"] = urls[:4]
    m = re.search(r"HTTP (\d{3})", message or "")
    if m:
        ev["http_status"] = int(m.group(1))
    for label, pat in (("load_ms", r"(\d+)\s*ms"), ("size_kb", r"(\d+)\s*KB"),
                       ("chars", r"(\d+)\s*chars"),
                       ("count", r"(\d+)\s+(?:image|link|element|script|"
                                 r"stylesheet|font|request|page|h1|button|"
                                 r"form|input|weight|family|families)")):
        m = re.search(pat, message or "")
        if m and label not in ev:
            ev[label] = int(m.group(1))
    return ev


def _find_snippet(message, parser, final_url):
    """Best-effort exact element/snippet for an issue message."""
    if parser is None:
        return "", _loc(final_url)
    msg = message or ""
    low = msg.lower()
    urls = re.findall(r"https?://[^\s\"'<>)\]]+", msg)
    # link / asset by URL or href fragment
    for rec in getattr(parser, "link_records", []):
        full = urljoin(final_url, rec["href"])
        if rec["href"] in msg or full in urls or \
                (rec["href"].startswith("#") and rec["href"] in msg):
            return rec["snippet"], _loc(
                final_url, "a", "href", rec["href"],
                f'a[href="{rec["href"]}"]')
    for img in parser.images:
        if img.get("src") and (img["src"] in msg or
                               urljoin(final_url, img["src"]) in urls):
            return img.get("snippet", ""), _loc(
                final_url, "img", "src", img["src"],
                f'img[src="{img["src"]}"]')
    for rec in parser.script_records:
        if rec["src"] in msg or urljoin(final_url, rec["src"]) in urls:
            return rec.get("snippet", ""), _loc(
                final_url, "script", "src", rec["src"],
                f'script[src="{rec["src"]}"]')
    for rec in parser.stylesheet_records:
        if rec["href"] in msg or urljoin(final_url, rec["href"]) in urls:
            return rec.get("snippet", ""), _loc(
                final_url, "link", "href", rec["href"],
                f'link[href="{rec["href"]}"]')
    if "canonical" in low:
        return parser.canonical_snippet, _loc(
            final_url, "link", "href", parser.canonical,
            'link[rel="canonical"]')
    if "viewport" in low or "pinch-zoom" in low:
        return parser.viewport_snippet, _loc(
            final_url, "meta", "content", parser.viewport,
            'meta[name="viewport"]')
    if "lang" in low or "charset" in low:
        return parser.html_snippet, _loc(final_url, "html", "lang",
                                         parser.html_lang, "html")
    if "title" in low:
        return (f"<title>{parser.clean_title}</title>"
                if parser.clean_title else "(no <title> in <head>)"), \
            _loc(final_url, "title", "", parser.clean_title, "head > title")
    if "meta description" in low:
        return (f'<meta name="description" '
                f'content="{_snippet(parser.meta_description, 200)}">'), \
            _loc(final_url, "meta", "content", parser.meta_description,
                 'meta[name="description"]')
    if "og:" in low or "twitter" in low or "robots" in low and "meta" in low:
        for rec in parser.meta_records:
            if rec["name"] and rec["name"] in low:
                return rec["snippet"], _loc(final_url, "meta", "content",
                                            rec["content"],
                                            f'meta[name="{rec["name"]}"]')
        return "(tag missing from <head>)", _loc(final_url, "head")
    if "duplicate id" in low:
        for rec in parser.id_records:
            if rec["id"] in msg:
                return rec["snippet"], _loc(final_url, rec["tag"], "id",
                                            rec["id"], f'#{rec["id"]}')
    if "heading" in low or "h1" in low:
        for rec in parser.heading_records:
            if rec["text"] and rec["text"][:40] in msg:
                return (f"{rec['snippet']}{_snippet(rec['text'], 80)}"
                        f"</h{rec['level']}>"), _loc(
                    final_url, f"h{rec['level']}", "", rec["text"],
                    f"h{rec['level']}")
        outline = " > ".join(f"H{r['level']}:{r['text'][:30]}"
                             for r in parser.heading_records[:8])
        return outline, _loc(final_url, "h1-h6", "", outline, "body")
    if "fixed width" in low or "font-size" in low or "under 12px" in low:
        for rec in parser.inline_style_records:
            if re.search(r"(?:min-)?width\s*:\s*\d{3,}px|font-size\s*:\s*\d+px",
                         rec["style"]):
                sel = rec["tag"] + (f"#{rec['id']}" if rec["id"] else "")
                return rec["snippet"], _loc(final_url, rec["tag"], "style",
                                            rec["style"], sel)
    if "form" in low or "label" in low or "input" in low \
            or "password" in low:
        for form in parser.forms:
            for inp in form["inputs"]:
                if inp["name"] and inp["name"] in msg or \
                        inp["id"] and inp["id"] in msg:
                    return inp.get("snippet", ""), _loc(
                        final_url, "input", "name",
                        inp["name"] or inp["id"],
                        f'input[name="{inp["name"]}"]' if inp["name"]
                        else f'input#{inp["id"]}')
            if form.get("snippet"):
                return form["snippet"], _loc(final_url, "form", "action",
                                             form["action"], "form")
    if "json-ld" in low or "schema" in low:
        if parser.jsonld_blocks:
            return _snippet(parser.jsonld_blocks[0], 300), _loc(
                final_url, "script", "type", "application/ld+json",
                'script[type="application/ld+json"]')
        return "(no JSON-LD block in page)", _loc(final_url, "head")
    if "@media" in low:
        return "(no @media rule in sampled CSS)", _loc(
            final_url, "style", "", "", "stylesheet")
    if urls:
        return "", _loc(final_url, "", "", urls[0])
    return "", _loc(final_url)


def enrich_issue(raw, index, final_url="", parser=None):
    """(sev, cat, msg[, detail]) -> full structured issue dict (v0.6).

    Keeps severity/category/message keys for old consumers and adds:
    id, title, page_url, location, code_snippet, evidence,
    why_it_matters, fix_steps, effort, impact.
    """
    if isinstance(raw, dict):
        sev, cat, msg = raw["severity"], raw["category"], raw["message"]
        detail = dict(raw.get("detail") or {})
        for k in ("page_url", "location", "code_snippet", "evidence",
                  "why_it_matters", "fix_steps", "effort", "impact",
                  "title"):
            if raw.get(k) not in (None, "", {}, []):
                detail.setdefault(k, raw[k])
    else:
        sev, cat, msg = raw[0], raw[1], raw[2]
        detail = dict(getattr(raw, "detail", {}) or {})
    # Page URL: explicit detail > path prefix in message > homepage.
    page_url = detail.get("page_url") or ""
    if not page_url:
        m = re.match(r"(/\S*)\s", msg or "")
        if m and final_url:
            page_url = urljoin(final_url, m.group(1))
        else:
            page_url = final_url
    snippet = detail.get("code_snippet") or ""
    location = detail.get("location") or {}
    if not snippet or not location:
        found_snippet, found_loc = _find_snippet(msg, parser, page_url)
        snippet = snippet or found_snippet
        if not location:
            location = found_loc
    if isinstance(location, dict):
        location.setdefault("page_url", page_url)
    evidence = dict(detail.get("evidence") or {})
    for k, v in _evidence_from_message(msg).items():
        evidence.setdefault(k, v)
    why, fix, effort, impact = _why_fix(msg, cat)
    title = detail.get("title") or re.split(r"\s+-\s+|\s+—\s+|:\s+",
                                            msg or "")[0][:110]
    enriched = {
        "id": f"QA-{index:03d}",
        "severity": sev, "category": cat, "message": msg,
        "title": title,
        "page_url": page_url,
        "location": location,
        "code_snippet": _snippet(snippet, 400),
        "evidence": evidence,
        "why_it_matters": detail.get("why_it_matters") or why,
        "fix_steps": detail.get("fix_steps") or fix,
        "effort": detail.get("effort") or effort,
        "impact": detail.get("impact") or impact,
    }
    try:
        return classify(enriched)
    except Exception:
        return enriched


def issue_detail_text(i):
    """Plain-text deep detail for one issue (copy button / Markdown)."""
    loc = i.get("location") or {}
    lines = [f"[{i.get('id', '')}] {i['severity'].upper()} · "
             f"{i['category']} — {i['message']}",
             f"Page: {i.get('page_url', '')}"]
    where = " ".join(x for x in (loc.get("element"), loc.get("selector"))
                     if x)
    if where or loc.get("value"):
        lines.append(f"Exact location: {where} "
                     f"{loc.get('attribute', '')}={loc.get('value', '')}"
                     .strip())
    if i.get("code_snippet"):
        lines.append(f"Code: {i['code_snippet']}")
    if i.get("evidence"):
        lines.append("Evidence: " + ", ".join(
            f"{k}={v}" for k, v in i["evidence"].items()))
    if i.get("why_it_matters"):
        lines.append(f"Why it matters: {i['why_it_matters']}")
    for n, step in enumerate(i.get("fix_steps") or [], 1):
        lines.append(f"Fix {n}: {step}")
    lines.append(f"Effort: {i.get('effort', '')} · "
                 f"Impact: {i.get('impact', '')}")
    return "\n".join(lines)


def contact_links(final_url="", score=None, issues=None):
    """mailto/tel/WhatsApp deep links with the audit pre-filled."""
    domain = urlparse(final_url or "").netloc or final_url or "my website"
    score_txt = f"{score}/100" if score is not None else "see report"
    subject = f"Fix my website bugs & SEO — {domain} (Score {score_txt})"
    top = sorted(issues or [],
                 key=lambda i: _SEV_ORDER.get(i.get("severity"), 9))[:5]
    top_lines = "\n".join(
        f"- [{i.get('severity', '').upper()}] {i.get('category', '')}: "
        f"{i.get('message', '')}" for i in top) or "- (see attached report)"
    body = (f"Hello Md,\n\nI ran your AI QA Agent on {final_url or domain} "
            f"and it scored {score_txt}. Please fix these bugs & SEO "
            f"problems:\n\n{top_lines}\n\nPlease share price and timeline."
            f"\n\nThank you.")
    wa_text = (f"Hello Md, I ran your AI QA Agent on "
               f"{final_url or domain} (score {score_txt}). "
               "Please fix my website bugs & SEO problems.")
    return {
        **CONTACT,
        "mailto": f"mailto:{CONTACT['email']}?subject={quote(subject)}"
                  f"&body={quote(body)}",
        "tel": f"tel:{CONTACT['mobile_e164']}",
        "whatsapp_url": f"https://wa.me/{CONTACT['whatsapp']}"
                        f"?text={quote(wa_text)}",
        "subject": subject,
    }


# ------------------------------------------- new technical SEO checks
_GENERIC_ANCHORS = {"click here", "here", "read more", "more", "link",
                    "this", "this link", "learn more", "go", "details",
                    "view", "open", "see more", "info"}
_SCHEMA_REQUIRED = {
    "Organization": ["name", "url"],
    "LocalBusiness": ["name", "address"],
    "WebSite": ["name", "url"],
    "Product": ["name", "offers"],
    "FAQPage": ["mainEntity"],
    "BreadcrumbList": ["itemListElement"],
    "Article": ["headline", "author", "datePublished"],
    "BlogPosting": ["headline", "author", "datePublished"],
    "NewsArticle": ["headline", "author", "datePublished"],
}


def _schema_items(parser):
    items = []
    for block in parser.jsonld_blocks:
        try:
            data = json.loads(block)
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                if item.get("@type"):
                    items.append(item)
                stack.extend(item.get("@graph", []) or [])
    return items


def structured_data_issues(parser, final_url=""):
    """Required-field validation for common schema types."""
    issues = []
    for item in _schema_items(parser):
        types = item.get("@type")
        for t in (types if isinstance(types, list) else [types]):
            required = _SCHEMA_REQUIRED.get(t)
            if not required:
                continue
            missing = [f for f in required
                       if item.get(f) in (None, "", [], {})]
            if missing:
                issues.append(issue(
                    "minor", "GEO/AEO",
                    f"{t} schema missing required field(s): "
                    f"{', '.join(missing)} - rich results may not show",
                    page_url=final_url,
                    location=_loc(final_url, "script", "type",
                                  "application/ld+json",
                                  'script[type="application/ld+json"]'),
                    code_snippet=_snippet(json.dumps(item)[:300]),
                    evidence={"schema_type": t,
                              "missing_fields": missing,
                              "present_fields": sorted(
                                  k for k in item if not k.startswith("@"))}))
    return issues


def url_structure_issues(urls, final_url=""):
    issues, seen = [], set()
    for url in urls:
        parsed = urlparse(url)
        path = parsed.path or "/"
        problems = []
        if len(url) > 100:
            problems.append(f"very long URL ({len(url)} chars)")
        if "_" in path:
            problems.append("underscores in path (use hyphens)")
        if any(c.isupper() for c in path):
            problems.append("uppercase letters in path")
        if parsed.query and len(parse_qs(parsed.query)) > 2:
            problems.append(f"{len(parse_qs(parsed.query))} query "
                            "parameters")
        if "//" in path:
            problems.append("double slash in path")
        for problem in problems:
            key = (problem.split(" (")[0], path)
            if key in seen:
                continue
            seen.add(key)
            issues.append(issue(
                "minor", "Bugs", f"URL structure: {problem}: {url[:120]}",
                page_url=url,
                location=_loc(url, "a", "href", url),
                evidence={"url": url, "path": path,
                          "length": len(url)}))
    return issues[:10]


def anchor_text_issues(parser, final_url=""):
    issues, seen = [], set()
    for rec in getattr(parser, "link_records", []):
        text = re.sub(r"\s+", " ", rec["text"]).strip().lower()
        if text in _GENERIC_ANCHORS and rec["href"] not in seen:
            seen.add(rec["href"])
            issues.append(issue(
                "minor", "Bugs",
                f"Generic anchor text \"{rec['text'].strip()}\" -> "
                f"{rec['href'][:100]}",
                page_url=final_url,
                location=_loc(final_url, "a", "href", rec["href"],
                              f'a[href="{rec["href"]}"]'),
                code_snippet=f"{rec['snippet']}"
                             f"{rec['text'].strip()}</a>",
                evidence={"anchor_text": rec["text"].strip(),
                          "href": rec["href"]}))
    return issues[:8]


def technical_seo_checks(parser, final_url=""):
    """Canonical mismatch, robots directives, hreflang, URL/anchor
    quality, schema required fields. Pure/offline-testable."""
    issues = []
    if parser.canonical:
        canon = urljoin(final_url, parser.canonical)
        here = (final_url or "").split("#")[0]
        norm = lambda u: u.rstrip("/").lower()  # noqa: E731
        if final_url and norm(canon) != norm(here):
            issues.append(issue(
                "minor", "Bugs",
                f"Canonical points to a different URL: {canon} "
                f"(this page: {here}) - confirm this is intentional, "
                "otherwise this page will not be indexed",
                page_url=final_url,
                location=_loc(final_url, "link", "href", parser.canonical,
                              'link[rel="canonical"]'),
                code_snippet=parser.canonical_snippet,
                evidence={"canonical": canon, "page_url": here}))
    robots = parser.robots_meta.lower()
    if "nofollow" in robots:
        issues.append(issue(
            "minor", "Bugs",
            f"Homepage robots meta includes nofollow "
            f"(content=\"{parser.robots_meta}\")",
            page_url=final_url,
            location=_loc(final_url, "meta", "content",
                          parser.robots_meta, 'meta[name="robots"]'),
            code_snippet=f'<meta name="robots" '
                         f'content="{parser.robots_meta}">',
            evidence={"robots_meta": parser.robots_meta}))
    if parser.hreflang_links:
        langs = [h["hreflang"].lower() for h in parser.hreflang_links]
        if "x-default" not in langs:
            issues.append(issue(
                "info", "Bugs",
                f"{len(langs)} hreflang link(s) ({', '.join(langs[:6])}) "
                "but no hreflang=\"x-default\" fallback",
                page_url=final_url,
                location=_loc(final_url, "link", "hreflang",
                              ", ".join(langs), "link[hreflang]"),
                code_snippet=parser.hreflang_links[0]["snippet"],
                evidence={"hreflang_values": langs}))
    elif parser.html_lang and parser.html_lang.lower() not in ("en",):
        pass  # single-language non-English site: hreflang not required
    issues += anchor_text_issues(parser, final_url)
    issues += structured_data_issues(parser, final_url)
    return issues


# ------------------------------------------------------------------ crawl
def crawl_pages(start_url, homepage_parser, max_pages, progress=None):
    """BFS crawl of same-domain pages. Returns (pages, issues)."""
    if max_pages <= 0 or urlparse(start_url).scheme not in ("http", "https"):
        return [], []
    domain = urlparse(start_url).netloc
    seen = {start_url.rstrip("/")}
    queue = []

    def enqueue(from_url, parser, depth=1):
        for href, _ in parser.links:
            full = urljoin(from_url, href).split("#")[0]
            parsed = urlparse(full)
            if parsed.netloc == domain and parsed.scheme in ("http", "https") \
                    and full.rstrip("/") not in seen \
                    and not re.search(r"\.(pdf|zip|jpe?g|png|gif|svg|mp4|"
                                      r"css|js|xml|txt)$", parsed.path, re.I):
                seen.add(full.rstrip("/"))
                queue.append((full, depth))

    enqueue(start_url, homepage_parser, depth=1)
    pages, issues = [], []
    inbound = Counter()
    for href, _ in homepage_parser.links:
        inbound[urljoin(start_url, href).split("#")[0].rstrip("/")] += 1
    idx = 0
    while idx < len(queue) and len(pages) < max_pages:
        url, depth = queue[idx]
        idx += 1
        if progress:
            progress(f"Crawling page {len(pages) + 1}/{max_pages}: "
                     f"{urlparse(url).path or '/'}",
                     0.65 + 0.25 * (len(pages) / max(1, max_pages)))
        try:
            r = fetch_full(url, timeout=12)
        except Exception as e:
            issues.append(("major", "Bugs",
                           f"{url} failed to load ({type(e).__name__})"))
            continue
        status, final_url = r["status"], r["final_url"]
        parser = parse_html(r["body"].decode("utf-8", errors="ignore"))
        path = urlparse(final_url).path or "/"
        page_issues = []
        classified = classify_link_status(final_url, status, r["headers"],
                                          r["body"][:20000].decode(
                                              "utf-8", errors="ignore"))
        if classified:
            sev, _ = classified
            if sev == "info":
                page_issues.append(("info", "Bugs",
                                    f"{path} is bot-protected / "
                                    f"login-required (HTTP {status}) - not "
                                    "counted as broken"))
            else:
                page_issues.append(("critical", "Bugs",
                                    f"{path} returned HTTP {status}"))
        if r["load_ms"] > 3000:
            page_issues.append(("major", "Performance",
                                f"{path} HTML took {r['load_ms']} ms"))
        elif r["ttfb_ms"] > 1800:
            page_issues.append(("minor", "Performance",
                                f"{path} TTFB {r['ttfb_ms']} ms"))
        if status < 400 and not parser.clean_title:
            page_issues.append(("major", "Bugs", f"{path} missing <title>"))
        h1s = [h for lvl, h in parser.headings if lvl == 1]
        if status < 400 and len(h1s) == 0:
            page_issues.append(("minor", "Accessibility",
                                f"{path} has no H1"))
        if status < 400 and not parser.viewport:
            page_issues.append(("major", "Mobile",
                                f"{path} missing viewport meta tag"))
        no_alt = [i for i in parser.images if not i["alt"]]
        if no_alt:
            page_issues.append(("minor", "Accessibility",
                                f"{path}: {len(no_alt)} image(s) missing "
                                "alt text"))
        if status < 400:
            page_issues += [i for i in bug_checks(parser, final_url, path)
                            if "Broken anchor" in i[2]
                            or "Duplicate id" in i[2]]
            page_issues += heading_order_issues(parser, path)
            page_issues += image_filename_issues(parser, path)
        if status < 400:
            robots_low = parser.robots_meta.lower()
            if "noindex" in robots_low:
                page_issues.append(issue(
                    "critical", "Bugs",
                    f"{path} has robots noindex "
                    f"(content=\"{parser.robots_meta}\") - it will be "
                    "removed from Google",
                    page_url=final_url,
                    location=_loc(final_url, "meta", "content",
                                  parser.robots_meta,
                                  'meta[name="robots"]'),
                    code_snippet=f'<meta name="robots" '
                                 f'content="{parser.robots_meta}">',
                    evidence={"robots_meta": parser.robots_meta,
                              "path": path}))
            if parser.canonical:
                canon = urljoin(final_url, parser.canonical)
                if canon.rstrip("/").lower() != \
                        final_url.rstrip("/").lower():
                    page_issues.append(issue(
                        "minor", "Bugs",
                        f"{path} canonical points elsewhere: {canon}",
                        page_url=final_url,
                        location=_loc(final_url, "link", "href",
                                      parser.canonical,
                                      'link[rel="canonical"]'),
                        code_snippet=parser.canonical_snippet,
                        evidence={"canonical": canon,
                                  "page_url": final_url}))
            page_issues += [i for i in technical_seo_checks(
                parser, final_url)
                if "anchor text" in i[2] or "schema missing" in i[2]][:4]
        issues.extend(page_issues)
        for href, _ in parser.links:
            inbound[urljoin(final_url, href).split("#")[0].rstrip("/")] += 1
        pages.append({"url": final_url, "path": path, "status": status,
                      "load_ms": r["load_ms"], "ttfb_ms": r["ttfb_ms"],
                      "title": parser.clean_title,
                      "title_length": len(parser.clean_title),
                      "meta_description": parser.meta_description,
                      "meta_description_length":
                          len(parser.meta_description),
                      "canonical": urljoin(final_url, parser.canonical)
                      if parser.canonical else "",
                      "robots_meta": parser.robots_meta,
                      "h1": h1s[0] if h1s else "",
                      "depth": depth,
                      "internal_links": internal_link_count(parser, final_url),
                      "issues": len(page_issues)})
        enqueue(final_url, parser, depth=depth + 1)
    for p in pages:
        p["inbound"] = inbound.get(p["url"].rstrip("/"), 0)
    return pages, issues


def score_issues(issues):
    """Health score /100 with per-category caps. issues: (sev, cat, msg)."""
    per_category = {}
    for sev, cat, _ in issues:
        cap = CATEGORY_CAPS.get(cat, 15)
        per_category[cat] = min(cap, per_category.get(cat, 0)
                                + SEVERITY_WEIGHTS.get(sev, 0))
    return max(0, round(100 - sum(per_category.values()))), per_category


# ------------------------------------------------------------------ audit
def _normalize_url(url):
    url = (url or "").strip()
    if not url:
        raise AuditError("Please enter a website address, "
                         "e.g. https://example.com")
    if "://" not in url:
        candidate = Path(url).expanduser()
        if candidate.is_file():
            return candidate.resolve().as_uri()
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https") and "." not in parsed.netloc \
            and parsed.netloc not in ("localhost",) \
            and not parsed.netloc.startswith("localhost:"):
        raise AuditError(f"That does not look like a valid website "
                         f"address: {url}")
    if parsed.scheme not in ("http", "https", "file"):
        raise AuditError(f"Only http/https websites can be audited: {url}")
    return url


def run_audit(url, max_pages=None, max_links=None, out_dir=None,
              progress_callback=None, preset=None, project=None,
              store_path=None, cancel_event=None):
    """Run a full audit. Used by the CLI and the desktop app.

    progress_callback(message: str, fraction: float|None) is called as
    stages complete. Returns the structured result dict (score, issues,
    issues_by_category, pages, report_paths, ...).
    Raises AuditError with a friendly message for bad/unreachable URLs.
    """
    def progress(message, fraction=None):
        if cancel_event is not None and cancel_event.is_set():
            raise AuditError("Audit cancelled by user. Partial results "
                             "were not saved as a completed run.")
        if progress_callback:
            try:
                progress_callback(message, fraction)
            except Exception:
                pass

    preset_name, max_pages, max_links = resolve_preset(
        preset, max_pages, max_links)
    url = _normalize_url(url)
    is_web = urlparse(url).scheme in ("http", "https")
    if out_dir is None:
        domain = urlparse(url).netloc or "local-file"
        out_dir = f"reports/{domain}"
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    issues = []  # (severity, category, message)

    progress(f"Loading {url} ...", 0.05)
    try:
        home = fetch_full(url)
    except Exception as e:
        raise AuditError(
            f"Could not reach {url} ({type(e).__name__}). Check the "
            "address and your internet connection, then try again.") from e
    status, final_url = home["status"], home["final_url"]
    body = home["body"]
    text = body.decode("utf-8", errors="ignore")
    parser = parse_html(text)
    progress("Homepage loaded - running checks ...", 0.2)

    classified = classify_link_status(final_url, status, home["headers"],
                                      text[:20000])
    if classified:
        sev, _ = classified
        if sev == "info":
            issues.append(("info", "Bugs",
                           f"Homepage is bot-protected / login-required "
                           f"(HTTP {status}) - audit results may be "
                           "incomplete; verify manually in a browser"))
        else:
            issues.append(("critical", "Bugs",
                           f"Homepage returned HTTP {status}"))
    if home["load_ms"] > 3000:
        issues.append(("major", "Performance",
                       f"Homepage HTML took {home['load_ms']} ms to load "
                       "(>3000 ms)"))
    elif home["load_ms"] > 1500:
        issues.append(("minor", "Performance",
                       f"Homepage HTML took {home['load_ms']} ms to load"))
    if not parser.clean_title:
        issues.append(("major", "Bugs", "Missing <title>"))
    if not parser.meta_description:
        issues.append(("minor", "Bugs", "Missing meta description"))
    if is_web and urlparse(final_url).scheme != "https":
        issues.append(("critical", "Security",
                       "Site is not served over HTTPS"))

    h1s = [h for lvl, h in parser.headings if lvl == 1]
    if len(h1s) == 0:
        issues.append(("major", "Accessibility", "No H1 heading found"))
    elif len(h1s) > 1:
        issues.append(("minor", "Accessibility",
                       f"{len(h1s)} H1 headings found (expected 1)"))

    no_alt = [i for i in parser.images if not i["alt"]]
    if no_alt:
        issues.append(("minor", "Accessibility",
                       f"{len(no_alt)}/{len(parser.images)} images missing "
                       "alt text"))
    empty_buttons = [b for b in parser.buttons if not b]
    if empty_buttons:
        issues.append(("major", "Accessibility",
                       f"{len(empty_buttons)} button(s) with no visible text"))
    empty_links = [href for href, t in parser.links if not t]
    if empty_links:
        issues.append(("minor", "Accessibility",
                       f"{len(empty_links)} link(s) with no text"))

    for i, form in enumerate(parser.forms, 1):
        if not form["has_submit"]:
            issues.append(("major", "Bugs",
                           f"Form #{i} has no submit button"))
        for inp in form["inputs"]:
            if inp["type"] == "password" and is_web \
                    and urlparse(final_url).scheme != "https":
                issues.append(("critical", "Security",
                               f"Form #{i} collects a password over HTTP"))
            if inp["id"] and inp["id"] not in parser.labels_for \
                    and inp["type"] not in ("hidden", "submit"):
                issues.append(("minor", "Accessibility",
                               f"Input '{inp['name'] or inp['id']}' has no "
                               "associated label"))

    issues.extend(bug_checks(parser, final_url))
    platform = detect_platform(parser, text, home["headers"], final_url)
    for sev, cat, msg, detail in platform_checks(
            parser, text, final_url, platform):
        issues.append(issue(sev, cat, msg, **detail))
    for sev, cat, msg, detail in accessibility_checks(parser, final_url):
        issues.append(issue(sev, cat, msg, **detail))

    # Link check (dedupe without fragment, skip anchors/mailto/tel/js)
    seen, to_check = set(), []
    for href, _ in parser.links:
        full = urljoin(final_url, href).split("#")[0]
        if urlparse(full).scheme in ("http", "https") and full not in seen:
            seen.add(full)
            to_check.append(full)
    broken = 0
    if is_web:
        for n, link in enumerate(to_check[:max_links], 1):
            progress(f"Checking links {n}/{min(len(to_check), max_links)}",
                     0.2 + 0.2 * n / max(1, min(len(to_check), max_links)))
            probe = probe_url(link)
            classified = classify_link_status(link, probe["status"],
                                              probe["headers"])
            if classified:
                sev, msg = classified
                issues.append((sev, "Bugs", msg))
                if sev != "info":
                    broken += 1

    # Redirect chains on sampled internal links + URL structure.
    if is_web:
        internal = [u for u in to_check
                    if urlparse(u).netloc == urlparse(final_url).netloc]
        for link in internal[:6]:
            chain = probe_redirects(link)
            hops = [c for c in chain if c["status"] in
                    (301, 302, 303, 307, 308)]
            if len(hops) >= 2:
                issues.append(issue(
                    "minor", "Bugs",
                    f"Redirect chain ({len(hops)} hops): "
                    + " -> ".join(c["url"] for c in chain),
                    page_url=final_url,
                    location=_loc(final_url, "a", "href", link,
                                  f'a[href="{link}"]'),
                    evidence={"chain": chain, "hops": len(hops)}))
            elif len(hops) == 1 and chain[-1]["status"] < 400:
                issues.append(issue(
                    "info", "Bugs",
                    f"Internal link redirects ({hops[0]['status']}): "
                    f"{link} -> {chain[-1]['url']} - link directly to "
                    "the final URL",
                    page_url=final_url,
                    location=_loc(final_url, "a", "href", link),
                    evidence={"chain": chain, "hops": 1}))
        issues.extend(url_structure_issues(
            [final_url] + internal[:20], final_url))
        # www / non-www + http->https consistency (sampled, info-level
        # unless both variants serve 200 = duplicate-content risk).
        parsed_home = urlparse(final_url)
        host = parsed_home.netloc
        bare = host[4:] if host.startswith("www.") else host
        variants = [f"https://www.{bare}/", f"https://{bare}/",
                    f"http://{bare}/"]
        served = []
        for variant in variants:
            if variant.rstrip("/").lower() == \
                    final_url.rstrip("/").lower():
                served.append((variant, status))
                continue
            chain = probe_redirects(variant, max_hops=3)
            if chain:
                served.append((variant, chain[0]["status"]))
        ok_variants = [v for v, code in served if code == 200]
        if len(ok_variants) > 1:
            issues.append(issue(
                "minor", "Bugs",
                "Multiple host variants serve HTTP 200 without "
                f"redirecting to one canonical host: "
                f"{', '.join(ok_variants)}",
                page_url=final_url,
                evidence={"variants_checked": served,
                          "serving_200": ok_variants}))

    progress("Checking mobile, fonts, performance, SEO ...", 0.45)
    css_sources = fetch_css_sources(parser, final_url)
    css_text = "\n".join(text for _, text in css_sources)
    mobile = mobile_checks(parser, final_url, issues, css_text=css_text)
    deep = deep_checks(
        parser, final_url, issues,
        homepage={"headers": home["headers"], "html_size": len(body),
                  "load_ms": home["load_ms"], "ttfb_ms": home["ttfb_ms"]},
        css_text=css_text, css_sources=css_sources, progress=progress)

    progress("Crawling inner pages ...", 0.65)
    pages, crawl_issues = crawl_pages(final_url, parser, max_pages,
                                      progress=progress)
    issues.extend(crawl_issues)
    homepage_entry = {"url": final_url,
                      "path": urlparse(final_url).path or "/",
                      "title": parser.clean_title,
                      "meta_description": parser.meta_description,
                      "internal_links": internal_link_count(parser, final_url),
                      "depth": 0, "inbound": 1}
    issues.extend(cross_page_checks([homepage_entry] + pages))

    extras = playwright_extras(final_url, out_dir) if is_web else None
    if extras and extras.get("console_errors"):
        for e in extras["console_errors"][:5]:
            issues.append(("major", "Bugs", f"Console error: {e[:160]}"))

    score, per_category = score_issues(issues)
    issue_dicts = [enrich_issue(raw, n, final_url, parser)
                   for n, raw in enumerate(issues, 1)]
    annotate(issue_dicts)
    by_category = {cat: [i for i in issue_dicts if i["category"] == cat]
                   for cat in CATEGORIES}
    for i in issue_dicts:  # safety: never drop an unknown category
        if i["category"] not in by_category:
            by_category[i["category"]] = [i]

    coverage = build_coverage(
        issue_dicts, pages=pages, browser_extras=extras,
        platform=platform.get("platform", ""),
        links_checked=min(len(to_check), max_links) if is_web else 0,
        links_total=len(to_check))
    result = {
        "version": VERSION,
        "schema_version": SCHEMA_VERSION,
        "preset": preset_name,
        "scope": scope_preview(url, preset_name, max_pages, max_links),
        "platform": platform,
        "coverage": coverage,
        "lifecycle_summary": lifecycle_summary(issue_dicts),
        "manual_review_tasks": MANUAL_REVIEW_TASKS,
        "deterministic_mode": True,
        "ai_connector": "not configured (optional; deterministic audit "
                        "needs no AI key)",
        "url": url, "final_url": final_url, "status": status,
        "load_ms": home["load_ms"], "ttfb_ms": home["ttfb_ms"],
        "title": parser.clean_title, "score": score,
        "score_deductions_by_category": per_category,
        "counts": {"links": len(parser.links),
                   "images": len(parser.images),
                   "forms": len(parser.forms),
                   "buttons": len(parser.buttons),
                   "links_checked": min(len(to_check), max_links)
                   if is_web else 0,
                   "broken_links": broken},
        "issues": issue_dicts,
        "issues_by_category": by_category,
        "contact": contact_links(final_url, score, issue_dicts),
        "browser": extras, "mobile": mobile,
        "pages": pages, "pages_crawled": pages, "deep": deep,
        "audited_at": datetime.now(timezone.utc).isoformat(),
    }
    if project is not None and Store is not None:
        try:
            store = Store(store_path)
            proj = store.create_project(
                project.get("name") or urlparse(final_url).netloc
                or "Project",
                project.get("url") or url,
                allowed_hosts=project.get("allowed_hosts"),
                preset=preset_name, max_pages=max_pages)
            result["project"] = {k: proj.get(k) for k in
                                 ("id", "name", "url", "preset",
                                  "max_pages")}
            result["changes"] = store.record_run(proj, result)
            result["run_id"] = result["changes"]["run_id"]
            result["lifecycle_summary"] = lifecycle_summary(issue_dicts)
            store.close()
        except Exception as e:  # history must never break an audit
            result["history_error"] = f"{type(e).__name__}: {e}"
    report_paths = {"json": str(Path(out_dir, "report.json")),
                    "md": str(Path(out_dir, "report.md")),
                    "html": str(Path(out_dir, "report.html"))}
    result["report_paths"] = report_paths
    Path(report_paths["json"]).write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    Path(report_paths["md"]).write_text(render_md(result), encoding="utf-8")
    Path(report_paths["html"]).write_text(render_html(result),
                                          encoding="utf-8")
    progress("Done", 1.0)
    return result


def audit(url, out_dir, max_links=25, max_pages=10):
    """Backward-compatible wrapper (v0.3 signature)."""
    return run_audit(url, max_pages=max_pages, max_links=max_links,
                     out_dir=out_dir)


# ---------------------------------------------------------------- reports
_SEV_ORDER = {"critical": 0, "major": 1, "minor": 2, "info": 3}
_SEV_ICON = {"critical": "🔴", "major": "🟠", "minor": "🟡", "info": "ℹ️"}


def _grouped_issues(r):
    by_cat = r.get("issues_by_category") or {}
    if not by_cat:
        by_cat = {}
        for i in r["issues"]:
            by_cat.setdefault(i["category"], []).append(i)
    ordered = [(cat, sorted(by_cat[cat],
                             key=lambda i: _SEV_ORDER.get(i["severity"], 9)))
               for cat in CATEGORIES if by_cat.get(cat)]
    ordered += [(cat, items) for cat, items in by_cat.items()
                if cat not in CATEGORIES and items]
    return ordered


def render_md(r):
    lines = [f"# QA Audit Report — {r['final_url']}", "",
             f"**Health score: {r['score']}/100**  |  HTTP {r['status']}  |  "
             f"HTML load {r['load_ms']} ms"
             + (f"  |  TTFB {r['ttfb_ms']} ms" if r.get("ttfb_ms") else ""),
             f"Title: {r['title'] or '(none)'}", "",
             f"Links: {r['counts']['links']} (checked "
             f"{r['counts']['links_checked']}, broken "
             f"{r['counts']['broken_links']}) · Images: "
             f"{r['counts']['images']} · Forms: {r['counts']['forms']} · "
             f"Buttons: {r['counts']['buttons']}", ""]
    if r.get("project"):
        lines += [f"Project: **{r['project'].get('name')}** · "
                  f"Preset: {r.get('preset', 'Standard')} · "
                  f"Run: {r.get('run_id', '')}", ""]
    try:
        lines += _qa_reports.platform_md(r)
        lines += _qa_reports.changes_md(r)
        lines += _qa_reports.coverage_md(r)
    except Exception:
        pass
    deep = r.get("deep") or {}
    perf = deep.get("performance") or {}
    fonts = deep.get("fonts") or {}
    if perf:
        lines.append(
            f"Performance: sampled page weight "
            f"{perf.get('page_weight_sampled_bytes', 0) / 1e6:.2f} MB · "
            f"~{perf.get('request_estimate', '?')} requests · "
            f"DOM {perf.get('dom_elements', '?')} elements · "
            f"compression {perf.get('compression') or 'none detected'}")
    if fonts:
        lines.append(
            f"Fonts: {', '.join(fonts.get('services') or []) or 'self-hosted/none'}"
            f" · families: {', '.join(fonts.get('families') or []) or 'none'}")
    if perf or fonts:
        lines.append("")
    if not r["issues"]:
        lines.append("✅ No issues found in this pass.")
    for cat, items in _grouped_issues(r):
        lines.append(f"## {cat} ({len(items)})")
        for i in items:
            lines.append(f"### {_SEV_ICON.get(i['severity'], '')} "
                         f"{i.get('id', '')} **{i['severity']}** — "
                         f"{i['message']}")
            loc = i.get("location") or {}
            if i.get("page_url"):
                lines.append(f"- **Page:** {i['page_url']}")
            where = " ".join(x for x in (loc.get("element"),
                                         loc.get("selector")) if x)
            if where or loc.get("value"):
                lines.append(f"- **Exact location:** {where} "
                             f"{loc.get('attribute', '')}="
                             f"`{loc.get('value', '')}`".strip())
            if i.get("code_snippet"):
                lines.append(f"- **Code:** `{i['code_snippet']}`")
            if i.get("evidence"):
                lines.append("- **Evidence:** " + ", ".join(
                    f"{k}={v}" for k, v in i["evidence"].items()))
            if i.get("why_it_matters"):
                lines.append(f"- **Why it matters:** "
                             f"{i['why_it_matters']}")
            for n, step in enumerate(i.get("fix_steps") or [], 1):
                lines.append(f"- **Fix {n}:** {step}")
            if i.get("effort") or i.get("impact"):
                lines.append(f"- **Effort:** {i.get('effort', '')} · "
                             f"**Impact:** {i.get('impact', '')}")
            if i.get("ruleId"):
                lines.append(
                    f"- **Rule:** {i['ruleId']} v{i.get('ruleVersion','')} "
                    f"· Status: {i.get('status','')} · Confidence: "
                    f"{i.get('confidence','')}"
                    + (f" · WCAG {i['wcag']}" if i.get("wcag") else "")
                    + f" · Fingerprint: {i.get('fingerprint','')}")
                lines.append(f"- **Expected:** {i.get('expected','')}")
                lines.append(f"- **Observed:** {i.get('observed','')}")
            lines.append("")
    if r.get("pages_crawled"):
        lines.append("## Pages crawled")
        lines += [f"- {p['path']} — HTTP {p['status']}, {p['load_ms']} ms, "
                  f"{p['issues']} issue(s)" for p in r["pages_crawled"]]
        lines.append("")
    if r.get("mobile"):
        m = r["mobile"]
        lines.append(f"Mobile: viewport={m['viewport'] or 'MISSING'} · "
                     f"@media rules={m['media_queries']} · fixed-wide "
                     f"elements={m['fixed_wide_elements']}")
        lines.append("")
    try:
        lines += _qa_reports.manual_md(r)
    except Exception:
        pass
    contact = r.get("contact") or contact_links(
        r.get("final_url", ""), r.get("score"), r.get("issues"))
    lines += ["## Get these bugs fixed", "",
              f"**{contact['name']} — {contact['role']}**  ",
              f"Email: {contact['email']}  ",
              f"Mobile / WhatsApp: {contact['mobile']}  ",
              f"{contact['pricing']}", "",
              f"- Email Md: {contact['mailto']}",
              f"- Call: {contact['tel']}",
              f"- WhatsApp: {contact['whatsapp_url']}", "",
              f"_Generated by DebugAgent v{VERSION}_"]
    return "\n".join(lines)


def render_html(r):
    """Liquid Glass HTML report: frosted cards, score ring, category
    grid at a glance. Same information as the Markdown report."""
    score = r["score"]
    colour = "#16a34a" if score >= 80 else "#d97706" if score >= 50 else "#dc2626"
    label = ("Excellent" if score >= 90 else "Good" if score >= 80 else
             "Needs work" if score >= 50 else "Critical attention needed")
    by_cat = r.get("issues_by_category") or {}
    sev_counts = {s: sum(1 for i in r["issues"] if i["severity"] == s)
                  for s in ("critical", "major", "minor", "info")}
    icons = {"Bugs": "🐞", "Bugs": "🔎", "GEO/AEO": "✨", "Accessibility": "🔤",
             "Performance": "⚡", "Mobile": "📱", "Accessibility": "♿",
             "Security": "🛡️"}
    cards = ""
    for cat in CATEGORIES:
        items = by_cat.get(cat) or []
        real = [i for i in items if i["severity"] != "info"]
        sevs = {i["severity"] for i in items}
        status, scol = (("Critical", "#dc2626") if "critical" in sevs else
                        ("Needs fix", "#d97706") if "major" in sevs else
                        ("Minor", "#64748b") if real else
                        ("Clean", "#16a34a"))
        cards += (f"<a class='cat' href='#cat-{html.escape(cat)}'>"
                  f"<span class='cat-icon'>{icons.get(cat, '•')}</span>"
                  f"<span class='cat-name'>{html.escape(cat)}</span>"
                  f"<span class='cat-count'>{len(real)} issue(s)</span>"
                  f"<span class='pill' style='color:{scol}'>{status}</span></a>")
    sections = ""
    for cat, items in _grouped_issues(r):
        rows = ""
        for i in items:
            loc = i.get("location") or {}
            detail_rows = ""
            if i.get("page_url"):
                detail_rows += (f"<div><b>Page:</b> "
                                f"{html.escape(i['page_url'])}</div>")
            where = " ".join(x for x in (loc.get("element"),
                                         loc.get("selector")) if x)
            if where or loc.get("value"):
                detail_rows += (
                    f"<div><b>Exact location:</b> {html.escape(where)} "
                    f"{html.escape(loc.get('attribute', ''))}=<code>"
                    f"{html.escape(str(loc.get('value', '')))}</code></div>")
            if i.get("code_snippet"):
                detail_rows += (f"<div><b>Code:</b></div>"
                                f"<pre class='code'>"
                                f"{html.escape(i['code_snippet'])}</pre>")
            if i.get("evidence"):
                ev = ", ".join(f"{k}={v}" for k, v in
                               i["evidence"].items())
                detail_rows += (f"<div><b>Evidence:</b> "
                                f"{html.escape(ev)}</div>")
            if i.get("why_it_matters"):
                detail_rows += (f"<div><b>Why it matters:</b> "
                                f"{html.escape(i['why_it_matters'])}</div>")
            for n, step in enumerate(i.get("fix_steps") or [], 1):
                detail_rows += (f"<div><b>Fix {n}:</b> "
                                f"{html.escape(step)}</div>")
            if i.get("effort") or i.get("impact"):
                detail_rows += (f"<div class='muted'>Effort: "
                                f"{html.escape(i.get('effort', ''))} · "
                                f"Impact: "
                                f"{html.escape(i.get('impact', ''))}</div>")
            rows += (f"<div class='issue'><span class='pill "
                     f"{i['severity']}'>{i['severity'].upper()}</span>"
                     f"<div style='flex:1'><div><b>"
                     f"{html.escape(i.get('id', ''))}</b> "
                     f"{html.escape(i['message'])}</div>"
                     f"<details><summary>Exact location, code &amp; "
                     f"fix</summary><div class='detail'>{detail_rows}"
                     f"</div></details></div></div>")
        sections += (f"<section class='glass' id='cat-{html.escape(cat)}'>"
                     f"<h2>{icons.get(cat, '')} {html.escape(cat)} "
                     f"<span class='muted'>({len(items)})</span></h2>"
                     f"{rows}</section>")
    if not sections:
        sections = "<section class='glass'><p>✅ No issues found in this pass.</p></section>"
    deep = r.get("deep") or {}
    perf, fonts = deep.get("performance") or {}, deep.get("fonts") or {}
    facts = [f"HTTP {r['status']}", f"HTML load {r['load_ms']} ms"]
    if r.get("ttfb_ms"):
        facts.append(f"TTFB {r['ttfb_ms']} ms")
    facts += [f"Links checked {r['counts']['links_checked']}",
              f"Broken {r['counts']['broken_links']}",
              f"Images {r['counts']['images']}",
              f"Forms {r['counts']['forms']}",
              f"Buttons {r['counts']['buttons']}"]
    if perf:
        facts.append(f"Page weight (sampled) "
                     f"{perf.get('page_weight_sampled_bytes', 0) / 1e6:.2f} MB")
        facts.append(f"~{perf.get('request_estimate', '?')} requests")
        facts.append(f"DOM {perf.get('dom_elements', '?')} elements")
        facts.append(f"Compression {perf.get('compression') or 'none'}")
    if fonts:
        facts.append("Fonts: " + (", ".join(fonts.get("services") or [])
                                  or "self-hosted/none"))
        if fonts.get("families"):
            facts.append("Families: " + ", ".join(fonts["families"]))
    if r.get("mobile"):
        m = r["mobile"]
        facts.append(f"Mobile viewport: {m['viewport'] or 'MISSING'}")
        facts.append(f"@media rules: {m['media_queries']}")
    facts_html = "".join(f"<span class='fact'>{html.escape(f)}</span>"
                         for f in facts)
    pages_html = ""
    if r.get("pages_crawled"):
        rows = "".join(
            f"<tr><td>{html.escape(p['path'])}</td><td>{p['status']}</td>"
            f"<td>{p['load_ms']} ms</td><td>{p['issues']}</td></tr>"
            for p in r["pages_crawled"])
        pages_html = ("<section class='glass'><h2>Pages crawled</h2>"
                      "<table><tr><th>Path</th><th>HTTP</th><th>Load</th>"
                      f"<th>Issues</th></tr>{rows}</table></section>")
    circ = 2 * 3.14159 * 64
    dash = circ * score / 100
    contact = r.get("contact") or contact_links(
        r.get("final_url", ""), score, r.get("issues"))
    contact_html = (
        "<section class='glass contact'><h2>Get these bugs fixed</h2>"
        f"<div><b>{html.escape(contact['name'])}</b> — "
        f"{html.escape(contact['role'])}</div>"
        f"<div class='muted'>{html.escape(contact['email'])} · "
        f"{html.escape(contact['mobile'])}</div>"
        f"<div class='muted'>{html.escape(contact['pricing'])}</div>"
        f"<a class='cta' href='{html.escape(contact['mailto'], quote=True)}'>"
        "✉️ Email Md</a>"
        f"<a class='cta alt' href='{html.escape(contact['tel'], quote=True)}'>"
        f"📞 Call {html.escape(contact['mobile'])}</a>"
        f"<a class='cta wa' "
        f"href='{html.escape(contact['whatsapp_url'], quote=True)}'>"
        "💬 WhatsApp</a></section>")
    try:
        coverage_section = _qa_reports.coverage_html(r)
    except Exception:
        coverage_section = ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>QA Audit — {html.escape(r['final_url'])}</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;color:#14213d;background:linear-gradient(135deg,#fff7ed,#eef4ff 45%,#e0f2fe 75%,#ede9fe);min-height:100vh;padding:36px 20px 56px}}
.wrap{{max-width:980px;margin:0 auto}} h1{{font-size:34px;margin:0 0 4px;letter-spacing:-.02em}} h2{{font-size:20px;margin:0 0 14px}}
.muted{{color:#5b6b8c}} .url{{color:#4f46e5;word-break:break-all}}
.glass{{background:rgba(255,255,255,.62);backdrop-filter:blur(22px) saturate(1.5);-webkit-backdrop-filter:blur(22px) saturate(1.5);border:1.2px solid rgba(255,255,255,.75);border-radius:28px;box-shadow:0 18px 44px rgba(46,74,122,.16);padding:26px;margin:18px 0}}
.hero{{display:flex;gap:28px;align-items:center;flex-wrap:wrap}} .ring{{position:relative;width:150px;height:150px;flex:none}}
.ring svg{{transform:rotate(-90deg)}} .ring-num{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}}
.ring-num b{{font-size:46px;color:{colour};line-height:1}} .ring-num span{{color:#5b6b8c;font-size:13px}}
.pill{{display:inline-block;padding:4px 11px;border-radius:999px;font-size:11px;font-weight:700;background:rgba(255,255,255,.85);white-space:nowrap}}
.critical{{color:#dc2626;background:#fee2e2}} .major{{color:#d97706;background:#fef3c7}} .minor{{color:#64748b;background:#e2e8f0}} .info{{color:#2563eb;background:#dbeafe}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px;margin:18px 0}}
.cat{{display:flex;flex-direction:column;gap:4px;text-decoration:none;color:inherit;background:rgba(255,255,255,.58);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);border:1.2px solid rgba(255,255,255,.75);border-radius:24px;box-shadow:0 12px 30px rgba(46,74,122,.13);padding:18px;transition:transform .15s}}
.cat:hover{{transform:translateY(-3px)}} .cat-icon{{font-size:24px}} .cat-name{{font-weight:700;font-size:16px}} .cat-count{{color:#5b6b8c;font-size:13px}} .cat .pill{{align-self:flex-start;margin-top:6px}}
.issue{{display:flex;gap:12px;align-items:flex-start;background:rgba(255,255,255,.55);border-radius:16px;padding:11px 14px;margin:8px 0;font-size:14px}}
.facts{{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}} .fact{{background:rgba(255,255,255,.7);border-radius:999px;padding:5px 12px;font-size:12.5px;color:#334155}}
table{{width:100%;border-collapse:collapse}} td,th{{border-bottom:1px solid rgba(20,33,61,.08);padding:9px;text-align:left;font-size:14px}}
details{{margin-top:6px}} summary{{cursor:pointer;color:#4f46e5;font-weight:700;font-size:13px}}
.detail{{margin-top:8px;display:flex;flex-direction:column;gap:6px;font-size:13.5px;word-break:break-word}}
.code{{background:#14213d;color:#e0f2fe;border-radius:14px;padding:12px 14px;overflow-x:auto;font-size:12.5px;white-space:pre-wrap;word-break:break-all;margin:2px 0}}
.contact{{text-align:center}} .contact h2{{font-size:26px}} .cta{{display:inline-block;margin:8px 6px 0;padding:13px 24px;border-radius:999px;background:#4f46e5;color:#fff;text-decoration:none;font-weight:700;box-shadow:0 12px 28px rgba(79,70,229,.35)}}
.cta.alt{{background:rgba(255,255,255,.85);color:#14213d}} .cta.wa{{background:#16a34a}}
footer{{color:#5b6b8c;font-size:13px;text-align:center;margin-top:26px}}
</style></head><body><div class="wrap">
<h1>QA Audit Report</h1><div class="url">{html.escape(r['final_url'])}</div>
<div class="muted">{html.escape(r.get('title') or '')}</div>
<section class="glass hero">
<div class="ring"><svg width="150" height="150"><circle cx="75" cy="75" r="64" fill="none" stroke="#e2e8f0" stroke-width="13"/><circle cx="75" cy="75" r="64" fill="none" stroke="{colour}" stroke-width="13" stroke-linecap="round" stroke-dasharray="{dash:.1f} {circ:.1f}"/></svg><div class="ring-num"><b>{score}</b><span>/ 100</span></div></div>
<div style="flex:1;min-width:260px"><h2 style="font-size:26px;margin-bottom:8px">{label}</h2>
<div><span class="pill critical">{sev_counts['critical']} critical</span> <span class="pill major">{sev_counts['major']} major</span> <span class="pill minor">{sev_counts['minor']} minor</span> <span class="pill info">{sev_counts['info']} info</span></div>
<div class="facts">{facts_html}</div></div></section>
<div class="grid">{cards}</div>
{sections}{coverage_section}{pages_html}{contact_html}
<footer>Generated by DebugAgent v{VERSION} · Blueprint Workspace report · Contact: {contact['email']} · {contact['mobile']}</footer>
</div></body></html>"""

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="AI QA Agent — audit a website")
    ap.add_argument("url")
    ap.add_argument("--out", default=None,
                    help="Output folder (default: reports/<domain>)")
    ap.add_argument("--max-links", type=int, default=None)
    ap.add_argument("--max-pages", type=int, default=None,
                    help="Same-domain pages to crawl (0 = homepage only)")
    ap.add_argument("--preset", default=None,
                    choices=["Quick", "Standard", "Deep", "Custom"],
                    help="Audit preset (default Standard)")
    ap.add_argument("--project", default=None,
                    help="Project name: saves run + finding lifecycle "
                         "to local SQLite workspace history")
    ap.add_argument("--store", default=None,
                    help="Workspace DB path (default "
                         "~/AI-QA-Agent-Reports/workspace.db)")
    args = ap.parse_args(argv)
    domain = urlparse(args.url if "://" in args.url
                      else "https://" + args.url).netloc
    out = args.out or f"reports/{domain}"
    try:
        r = run_audit(args.url, max_pages=args.max_pages,
                      max_links=args.max_links, out_dir=out,
                      preset=args.preset,
                      project=({"name": args.project, "url": args.url}
                               if args.project else None),
                      store_path=args.store)
    except AuditError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    print(f"Score: {r['score']}/100 | Issues: {len(r['issues'])} | "
          f"Pages crawled: {len(r.get('pages_crawled', []))} | "
          f"Report: {out}/report.html")
    for i in r["issues"]:
        print(f"  [{i['severity'].upper()}] {i['category']}: {i['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

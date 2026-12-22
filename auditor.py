#!/usr/bin/env python3
"""
AI QA Agent - v0.5 (Liquid Glass desktop UI; fonts + performance + bug fixes)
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
from urllib.parse import parse_qs, unquote, urljoin, urlparse

VERSION = "0.5.0"
UA = {"User-Agent": f"AI-QA-Agent/{VERSION} (+website audit)",
      "Accept-Encoding": "gzip"}

# Canonical issue groups (GUI + reports group by these).
CATEGORIES = ("Bugs", "SEO", "GEO/AEO", "Fonts", "Performance",
              "Mobile", "Accessibility", "Security")
SEVERITY_WEIGHTS = {"critical": 20, "major": 5, "minor": 1, "info": 0}
# Per-category caps keep one noisy area from tanking the whole score.
# (Recalibrated in v0.4: many more checks, so minors weigh less.)
CATEGORY_CAPS = {"Bugs": 25, "SEO": 12, "GEO/AEO": 8, "Fonts": 6,
                 "Performance": 12, "Mobile": 10, "Accessibility": 10,
                 "Security": 12}
TITLE_MAX_CHARS = 200


class AuditError(Exception):
    """Friendly, user-facing audit failure (bad URL, unreachable site)."""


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

    # -- helpers ------------------------------------------------------
    def _record_resource(self, tag, url):
        if url:
            self.resource_urls.append((tag, url))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.element_count += 1
        if a.get("id"):
            self.ids.append(a["id"])
        if a.get("style"):
            self.inline_styles.append(a["style"])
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
                    {"href": a["href"], "in_head": self._in_head})
                if is_font_service_url(a["href"]):
                    self.font_links.append(a["href"])
            elif "preload" in rel:
                self.preloads.append({"href": a["href"],
                                      "as": (a.get("as") or "").lower()})
            elif "canonical" in rel:
                self.canonical = a["href"]
            elif "icon" in rel:
                self.favicon = True
            if a.get("hreflang"):
                self.hreflang += 1
        elif tag == "style":
            self._in_style = True
        elif tag == "html":
            self.html_lang = a.get("lang", "")
        elif tag == "script":
            self._script_type = (a.get("type") or "").lower()
            self._script_buf = ""
            if a.get("src"):
                self.scripts.append(a["src"])
                self.script_records.append({
                    "src": a["src"], "in_head": self._in_head,
                    "async": "async" in a, "defer": "defer" in a,
                    "type": self._script_type})
                self._record_resource("script", a["src"])
        elif tag == "a" and a.get("href"):
            self._cur_link = [a["href"], ""]
        elif tag == "img":
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt"),
                                "width": a.get("width"),
                                "height": a.get("height"),
                                "loading": (a.get("loading") or "").lower()})
            self._record_resource("img", a.get("src", ""))
        elif tag in ("iframe", "video", "audio", "source", "embed", "track"):
            if tag == "iframe":
                self.iframes += 1
            self._record_resource(tag, a.get("src", ""))
        elif tag == "form":
            self._cur_form = {"action": a.get("action", ""),
                              "method": a.get("method", "get"),
                              "inputs": [], "has_submit": False}
            self.forms.append(self._cur_form)
        elif tag == "input":
            if a.get("id"):
                self.input_ids.append(a["id"])
            if self._cur_form is not None:
                self._cur_form["inputs"].append(
                    {"type": a.get("type", "text"), "name": a.get("name", ""),
                     "id": a.get("id", "")})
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
            self._script_buf = None
            self._script_type = None
        elif re.fullmatch(r"h[1-6]", tag) and self._cur_heading:
            self.headings.append((self._cur_heading[0],
                                  self._cur_heading[1].strip()))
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
                issues.append(("minor", "Fonts",
                               "Google Fonts loaded without display=swap - "
                               "text may stay invisible while fonts load (FOIT)"))
            elif parsed["display"] == "block":
                issues.append(("minor", "Fonts",
                               "Google Fonts display=block hides text while "
                               "loading (FOIT); prefer display=swap"))
    faces = parse_font_faces(css_text)
    all_families = {normalize_font_family(f) for f in families if f} | \
        {normalize_font_family(f["family"]) for f in faces if f["family"]}
    all_families.discard("")
    if len(all_families) > 5:
        issues.append(("major", "Fonts",
                       f"{len(all_families)} font families loaded "
                       f"({', '.join(sorted(all_families)[:6])}) - each adds "
                       "download + layout shift; 1-2 is typical"))
    elif len(all_families) > 3:
        issues.append(("minor", "Fonts",
                       f"{len(all_families)} font families loaded - consider "
                       "trimming to 1-2 families"))
    if weights > 8:
        issues.append(("minor", "Fonts",
                       f"{weights} font weights/styles requested - every "
                       "weight is a separate file download"))
    # @font-face quality
    if faces:
        no_display = [f for f in faces if not f["display"]]
        blocking = [f for f in faces if f["display"] == "block"]
        if blocking:
            issues.append(("minor", "Fonts",
                           f"{len(blocking)} @font-face rule(s) use "
                           "font-display: block (invisible text / FOIT risk)"))
        elif no_display and not parser.font_links:
            issues.append(("minor", "Fonts",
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
            issues.append(("minor", "Fonts",
                           f"Webfonts served as {', '.join(old_formats)} - "
                           "woff2 is ~30% smaller and supported everywhere"))
    # Large font files (sampled sizes)
    for asset in (font_assets or []):
        size = asset.get("size") or 0
        if size > 400_000:
            issues.append(("major", "Fonts",
                           f"Large font file {size // 1024} KB: {asset['url'][:110]}"))
        elif size > 200_000:
            issues.append(("minor", "Fonts",
                           f"Font file {size // 1024} KB (consider subsetting): "
                           f"{asset['url'][:110]}"))
    uses_webfonts = bool(parser.font_links or faces)
    font_preloads = [p for p in parser.preloads if p["as"] == "font"]
    if uses_webfonts and not font_preloads:
        issues.append(("minor", "Fonts",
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
    return [("minor", "SEO",
             f"{tag}{len(bad)} image(s) with generic filenames "
             f"(e.g. {', '.join(bad[:3])}) - descriptive names help "
             "image search")]


def heading_order_issues(parser, prefix=""):
    tag = f"{prefix} " if prefix else ""
    issues, prev = [], 0
    for level, text in parser.headings:
        if prev and level > prev + 1:
            issues.append(("minor", "SEO",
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
        issues.append(("minor", "SEO", "Missing canonical URL tag"))
    if not parser.favicon:
        issues.append(("minor", "SEO", "No favicon declared"))
    if "noindex" in parser.robots_meta.lower():
        issues.append(("critical", "SEO",
                       "Homepage has robots noindex - it will be removed "
                       "from Google"))
    title_len = len(parser.clean_title)
    if title_len and not (30 <= title_len <= 65):
        issues.append(("minor", "SEO",
                       f"Title length {title_len} chars (ideal 30-65)"))
    desc_len = len(parser.meta_description)
    if desc_len and not (70 <= desc_len <= 165):
        issues.append(("minor", "SEO",
                       f"Meta description length {desc_len} chars "
                       "(ideal 70-165)"))
    for prop in ("og:title", "og:description", "og:image"):
        if prop not in parser.og:
            issues.append(("minor", "SEO",
                           f"Missing {prop} - shared links will look broken"))
    if not parser.twitter_card:
        issues.append(("minor", "SEO", "Missing twitter:card meta"))
    issues += heading_order_issues(parser)
    issues += image_filename_issues(parser)
    internal = internal_link_count(parser, final_url)
    if internal < 3:
        issues.append(("minor", "SEO",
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
                issues.append(("minor", "SEO",
                               f"Duplicate {label} on {len(paths)} pages "
                               f"({', '.join(paths[:4])}): \"{value[:60]}\""))
    for p in pages:
        if (p.get("path") or "/") != "/" and p.get("inbound") == 0:
            issues.append(("info", "SEO",
                           f"Possible orphan page (no inbound internal links "
                           f"found in crawl): {p.get('path') or p['url']}"))
        if p.get("internal_links") is not None and p["internal_links"] < 2 \
                and (p.get("path") or "/") != "/":
            issues.append(("minor", "SEO",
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
            issues.append(("minor", "SEO", "No BreadcrumbList schema"))

    # --- SEO basics (incl. heading order, image filenames, internal links)
    issues.extend(seo_checks(parser, final_url))

    # --- GEO/AEO: AI-crawler readiness + security headers (web only) ---
    if is_web:
        for path, label, sev in [("/robots.txt", "robots.txt", "major"),
                                 ("/sitemap.xml", "sitemap.xml", "major"),
                                 ("/llms.txt", "llms.txt (AI crawler guide)",
                                  "minor")]:
            code = check_link(origin + path)
            info[label] = code
            if code >= 400 or code == 0:
                issues.append((sev, "GEO/AEO",
                               f"Missing {label} at {origin}{path}"))
        headers = homepage.get("headers")
        if headers is None:
            headers = probe_url(final_url)["headers"]
        for header, label in [("strict-transport-security", "HSTS"),
                              ("content-security-policy",
                               "Content-Security-Policy"),
                              ("x-content-type-options",
                               "X-Content-Type-Options")]:
            if header not in headers:
                issues.append(("minor", "Security",
                               f"Missing {label} header"))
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


# ------------------------------------------------------------------ crawl
def crawl_pages(start_url, homepage_parser, max_pages, progress=None):
    """BFS crawl of same-domain pages. Returns (pages, issues)."""
    if max_pages <= 0 or urlparse(start_url).scheme not in ("http", "https"):
        return [], []
    domain = urlparse(start_url).netloc
    seen = {start_url.rstrip("/")}
    queue = []

    def enqueue(from_url, parser):
        for href, _ in parser.links:
            full = urljoin(from_url, href).split("#")[0]
            parsed = urlparse(full)
            if parsed.netloc == domain and parsed.scheme in ("http", "https") \
                    and full.rstrip("/") not in seen \
                    and not re.search(r"\.(pdf|zip|jpe?g|png|gif|svg|mp4|"
                                      r"css|js|xml|txt)$", parsed.path, re.I):
                seen.add(full.rstrip("/"))
                queue.append(full)

    enqueue(start_url, homepage_parser)
    pages, issues = [], []
    inbound = Counter()
    for href, _ in homepage_parser.links:
        inbound[urljoin(start_url, href).split("#")[0].rstrip("/")] += 1
    idx = 0
    while idx < len(queue) and len(pages) < max_pages:
        url = queue[idx]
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
            page_issues.append(("major", "SEO", f"{path} missing <title>"))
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
        issues.extend(page_issues)
        for href, _ in parser.links:
            inbound[urljoin(final_url, href).split("#")[0].rstrip("/")] += 1
        pages.append({"url": final_url, "path": path, "status": status,
                      "load_ms": r["load_ms"], "ttfb_ms": r["ttfb_ms"],
                      "title": parser.clean_title,
                      "meta_description": parser.meta_description,
                      "internal_links": internal_link_count(parser, final_url),
                      "issues": len(page_issues)})
        enqueue(final_url, parser)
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


def run_audit(url, max_pages=10, max_links=25, out_dir=None,
              progress_callback=None):
    """Run a full audit. Used by the CLI and the desktop app.

    progress_callback(message: str, fraction: float|None) is called as
    stages complete. Returns the structured result dict (score, issues,
    issues_by_category, pages, report_paths, ...).
    Raises AuditError with a friendly message for bad/unreachable URLs.
    """
    def progress(message, fraction=None):
        if progress_callback:
            try:
                progress_callback(message, fraction)
            except Exception:
                pass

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
        issues.append(("major", "SEO", "Missing <title>"))
    if not parser.meta_description:
        issues.append(("minor", "SEO", "Missing meta description"))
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
                      "inbound": 1}
    issues.extend(cross_page_checks([homepage_entry] + pages))

    extras = playwright_extras(final_url, out_dir) if is_web else None
    if extras and extras.get("console_errors"):
        for e in extras["console_errors"][:5]:
            issues.append(("major", "Bugs", f"Console error: {e[:160]}"))

    score, per_category = score_issues(issues)
    issue_dicts = [{"severity": s, "category": c, "message": m}
                   for s, c, m in issues]
    by_category = {cat: [i for i in issue_dicts if i["category"] == cat]
                   for cat in CATEGORIES}
    for i in issue_dicts:  # safety: never drop an unknown category
        if i["category"] not in by_category:
            by_category[i["category"]] = [i]

    result = {
        "version": VERSION,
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
        "browser": extras, "mobile": mobile,
        "pages": pages, "pages_crawled": pages, "deep": deep,
        "audited_at": datetime.now(timezone.utc).isoformat(),
    }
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
        lines += [f"- {_SEV_ICON.get(i['severity'], '')} "
                  f"**{i['severity']}** — {i['message']}" for i in items]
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
    lines.append(f"_Generated by AI QA Agent v{VERSION}_")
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
    icons = {"Bugs": "🐞", "SEO": "🔎", "GEO/AEO": "✨", "Fonts": "🔤",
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
        rows = "".join(
            f"<div class='issue'><span class='pill {i['severity']}'>"
            f"{i['severity'].upper()}</span><span>"
            f"{html.escape(i['message'])}</span></div>" for i in items)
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
{sections}{pages_html}
<footer>Generated by AI QA Agent v{VERSION} · Liquid Glass report</footer>
</div></body></html>"""

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="AI QA Agent — audit a website")
    ap.add_argument("url")
    ap.add_argument("--out", default=None,
                    help="Output folder (default: reports/<domain>)")
    ap.add_argument("--max-links", type=int, default=25)
    ap.add_argument("--max-pages", type=int, default=10,
                    help="Same-domain pages to crawl (0 = homepage only)")
    args = ap.parse_args(argv)
    domain = urlparse(args.url if "://" in args.url
                      else "https://" + args.url).netloc
    out = args.out or f"reports/{domain}"
    try:
        r = audit(args.url, out, args.max_links, args.max_pages)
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

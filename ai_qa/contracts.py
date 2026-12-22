"""Shared contracts: presets, lifecycle, fingerprints, manual tasks.

Blueprint mapping: packages/contracts + packages/findings (identity part).
Pure stdlib, no imports from auditor (avoids cycles).
"""
import hashlib
import re
from urllib.parse import urlparse

SCHEMA_VERSION = "2.0"
RULES_VERSION = "1"

LIFECYCLE = ("candidate", "confirmed", "intermittent", "resolved",
             "accepted", "inconclusive")

PRESETS = {
    "Quick": {"max_pages": 3, "max_links": 10,
              "description": "Homepage + up to 3 inner pages, fast pass"},
    "Standard": {"max_pages": 10, "max_links": 25,
                 "description": "Homepage + up to 10 inner pages (default)"},
    "Deep": {"max_pages": 25, "max_links": 50,
             "description": "Wider crawl for larger sites"},
    "Custom": {"max_pages": 10, "max_links": 25,
               "description": "Your own page/link limits"},
}


def resolve_preset(name=None, max_pages=None, max_links=None):
    """Return (preset_name, max_pages, max_links). Explicit limits win."""
    key = None
    for k in PRESETS:
        if name and k.lower() == str(name).strip().lower():
            key = k
    if key is None:
        key = "Custom" if (max_pages is not None or max_links is not None) \
            else "Standard"
    base = PRESETS[key]
    return (key,
            base["max_pages"] if max_pages is None else int(max_pages),
            base["max_links"] if max_links is None else int(max_links))


def normalize_route(url):
    """Stable route identity: scheme/host lower, no fragment/query noise
    except meaningful params kept sorted; trailing slash normalised."""
    try:
        p = urlparse(url or "")
    except Exception:
        return (url or "").strip().lower()
    path = re.sub(r"/{2,}", "/", p.path or "/")
    if len(path) > 1:
        path = path.rstrip("/")
    query = ""
    if p.query:
        pairs = sorted(x for x in p.query.split("&") if x and
                       not x.split("=")[0].lower().startswith(
                           ("utm_", "fbclid", "gclid")))
        query = "&".join(pairs)
    host = (p.netloc or "").lower()
    return f"{host}{path}" + (f"?{query}" if query else "")


def element_identity(issue):
    loc = issue.get("location") or {}
    bits = [loc.get("element", ""), loc.get("selector", ""),
            loc.get("attribute", ""), str(loc.get("value", ""))[:120]]
    ident = "|".join(b for b in bits if b)
    if not ident:
        # Fall back to a normalised message (numbers/urls stripped) so the
        # same defect fingerprints identically across runs.
        msg = issue.get("message", "")
        msg = re.sub(r"https?://\S+", "", msg)
        msg = re.sub(r"\d+", "#", msg)
        ident = re.sub(r"\s+", " ", msg).strip().lower()[:160]
    return ident


def fingerprint(issue):
    """rule id + normalized route + stable element identity (blueprint §6)."""
    raw = "|".join([issue.get("ruleId") or issue.get("category", ""),
                    normalize_route(issue.get("page_url", "")),
                    element_identity(issue)])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


MANUAL_REVIEW_TASKS = [
    {"id": "MANUAL-001", "area": "Accessibility",
     "task": "Keyboard-only traversal: every interactive element reachable, "
             "visible focus, logical order (WCAG 2.1.1, 2.4.7)",
     "reason": "Needs a real browser + human judgement"},
    {"id": "MANUAL-002", "area": "Accessibility",
     "task": "Screen-reader pass on key pages (headings, landmarks, "
             "form errors announced)",
     "reason": "Automation cannot establish comprehension"},
    {"id": "MANUAL-003", "area": "Accessibility",
     "task": "Rendered colour contrast incl. text over images/gradients "
             "(WCAG 1.4.3)",
     "reason": "Static audit only computes inline-style contrast"},
    {"id": "MANUAL-004", "area": "Functional QA",
     "task": "Configured journeys (search, filters, login, cart/checkout) "
             "with test data in a test environment",
     "reason": "Read-only default; journeys are roadmap (Phase 4)"},
    {"id": "MANUAL-005", "area": "Performance",
     "task": "Core Web Vitals lab + field data (LCP/CLS/INP) via "
             "PageSpeed Insights / Search Console",
     "reason": "Static audit flags risks; it does not measure CWV"},
    {"id": "MANUAL-006", "area": "Visual QA",
     "task": "Visual baseline comparison at mobile/tablet/desktop "
             "viewports with approved screenshots",
     "reason": "Needs browser rendering + human approval (Phase 4)"},
]

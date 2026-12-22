"""Rule registry (blueprint §6/§20): every rule has an ID, version,
category, severity rationale and applicability. Findings are classified
deterministically from category + message patterns.
"""
from .contracts import RULES_VERSION

# id, category, title, severity rationale, applicability, patterns, wcag
_RULE_DEFS = [
    ("NAV-001", "Bugs", "Broken destination link",
     "Dead ends break journeys and waste crawl budget", "all pages",
     ("broken link", "returned http 4", "returned http 5"), ""),
    ("NAV-002", "Bugs", "Broken fragment/anchor target",
     "In-page navigation silently does nothing", "pages with # links",
     ("broken anchor", "no element with id"), ""),
    ("BUG-001", "Bugs", "Broken asset (JS/CSS/image)",
     "Missing assets break layout/function", "all pages",
     ("broken asset", "asset returned", "failed to load"), ""),
    ("BUG-002", "Bugs", "Duplicate element ID",
     "Invalid HTML; anchors/scripts target the wrong element", "all pages",
     ("duplicate id",), "4.1.1"),
    ("BUG-003", "Bugs", "Mixed content",
     "Browsers block/warn on http assets on https pages", "https pages",
     ("mixed content",), ""),
    ("BUG-004", "Bugs", "Form has no submit control",
     "Users may be unable to submit", "pages with forms",
     ("no submit",), "3.3.1"),
    ("BUG-005", "Bugs", "JavaScript console error",
     "Runtime errors break features silently", "browser-rendered pages",
     ("console error",), ""),
    ("BUG-006", "Bugs", "Inline JS/CSS syntax problem",
     "Broken code blocks execution/styling", "pages with inline code",
     ("syntax error", "unbalanced", "brace"), ""),
    ("BUG-007", "Bugs", "Missing lang/charset declaration",
     "Encoding/screen-reader language ambiguity", "all pages",
     ("missing lang", "no lang", "charset"), "3.1.1"),
    ("SEO-001", "SEO", "Missing/weak title",
     "Title is the strongest on-page relevance signal", "all pages",
     ("missing <title>", "title is", "title too", "duplicate title"), ""),
    ("SEO-002", "SEO", "Missing/weak meta description",
     "Controls search snippet click-through", "all pages",
     ("meta description", "duplicate meta"), ""),
    ("SEO-003", "SEO", "Canonical problem",
     "Wrong canonical splits ranking signals", "all pages",
     ("canonical",), ""),
    ("SEO-004", "SEO", "Indexability directive",
     "noindex/nofollow can remove pages from search", "all pages",
     ("noindex", "nofollow", "robots meta"), ""),
    ("SEO-005", "SEO", "robots.txt problem",
     "Blocking rules can deindex the site", "web sites",
     ("robots.txt", "disallow"), ""),
    ("SEO-006", "SEO", "Sitemap problem",
     "Sitemap guides discovery of important URLs", "web sites",
     ("sitemap",), ""),
    ("SEO-007", "SEO", "Redirect chain / host variant",
     "Chains waste crawl budget and slow users", "web sites",
     ("redirect chain", "redirects (", "host variants"), ""),
    ("SEO-008", "SEO", "URL structure",
     "Readable URLs help users and crawlers", "all pages",
     ("url is", "url contains", "long url", "underscore"), ""),
    ("SEO-009", "SEO", "Heading structure",
     "Headings convey document outline", "all pages",
     ("heading", "h1"), "1.3.1"),
    ("SEO-010", "SEO", "Internal linking / orphan page",
     "Orphans are hard to discover and rank", "crawled sites",
     ("orphan", "internal link", "crawl depth", "trailing-slash",
      "trailing slash"), ""),
    ("SEO-011", "SEO", "Generic anchor text",
     "'Click here' gives no relevance/context", "pages with links",
     ("anchor text", "generic anchor"), "2.4.4"),
    ("SEO-012", "SEO", "Open Graph / Twitter cards",
     "Controls social sharing appearance", "all pages",
     ("open graph", "og:", "twitter"), ""),
    ("SEO-013", "SEO", "hreflang problem",
     "Wrong hreflang serves wrong language/region", "multilingual sites",
     ("hreflang",), ""),
    ("GEO-001", "GEO/AEO", "Structured data problem",
     "Schema enables rich results/AI answers", "all pages",
     ("json-ld", "schema", "structured data"), ""),
    ("GEO-002", "GEO/AEO", "AI-search readiness",
     "Entity/FAQ/llms.txt help AI citation", "all pages",
     ("llms.txt", "faqpage", "question-style", "entity"), ""),
    ("FONT-001", "Fonts", "Font loading / FOIT risk",
     "Invisible text hurts UX and LCP", "pages with webfonts",
     ("font-display", "foit", "font"), ""),
    ("PERF-001", "Performance", "Slow HTML / TTFB",
     "Slow first byte delays everything", "web sites",
     ("took", "ttfb", "load time"), ""),
    ("PERF-002", "Performance", "Page weight / requests",
     "Heavy pages load slowly on mobile networks", "all pages",
     ("page weight", "requests", "dom"), ""),
    ("PERF-003", "Performance", "Oversized / unoptimised image",
     "Images dominate page weight", "pages with images",
     ("oversized", "image is", "lazy", "dimensions"), ""),
    ("PERF-004", "Performance", "Render-blocking resource",
     "Blocks first paint", "all pages",
     ("render-blocking", "unminified"), ""),
    ("PERF-005", "Performance", "Compression / cache headers",
     "Repeat visits and transfer size", "web sites",
     ("compression", "gzip", "cache"), ""),
    ("MOB-001", "Mobile", "Viewport problem",
     "Without viewport mobile rendering breaks", "all pages",
     ("viewport", "pinch-zoom"), "1.4.10"),
    ("MOB-002", "Mobile", "Fixed width / tiny font / no media queries",
     "Horizontal scroll and unreadable text on phones", "all pages",
     ("fixed width", "under 12px", "@media", "font-size"), "1.4.4"),
    ("A11Y-001", "Accessibility", "Image missing alt text",
     "Screen readers cannot describe the image", "pages with images",
     ("alt text", "missing alt"), "1.1.1"),
    ("A11Y-002", "Accessibility", "Control has no accessible name",
     "Assistive tech announces only 'button/link'", "all pages",
     ("no visible text", "no text", "accessible name"), "4.1.2"),
    ("A11Y-003", "Accessibility", "Form input without label",
     "Users/AT cannot tell what to enter", "pages with forms",
     ("no associated label", "unlabelled", "label"), "3.3.2"),
    ("A11Y-004", "Accessibility", "Inline contrast too low",
     "Low contrast text is unreadable for many users", "inline styles",
     ("contrast",), "1.4.3"),
    ("A11Y-005", "Accessibility", "Touch target too small (hint)",
     "Small targets are hard to tap", "inline styles",
     ("touch target",), "2.5.8"),
    ("SEC-001", "Security", "Not served over HTTPS",
     "Traffic can be intercepted/modified", "web sites",
     ("not served over https", "password over http"), ""),
    ("SEC-002", "Security", "Missing security header",
     "Defence-in-depth against XSS/clickjacking/MIME sniffing",
     "web sites",
     ("hsts", "content-security-policy", "x-content-type", "header"), ""),
    ("PLAT-001", "Bugs", "Platform pack finding",
     "Platform-specific correctness (Shopify/WP/static/SPA)",
     "detected platform", ("shopify", "wordpress", "php warning",
                            "spa", "static site", "custom 404"), ""),
]

RULES = {}
for rid, cat, title, rationale, applicability, patterns, wcag in _RULE_DEFS:
    RULES[rid] = {"id": rid, "version": RULES_VERSION, "category": cat,
                  "title": title, "severity_rationale": rationale,
                  "applicability": applicability, "patterns": patterns,
                  "wcag": wcag}

_CATEGORY_FALLBACK = {"Bugs": "BUG-001", "SEO": "SEO-001",
                      "GEO/AEO": "GEO-001", "Fonts": "FONT-001",
                      "Performance": "PERF-002", "Mobile": "MOB-002",
                      "Accessibility": "A11Y-002", "Security": "SEC-002"}


def classify(issue):
    """Attach ruleId/ruleVersion/status/confidence/expected/observed/steps.

    Deterministic: info findings and heuristic hints are 'candidate'
    (suspected), measured failures are 'confirmed'. Never upgrades an
    unsupported check to passed — classification only labels findings.
    """
    msg = (issue.get("message") or "").lower()
    cat = issue.get("category", "")
    rule = None
    for r in RULES.values():
        if r["category"] == cat and any(p in msg for p in r["patterns"]):
            rule = r
            break
    if rule is None:
        for r in RULES.values():
            if any(p in msg for p in r["patterns"]):
                rule = r
                break
    if rule is None:
        rule = RULES[_CATEGORY_FALLBACK.get(cat, "BUG-001")]
    sev = issue.get("severity", "minor")
    heuristic = any(k in msg for k in ("hint", "may ", "possible",
                                       "bot-protected", "verify manually",
                                       "sampled", "estimate"))
    status = "candidate" if (sev == "info" or heuristic) else "confirmed"
    confidence = ("low" if sev == "info" else
                  "medium" if heuristic else "high")
    out = dict(issue)
    out.update({
        "ruleId": rule["id"], "ruleVersion": rule["version"],
        "rule_title": rule["title"],
        "severity_rationale": rule["severity_rationale"],
        "status": issue.get("status") or status,
        "confidence": confidence,
        "confidence_rationale": (
            "Deterministic assertion on fetched HTML/headers"
            if confidence == "high" else
            "Heuristic/sampled evidence — verify before acting"
            if confidence == "medium" else
            "Informational observation, not a verified failure"),
        "expected": issue.get("expected") or
        f"{rule['title']}: check passes ({rule['applicability']})",
        "observed": issue.get("observed") or issue.get("message", ""),
        "reproduction_steps": issue.get("reproduction_steps") or [
            f"Open {issue.get('page_url') or 'the audited page'}",
            "Inspect the exact location/code snippet in this finding",
            "Re-run the audit (recheck) after fixing to verify"],
        "browser": issue.get("browser") or "static-http",
        "viewport": issue.get("viewport") or
        "not rendered (static HTTP audit)",
    })
    if rule["wcag"]:
        out["wcag"] = rule["wcag"]
    return out


def rules_by_category():
    out = {}
    for r in RULES.values():
        out.setdefault(r["category"], []).append(r["id"])
    return out

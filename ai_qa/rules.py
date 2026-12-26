"""Rule registry (blueprint §6/§20): every rule has an ID, version,
category, severity rationale and applicability. Findings are classified
deterministically from category + message patterns.
"""
import re

from .contracts import RULES_VERSION

# Forbidden product scope (AGENTS.md section 5): SEO/GEO/font marketing
# audits are a separate product. Legacy engine versions relabelled some
# of these findings "Bugs"/"Accessibility", so category alone is not
# enough — the message patterns below catch the relabelled ones. Every
# score/persist/export path filters through is_legacy_issue BEFORE the
# finding can be scored, stored, or written to a report file.
FORBIDDEN_CATEGORIES = frozenset({"SEO", "GEO/AEO", "GEO", "AEO",
                                  "Fonts", "Font"})
FORBIDDEN_RULE_PREFIXES = ("SEO-", "GEO-", "FONT-")

_LEGACY_MESSAGE_RE = re.compile(
    r"(?i)("
    r"missing (canonical|meta description|og:|twitter:card|favicon|"
    r"robots\.txt|sitemap|llms\.txt|json-ld|structured data)"
    r"|no (json-ld|structured data|faqpage|breadcrumb|favicon|"
    r"question-style|hreflang|sitemap)"
    r"|canonical (url|tag|points|link|host)|points to a different url"
    r"|robots (noindex|nofollow|meta)|noindex|nofollow"
    r"|meta description (length|missing)|title length \d+ chars"
    r"|missing og:|twitter:card|open graph"
    r"|json-ld|structured data|schema missing|missing required field"
    r"|(organization|website|faqpage|breadcrumb) schema"
    r"|robots\.txt|sitemap\.xml|sitemap url|llms\.txt"
    r"|question-style headings|answer[- ]engine|ai crawler"
    r"|hreflang|generic filenames|image search"
    r"|internal link\(s\) on homepage|weak internal linking"
    r"|duplicate (title|meta description) on|orphan page"
    r"|deep page:.*clicks|trailing-slash duplicate"
    r"|url structure:|host variants serve|duplicate-content"
    r"|font (families|weights|file|files|display)|font-display"
    r"|webfonts?|google fonts|@font-face|foit|display=swap"
    r"|fonts? (loaded|used but none preloaded)"
    r")")


def is_legacy_issue(issue):
    """True for out-of-scope SEO/GEO/font findings, however labelled.

    Accepts an issue dict or a (severity, category, message) tuple.
    """
    if isinstance(issue, dict):
        category = issue.get("category", "")
        message = issue.get("message", "")
        rule = str(issue.get("ruleId") or issue.get("rule_id") or "")
        if issue.get("out_of_scope"):
            return True
    elif isinstance(issue, (list, tuple)) and len(issue) >= 3:
        category, message, rule = issue[1], issue[2], ""
    else:
        return False
    if category in FORBIDDEN_CATEGORIES:
        return True
    if rule.startswith(FORBIDDEN_RULE_PREFIXES):
        return True
    return bool(_LEGACY_MESSAGE_RE.search(str(message or "")))


def filter_legacy_issues(issues):
    """Drop out-of-scope findings; keep debugging findings in order."""
    return [i for i in (issues or []) if not is_legacy_issue(i)]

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
    ("A11Y-006", "Accessibility", "Heading structure",
     "Headings convey document outline to assistive tech", "all pages",
     ("heading", "h1"), "1.3.1"),
    ("A11Y-007", "Accessibility", "Generic anchor text",
     "Link purpose must be clear out of context", "pages with links",
     ("anchor text", "generic anchor"), "2.4.4"),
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
    ("MOB-002", "Mobile", "Fixed width / tiny text / no media queries",
     "Horizontal scroll and unreadable text on phones", "all pages",
     ("fixed width", "under 12px", "@media"), "1.4.4"),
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

_CATEGORY_FALLBACK = {"Bugs": "BUG-001",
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
    if is_legacy_issue(issue):
        # Outside Anexo debugging scope: never assign a debug rule.
        # Score/persist/export paths drop these before they can be
        # scored, stored, or written to a report file.
        out = dict(issue)
        out.update({"ruleId": None, "ruleVersion": RULES_VERSION,
                    "out_of_scope": True,
                    "status": issue.get("status") or "candidate"})
        return out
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

"""Coverage & scoring (blueprint §20): checked/passed/failed/
skipped/inconclusive per category. Unsupported checks are listed as
skipped with a reason and excluded from denominators — never passed.
"""
from .rules import filter_legacy_issues, rules_by_category

CATEGORIES = ("Bugs", "Performance", "Mobile", "Accessibility",
              "Security")


def skipped_checks(browser_extras=None, platform=""):
    skipped = [
        {"check": "Configured user journeys (search/login/cart/checkout)",
         "category": "Bugs",
         "reason": "Roadmap Phase 4 — needs test config + test data; "
                   "read-only default"},
        {"check": "Core Web Vitals LCP/CLS/INP (lab + field)",
         "category": "Performance",
         "reason": "Needs real-browser/field data (PageSpeed/GSC "
                   "connector roadmap); static risks reported instead"},
        {"check": "Keyboard traversal + visible focus",
         "category": "Accessibility",
         "reason": "Manual-review task MANUAL-001"},
        {"check": "Rendered contrast (text over images/gradients)",
         "category": "Accessibility",
         "reason": "Only inline-style contrast computed statically"},
        {"check": "Visual baseline comparison",
         "category": "Mobile",
         "reason": "Roadmap Phase 4 — needs approved screenshots"},
    ]
    if not browser_extras:
        skipped.append(
            {"check": "Browser console errors + screenshot (Playwright)",
             "category": "Bugs",
             "reason": "Playwright browser not available in this "
                       "installation — marked skipped, not passed"})
    return skipped


def build_coverage(issues, pages=None, browser_extras=None,
                   platform="", links_checked=0, links_total=0):
    issues = [i for i in filter_legacy_issues(issues)
              if i.get("category") in CATEGORIES]
    by_cat_rules = rules_by_category()
    failed_rules = {}
    for i in issues:
        if i.get("severity") != "info":
            failed_rules.setdefault(i.get("category", ""), set()).add(
                i.get("ruleId", ""))
    skipped = skipped_checks(browser_extras, platform)
    categories = {}
    for cat in CATEGORIES:
        checked = len(by_cat_rules.get(cat, []))
        failed = len(failed_rules.get(cat, set()) & set(
            by_cat_rules.get(cat, []))) or len(failed_rules.get(cat, set()))
        failed = min(failed, checked) if checked else failed
        cat_skipped = [s for s in skipped if s["category"] == cat]
        categories[cat] = {
            "checked": checked,
            "passed": max(0, checked - failed),
            "failed": failed,
            "skipped": len(cat_skipped),
            "inconclusive": sum(1 for i in issues
                                if i.get("category") == cat
                                and i.get("status") == "inconclusive"),
            "findings": sum(1 for i in issues
                            if i.get("category") == cat),
        }
    severe = [i for i in issues if i.get("severity") == "critical"
              and i.get("status") == "confirmed"]
    return {
        "categories": categories,
        "pages_crawled": 1 + len(pages or []),
        "inner_pages": len(pages or []),
        "links_checked": links_checked,
        "links_discovered": links_total,
        "browsers": (["chromium (Playwright)"] if browser_extras
                     else []),
        "viewports": (["desktop (Playwright default)"]
                      if browser_extras else []),
        "rendering": ("Playwright browser + static HTTP"
                      if browser_extras else
                      "Static HTTP/HTML only — no browser rendering; "
                      "mobile checks are markup/CSS based"),
        "skipped_checks": skipped,
        "severe_confirmed_failures": len(severe),
        "scoring_note": "Category scores show checked/passed/failed/"
                        "skipped; skipped checks are excluded from "
                        "denominators and never counted as passed. "
                        "Severe confirmed failures are shown "
                        "independently of the aggregate score.",
    }

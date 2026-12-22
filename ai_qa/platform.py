"""Deterministic platform detection + static platform packs (blueprint
§7 Shopify/WordPress/Static/SPA, Phase 5 foundations). Read-only.
Journey/cart/checkout tests need test config -> roadmap, never faked.
"""
import re
from urllib.parse import urljoin, urlparse


def _issue(sev, cat, msg, **detail):
    return (sev, cat, msg, detail)


def detect_platform(parser, html_text="", headers=None, final_url=""):
    """Return {platform, confidence, evidence[]} from markup/headers."""
    text = (html_text or "").lower()
    headers = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    evidence = []
    scores = {"Shopify": 0, "WordPress": 0, "SPA": 0, "Static HTML": 0}
    if "cdn.shopify.com" in text or "shopify" in text and \
            ("/cart" in text or "myshopify" in text):
        scores["Shopify"] += 3
        evidence.append("Shopify CDN/markup markers in HTML")
    if headers.get("x-shopify-stage") or "shopify" in \
            headers.get("powered-by", "").lower():
        scores["Shopify"] += 3
        evidence.append("Shopify response header")
    if "/wp-content/" in text or "/wp-includes/" in text:
        scores["WordPress"] += 3
        evidence.append("wp-content/wp-includes asset paths")
    gen = ""
    for rec in getattr(parser, "meta_records", []):
        if rec.get("name") == "generator":
            gen = rec.get("content", "")
    if "wordpress" in gen.lower():
        scores["WordPress"] += 3
        evidence.append(f"generator meta: {gen}")
    root_ids = [i for i in getattr(parser, "ids", [])
                if i in ("root", "app", "__next", "__nuxt")]
    bundles = [s for s in getattr(parser, "scripts", [])
               if re.search(r"(main|app|index|chunk)[\.\-][\w\-]+\.js",
                            s or "")]
    visible = len(re.sub(r"<[^>]+>", " ", html_text or "").split())
    if root_ids and bundles:
        scores["SPA"] += 3
        evidence.append(f"SPA root element #{root_ids[0]} + JS bundle")
    if root_ids and visible < 60:
        scores["SPA"] += 2
        evidence.append(f"Server HTML nearly empty ({visible} words) — "
                        "content renders client-side")
    if max(scores.values()) == 0:
        scores["Static HTML"] = 1
        evidence.append("No CMS/SPA markers; treated as static HTML")
    platform = max(scores, key=lambda k: scores[k])
    conf = "high" if scores[platform] >= 3 else "medium"
    return {"platform": platform, "confidence": conf,
            "evidence": evidence, "scores": scores,
            "generator": gen}


def platform_checks(parser, html_text, final_url, detection):
    """Static, read-only platform checks. Returns issue tuples with
    detail dicts (auditor wraps them)."""
    issues = []
    platform = detection["platform"]
    text = html_text or ""
    low = text.lower()
    links = [h for h, _ in getattr(parser, "links", [])]
    if platform == "Shopify":
        has_product_schema = '"@type": "product"' in low.replace(
            " ", "") or '"@type":"product"' in low.replace(" ", "")
        if "/products/" in (final_url or "") and not has_product_schema:
            issues.append(_issue(
                "minor", "SEO",
                "Shopify product page has no Product structured data - "
                "price/availability rich results may be missing",
                page_url=final_url))
        if not any("/cart" in h for h in links):
            issues.append(_issue(
                "info", "Bugs",
                "Shopify: no /cart link found on this page - verify cart "
                "is reachable (journey test needs test config, roadmap)",
                page_url=final_url))
        if "/products/" in (final_url or "") and \
                'name="id"' not in low and "variant" not in low:
            issues.append(_issue(
                "info", "Bugs",
                "Shopify product page: no variant selector detected "
                "statically - verify variant/price update in browser",
                page_url=final_url))
    elif platform == "WordPress":
        for pat in ("warning:", "fatal error", "parse error",
                    "notice: undefined"):
            if pat in low:
                issues.append(_issue(
                    "major", "Bugs",
                    f"WordPress: visible PHP warning/error text on page "
                    f"('{pat}') - disable display_errors in production",
                    page_url=final_url,
                    evidence={"pattern": pat}))
                break
        if detection.get("generator"):
            issues.append(_issue(
                "info", "Security",
                f"WordPress version exposed via generator meta "
                f"('{detection['generator']}') - consider removing it",
                page_url=final_url))
        if "?p=" in (final_url or "") or "?page_id=" in (final_url or ""):
            issues.append(_issue(
                "minor", "SEO",
                "WordPress plain permalink (?p=) in URL - switch to "
                "post-name permalinks for readable URLs",
                page_url=final_url))
    elif platform == "SPA":
        issues.append(_issue(
            "info", "SEO",
            "SPA detected: server HTML may be near-empty, so crawlers/AI "
            "that do not render JS see little content - consider SSR/"
            "prerendering for key pages (verify rendered vs server HTML)",
            page_url=final_url,
            evidence={"platform_evidence": detection["evidence"]}))
    else:  # Static HTML
        nested = urlparse(final_url or "").path.count("/") > 1
        if nested:
            rel = [u for tag, u in getattr(parser, "resource_urls", [])
                   if u and not u.startswith(("/", "http", "data:", "#"))]
            if rel:
                issues.append(_issue(
                    "info", "Bugs",
                    f"Static site nested page uses {len(rel)} relative "
                    f"asset path(s) (e.g. {rel[0]}) - verify they resolve "
                    "from this depth",
                    page_url=final_url,
                    evidence={"relative_assets": rel[:5]}))
        if not getattr(parser, "favicon", False):
            issues.append(_issue(
                "info", "Bugs",
                "Static site: no favicon link found - browsers will "
                "request /favicon.ico and may 404",
                page_url=final_url))
    return issues

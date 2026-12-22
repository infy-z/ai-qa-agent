"""Offline tests for v0.6 deep technical detail + contact."""
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auditor  # noqa: E402
import glass_app  # noqa: E402


def page(body="", head=""):
    return auditor.parse_html(
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>A Reasonable Test Page Title Here</title>{head}</head>"
        f"<body>{body}</body></html>")


class DeepDetailTests(unittest.TestCase):
    def test_enrich_broken_anchor_exact_location(self):
        parser = page(body="<a href='#pricing'>Pricing</a>")
        raw = auditor.bug_checks(parser, "https://example.com/")[0]
        i = auditor.enrich_issue(raw, 1, "https://example.com/", parser)
        self.assertEqual(i["id"], "QA-001")
        self.assertEqual(i["page_url"], "https://example.com/")
        self.assertIn("#pricing", i["code_snippet"])
        self.assertEqual(i["location"]["element"], "a")
        self.assertEqual(i["location"]["value"], "#pricing")
        self.assertTrue(i["why_it_matters"])
        self.assertTrue(i["fix_steps"])
        self.assertIn(i["effort"], ("Low", "Medium", "High"))
        self.assertIn("Exact location", auditor.issue_detail_text(i))

    def test_enrich_keeps_old_keys_and_tuple_compat(self):
        raw = auditor.issue("major", "Bugs", "Broken link: https://e.com/x "
                            "-> HTTP 404", evidence={"http_status": 404})
        sev, cat, msg = raw  # old 3-tuple unpacking still works
        self.assertEqual((sev, cat), ("major", "Bugs"))
        i = auditor.enrich_issue(raw, 2, "https://e.com/")
        for key in ("severity", "category", "message", "title",
                    "page_url", "location", "code_snippet", "evidence",
                    "why_it_matters", "fix_steps", "effort", "impact"):
            self.assertIn(key, i)
        self.assertEqual(i["evidence"]["http_status"], 404)

    def test_canonical_mismatch_detail(self):
        parser = page(head="<link rel='canonical' "
                           "href='https://example.com/other'>")
        issues = auditor.technical_seo_checks(parser,
                                              "https://example.com/page")
        canon = [i for i in issues if "Canonical points" in i[2]]
        self.assertEqual(len(canon), 1)
        self.assertIn("canonical", canon[0].detail["code_snippet"])
        self.assertEqual(canon[0].detail["evidence"]["canonical"],
                         "https://example.com/other")

    def test_canonical_self_reference_clean(self):
        parser = page(head="<link rel='canonical' "
                           "href='https://example.com/page'>")
        issues = auditor.technical_seo_checks(parser,
                                              "https://example.com/page")
        self.assertNotIn("Canonical points",
                         " | ".join(m for _, _, m in issues))

    def test_robots_nofollow_and_hreflang(self):
        parser = page(head="<meta name='robots' "
                           "content='index, nofollow'>"
                           "<link rel='alternate' hreflang='hi' "
                           "href='https://example.com/hi'>")
        msgs = " | ".join(m for _, _, m in
                          auditor.technical_seo_checks(
                              parser, "https://example.com/"))
        self.assertIn("nofollow", msgs)
        self.assertIn("x-default", msgs)

    def test_generic_anchor_text(self):
        parser = page(body="<a href='/pricing'>click here</a>"
                           "<a href='/about'>About our team</a>")
        issues = auditor.anchor_text_issues(parser, "https://e.com/")
        self.assertEqual(len(issues), 1)
        self.assertIn("/pricing", issues[0][2])
        self.assertIn("click here", issues[0].detail["code_snippet"])

    def test_url_structure(self):
        issues = auditor.url_structure_issues(
            ["https://e.com/About_Us_Page", "https://e.com/clean-path",
             "https://e.com/search?a=1&b=2&c=3"])
        msgs = " | ".join(m for _, _, m in issues)
        self.assertIn("underscores", msgs)
        self.assertIn("uppercase", msgs)
        self.assertIn("query parameters", msgs)
        self.assertNotIn("clean-path", msgs)

    def test_schema_required_fields(self):
        parser = page(head='<script type="application/ld+json">'
                           '{"@type":"Product","name":"Shoes"}</script>'
                           '<script type="application/ld+json">'
                           '{"@type":"Organization","name":"Acme",'
                           '"url":"https://e.com"}</script>')
        issues = auditor.structured_data_issues(parser, "https://e.com/")
        self.assertEqual(len(issues), 1)
        self.assertIn("offers", issues[0][2])
        self.assertEqual(issues[0].detail["evidence"]["schema_type"],
                         "Product")

    def test_cross_page_depth_and_trailing_slash(self):
        pages = [
            {"url": "https://e.com/a", "path": "/a", "title": "A",
             "meta_description": "a", "internal_links": 3, "inbound": 1,
             "depth": 1},
            {"url": "https://e.com/a/", "path": "/a/", "title": "A2",
             "meta_description": "a2", "internal_links": 3, "inbound": 1,
             "depth": 4},
        ]
        msgs = " | ".join(m for _, _, m in
                          auditor.cross_page_checks(pages))
        self.assertIn("Trailing-slash", msgs)
        self.assertIn("Deep page", msgs)


class ContactTests(unittest.TestCase):
    def test_contact_links_encoded_and_prefilled(self):
        issues = [{"severity": "critical", "category": "SEO",
                   "message": "Homepage has robots noindex"}]
        c = auditor.contact_links("https://shop.example.com/", 42, issues)
        self.assertEqual(c["email"], "zahidmd248@gmail.com")
        self.assertEqual(c["mobile"], "+91 9315102817")
        self.assertEqual(c["tel"], "tel:+919315102817")
        mail = urlparse(c["mailto"])
        self.assertEqual(mail.scheme, "mailto")
        qs = parse_qs(mail.query)
        self.assertIn("shop.example.com", qs["subject"][0])
        self.assertIn("42/100", qs["subject"][0])
        self.assertIn("noindex", qs["body"][0])
        self.assertTrue(c["whatsapp_url"].startswith(
            "https://wa.me/919315102817?text="))
        self.assertIn("shop.example.com",
                      unquote(c["whatsapp_url"]))

    def test_reports_contain_detail_and_contact(self):
        parser = page(body="<a href='#pricing'>Pricing</a>")
        raw = auditor.bug_checks(parser, "https://example.com/")
        issues = [auditor.enrich_issue(r, n, "https://example.com/",
                                       parser)
                  for n, r in enumerate(raw, 1)]
        result = {
            "final_url": "https://example.com/", "title": "Example",
            "score": 70, "status": 200, "load_ms": 500, "ttfb_ms": 300,
            "counts": {"links": 1, "links_checked": 1,
                       "broken_links": 0, "images": 0, "forms": 0,
                       "buttons": 0},
            "issues": issues,
            "issues_by_category": {cat: [i for i in issues
                                         if i["category"] == cat]
                                   for cat in auditor.CATEGORIES},
            "deep": {}, "mobile": None, "pages_crawled": [],
            "contact": auditor.contact_links("https://example.com/",
                                             70, issues),
        }
        md = auditor.render_md(result)
        for needle in ("Exact location", "#pricing", "Why it matters",
                       "Get these bugs fixed", "zahidmd248@gmail.com",
                       "+91 9315102817", "wa.me/919315102817", "₹4,999"):
            self.assertIn(needle, md)
        html_out = auditor.render_html(result)
        for needle in ("Exact location", "Get these bugs fixed",
                       "zahidmd248@gmail.com", "tel:+919315102817",
                       "wa.me/919315102817", "mailto:zahidmd248@gmail.com"):
            self.assertIn(needle, html_out)


class FilterTests(unittest.TestCase):
    def test_filter_issues(self):
        issues = [
            {"severity": "major", "category": "Bugs", "id": "QA-001",
             "message": "Broken link /x", "page_url": "https://e.com/",
             "code_snippet": "<a href='/x'>", "location": {}},
            {"severity": "minor", "category": "SEO", "id": "QA-002",
             "message": "Missing canonical", "page_url": "https://e.com/",
             "code_snippet": "", "location": {}},
        ]
        self.assertEqual(len(glass_app.filter_issues(issues)), 2)
        self.assertEqual(len(glass_app.filter_issues(
            issues, category="SEO")), 1)
        self.assertEqual(len(glass_app.filter_issues(
            issues, severity="Major")), 1)
        self.assertEqual(len(glass_app.filter_issues(
            issues, query="canonical")), 1)
        self.assertEqual(len(glass_app.filter_issues(
            issues, query="nomatch")), 0)


    def test_parse_robots_group_aware(self):
        groups = auditor.parse_robots(
            "User-agent: HTTrack\nDisallow: /\n\n"
            "User-agent: *\nDisallow: /admin/\n")
        self.assertEqual(groups["httrack"], ["/"])
        self.assertEqual(groups["*"], ["/admin/"])


if __name__ == "__main__":
    unittest.main()

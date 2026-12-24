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

    def test_generic_anchor_text(self):
        parser = page(body="<a href='/pricing'>click here</a>"
                           "<a href='/about'>About our team</a>")
        issues = auditor.anchor_text_issues(parser, "https://e.com/")
        self.assertEqual(len(issues), 1)
        self.assertIn("/pricing", issues[0][2])
        self.assertIn("click here", issues[0].detail["code_snippet"])

class ContactTests(unittest.TestCase):
    def test_contact_links_encoded_and_prefilled(self):
        issues = [{"severity": "critical", "category": "Bugs",
                   "message": "Homepage returned HTTP 500"}]
        c = auditor.contact_links("https://shop.example.com/", 42, issues)
        self.assertEqual(c["email"], "zahidmd248@gmail.com")
        self.assertEqual(c["mobile"], "+91 9315102817")
        self.assertEqual(c["tel"], "tel:+919315102817")
        mail = urlparse(c["mailto"])
        self.assertEqual(mail.scheme, "mailto")
        qs = parse_qs(mail.query)
        self.assertIn("shop.example.com", qs["subject"][0])
        self.assertIn("42/100", qs["subject"][0])
        self.assertIn("HTTP 500", qs["body"][0])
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
            {"severity": "minor", "category": "Performance",
             "id": "QA-002", "message": "Slow HTML response",
             "page_url": "https://e.com/",
             "code_snippet": "", "location": {}},
        ]
        self.assertEqual(len(glass_app.filter_issues(issues)), 2)
        self.assertEqual(len(glass_app.filter_issues(
            issues, category="Performance")), 1)
        self.assertEqual(len(glass_app.filter_issues(
            issues, severity="Major")), 1)
        self.assertEqual(len(glass_app.filter_issues(
            issues, query="slow")), 1)
        self.assertEqual(len(glass_app.filter_issues(
            issues, query="nomatch")), 0)

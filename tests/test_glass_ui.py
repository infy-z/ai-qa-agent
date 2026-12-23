"""Offline tests for the Liquid Glass UI helpers + HTML report (v0.5)."""
import unittest

import auditor
import glass_app


def issue(sev, cat="Bugs", msg="Broken link: /x (HTTP 404)"):
    return {"severity": sev, "category": cat, "message": msg}


class GlassHelperTests(unittest.TestCase):
    def test_score_colour_and_label(self):
        self.assertEqual(glass_app.score_colour(95), "#16a34a")
        self.assertEqual(glass_app.score_colour(60), "#d97706")
        self.assertEqual(glass_app.score_colour(20), "#dc2626")
        self.assertEqual(glass_app.score_label(95), "Excellent")
        self.assertEqual(glass_app.score_label(20),
                         "Critical attention needed")

    def test_category_status(self):
        self.assertEqual(glass_app.category_status([])[0], "Clean")
        self.assertEqual(
            glass_app.category_status([issue("info")])[0], "Clean")
        self.assertEqual(
            glass_app.category_status([issue("minor")])[0], "Minor")
        self.assertEqual(
            glass_app.category_status([issue("major")])[0], "Needs fix")
        self.assertEqual(
            glass_app.category_status(
                [issue("minor"), issue("critical")])[0], "Critical")

    def test_fix_hints(self):
        self.assertIn("Fix the URL", glass_app.fix_hint(issue("major")))
        self.assertIn("font-display", glass_app.fix_hint(
            issue("minor", "Fonts", "Missing font-display: swap")))
        self.assertEqual(glass_app.fix_hint(
            issue("minor", "SEO", "Something unusual")), "")

    def test_all_categories_have_meta(self):
        for cat in auditor.CATEGORIES:
            self.assertIn(cat, glass_app.CATEGORY_META)


class GlassReportTests(unittest.TestCase):
    def _result(self):
        return {
            "final_url": "https://example.com", "title": "Example",
            "score": 69, "status": 200, "load_ms": 900, "ttfb_ms": 800,
            "counts": {"links": 3, "links_checked": 2, "broken_links": 1,
                       "images": 4, "forms": 1, "buttons": 2},
            "issues": [issue("major"), issue("minor", "SEO",
                                             "Missing meta description")],
            "issues_by_category": {
                cat: ([issue("major")] if cat == "Bugs" else
                      [issue("minor", "SEO", "Missing meta description")]
                      if cat == "SEO" else [])
                for cat in auditor.CATEGORIES},
            "deep": {"performance": {"page_weight_sampled_bytes": 500000,
                                     "request_estimate": 12,
                                     "dom_elements": 300,
                                     "compression": "gzip"},
                     "fonts": {"services": ["Google Fonts"],
                               "families": ["Inter"]}},
            "mobile": {"viewport": "width=device-width",
                       "media_queries": 3, "fixed_wide_elements": 0},
            "pages_crawled": [{"path": "/about", "status": 200,
                               "load_ms": 500, "issues": 1}],
        }

    def test_html_report_glass_and_complete(self):
        out = auditor.render_html(self._result())
        for needle in ("backdrop-filter:blur", "69", "Needs work",
                       "Bugs", "SEO", "Performance", "Accessibility",
                       "Broken link", "Missing meta description",
                       "Pages crawled", "/about", "Google Fonts",
                       f"AI QA Agent v{auditor.VERSION}"):
            self.assertIn(needle, out)

    def test_html_report_escapes(self):
        r = self._result()
        r["title"] = "<script>alert(1)</script>"
        self.assertNotIn("<script>alert", auditor.render_html(r))


if __name__ == "__main__":
    unittest.main()

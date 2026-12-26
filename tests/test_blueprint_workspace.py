"""v0.7 Blueprint Workspace tests: persistence, lifecycle/recheck,
coverage reporting, platform packs, rule registry, presets, a11y."""
import tempfile
import unittest
from pathlib import Path

import auditor
from ai_qa import (Store, accessibility_checks, build_coverage, classify,
                   compare_issue_sets, detect_platform, fingerprint,
                   platform_checks, resolve_preset)
from ai_qa.rules import RULES


def issue(msg="Broken link: /gone returned HTTP 404",
          page="https://example.com/", sev="major", cat="Bugs"):
    return classify({"severity": sev, "category": cat, "message": msg,
                     "page_url": page,
                     "location": {"element": "a",
                                  "selector": 'a[href="/gone"]',
                                  "attribute": "href", "value": "/gone"},
                     "code_snippet": "", "evidence": {}})


class TestPresetsRules(unittest.TestCase):
    def test_presets(self):
        self.assertEqual(resolve_preset("Quick"), ("Quick", 3, 10))
        self.assertEqual(resolve_preset(None), ("Standard", 10, 25))
        self.assertEqual(resolve_preset("Custom", 5, 7),
                         ("Custom", 5, 7))
        self.assertEqual(resolve_preset("deep")[0], "Deep")

    def test_rule_registry_fields(self):
        for r in RULES.values():
            self.assertTrue(r["id"] and r["version"] and
                            r["severity_rationale"] and
                            r["applicability"])
        i = issue()
        self.assertEqual(i["ruleId"], "NAV-001")
        self.assertEqual(i["status"], "confirmed")
        self.assertTrue(i["expected"] and i["observed"] and
                        i["reproduction_steps"])

    def test_no_marketing_audit_rules(self):
        cats = {r["category"] for r in RULES.values()}
        self.assertTrue(cats.isdisjoint({"SEO", "GEO/AEO", "Fonts"}))
        self.assertFalse(any(r.startswith(("SEO-", "GEO-", "FONT-"))
                             for r in RULES))
        legacy = classify({"severity": "minor", "category": "SEO",
                           "message": "Missing meta description"})
        self.assertTrue(legacy["out_of_scope"])
        self.assertIsNone(legacy["ruleId"])

    def test_info_is_candidate_not_confirmed(self):
        i = issue("Bot-protected page (HTTP 403) - verify manually",
                  sev="info", cat="Bugs")
        self.assertEqual(i["status"], "candidate")

    def test_fingerprint_stable(self):
        self.assertEqual(fingerprint(issue()), fingerprint(issue()))
        self.assertNotEqual(
            fingerprint(issue()),
            fingerprint(issue(page="https://example.com/about")))


class TestPersistenceLifecycle(unittest.TestCase):
    def _store(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Store(Path(tmp.name) / "ws.db")

    def _result(self, issues, pages=None):
        return {"final_url": "https://example.com/", "score": 90,
                "issues": issues, "pages": pages or [],
                "audited_at": "2026-12-22T00:00:00+00:00"}

    def test_seeded_defect_resolves_only_after_comparable_recheck(self):
        store = self._store()
        proj = store.create_project("Example", "https://example.com/")
        ch1 = store.record_run(proj, self._result([issue()]))
        self.assertEqual(ch1["summary"]["new"], 1)
        # Still present on recheck
        ch2 = store.record_run(proj, self._result([issue()]))
        self.assertEqual(ch2["summary"]["still_present"], 1)
        # Fixed + homepage comparable -> resolved
        ch3 = store.record_run(proj, self._result([]))
        self.assertEqual(ch3["summary"]["resolved"], 1)
        findings = store.list_findings(proj["id"])
        self.assertEqual(findings[0]["status"], "resolved")
        self.assertGreaterEqual(findings[0]["occurrence_count"], 2)
        # Regression after resolution -> intermittent
        ch4 = store.record_run(proj, self._result([issue()]))
        self.assertEqual(ch4["summary"]["intermittent"], 1)
        store.close()

    def test_inconclusive_when_page_not_comparable(self):
        store = self._store()
        proj = store.create_project("Example", "https://example.com/")
        inner = issue(page="https://example.com/about")
        store.record_run(proj, self._result(
            [inner], pages=[{"url": "https://example.com/about",
                             "status": 200}]))
        # Next run did not crawl /about -> inconclusive, NOT resolved
        ch = store.record_run(proj, self._result([]))
        self.assertEqual(ch["summary"]["resolved"], 0)
        self.assertEqual(ch["summary"]["inconclusive"], 1)
        store.close()

    def test_accepted_finding_stays_accepted(self):
        store = self._store()
        proj = store.create_project("Example", "https://example.com/")
        store.record_run(proj, self._result([issue()]))
        fp = store.list_findings(proj["id"])[0]["fingerprint"]
        store.set_finding_status(proj["id"], fp, "accepted")
        store.record_run(proj, self._result([issue()]))
        self.assertEqual(store.list_findings(proj["id"])[0]["status"],
                         "accepted")
        store.close()

    def test_compare_issue_sets(self):
        out = compare_issue_sets([issue()], [],
                                 ["https://example.com/"])
        self.assertEqual(out["summary"]["resolved"], 1)
        out2 = compare_issue_sets([issue()], [], [])
        self.assertEqual(out2["summary"]["inconclusive"], 1)


class TestCoveragePlatformA11y(unittest.TestCase):
    def test_coverage_skipped_never_passed(self):
        cov = build_coverage([issue()], pages=[], browser_extras=None)
        bugs = cov["categories"]["Bugs"]
        self.assertEqual(bugs["passed"] + bugs["failed"], bugs["checked"])
        self.assertEqual(set(cov["categories"]),
                         {"Bugs", "Performance", "Mobile",
                          "Accessibility", "Security"})
        self.assertGreater(cov["categories"]["Bugs"]["skipped"], 0)
        checks = " ".join(s["check"] for s in cov["skipped_checks"])
        self.assertIn("Playwright", checks)
        self.assertIn("journeys", checks.lower())
        self.assertEqual(cov["browsers"], [])

    def test_platform_detection(self):
        shop = auditor.parse_html(
            '<html><body><a href="/cart">Cart</a>'
            '<script src="https://cdn.shopify.com/x.js"></script>'
            '</body></html>')
        d = detect_platform(shop, "cdn.shopify.com /cart", {},
                            "https://shop.example/")
        self.assertEqual(d["platform"], "Shopify")
        wp = auditor.parse_html(
            '<html><head><meta name="generator" content="WordPress 6.8">'
            '</head><body>Warning: undefined variable</body></html>')
        d2 = detect_platform(wp, "/wp-content/themes/x.css", {},
                             "https://blog.example/")
        self.assertEqual(d2["platform"], "WordPress")
        msgs = [m for _, _, m, _ in platform_checks(
            wp, "Warning: undefined variable", "https://blog.example/",
            d2)]
        self.assertTrue(any("PHP warning" in m for m in msgs))
        spa = auditor.parse_html(
            '<html><body><div id="root"></div>'
            '<script src="/assets/main-abc123.js"></script></body></html>')
        d3 = detect_platform(spa, '<div id="root"></div>', {},
                             "https://app.example/")
        self.assertEqual(d3["platform"], "SPA")

    def test_a11y_contrast_and_placeholder(self):
        parser = auditor.parse_html(
            '<html><body><p style="color:#999999;'
            'background-color:#ffffff">faint</p>'
            '<form><input name="q" placeholder="Search">'
            '<button type="submit">Go</button></form></body></html>')
        msgs = [m for _, _, m, _ in accessibility_checks(
            parser, "https://example.com/")]
        self.assertTrue(any("contrast" in m.lower() for m in msgs))
        self.assertTrue(any("placeholder" in m.lower() for m in msgs))


class TestFixtureRecheck(unittest.TestCase):
    def test_local_fixture_defect_then_fix(self):
        """Seeded defect in a local file resolves only after recheck."""
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "index.html"
            bad = ("<html lang='en'><head><title>Fixture</title></head>"
                   "<body><h1>Hi</h1><a href='#missing'>jump</a>"
                   "</body></html>")
            page.write_text(bad)
            store_path = Path(tmp) / "ws.db"
            r1 = auditor.run_audit(
                str(page), max_pages=0, out_dir=str(Path(tmp) / "r1"),
                project={"name": "Fixture", "url": str(page)},
                store_path=str(store_path))
            self.assertTrue(any("anchor" in i["message"].lower()
                                for i in r1["issues"]))
            self.assertEqual(r1["schema_version"], "2.0")
            self.assertIn("coverage", r1)
            page.write_text(bad.replace("#missing", "#top").replace(
                "<h1>", "<h1 id='top'>"))
            r2 = auditor.run_audit(
                str(page), max_pages=0, out_dir=str(Path(tmp) / "r2"),
                project={"name": "Fixture", "url": str(page)},
                store_path=str(store_path))
            self.assertGreaterEqual(
                r2["changes"]["summary"]["resolved"], 1)


if __name__ == "__main__":
    unittest.main()

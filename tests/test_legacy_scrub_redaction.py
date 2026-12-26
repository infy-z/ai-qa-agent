"""v1.1.0 hotfix: legacy SEO/GEO/font scrub + redaction at persist/export.

Proves, end to end:
- no SEO/GEO/font findings in audit output, report.json/md/html, or
  the SQLite store (including relabelled-as-"Bugs" legacy findings);
- the health score never deducts for legacy findings;
- planted secrets (API key / password / token) never reach an
  exported or persisted file, even with the PII toggle off;
- email/phone PII is redacted by default and only kept when the
  toggle is explicitly off.
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auditor  # noqa: E402
from ai_qa import Store, classify, redact_value  # noqa: E402

FAKE_KEY = "sk-fakeplantedkey1234567890"
FAKE_PASSWORD = "FakePlantedPassword123"
FAKE_TOKEN = "FakePlantedToken123456"
PLANTED_EMAIL = "owner@planted.example"
LEGACY_PHRASES = ("meta description", "canonical", "json-ld", "sitemap",
                  "robots.txt", "llms.txt", "font families",
                  "google fonts", "geo/aeo", '"seo"', '"fonts"',
                  "question-style", "hreflang", "webfont")


def assert_clean(test, text, secrets=(FAKE_KEY, FAKE_PASSWORD, FAKE_TOKEN)):
    low = text.lower()
    for secret in secrets:
        test.assertNotIn(secret, text)
    for phrase in LEGACY_PHRASES:
        test.assertNotIn(phrase, low)


class LegacyScrubTests(unittest.TestCase):
    def test_score_excludes_legacy_even_relabelled(self):
        issues = [("minor", "Bugs", "Broken anchor #pricing"),
                  ("critical", "SEO", "Missing meta description"),
                  ("critical", "GEO/AEO", "Missing llms.txt"),
                  ("major", "Bugs", "Missing canonical URL tag"),
                  ("major", "Accessibility", "6 font families loaded"),
                  ("minor", "Bugs", "No BreadcrumbList schema")]
        score, deductions = auditor.score_issues(issues)
        self.assertEqual(score, 99)  # only the broken anchor deducts
        self.assertEqual(deductions, {"Bugs": 1})

    def test_classify_marks_relabelled_legacy_out_of_scope(self):
        legacy = classify({"severity": "minor", "category": "Bugs",
                           "message": "Missing canonical URL tag"})
        self.assertTrue(legacy["out_of_scope"])
        self.assertIsNone(legacy["ruleId"])

    def test_deep_checks_generate_no_legacy_findings_or_keys(self):
        parser = auditor.parse_html(
            "<html lang='en'><head><title>Shop</title>"
            "<link rel='stylesheet' href='https://fonts.googleapis.com/"
            "css2?family=Inter:wght@400;700;900'>"
            "<style>@font-face{font-family:X;src:url(x.ttf)}</style>"
            "</head><body><h1>Shop</h1></body></html>")
        issues = []
        info = auditor.deep_checks(parser, "file:///tmp/shop.html",
                                   issues, homepage={})
        assert_clean(self, " | ".join(m for _, _, m in issues))
        for key in ("fonts", "jsonld_types", "robots.txt", "sitemap.xml"):
            self.assertNotIn(key, info)

    def test_exportable_result_rescores_and_scrubs_old_result(self):
        old = {"score": 40, "final_url": "https://e.com/",
               "score_deductions_by_category": {"Bugs": 1, "SEO": 59},
               "deep": {"fonts": {"services": ["Google Fonts"]}},
               "issues": [
                   {"severity": "critical", "category": "SEO",
                    "message": "Missing meta description"},
                   {"severity": "minor", "category": "Bugs",
                    "message": "Broken anchor #x"}]}
        clean = auditor.exportable_result(old)
        self.assertEqual(clean["score"], 99)
        self.assertEqual(clean["score_deductions_by_category"],
                         {"Bugs": 1})
        self.assertEqual(len(clean["issues"]), 1)
        assert_clean(self, json.dumps(clean))


class RedactionTests(unittest.TestCase):
    def test_redact_value_sensitive_keys_and_shapes(self):
        dirty = {"api_key": FAKE_KEY,
                 "evidence": {"Authorization": f"Bearer {FAKE_TOKEN}"},
                 "msg": f'password="{FAKE_PASSWORD}" mail {PLANTED_EMAIL}',
                 "url": f"https://e.com/x?token={FAKE_TOKEN}&ok=1"}
        clean = redact_value(dirty)
        assert_clean(self, json.dumps(clean))
        self.assertNotIn(PLANTED_EMAIL, json.dumps(clean))
        # Toggle off keeps PII only; secrets are still always redacted.
        kept = redact_value(dirty, include_pii=False)
        assert_clean(self, json.dumps(kept))
        self.assertIn(PLANTED_EMAIL, json.dumps(kept))

    def _result_with_secret(self):
        return {
            "final_url": f"https://example.com/?token={FAKE_TOKEN}",
            "title": f"Shop api_key={FAKE_KEY} {PLANTED_EMAIL}",
            "score": 40, "status": 200, "load_ms": 100, "ttfb_ms": 50,
            "counts": {"links": 1, "links_checked": 1, "broken_links": 0,
                       "images": 0, "forms": 0, "buttons": 0},
            "deep": {"fonts": {"services": ["Google Fonts"]}},
            "coverage": {"categories": {"SEO": {"checked": 1}}},
            "mobile": None, "pages_crawled": [],
            "issues": [
                {"id": "QA-001", "severity": "critical", "category": "SEO",
                 "message": "Missing meta description",
                 "page_url": "https://example.com/", "location": {}},
                {"id": "QA-002", "severity": "minor", "category": "Bugs",
                 "message": f"Broken anchor, password={FAKE_PASSWORD}",
                 "page_url": "https://example.com/", "location": {},
                 "code_snippet": f"<a href='?api_key={FAKE_KEY}'>",
                 "evidence": {"api_key": FAKE_KEY,
                              "owner": PLANTED_EMAIL}}]}

    def test_exports_contain_no_secret_or_legacy(self):
        result = self._result_with_secret()
        for text in (json.dumps(auditor.exportable_result(result)),
                     auditor.render_md(result),
                     auditor.render_html(result)):
            assert_clean(self, text)
            self.assertNotIn(PLANTED_EMAIL, text)
        # Intentionally public contact identity survives redaction.
        self.assertIn("zahidmd248@gmail.com", auditor.render_md(result))

    def test_export_toggle_off_still_redacts_secrets(self):
        result = self._result_with_secret()
        for text in (json.dumps(auditor.exportable_result(
                        result, redact_pii=False)),
                     auditor.render_md(result, redact_pii=False),
                     auditor.render_html(result, redact_pii=False)):
            assert_clean(self, text)
            self.assertIn(PLANTED_EMAIL, text)  # PII kept


class PersistedAuditTests(unittest.TestCase):
    PAGE = (
        "<html lang='en'><head><meta charset='utf-8'>"
        f"<title>Shop api_key={FAKE_KEY} {PLANTED_EMAIL}</title>"
        "<link rel='stylesheet' href='https://fonts.googleapis.com/"
        "css2?family=Inter'>"
        "<style>@font-face{font-family:X;src:url(x.ttf)}</style></head>"
        "<body><h1>Shop</h1><a href='#missing'>jump</a>"
        f"<form><input id='k' name='api_key' value='{FAKE_PASSWORD}'>"
        "</form></body></html>")

    def _run(self, tmp, redact_pii=True):
        page = Path(tmp) / "index.html"
        page.write_text(self.PAGE)
        store_path = Path(tmp) / "ws.db"
        result = auditor.run_audit(
            str(page), max_pages=0, out_dir=str(Path(tmp) / "report"),
            project={"name": "Fixture", "url": str(page)},
            store_path=str(store_path), redact_pii=redact_pii)
        return result, store_path

    def test_run_audit_output_and_files_are_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, store_path = self._run(tmp)
            self.assertTrue(result["issues"])  # real bugs still found
            self.assertTrue({i["category"] for i in result["issues"]}
                            <= set(auditor.CATEGORIES))
            score, deductions = auditor.score_issues(
                [(i["severity"], i["category"], i["message"])
                 for i in result["issues"]])
            self.assertEqual(result["score"], score)
            self.assertEqual(result["score_deductions_by_category"],
                             deductions)
            for path in result["report_paths"].values():
                text = Path(path).read_text(encoding="utf-8")
                assert_clean(self, text)
                self.assertNotIn(PLANTED_EMAIL, text)
            db_bytes = store_path.read_bytes()
            for secret in (FAKE_KEY, FAKE_PASSWORD, PLANTED_EMAIL):
                self.assertNotIn(secret.encode(), db_bytes)
            assert_clean(self, db_bytes.decode("utf-8", errors="ignore"))

    def test_run_audit_toggle_off_keeps_pii_never_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, store_path = self._run(tmp, redact_pii=False)
            report = Path(result["report_paths"]["json"]).read_text()
            assert_clean(self, report)
            self.assertIn(PLANTED_EMAIL, report)
            self.assertNotIn(FAKE_KEY.encode(), store_path.read_bytes())
            self.assertNotIn(FAKE_PASSWORD.encode(),
                             store_path.read_bytes())

    def test_store_record_run_scrubs_before_insert(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "ws.db")
            proj = store.create_project(
                "Example", f"https://example.com/?token={FAKE_TOKEN}")
            result = {"final_url": "https://example.com/", "score": 99,
                      "pages": [],
                      "audited_at": "2026-12-26T00:00:00+00:00",
                      "issues": [
                          {"severity": "critical", "category": "SEO",
                           "message": "Missing meta description",
                           "title": "Missing meta description",
                           "page_url": "https://example.com/",
                           "location": {}, "code_snippet": "",
                           "evidence": {}},
                          {"severity": "minor", "category": "Bugs",
                           "message": f"Broken anchor password="
                                      f"{FAKE_PASSWORD} {PLANTED_EMAIL}",
                           "title": "Broken anchor",
                           "page_url": "https://example.com/",
                           "location": {}, "code_snippet": "",
                           "evidence": {"api_key": FAKE_KEY}}]}
            store.record_run(proj, result)
            findings = store.list_findings(proj["id"])
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0]["category"], "Bugs")
            dump = []
            for (table,) in store.db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"):
                for row in store.db.execute(f"SELECT * FROM {table}"):
                    dump.append(repr(tuple(row)))
            store.close()
            assert_clean(self, "\n".join(dump))
            self.assertNotIn(PLANTED_EMAIL, "\n".join(dump))
            raw = Path(tmp, "ws.db").read_bytes()
            for secret in (FAKE_KEY, FAKE_PASSWORD, FAKE_TOKEN,
                           PLANTED_EMAIL):
                self.assertNotIn(secret.encode(), raw)


if __name__ == "__main__":
    unittest.main()

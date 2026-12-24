"""v0.8 PySide6 Qt workspace tests.

Pure-helper tests always run. Window smoke tests run only when
PySide6 is installed and a (offscreen) platform is available, so the
suite stays green on machines without Qt.
"""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import auditor
try:
    import qt_app
except Exception as exc:  # PySide6 present but Qt system libs missing (CI)
    qt_app = None
    _QT_IMPORT_ERROR = exc
else:
    _QT_IMPORT_ERROR = None


@unittest.skipIf(qt_app is None, f"Qt unavailable: {_QT_IMPORT_ERROR}")
class QtHelperTests(unittest.TestCase):
    def test_version_is_semver_at_least_090(self):
        parts = tuple(int(x) for x in auditor.VERSION.split("."))
        self.assertGreaterEqual(parts, (0, 9, 0))

    def test_nav_items_parity_with_flet(self):
        self.assertEqual(
            qt_app.NAV_ITEMS,
            ("Audit", "Projects", "Findings", "Reports",
             "Journeys (roadmap)", "Integrations (roadmap)",
             "Settings"))

    def test_detail_rich_includes_code_evidence_fix(self):
        issue = {
            "id": "QA-001", "severity": "major", "category": "Bugs",
            "message": "Broken link: /gone returned HTTP 404",
            "page_url": "https://example.com/",
            "location": {"element": "a", "selector": "a",
                         "attribute": "href", "value": "/gone"},
            "code_snippet": "<a href='/gone'>Gone</a>",
            "evidence": {"length": 0},
            "why_it_matters": "Dead ends break journeys.",
            "fix_steps": ["Fix the URL or restore the page."],
            "effort": "Low", "impact": "Medium",
            "ruleId": "NAV-001", "ruleVersion": "1",
            "status": "confirmed", "confidence": "high",
            "fingerprint": "abc123",
            "expected": "Link resolves",
            "observed": "Absent",
            "reproduction_steps": ["Open page source"],
        }
        text = qt_app.issue_detail_rich(issue)
        for needle in ("<a href=", "length=0",
                       "Fix the URL", "NAV-001", "abc123",
                       "Expected:", "Observed:", "Reproduce 1:"):
            self.assertIn(needle, text)

    def test_no_gpl_only_qt_imports(self):
        import pathlib
        src = pathlib.Path(qt_app.__file__).read_text(encoding="utf-8")
        for banned in ("QtCharts", "QtWebEngine", "QtMultimedia",
                       "QtQuick", "QtQml", "QtDataVisualization",
                       "QtNetworkAuth", "Qt3D"):
            self.assertNotIn(banned, src)

    def test_contact_footer_data(self):
        c = auditor.contact_links()
        self.assertEqual(c["email"], "zahidmd248@gmail.com")
        self.assertEqual(c["mobile"], "+91 9315102817")


try:
    # Import QtWidgets, not just PySide6: on CI runners without Qt
    # system libraries (libEGL etc.) `import PySide6` succeeds but
    # QtWidgets/QApplication fails, which errored the whole suite.
    from PySide6.QtWidgets import QApplication  # noqa: F401
    HAS_QT = True
except Exception:
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
@unittest.skipIf(qt_app is None, f"Qt unavailable: {_QT_IMPORT_ERROR}")
class QtWindowSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        cls.win = qt_app.build_window()

    def test_window_builds_with_all_views(self):
        self.assertEqual(self.win.stack.count(), 7)
        self.assertEqual(self.win.nav.count(), 7)
        self.assertIn(auditor.VERSION, self.win.windowTitle())

    def test_show_result_populates_table_and_ring(self):
        result = {
            "score": 69, "final_url": "https://example.com/",
            "title": "Example Domain", "status": 200, "load_ms": 120,
            "pages": [],
            "counts": {"broken_links": 0, "images": 1, "forms": 0},
            "issues": [{
                "id": "QA-001", "severity": "major", "category": "Bugs",
                "message": "Broken link: /gone returned HTTP 404",
                "page_url": "https://example.com/",
                "location": {}, "code_snippet": "<head></head>",
                "evidence": {}, "why_it_matters": "Dead end.",
                "fix_steps": ["Fix the URL."],
                "effort": "Low", "impact": "Medium",
                "ruleId": "NAV-001", "status": "confirmed",
            }],
            "issues_by_category": {},
            "coverage": {}, "changes": {}, "platform": {},
            "report_paths": {"html": "/tmp/x.html", "md": "/tmp/x.md",
                             "json": "/tmp/x.json"},
        }
        result["issues_by_category"] = {
            cat: [i for i in result["issues"] if i["category"] == cat]
            for cat in auditor.CATEGORIES}
        self.win.search_field.setText("")
        self.win.show_result(result)
        self.assertEqual(self.win.ring.score, 69)
        self.assertEqual(self.win.table.rowCount(), 1)
        self.assertIn("NAV-001", self.win.detail.toPlainText())
        self.assertTrue(self.win.open_button.isEnabled())

    def test_filter_narrows_findings(self):
        if not self.win.result:
            self.test_show_result_populates_table_and_ring()
        self.win.search_field.setText("no-such-issue-xyz")
        self.assertEqual(self.win.table.rowCount(), 0)
        self.win.search_field.setText("")
        self.assertEqual(self.win.table.rowCount(), 1)


if __name__ == "__main__":
    unittest.main()

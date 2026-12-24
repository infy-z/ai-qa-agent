"""Anexo sidecar NDJSON v1 tests (offline, stdlib only).

Covers: --healthcheck, envelope shape, command dispatch, forbidden
scope scrubbing, browser discovery (injected), loopback-only CDP
attach via a local fixture server, memory delta, cancel/shutdown,
legacy shim, and an end-to-end start_url_run against a local HTTP
fixture whose page would trigger legacy marketing findings.
"""
import io
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIDECAR_DIR = ROOT / "tauri-app" / "sidecar"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SIDECAR_DIR))

import main as sidecar  # noqa: E402


def frames(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


class EnvelopeAndScrubTests(unittest.TestCase):
    def test_emit_envelope_v1(self):
        out = io.StringIO()
        frame = sidecar.emit("ready", {"status": "ok"}, run_id="r1",
                             out=out)
        self.assertEqual(frame["v"], 1)
        self.assertEqual(frame["type"], "ready")
        self.assertEqual(frame["run_id"], "r1")
        self.assertTrue(frame["id"] and frame["ts"] > 0)
        self.assertEqual(frames(out.getvalue()), [frame])

    def test_emit_rejects_unknown_type(self):
        with self.assertRaises(ValueError):
            sidecar.emit("result", {}, out=io.StringIO())

    def test_scrub_forbidden_everywhere_and_rescore(self):
        result = {
            "score": 70,
            "score_deductions_by_category": {"Bugs": 10, "SEO": 12,
                                             "Fonts": 8},
            "issues": [
                {"category": "Bugs", "ruleId": "NAV-001",
                 "message": "Broken link"},
                {"category": "SEO", "ruleId": "SEO-002",
                 "message": "Missing meta description"},
                {"category": "GEO/AEO", "ruleId": "GEO-001",
                 "message": "Structured data problem"},
                {"category": "Fonts", "ruleId": "FONT-001",
                 "message": "Font loading risk"},
            ],
            "issues_by_category": {"Bugs": [{"category": "Bugs"}],
                                   "SEO": [{"category": "SEO"}]},
            "deep": {"fonts": {"services": ["x"]},
                     "performance": {"dom_elements": 10}},
            "coverage": {"categories": {"Bugs": {}, "SEO": {}},
                         "skipped_checks": [
                             {"check": "a", "category": "SEO"},
                             {"check": "b", "category": "Bugs"}]},
        }
        clean = sidecar.scrub_forbidden(result)
        blob = json.dumps(clean)
        for banned in ("SEO", "GEO", "Fonts", "fonts", "meta description"):
            self.assertNotIn(banned, blob)
        self.assertEqual([i["category"] for i in clean["issues"]],
                         ["Bugs"])
        self.assertEqual(clean["score"], 90)  # 100 - Bugs deduction only
        self.assertEqual(clean["deep"]["performance"]["dom_elements"], 10)
        # input not mutated
        self.assertEqual(len(result["issues"]), 4)


class DiscoveryTests(unittest.TestCase):
    def test_discover_browsers_injected(self):
        found = sidecar.discover_browsers(
            which=lambda name: "/usr/bin/chromium"
            if name == "chromium" else None,
            exists=lambda p: p == "/usr/bin/chromium")
        # known-path candidate wins; the PATH hit de-duplicates to it
        self.assertEqual(found, [{"name": "Chromium",
                                  "path": "/usr/bin/chromium",
                                  "source": "known_path"}])

    def test_healthcheck_payload(self):
        payload = sidecar.healthcheck_payload()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["v"], 1)
        for cmd in ("healthcheck", "discover_browsers", "start_url_run",
                    "attach_live_browser", "inspect_page_state",
                    "capture_memory_delta", "cancel_run", "shutdown"):
            self.assertIn(cmd, payload["commands"])


class CommandDispatchTests(unittest.TestCase):
    def setUp(self):
        self.out = io.StringIO()
        self.sc = sidecar.Sidecar(out=self.out)

    def sent(self):
        return frames(self.out.getvalue())

    def test_healthcheck_discover_memory_cancel_unknown(self):
        self.assertTrue(self.sc.handle({"cmd": "healthcheck"}))
        self.assertTrue(self.sc.handle({"cmd": "discover_browsers"}))
        self.assertTrue(self.sc.handle(
            {"cmd": "capture_memory_delta",
             "args": {"run_id": "r1", "label": "base"}}))
        self.assertTrue(self.sc.handle(
            {"cmd": "capture_memory_delta",
             "args": {"run_id": "r1", "label": "after"}}))
        self.assertTrue(self.sc.handle(
            {"cmd": "cancel_run", "args": {"run_id": "nope"}}))
        self.assertTrue(self.sc.handle({"cmd": "bogus"}))
        types = [f["type"] for f in self.sent()]
        self.assertEqual(types, ["ready", "done", "memory_delta",
                                 "memory_delta", "done", "error"])
        mem = self.sent()[2]["payload"]
        self.assertTrue(mem["baseline"])
        self.assertIsNotNone(mem["snapshot"]["rss_bytes"])
        self.assertFalse(self.sent()[4]["payload"]["cancelled"])
        self.assertEqual(self.sent()[5]["payload"]["code"],
                         "unknown_command")
        for frame in self.sent():
            self.assertEqual(frame["v"], 1)
            self.assertIn(frame["type"], sidecar.EVENT_TYPES)

    def test_shutdown_stops_serving(self):
        self.assertFalse(self.sc.handle({"cmd": "shutdown"}))
        self.assertEqual(self.sent()[0]["payload"]["status"],
                         "shutting_down")

    def test_start_url_run_validation(self):
        self.sc.handle({"cmd": "start_url_run", "args": {"run_id": "a"}})
        self.sc.handle({"cmd": "start_url_run",
                        "args": {"run_id": "b", "url": "ftp://x.test/"}})
        codes = [f["payload"]["code"] for f in self.sent()]
        self.assertEqual(codes, ["missing_url", "invalid_url"])

    def test_attach_rejects_non_loopback_and_missing(self):
        self.sc.handle({"cmd": "attach_live_browser",
                        "args": {"run_id": "a"}})
        self.sc.handle({"cmd": "attach_live_browser",
                        "args": {"run_id": "b",
                                 "cdp_endpoint": "http://192.168.1.5:9222"}})
        codes = [f["payload"]["code"] for f in self.sent()]
        self.assertEqual(codes, ["missing_cdp_endpoint",
                                 "cdp_not_loopback"])

    def test_inspect_without_attach_errors(self):
        self.sc.handle({"cmd": "inspect_page_state",
                        "args": {"run_id": "a"}})
        self.assertEqual(self.sent()[0]["payload"]["code"], "not_attached")

    def test_serve_survives_bad_json(self):
        out = io.StringIO()
        rc = sidecar.serve(
            stdin=io.StringIO('not json\n{"cmd": "shutdown"}\n'),
            stdout=out)
        self.assertEqual(rc, 0)
        types = [f["type"] for f in frames(out.getvalue())]
        self.assertEqual(types, ["ready", "error", "done"])


class _FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/json/list":
            body = json.dumps([{
                "type": "page", "title": "Fixture",
                "url": "http://127.0.0.1/fixture?token=secret123456",
                "webSocketDebuggerUrl": "ws://127.0.0.1/devtools/1",
            }]).encode()
            ctype = "application/json"
        else:
            # No <title>/meta on purpose: legacy engine emits marketing
            # findings for this page; the sidecar must scrub them all.
            body = (b"<html lang='en'><body><h1>Hi</h1>"
                    b"<a href='#missing'>jump</a></body></html>")
            ctype = "text/html"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                         _FixtureHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_attach_cdp_http_and_inspect(self):
        out = io.StringIO()
        sc = sidecar.Sidecar(out=out)
        sc.handle({"cmd": "attach_live_browser",
                   "args": {"run_id": "live",
                            "cdp_endpoint":
                                f"http://127.0.0.1:{self.port}",
                            "ring_seconds": 60}})
        sc.handle({"cmd": "inspect_page_state",
                   "args": {"run_id": "live"}})
        sent = frames(out.getvalue())
        self.assertEqual([f["type"] for f in sent],
                         ["page_state", "page_state"])
        self.assertEqual(sent[0]["payload"]["status"], "attached")
        self.assertEqual(sent[0]["payload"]["pages"][0]["title"],
                         "Fixture")
        self.assertNotIn("secret123456", out.getvalue())

    def test_start_url_run_end_to_end_scrubbed(self):
        out = io.StringIO()
        sc = sidecar.Sidecar(out=out)
        with tempfile.TemporaryDirectory() as tmp:
            sc.handle({"cmd": "start_url_run", "args": {
                "run_id": "run-1",
                "url": f"http://127.0.0.1:{self.port}/",
                "max_pages": 0, "max_links": 0,
                "out_dir": str(Path(tmp) / "reports"),
                "store_path": str(Path(tmp) / "ws.db"),
            }})
            deadline = time.time() + 30
            done = None
            while time.time() < deadline:
                for frame in frames(out.getvalue()):
                    if frame["type"] in ("done", "error") and \
                            frame["run_id"] == "run-1":
                        done = frame
                if done:
                    break
                time.sleep(0.05)
        self.assertIsNotNone(done, out.getvalue())
        self.assertEqual(done["type"], "done", done)
        result = done["payload"]["result"]
        self.assertTrue(result["debug_focus"])
        cats = {i["category"] for i in result["issues"]}
        self.assertTrue(cats.isdisjoint({"SEO", "GEO/AEO", "Fonts"}),
                        cats)
        self.assertNotIn('"SEO"', json.dumps(result))
        self.assertTrue(any("anchor" in i["message"].lower()
                            for i in result["issues"]))
        progress = [f for f in frames(out.getvalue())
                    if f["type"] == "progress"]
        self.assertTrue(progress)


class SubprocessTests(unittest.TestCase):
    def test_healthcheck_flag(self):
        proc = subprocess.run(
            [sys.executable, str(SIDECAR_DIR / "main.py"),
             "--healthcheck"],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["v"], 1)

    def test_ndjson_loop_and_legacy_shim(self):
        proc = subprocess.run(
            [sys.executable, str(SIDECAR_DIR / "main.py")],
            input='{"cmd":"healthcheck"}\n{"cmd":"shutdown"}\n',
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual([f["type"] for f in frames(proc.stdout)],
                         ["ready", "ready", "done"])
        legacy = subprocess.run(
            [sys.executable, str(SIDECAR_DIR / "audit_sidecar.py")],
            input='{"action":"list_projects","store_path":'
                  '"/tmp/anexo-sidecar-test.db"}\n',
            capture_output=True, text=True, timeout=30)
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertEqual(frames(legacy.stdout)[0]["type"], "result")


if __name__ == "__main__":
    unittest.main()

"""Bug3 regression tests: WinError 5 Access denied 'reports'.

The installed app runs with its install folder (Program Files) as
cwd, which a normal Windows user cannot write to. Default report /
store / export writes must land in per-user app-data
(com.fyntirix.anexo), never in a cwd-relative reports/ folder, and
pre-fix legacy data must be migrated across (copied, not moved).
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SIDECAR_DIR = ROOT / "tauri-app" / "sidecar"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SIDECAR_DIR))

import auditor  # noqa: E402
import main as sidecar  # noqa: E402
from ai_qa import app_paths  # noqa: E402
from ai_qa.persistence import Store  # noqa: E402

PAGE = ("<html lang='en'><head><title>Fixture</title></head>"
        "<body><h1>Hi</h1></body></html>")


class AppDataDirTests(unittest.TestCase):
    def test_windows_uses_appdata(self):
        got = app_paths.app_data_dir(
            env={"APPDATA": r"C:\Users\md\AppData\Roaming"},
            platform="win32", home=r"C:\Users\md")
        self.assertEqual(
            got, Path(r"C:\Users\md\AppData\Roaming")
            / "com.fyntirix.anexo")

    def test_windows_without_appdata_env(self):
        got = app_paths.app_data_dir(env={}, platform="win32",
                                     home="/home/md")
        self.assertEqual(got, Path("/home/md/AppData/Roaming")
                         / "com.fyntirix.anexo")

    def test_macos_application_support(self):
        got = app_paths.app_data_dir(env={}, platform="darwin",
                                     home="/Users/md")
        self.assertEqual(got, Path("/Users/md/Library/Application "
                                   "Support/com.fyntirix.anexo"))

    def test_linux_xdg_and_default(self):
        self.assertEqual(
            app_paths.app_data_dir(env={"XDG_DATA_HOME": "/xdg"},
                                   platform="linux", home="/home/md"),
            Path("/xdg/com.fyntirix.anexo"))
        self.assertEqual(
            app_paths.app_data_dir(env={}, platform="linux",
                                   home="/home/md"),
            Path("/home/md/.local/share/com.fyntirix.anexo"))

    def test_explicit_base_and_env_override_win(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                app_paths.app_data_dir(base=tmp, env={}),
                Path(tmp).resolve())
            self.assertEqual(
                app_paths.app_data_dir(
                    env={"ANEXO_APP_DATA_DIR": tmp}),
                Path(tmp).resolve())

    def test_sanitize_domain_windows_safe(self):
        self.assertEqual(app_paths.sanitize_domain("example.com"),
                         "example.com")
        self.assertEqual(app_paths.sanitize_domain("localhost:3000"),
                         "localhost_3000")
        self.assertEqual(app_paths.sanitize_domain("[::1]:8080"),
                         "1_8080")
        self.assertEqual(app_paths.sanitize_domain(""), "local-file")
        self.assertEqual(app_paths.sanitize_domain(".."), "local-file")

    def test_resolve_re_roots_relative_keeps_absolute(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "appdata"
            # The exact pre-fix relative default must not survive.
            self.assertEqual(
                app_paths.resolve_output_dir(
                    "reports/example.com", "example.com", base),
                base / "reports" / "example.com")
            self.assertEqual(
                app_paths.resolve_output_dir(None, "localhost:3000",
                                             base),
                base / "reports" / "localhost_3000")
            absolute = Path(tmp) / "elsewhere"
            self.assertEqual(
                app_paths.resolve_output_dir(str(absolute), "x", base),
                absolute)
            self.assertEqual(
                app_paths.resolve_store_path("workspace.db", base),
                base / "workspace.db")
            self.assertEqual(
                app_paths.resolve_store_path(None, base),
                base / "workspace.db")


class MigrationTests(unittest.TestCase):
    def test_migrate_legacy_copies_never_overwrites_or_deletes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            home, cwd = tmp / "home", tmp / "install"
            base = tmp / "appdata"
            legacy = home / "AI-QA-Agent-Reports"
            (legacy / "example.com").mkdir(parents=True)
            (legacy / "workspace.db").write_text("db")
            (legacy / "example.com" / "report.json").write_text("old")
            (home / "Anexo-Reports").mkdir(parents=True)
            (home / "Anexo-Reports" / "report.md").write_text("exp")
            (cwd / "reports" / "old.example").mkdir(parents=True)
            (cwd / "reports" / "old.example"
             / "report.html").write_text("cwd")
            (base / "reports" / "example.com").mkdir(parents=True)
            (base / "reports" / "example.com"
             / "report.json").write_text("new")

            migrated = app_paths.migrate_legacy(
                base=base, home=home, cwd=cwd)

            self.assertEqual((base / "workspace.db").read_text(), "db")
            self.assertEqual(
                (base / "reports" / "example.com"
                 / "report.json").read_text(), "new")
            self.assertEqual(
                (base / "exports" / "report.md").read_text(), "exp")
            self.assertEqual(
                (base / "reports" / "old.example"
                 / "report.html").read_text(), "cwd")
            self.assertIn(str(base / "workspace.db"), migrated)
            # Originals untouched; second run is a no-op.
            self.assertTrue((legacy / "workspace.db").is_file())
            self.assertEqual(app_paths.migrate_legacy(
                base=base, home=home, cwd=cwd), [])

    def test_store_default_migrates_legacy_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            home, base = tmp / "home", tmp / "appdata"
            legacy_db = home / "AI-QA-Agent-Reports" / "workspace.db"
            store = Store(legacy_db)
            store.create_project("Legacy", "https://example.com")
            store.close()
            env = {"HOME": str(home), "USERPROFILE": str(home),
                   "ANEXO_APP_DATA_DIR": str(base)}
            with mock.patch.dict(os.environ, env):
                store = Store()
                try:
                    self.assertEqual(store.path, base / "workspace.db")
                    names = [p["name"] for p in store.list_projects()]
                finally:
                    store.close()
            self.assertIn("Legacy", names)
            self.assertTrue(legacy_db.is_file())


class ReadOnlyCwdTests(unittest.TestCase):
    """Simulate the installed app: cwd is a read-only install dir."""

    def _readonly_cwd(self, tmp):
        install = Path(tmp) / "Program Files" / "Anexo"
        install.mkdir(parents=True)
        install.chmod(0o555)
        self.addCleanup(
            lambda: install.exists() and install.chmod(0o755))
        return install

    def test_auditor_default_out_dir_is_app_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            install = self._readonly_cwd(tmp)
            page = Path(tmp) / "index.html"
            page.write_text(PAGE)
            env = {"HOME": str(Path(tmp) / "home"),
                   "USERPROFILE": str(Path(tmp) / "home"),
                   "ANEXO_APP_DATA_DIR": str(Path(tmp) / "appdata")}
            old_cwd = os.getcwd()
            os.chdir(install)
            try:
                with mock.patch.dict(os.environ, env):
                    result = auditor.run_audit(
                        str(page), max_pages=0,
                        project={"name": "Fixture", "url": str(page)})
            finally:
                os.chdir(old_cwd)
            report = Path(result["report_paths"]["json"])
            self.assertTrue(report.is_file())
            self.assertEqual(
                report.parent,
                Path(tmp) / "appdata" / "reports" / "local-file")
            self.assertTrue(
                (Path(tmp) / "appdata" / "workspace.db").is_file())
            # Nothing was written into the install dir.
            self.assertFalse((install / "reports").exists())

    def test_sidecar_legacy_no_out_dir_from_readonly_cwd(self):
        """Exact Start Session shape: Rust legacy request, no paths.

        Run as a subprocess with cwd = read-only install dir, like
        the packaged Windows app (where this died with WinError 5).
        """
        with tempfile.TemporaryDirectory() as tmp:
            install = self._readonly_cwd(tmp)
            page = Path(tmp) / "index.html"
            page.write_text(PAGE)
            app_data = Path(tmp) / "appdata"
            env = {**os.environ, "HOME": str(Path(tmp) / "home"),
                   "USERPROFILE": str(Path(tmp) / "home"),
                   "ANEXO_APP_DATA_DIR": str(app_data)}
            proc = subprocess.run(
                [sys.executable, str(SIDECAR_DIR / "main.py"),
                 "--legacy"],
                input=json.dumps({"url": str(page),
                                  "max_pages": 0}) + "\n",
                capture_output=True, text=True, timeout=60,
                cwd=install, env=env)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            frames = [json.loads(line) for line
                      in proc.stdout.splitlines() if line.strip()]
            result = frames[-1]["result"]
            self.assertEqual(Path(result["output_dir"]),
                             app_data / "reports" / "local-file")
            self.assertTrue(Path(
                result["report_paths"]["html"]).is_file())
            self.assertTrue((app_data / "workspace.db").is_file())
            self.assertFalse((install / "reports").exists())

    def test_sidecar_relative_out_dir_re_rooted(self):
        with tempfile.TemporaryDirectory() as tmp:
            install = self._readonly_cwd(tmp)
            page = Path(tmp) / "index.html"
            page.write_text(PAGE)
            app_data = Path(tmp) / "appdata"
            out = io.StringIO()
            old_cwd = os.getcwd()
            os.chdir(install)
            try:
                with mock.patch.dict(os.environ, {
                        "HOME": str(Path(tmp) / "home"),
                        "USERPROFILE": str(Path(tmp) / "home")}):
                    rc = sidecar.legacy_main(
                        stdin=io.StringIO(json.dumps({
                            "url": str(page), "max_pages": 0,
                            "out_dir": "reports/example.com",
                            "store_path": "workspace.db",
                            "app_data_dir": str(app_data)}) + "\n"),
                        stdout=out)
            finally:
                os.chdir(old_cwd)
            self.assertEqual(rc, 0, out.getvalue())
            frames = [json.loads(line) for line
                      in out.getvalue().splitlines() if line.strip()]
            result = frames[-1]["result"]
            self.assertEqual(Path(result["output_dir"]),
                             app_data / "reports" / "example.com")
            self.assertTrue((app_data / "workspace.db").is_file())
            self.assertFalse((install / "reports").exists())


if __name__ == "__main__":
    unittest.main()

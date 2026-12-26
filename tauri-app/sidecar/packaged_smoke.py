#!/usr/bin/env python3
"""Packaged sidecar end-to-end smoke test (beyond --healthcheck).

Runs the built anexo-sidecar binary (or, with --python-source, the
source equivalent) exactly as the Rust app does (--legacy one-shot)
against a local fixture page with planted bugs and asserts real
findings come back. Also exercises list_projects through the same
binary, proving no system Python / loose shim is needed, and proves
the browser dependency-check would verify (ANEXO_BROWSER) is the
browser Playwright actually launches (result.browser.browser_path).

Usage:
  python tauri-app/sidecar/packaged_smoke.py \
      --sidecar tauri-app/src-tauri/binaries/anexo-sidecar-<triple>
  python tauri-app/sidecar/packaged_smoke.py --python-source \
      --allow-no-browser   # local dev without Chrome/Playwright

CI runs without --allow-no-browser: a missing browser fails loudly
instead of silently shipping an unproven capture path.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIXTURE = b"""<!doctype html>
<html><head><title>Fixture</title></head>
<body>
<h1>Planted bugs</h1>
<a href="#missing-anchor">broken anchor</a>
<a href="/definitely-not-here">broken internal link</a>
<img src="/missing.png">
<script>console.error("anexo-smoke-console-error")</script>
</body></html>"""


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body, code, ctype = FIXTURE, 200, "text/html"
        else:
            body, code, ctype = b"not found", 404, "text/plain"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def discover_browser():
    """Same candidates the Rust dependency check verifies."""
    env_path = (os.environ.get("ANEXO_BROWSER") or "").strip()
    if env_path:
        return env_path if Path(env_path).is_file() else None
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        "/Applications/Arc.app/Contents/MacOS/Arc",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium", "/usr/bin/chromium-browser",
        "/usr/bin/microsoft-edge", "/usr/bin/brave-browser",
    ]
    for root in (os.environ.get("ProgramFiles"),
                 os.environ.get("ProgramFiles(x86)"),
                 os.environ.get("LOCALAPPDATA")):
        if root:
            candidates += [
                str(Path(root) / r"Google\Chrome\Application\chrome.exe"),
                str(Path(root) / r"Microsoft\Edge\Application\msedge.exe"),
                str(Path(root) /
                    r"BraveSoftware\Brave-Browser\Application\brave.exe"),
            ]
    for cand in candidates:
        if Path(cand).is_file():
            return cand
    for name in ("google-chrome", "google-chrome-stable", "chromium",
                 "chromium-browser", "microsoft-edge", "msedge",
                 "brave-browser", "brave", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_sidecar(cmd, request, env, timeout):
    proc = subprocess.run(cmd, input=json.dumps(request) + "\n",
                          capture_output=True, text=True, env=env,
                          timeout=timeout)
    frames = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            try:
                frames.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return proc, frames


def fail(message, proc=None):
    print(f"FAIL: {message}", file=sys.stderr)
    if proc is not None:
        print(f"  exit={proc.returncode}\n  stdout tail: "
              f"{proc.stdout[-2000:]}\n  stderr tail: "
              f"{proc.stderr[-2000:]}", file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sidecar", help="packaged sidecar binary path")
    parser.add_argument("--python-source", action="store_true",
                        help="run tauri-app/sidecar/main.py with this "
                             "Python instead of a packaged binary")
    parser.add_argument("--allow-no-browser", action="store_true",
                        help="pass without a system browser (local dev); "
                             "CI must not use this")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args(argv)

    if args.python_source:
        main_py = Path(__file__).resolve().parent / "main.py"
        base_cmd = [sys.executable, str(main_py)]
    elif args.sidecar:
        if not Path(args.sidecar).is_file():
            return fail(f"sidecar binary not found: {args.sidecar}")
        base_cmd = [str(Path(args.sidecar).resolve())]
    else:
        return fail("pass --sidecar <binary> or --python-source")

    browser = discover_browser()
    if browser is None and not args.allow_no_browser:
        return fail("no Chrome/Edge/Brave/Arc/Chromium found and "
                    "--allow-no-browser not set; install a browser or "
                    "set ANEXO_BROWSER (Anexo never downloads one)")
    env = dict(os.environ)
    if browser:
        env["ANEXO_BROWSER"] = browser
    else:
        env.pop("ANEXO_BROWSER", None)
    if os.environ.get("CI"):
        env.setdefault("ANEXO_BROWSER_NO_SANDBOX", "1")

    # 1. Healthcheck (necessary, not sufficient).
    proc = subprocess.run(base_cmd + ["--healthcheck"],
                          capture_output=True, text=True, env=env,
                          timeout=60)
    if proc.returncode != 0:
        return fail("--healthcheck exited nonzero", proc)
    try:
        health = json.loads(proc.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return fail("--healthcheck did not print JSON", proc)
    if health.get("status") != "ok":
        return fail(f"--healthcheck status not ok: {health}", proc)
    print(f"ok healthcheck: playwright_available="
          f"{health.get('playwright_available')} "
          f"browsers_found={health.get('browsers_found')}")
    if not args.python_source and not health.get("playwright_available"):
        return fail("packaged sidecar lacks Playwright driver "
                    "(spec collect_all regression)", proc)

    with tempfile.TemporaryDirectory() as tmp:
        # 2. list_projects through the packaged binary (no system
        #    Python, no loose audit_sidecar.py shim).
        proc, frames = run_sidecar(
            base_cmd + ["--legacy"],
            {"action": "list_projects",
             "store_path": str(Path(tmp) / "smoke.db")},
            env, args.timeout)
        results = [f for f in frames if f.get("type") == "result"]
        if proc.returncode != 0 or not results:
            return fail("list_projects via sidecar failed", proc)
        projects = results[-1]["result"].get("projects")
        if not isinstance(projects, list):
            return fail(f"list_projects result malformed: {results[-1]}",
                        proc)
        print(f"ok list_projects: {len(projects)} project(s)")

        # 3. Real audit of the planted-bug fixture.
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever,
                                  daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_address[1]}/"
            proc, frames = run_sidecar(
                base_cmd + ["--legacy"],
                {"url": url, "max_pages": 1, "max_links": 10,
                 "out_dir": str(Path(tmp) / "reports"),
                 "store_path": str(Path(tmp) / "smoke.db")},
                env, args.timeout)
        finally:
            server.shutdown()
        errors = [f for f in frames if f.get("type") == "error"]
        results = [f for f in frames if f.get("type") == "result"]
        if errors or not results:
            return fail(f"fixture audit failed: {errors}", proc)
        result = results[-1]["result"]
        issues = result.get("issues") or []
        if not issues:
            return fail("fixture audit returned no findings for a page "
                        "with planted bugs", proc)
        messages = " | ".join(str(i.get("message", "")).lower()
                              for i in issues)
        if "anchor" not in messages and "404" not in messages \
                and "broken" not in messages:
            return fail(f"planted broken anchor/link not in findings: "
                        f"{messages[:500]}", proc)
        print(f"ok fixture audit: score={result.get('score')} "
              f"issues={len(issues)}")

        # 4. The verified browser is the launched browser.
        browser_result = result.get("browser") or {}
        if browser:
            launched = browser_result.get("browser_path")
            if not launched or os.path.normcase(
                    os.path.abspath(launched)) != os.path.normcase(
                    os.path.abspath(browser)):
                return fail(f"Playwright launched {launched!r}, expected "
                            f"verified browser {browser!r} "
                            f"(browser_error="
                            f"{browser_result.get('browser_error')!r})",
                            proc)
            if browser_result.get("browser_error"):
                return fail("browser launch error: "
                            f"{browser_result['browser_error']}", proc)
            shot = browser_result.get("screenshot")
            if not shot or not Path(shot).is_file():
                return fail(f"screenshot missing: {shot!r}", proc)
            console = " ".join(browser_result.get("console_errors") or [])
            if "anexo-smoke-console-error" not in console:
                return fail(f"planted console error not captured: "
                            f"{console!r}", proc)
            print(f"ok browser capture: launched={launched} "
                  f"screenshot={shot}")
        else:
            # Playwright present but no browser: clear, actionable
            # error required (never a downloaded-Chromium hunt).
            if health.get("playwright_available"):
                err = str(browser_result.get("browser_error") or "")
                if "ANEXO_BROWSER" not in err:
                    return fail("no-browser error is not clear/"
                                f"actionable: {err!r}", proc)
            print("ok browser capture skipped (--allow-no-browser): "
                  f"browser_error={browser_result.get('browser_error')!r}")
    print("PASS packaged sidecar smoke")
    return 0


if __name__ == "__main__":
    sys.exit(main())

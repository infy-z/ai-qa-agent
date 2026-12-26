#!/usr/bin/env python3
"""Anexo - Debug Agent Python capture sidecar (NDJSON v1).

Protocol (anexo-contracts.yaml `ipc_contract`):
  stdin : one JSON command per line, e.g.
          {"cmd": "healthcheck"}
          {"cmd": "start_url_run", "args": {"run_id": "...", "url": "..."}}
          Flat fields next to ``cmd`` are accepted as args too.
  stdout: one JSON event per line (NDJSON), envelope v1:
          {"v": 1, "id": "<uuid>", "type": "ready|progress|log|network|"
           "exception|screenshot|page_state|memory_delta|error|done",
           "ts": <unix_ms>, "run_id": "...", "payload": {...}}
  stderr: human logs only; never parsed as protocol frames.

``--healthcheck`` prints ``{"status": "ok", "v": 1, ...}`` and exits 0
without reading stdin (used by the Rust supervisor / CI smoke test).

Scope is debugging only: websites, web applications and software. Any
legacy marketing-audit categories still produced by the reused engine
are scrubbed here at the boundary (see ``scrub_forbidden``) so they can
never reach Rust/React, reports-in-payload, or stored results.

Stdlib-only at import time; Playwright is imported lazily and only for
live-browser attach / page inspection when it is installed. Browser
binaries are never downloaded by this sidecar
(PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 in packaging).
"""
import argparse
import importlib.util
import json
import os
import platform
import shutil
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROTOCOL_V = 1
SIDECAR_NAME = "anexo-sidecar"
SIDECAR_VERSION = "1.1.1"
EVENT_TYPES = ("ready", "progress", "log", "network", "exception",
               "screenshot", "page_state", "memory_delta", "error", "done")
COMMANDS = ("healthcheck", "discover_browsers", "start_url_run",
            "attach_live_browser", "inspect_page_state",
            "capture_memory_delta", "cancel_run", "shutdown",
            "list_projects")

# Forbidden product scope (AGENTS.md section 5). Kept as data so the
# scrub is testable; these strings must not appear in emitted payloads.
FORBIDDEN_CATEGORIES = frozenset({"SEO", "GEO/AEO", "GEO", "AEO", "Fonts"})
FORBIDDEN_RULE_PREFIXES = ("SEO-", "GEO-", "FONT-")
FORBIDDEN_KEYS = frozenset({"seo", "geo", "aeo", "fonts", "font",
                            "geo_aeo", "seo_geo"})

_emit_lock = threading.Lock()


def _now_ms():
    return int(time.time() * 1000)


def emit(event_type, payload=None, run_id="", out=None):
    """Write one NDJSON v1 envelope. Thread-safe (worker runs emit too)."""
    if event_type not in EVENT_TYPES:
        raise ValueError(f"unknown event type: {event_type!r}")
    frame = {"v": PROTOCOL_V, "id": str(uuid.uuid4()), "type": event_type,
             "ts": _now_ms(), "run_id": run_id or "",
             "payload": payload or {}}
    line = json.dumps(frame, ensure_ascii=False, default=str)
    with _emit_lock:
        stream = out if out is not None else sys.stdout
        stream.write(line + "\n")
        stream.flush()
    return frame


def log_stderr(message):
    print(f"[{SIDECAR_NAME}] {message}", file=sys.stderr, flush=True)


# ------------------------------------------------------------------ scrub
def _is_forbidden_item(item):
    if not isinstance(item, dict):
        return False
    if item.get("category") in FORBIDDEN_CATEGORIES:
        return True
    rule = str(item.get("ruleId") or item.get("rule_id") or "")
    return rule.startswith(FORBIDDEN_RULE_PREFIXES)


def scrub_forbidden(obj):
    """Recursively drop forbidden-scope categories/keys from a result.

    Returns a new structure; the input (engine result) is not mutated.
    Score is recomputed from the surviving per-category deductions so a
    removed category can no longer drag the debugging score down.
    """
    if isinstance(obj, dict):
        out = {}
        for key, value in obj.items():
            if key in FORBIDDEN_CATEGORIES or \
                    str(key).lower() in FORBIDDEN_KEYS:
                continue
            out[key] = scrub_forbidden(value)
        deductions = out.get("score_deductions_by_category")
        if isinstance(deductions, dict) and "score" in out:
            try:
                out["score"] = max(0, min(100, 100 - sum(
                    float(v) for v in deductions.values())))
                if float(out["score"]).is_integer():
                    out["score"] = int(out["score"])
            except (TypeError, ValueError):
                pass
        return out
    if isinstance(obj, list):
        return [scrub_forbidden(v) for v in obj
                if not _is_forbidden_item(v)]
    if isinstance(obj, tuple):
        return [scrub_forbidden(v) for v in obj]
    return obj


def _redact(text):
    try:
        from ai_qa.telemetry import redact_secrets
        return redact_secrets(str(text))[0]
    except Exception:
        return str(text)


# ------------------------------------------------------------ app paths
def _resolve_run_paths(args, url):
    """Explicit absolute (out_dir, store_path) for a run.

    Bug3 (WinError 5 'reports'): the installed app's cwd is its
    read-only install folder, so a missing or relative output path
    must NEVER reach the engine as-is. The Rust shell passes
    ``app_data_dir``/``out_dir``/``store_path`` explicitly; anything
    missing or relative here is re-rooted under per-user app-data
    (``%APPDATA%\\com.fyntirix.anexo`` on Windows, equivalents on
    macOS/Linux — see ai_qa.app_paths), directories are created,
    and pre-fix legacy data is migrated across (copied, originals
    kept). Absolute caller paths (tests, smoke) are kept as-is.
    """
    from ai_qa import app_paths
    base = args.get("app_data_dir")
    raw_out = args.get("out_dir") or args.get("output_dir")
    raw_store = args.get("store_path")
    domain = urlparse(url if "://" in url else f"https://{url}").netloc \
        or "local-file"
    out_dir = app_paths.resolve_output_dir(raw_out, domain, base)
    store_path = app_paths.resolve_store_path(raw_store, base)
    uses_app_data = bool(base or os.environ.get(
        app_paths.ENV_OVERRIDE)) or not (
            raw_out and Path(raw_out).expanduser().is_absolute()
            and raw_store
            and Path(raw_store).expanduser().is_absolute())
    if uses_app_data:
        app_paths.migrate_legacy(base)
    out_dir.mkdir(parents=True, exist_ok=True)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    return str(out_dir), str(store_path)


def _resolve_store_path(args):
    """Explicit absolute workspace-DB path for list_projects."""
    from ai_qa import app_paths
    base = args.get("app_data_dir")
    raw_store = args.get("store_path")
    store_path = app_paths.resolve_store_path(raw_store, base)
    if base or not (raw_store
                    and Path(raw_store).expanduser().is_absolute()):
        app_paths.migrate_legacy(base)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    return str(store_path)


# ------------------------------------------------------------- discovery
_BROWSER_CANDIDATES = {
    "darwin": [
        ("Google Chrome",
         "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        ("Microsoft Edge",
         "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        ("Brave Browser",
         "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
        ("Arc", "/Applications/Arc.app/Contents/MacOS/Arc"),
        ("Chromium", "/Applications/Chromium.app/Contents/MacOS/Chromium"),
    ],
    "linux": [
        ("Google Chrome", "/usr/bin/google-chrome"),
        ("Google Chrome", "/usr/bin/google-chrome-stable"),
        ("Chromium", "/usr/bin/chromium"),
        ("Chromium", "/usr/bin/chromium-browser"),
        ("Microsoft Edge", "/usr/bin/microsoft-edge"),
        ("Brave Browser", "/usr/bin/brave-browser"),
    ],
}
_PATH_NAMES = ("google-chrome", "google-chrome-stable", "chromium",
               "chromium-browser", "microsoft-edge", "brave-browser",
               "chrome", "msedge", "brave")


def _windows_candidates(env=None):
    env = env if env is not None else os.environ
    roots = [env.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)",
                                  "LocalAppData")]
    rels = [("Google Chrome", r"Google\Chrome\Application\chrome.exe"),
            ("Microsoft Edge", r"Microsoft\Edge\Application\msedge.exe"),
            ("Brave Browser",
             r"BraveSoftware\Brave-Browser\Application\brave.exe")]
    return [(name, str(Path(root) / rel))
            for root in roots if root for name, rel in rels]


def discover_browsers(env=None, which=None, exists=None):
    """Find installed Chromium-family browsers. Never launches anything.

    Returns [{name, path, source}] de-duplicated by resolved path.
    ``which``/``exists`` are injectable for tests.
    """
    which = which or shutil.which
    exists = exists or (lambda p: Path(p).is_file())
    system = platform.system().lower()
    candidates = []
    if system == "windows":
        candidates += [(n, p, "program_files")
                       for n, p in _windows_candidates(env)]
    else:
        candidates += [(n, p, "known_path")
                       for n, p in _BROWSER_CANDIDATES.get(system, [])]
    for name in _PATH_NAMES:
        found = which(name)
        if found:
            candidates.append((name, found, "path"))
    seen, out = set(), []
    for name, path, source in candidates:
        key = os.path.normcase(os.path.abspath(str(path)))
        if key in seen or not exists(path):
            continue
        seen.add(key)
        out.append({"name": name, "path": str(path), "source": source})
    return out


def playwright_available():
    return importlib.util.find_spec("playwright") is not None


def healthcheck_payload():
    browsers = discover_browsers()
    try:
        from ai_qa import app_paths
        paths = {"app_data_dir": str(app_paths.app_data_dir()),
                 "reports_dir": str(app_paths.reports_dir()),
                 "store_path": str(app_paths.default_store_path())}
    except Exception:
        paths = {}
    return {"status": "ok", "v": PROTOCOL_V, "sidecar": SIDECAR_NAME,
            "version": SIDECAR_VERSION, **paths,
            "python": platform.python_version(),
            "platform": platform.system().lower(),
            "arch": platform.machine(),
            "playwright_available": playwright_available(),
            "browsers_found": len(browsers),
            "commands": list(COMMANDS)}


# ------------------------------------------------------------------- runs
class Sidecar:
    """Stateful NDJSON command handler (one process, many commands)."""

    def __init__(self, out=None):
        self.out = out
        self._cancel = {}          # run_id -> threading.Event
        self._threads = {}         # run_id -> Thread
        self._lock = threading.Lock()
        self._attach = None        # {run_id, endpoint, mode, pw, browser}
        self._memory_baseline = {}  # run_id -> snapshot dict

    # -- plumbing ------------------------------------------------------
    def _emit(self, event_type, payload=None, run_id=""):
        return emit(event_type, payload, run_id=run_id, out=self.out)

    def _error(self, run_id, code, message, request_id=None):
        payload = {"code": code, "message": _redact(message)}
        if request_id:
            payload["request_id"] = request_id
        return self._emit("error", payload, run_id=run_id)

    # -- commands ------------------------------------------------------
    def handle(self, request):
        """Dispatch one parsed command. Returns False to stop serving."""
        if not isinstance(request, dict):
            self._error("", "bad_request", "Command must be a JSON object.")
            return True
        cmd = str(request.get("cmd") or request.get("command") or
                  request.get("action") or "").strip()
        args = dict(request.get("args") or {})
        for key, value in request.items():
            if key not in ("cmd", "command", "action", "args"):
                args.setdefault(key, value)
        request_id = args.get("request_id") or request.get("id")
        run_id = str(args.get("run_id") or "")

        # Legacy one-shot shapes (pre-NDJSON Rust): {"url": ...}
        if not cmd and args.get("url"):
            cmd = "start_url_run"
        if cmd == "list_projects":
            return self._list_projects(args, request_id)
        if cmd == "healthcheck":
            payload = healthcheck_payload()
            if request_id:
                payload["request_id"] = request_id
            self._emit("ready", payload, run_id=run_id)
            return True
        if cmd == "discover_browsers":
            browsers = discover_browsers()
            payload = {"browsers": browsers, "count": len(browsers)}
            if request_id:
                payload["request_id"] = request_id
            if not browsers:
                payload["guidance"] = (
                    "No Chromium browser detected. Install a managed "
                    "browser or select a browser path.")
            self._emit("done", payload, run_id=run_id)
            return True
        if cmd == "start_url_run":
            self._start_url_run(args, request_id)
            return True
        if cmd == "attach_live_browser":
            self._attach_live_browser(args, request_id)
            return True
        if cmd == "inspect_page_state":
            self._inspect_page_state(args, request_id)
            return True
        if cmd == "capture_memory_delta":
            self._capture_memory_delta(args, request_id)
            return True
        if cmd == "cancel_run":
            cancelled = self.cancel(run_id)
            self._emit("done", {"command": cmd, "run_id": run_id,
                                "cancelled": cancelled,
                                "request_id": request_id},
                       run_id=run_id)
            return True
        if cmd == "shutdown":
            self.cancel_all()
            self._close_attach()
            self._emit("done", {"command": cmd, "status": "shutting_down",
                                "request_id": request_id}, run_id=run_id)
            return False
        self._error(run_id, "unknown_command",
                    f"Unknown command {cmd!r}. Supported: "
                    + ", ".join(COMMANDS), request_id)
        return True

    def cancel(self, run_id):
        with self._lock:
            event = self._cancel.get(run_id)
        if event is None:
            return False
        event.set()
        return True

    def cancel_all(self):
        with self._lock:
            events = list(self._cancel.values())
        for event in events:
            event.set()

    # -- list_projects (legacy surface, kept for migration) -------------
    def _list_projects(self, args, request_id):
        try:
            from ai_qa.persistence import Store
            store = Store(_resolve_store_path(args))
            try:
                projects = store.list_projects()
                for proj in projects:
                    proj["runs"] = store.list_runs(proj["id"], limit=5)
                payload = {"projects": scrub_forbidden(projects),
                           "store_path": str(store.path)}
            finally:
                store.close()
        except Exception as exc:  # never crash the protocol loop
            self._error("", "list_projects_failed", str(exc), request_id)
            return True
        if request_id:
            payload["request_id"] = request_id
        self._emit("done", payload)
        return True

    # -- start_url_run ---------------------------------------------------
    def _start_url_run(self, args, request_id):
        run_id = str(args.get("run_id") or uuid.uuid4())
        url = str(args.get("url") or "").strip()
        if not url:
            self._error(run_id, "missing_url",
                        "Enter a website URL first.", request_id)
            return
        parsed = urlparse(url if "://" in url else f"https://{url}")
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            self._error(run_id, "invalid_url",
                        f"Only http(s) URLs can be debugged: {url!r}",
                        request_id)
            return
        with self._lock:
            if run_id in self._threads and \
                    self._threads[run_id].is_alive():
                self._error(run_id, "run_already_active",
                            f"Run {run_id} is already active.", request_id)
                return
            cancel_event = threading.Event()
            self._cancel[run_id] = cancel_event
            thread = threading.Thread(
                target=self._run_url, args=(run_id, url, args,
                                            cancel_event, request_id),
                name=f"anexo-run-{run_id[:8]}", daemon=True)
            self._threads[run_id] = thread
        thread.start()

    def _run_url(self, run_id, url, args, cancel_event, request_id):
        from ai_qa import telemetry
        ring = telemetry.RingBuffer(capacity=100_000)

        def progress(message, fraction=None):
            clean = _redact(message)
            ring.push({"severity": "info", "source": "capture",
                       "message": clean})
            payload = {"message": clean, "fraction": fraction}
            if request_id:
                payload["request_id"] = request_id
            self._emit("progress", payload, run_id=run_id)

        out_dir = None
        try:
            import auditor
            # Explicit absolute app-data paths, always (Bug3): a
            # missing/relative out_dir would resolve against the
            # installed app's read-only cwd and die with WinError 5.
            out_dir, store_path = _resolve_run_paths(args, url)
            result = auditor.run_audit(
                url, preset=args.get("preset", "Standard"),
                max_pages=args.get("max_pages"),
                max_links=args.get("max_links"),
                out_dir=out_dir,
                progress_callback=progress,
                project={"name": args.get("project") or url, "url": url},
                store_path=store_path,
                cancel_event=cancel_event)
        except Exception as exc:
            code = "cancelled" if cancel_event.is_set() else "run_failed"
            self._error(run_id, code, str(exc), request_id)
            return
        finally:
            with self._lock:
                self._cancel.pop(run_id, None)

        result = scrub_forbidden(result)
        result["debug_focus"] = True
        result["output_dir"] = out_dir
        snapshot = ring.snapshot()
        result["telemetry"] = {
            "log_events": ring.snapshot(limit=200),
            "clusters": telemetry.cluster_logs(
                [e["message"] for e in snapshot]),
            "dropped": ring.dropped,
        }
        browser = result.get("browser") or {}
        for message in browser.get("console_errors") or []:
            self._emit("exception",
                       {"message": _redact(message), "source": "console"},
                       run_id=run_id)
        if browser.get("screenshot"):
            self._emit("screenshot",
                       {"path": browser["screenshot"],
                        "reason": "url_run_capture"}, run_id=run_id)
        payload = {"command": "start_url_run", "status": "completed",
                   "result": result}
        if request_id:
            payload["request_id"] = request_id
        self._emit("done", payload, run_id=run_id)

    # -- live browser attach / inspect / memory -------------------------
    @staticmethod
    def _loopback_cdp(endpoint):
        parsed = urlparse(str(endpoint or ""))
        return parsed.scheme in ("http", "https", "ws", "wss") and \
            parsed.hostname in ("127.0.0.1", "localhost", "::1")

    def _attach_live_browser(self, args, request_id):
        run_id = str(args.get("run_id") or uuid.uuid4())
        endpoint = str(args.get("cdp_endpoint") or
                       args.get("endpoint") or "").strip()
        if not endpoint:
            self._error(run_id, "missing_cdp_endpoint",
                        "cdp_endpoint is required (e.g. "
                        "http://127.0.0.1:9222).", request_id)
            return
        if not self._loopback_cdp(endpoint):
            self._error(run_id, "cdp_not_loopback",
                        "Live attach is loopback-only; refusing "
                        f"non-local CDP endpoint {endpoint!r}.", request_id)
            return
        self._close_attach()
        ring_seconds = args.get("ring_seconds", 60)
        if playwright_available():
            try:
                from playwright.sync_api import sync_playwright
                pw = sync_playwright().start()
                browser = pw.chromium.connect_over_cdp(endpoint)
                pages = [p for ctx in browser.contexts for p in ctx.pages]
                self._attach = {"run_id": run_id, "endpoint": endpoint,
                                "mode": "playwright_cdp", "pw": pw,
                                "browser": browser}
                self._emit("page_state", {
                    "command": "attach_live_browser", "status": "attached",
                    "mode": "playwright_cdp", "ring_seconds": ring_seconds,
                    "request_id": request_id,
                    "pages": [{"url": _redact(p.url),
                               "title": _safe_title(p)} for p in pages],
                }, run_id=run_id)
                return
            except Exception as exc:
                log_stderr(f"playwright attach failed, CDP HTTP fallback: "
                           f"{exc}")
        # Stdlib fallback: CDP HTTP discovery only. About its limits:
        # page_state lists targets; JS evaluation needs Playwright.
        try:
            targets = self._cdp_targets(endpoint)
        except Exception as exc:
            self._error(run_id, "cdp_unreachable",
                        f"Could not reach CDP at {endpoint}: {exc}",
                        request_id)
            return
        self._attach = {"run_id": run_id, "endpoint": endpoint,
                        "mode": "cdp_http", "targets": targets}
        self._emit("page_state", {
            "command": "attach_live_browser", "status": "attached",
            "mode": "cdp_http", "ring_seconds": ring_seconds,
            "request_id": request_id,
            "pages": [{"url": _redact(t.get("url", "")),
                       "title": t.get("title", ""),
                       "type": t.get("type", "")} for t in targets],
            "note": "Playwright not installed: target discovery only, "
                    "JS inspection unavailable.",
        }, run_id=run_id)

    @staticmethod
    def _cdp_targets(endpoint, timeout=5):
        base = endpoint.rstrip("/")
        if base.startswith(("ws://", "wss://")):
            base = "http://" + base.split("://", 1)[1].split("/")[0]
        with urllib.request.urlopen(f"{base}/json/list",
                                    timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "ignore"))
        return data if isinstance(data, list) else []

    def _attached_page(self):
        if not self._attach or self._attach.get("mode") != "playwright_cdp":
            return None
        for ctx in self._attach["browser"].contexts:
            if ctx.pages:
                return ctx.pages[0]
        return None

    def _close_attach(self):
        attach, self._attach = self._attach, None
        if not attach:
            return
        # connect_over_cdp: closing detaches; it must not kill the
        # user's browser. Playwright's Browser.close() on a CDP
        # connection only closes the connection.
        try:
            if attach.get("browser") is not None:
                attach["browser"].close()
        except Exception:
            pass
        try:
            if attach.get("pw") is not None:
                attach["pw"].stop()
        except Exception:
            pass

    def _inspect_page_state(self, args, request_id):
        run_id = str(args.get("run_id") or
                     (self._attach or {}).get("run_id") or "")
        if not self._attach:
            self._error(run_id, "not_attached",
                        "No live browser attached; call "
                        "attach_live_browser first.", request_id)
            return
        selector_or_expr = args.get("selector_or_expr") or \
            args.get("selector") or args.get("expr")
        page = self._attached_page()
        if page is None:
            targets = []
            try:
                targets = self._cdp_targets(self._attach["endpoint"])
            except Exception:
                targets = self._attach.get("targets") or []
            self._emit("page_state", {
                "command": "inspect_page_state", "mode": "cdp_http",
                "request_id": request_id,
                "pages": [{"url": _redact(t.get("url", "")),
                           "title": t.get("title", "")} for t in targets],
                "note": "Selector/expression evaluation needs Playwright; "
                        "returning live target list only.",
            }, run_id=run_id)
            return
        try:
            state = page.evaluate(
                """() => ({
                  url: location.href, title: document.title,
                  ready_state: document.readyState,
                  dom_nodes: document.getElementsByTagName('*').length,
                  local_storage_keys: Object.keys(localStorage),
                  session_storage_keys: Object.keys(sessionStorage),
                })""")
            state["url"] = _redact(state.get("url", ""))
            if selector_or_expr:
                expr = str(selector_or_expr)[:2000]
                if _looks_like_selector(expr):
                    state["selector"] = expr
                    state["matches"] = page.locator(expr).count()
                    state["first_text"] = _redact(
                        page.locator(expr).first.inner_text(
                            timeout=2000)[:500]) \
                        if state["matches"] else None
                else:
                    state["expr"] = expr
                    state["value"] = _json_safe(page.evaluate(expr))
        except Exception as exc:
            self._error(run_id, "inspect_failed", str(exc), request_id)
            return
        state.update({"command": "inspect_page_state",
                      "mode": "playwright_cdp", "request_id": request_id})
        self._emit("page_state", scrub_forbidden(state), run_id=run_id)

    def _capture_memory_delta(self, args, request_id):
        run_id = str(args.get("run_id") or
                     (self._attach or {}).get("run_id") or "default")
        label = str(args.get("label") or "")
        snapshot = _process_memory()
        page = self._attached_page()
        if page is not None:
            try:
                snapshot["page"] = page.evaluate(
                    """() => ({
                      dom_nodes:
                        document.getElementsByTagName('*').length,
                      js_heap_used_bytes:
                        (performance.memory || {}).usedJSHeapSize || null,
                      js_heap_total_bytes:
                        (performance.memory || {}).totalJSHeapSize || null,
                    })""")
            except Exception as exc:
                snapshot["page_error"] = _redact(str(exc))
        previous = self._memory_baseline.get(run_id)
        delta = {}
        if previous:
            for key in ("rss_bytes",):
                if snapshot.get(key) is not None and \
                        previous.get(key) is not None:
                    delta[key] = snapshot[key] - previous[key]
            prev_page = previous.get("page") or {}
            cur_page = snapshot.get("page") or {}
            for key in ("dom_nodes", "js_heap_used_bytes"):
                if cur_page.get(key) is not None and \
                        prev_page.get(key) is not None:
                    delta[key] = cur_page[key] - prev_page[key]
        self._memory_baseline[run_id] = snapshot
        self._emit("memory_delta", {
            "command": "capture_memory_delta", "label": label,
            "scope": "page+sidecar_process" if page is not None
                     else "sidecar_process",
            "snapshot": snapshot, "delta": delta,
            "baseline": previous is None, "request_id": request_id,
        }, run_id=run_id)


def _safe_title(page):
    try:
        return page.title()
    except Exception:
        return ""


def _looks_like_selector(expr):
    expr = expr.strip()
    if not expr or " " in expr or "(" in expr:
        return False
    return expr[0] in "#.[" or \
        expr.replace("-", "").replace("_", "").isalnum()


def _json_safe(value, limit=4000):
    try:
        text = json.dumps(value, default=str)
    except (TypeError, ValueError):
        return _redact(str(value))[:limit]
    if len(text) > limit:
        return _redact(text)[:limit] + "...[truncated]"
    return json.loads(_redact(text)) if isinstance(value, str) else value


def _process_memory():
    """Sidecar process RSS (bytes) via stdlib only; None if unknown."""
    rss = None
    try:  # Linux
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1]) * 1024
                break
    except Exception:
        pass
    if rss is None:
        try:
            import resource
            rss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            if platform.system() != "Darwin":  # Linux reports KiB
                rss *= 1024
        except Exception:
            rss = None
    return {"rss_bytes": rss, "pid": os.getpid()}


# ------------------------------------------------------------ legacy shim
def legacy_main(stdin=None, stdout=None):
    """Pre-NDJSON one-shot protocol, kept until Rust supervisor lands.

    One JSON request on stdin; {type:progress|result|error} lines out.
    New code MUST use the NDJSON v1 loop in ``serve``.
    """
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout

    def legacy_emit(obj):
        stdout.write(json.dumps(obj, default=str) + "\n")
        stdout.flush()

    try:
        req = json.loads(stdin.readline() or "{}")
    except json.JSONDecodeError as exc:
        legacy_emit({"type": "error", "message": f"Bad request JSON: {exc}"})
        return 2
    if req.get("action") == "list_projects":
        from ai_qa.persistence import Store
        store = Store(_resolve_store_path(req))
        try:
            projects = store.list_projects()
            for proj in projects:
                proj["runs"] = store.list_runs(proj["id"], limit=5)
            legacy_emit({"type": "result", "result": {
                "projects": scrub_forbidden(projects),
                "store_path": str(store.path)}})
        finally:
            store.close()
        return 0
    url = str(req.get("url", "")).strip()
    if not url:
        legacy_emit({"type": "error",
                     "message": "Enter a website URL first."})
        return 2
    import auditor
    from ai_qa import telemetry
    ring = telemetry.RingBuffer(capacity=100_000)

    def progress(message, fraction=None):
        ring.push({"severity": "info", "source": "audit",
                   "message": _redact(message)})
        legacy_emit({"type": "progress", "message": message,
                     "fraction": fraction})

    try:
        # Explicit absolute app-data paths, always (Bug3 WinError 5):
        # this legacy protocol is what the Rust shell spawns today.
        out_dir, store_path = _resolve_run_paths(req, url)
        result = auditor.run_audit(
            url, preset=req.get("preset", "Standard"),
            max_pages=req.get("max_pages"), max_links=req.get("max_links"),
            out_dir=out_dir, progress_callback=progress,
            project={"name": req.get("project") or url, "url": url},
            store_path=store_path)
    except Exception as exc:
        legacy_emit({"type": "error", "message": str(exc)})
        return 2
    result = scrub_forbidden(result)
    result["debug_focus"] = True
    result["output_dir"] = out_dir
    result["telemetry"] = {
        "log_events": ring.snapshot(limit=200),
        "clusters": telemetry.cluster_logs(
            [e["message"] for e in ring.snapshot()]),
    }
    legacy_emit({"type": "result", "result": result})
    return 0


# ------------------------------------------------------------------ serve
def serve(stdin=None, stdout=None):
    """NDJSON v1 loop: ready frame, then one command per stdin line."""
    stdin = stdin if stdin is not None else sys.stdin
    sidecar = Sidecar(out=stdout)
    emit("ready", healthcheck_payload(), out=stdout)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            sidecar._error("", "bad_json", f"Invalid JSON line: {exc}")
            continue
        try:
            keep_going = sidecar.handle(request)
        except Exception as exc:  # protocol loop must survive bad input
            log_stderr(f"handler error: {exc!r}")
            sidecar._error("", "internal_error", str(exc))
            keep_going = True
        if not keep_going:
            break
    sidecar.cancel_all()
    sidecar._close_attach()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog=SIDECAR_NAME,
        description="Anexo - Debug Agent Python capture sidecar "
                    "(NDJSON v1 over stdin/stdout).")
    parser.add_argument("--healthcheck", action="store_true",
                        help='print {"status":"ok","v":1,...} and exit 0')
    parser.add_argument("--version", action="store_true",
                        help="print sidecar version and exit 0")
    parser.add_argument("--legacy", action="store_true",
                        help="pre-NDJSON one-shot protocol (migration only)")
    args = parser.parse_args(argv)
    if args.healthcheck:
        print(json.dumps(healthcheck_payload()))
        return 0
    if args.version:
        print(f"{SIDECAR_NAME} {SIDECAR_VERSION} (protocol v{PROTOCOL_V})")
        return 0
    if args.legacy:
        return legacy_main()
    return serve()


if __name__ == "__main__":
    sys.exit(main())

"""User app-data paths: the ONLY place Anexo writes by default.

Bug3 (v1.1.1, Windows WinError 5 'reports'): the installed app's
working directory is its install folder (e.g. under Program Files),
which a normal user cannot write to. Default report output used to
be the relative path ``reports/<domain>``, so Start Session died on
``mkdir`` before any debugging happened. Every default write now
lands in the per-user app-data directory for bundle id
``com.fyntirix.anexo`` — the same directory Tauri's
``app.path().app_data_dir()`` resolves to:

- Windows: ``%APPDATA%\\com.fyntirix.anexo``
- macOS:   ``~/Library/Application Support/com.fyntirix.anexo``
- Linux:   ``$XDG_DATA_HOME/com.fyntirix.anexo``
           (default ``~/.local/share/com.fyntirix.anexo``)

The Rust shell passes its resolved app-data dir to the sidecar
explicitly (``app_data_dir`` arg + ``ANEXO_APP_DATA_DIR`` env); the
env var / ``base`` parameters here are that override, and also let
tests point every write at a temp dir. Nothing in this module ever
resolves a default path relative to the current working directory.

Legacy locations written by older versions are migrated (copied,
never moved or deleted, and only where the new file does not yet
exist) on first use: ``~/AI-QA-Agent-Reports/`` (workspace DB +
per-domain reports), ``~/Anexo-Reports/`` (Rust exports), and a
cwd-relative ``reports/`` folder from pre-fix runs that happened to
be writable. Migration failures never break a run.
"""
import os
import re
import shutil
import sys
from pathlib import Path

APP_ID = "com.fyntirix.anexo"
ENV_OVERRIDE = "ANEXO_APP_DATA_DIR"

_REPORT_FILES = ("report.json", "report.md", "report.html",
                 "screenshot.png")
_EXPORT_FILES = ("report.json", "report.md", "report.html")


def app_data_dir(base=None, env=None, platform=None, home=None):
    """Per-user app-data dir for com.fyntirix.anexo (absolute).

    ``base`` (explicit, from the Rust shell) wins, then the
    ``ANEXO_APP_DATA_DIR`` env var, then the platform default.
    ``env``/``platform``/``home`` are injectable for tests; platform
    uses ``sys.platform`` spellings (win32/darwin/linux).
    """
    env = os.environ if env is None else env
    explicit = base or env.get(ENV_OVERRIDE)
    if explicit:
        return Path(explicit).expanduser().resolve()
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else Path(home)
    if platform.startswith("win"):
        roaming = env.get("APPDATA")
        root = Path(roaming) if roaming else \
            home / "AppData" / "Roaming"
        return root / APP_ID
    if platform == "darwin":
        return home / "Library" / "Application Support" / APP_ID
    xdg = env.get("XDG_DATA_HOME")
    root = Path(xdg).expanduser() if xdg else home / ".local" / "share"
    return root / APP_ID


def reports_dir(base=None, **kw):
    return app_data_dir(base, **kw) / "reports"


def exports_dir(base=None, **kw):
    return app_data_dir(base, **kw) / "exports"


def default_store_path(base=None, **kw):
    return app_data_dir(base, **kw) / "workspace.db"


def sanitize_domain(domain):
    """Filesystem-safe folder name for a host[:port] (Windows-safe).

    ``localhost:3000`` and IPv6 literals contain characters Windows
    forbids in path components; the old relative default broke on
    those too, even from a writable cwd.
    """
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(domain or "")).strip("._")
    return name or "local-file"


def default_report_dir(domain, base=None, **kw):
    return reports_dir(base, **kw) / sanitize_domain(domain)


def ensure_app_dirs(base=None, **kw):
    """Create app-data + reports + exports; return the app-data dir."""
    root = app_data_dir(base, **kw)
    for sub in (root, root / "reports", root / "exports"):
        sub.mkdir(parents=True, exist_ok=True)
    return root


def resolve_output_dir(out_dir, domain, base=None, **kw):
    """Absolute output dir for a run; never cwd-relative.

    Missing -> ``<app-data>/reports/<domain>``. A relative path from
    an older caller (the pre-fix Rust shell sent none, but a stale
    ``reports/<domain>`` must not resurrect the bug) is re-rooted
    under app-data instead of the (possibly read-only) cwd. An
    absolute path is the caller's explicit choice and is kept.
    """
    if not out_dir:
        return default_report_dir(domain, base, **kw)
    path = Path(out_dir).expanduser()
    if path.is_absolute():
        return path
    return app_data_dir(base, **kw) / path


def resolve_store_path(store_path, base=None, **kw):
    """Absolute workspace-DB path; same rules as resolve_output_dir."""
    if not store_path:
        return default_store_path(base, **kw)
    path = Path(store_path).expanduser()
    if path.is_absolute():
        return path
    return app_data_dir(base, **kw) / path


def _copy_if_missing(src, dst, migrated):
    try:
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            migrated.append(str(dst))
    except OSError:
        pass  # legacy data is a courtesy; never break the run


def _migrate_report_tree(src_root, dst_root, migrated):
    try:
        children = sorted(src_root.iterdir()) if src_root.is_dir() \
            else []
    except OSError:
        return
    for child in children:
        if not child.is_dir():
            continue
        for name in _REPORT_FILES:
            _copy_if_missing(child / name,
                             dst_root / sanitize_domain(child.name)
                             / name, migrated)


def migrate_legacy(base=None, home=None, cwd=None, **kw):
    """Copy pre-fix data into app-data where the new file is absent.

    Returns the list of destination paths created. Originals are
    left untouched (read-old, never delete), so a downgrade or a
    second machine profile still sees its data.
    """
    root = ensure_app_dirs(base, home=home, **kw)
    home = Path.home() if home is None else Path(home)
    cwd = Path.cwd() if cwd is None else Path(cwd)
    migrated = []
    legacy = home / "AI-QA-Agent-Reports"
    if legacy.resolve() != root.resolve():
        # Workspace DB (+ SQLite sidecars if a WAL was left behind).
        for suffix in ("", "-wal", "-shm"):
            _copy_if_missing(legacy / f"workspace.db{suffix}",
                             root / f"workspace.db{suffix}", migrated)
        _migrate_report_tree(legacy, root / "reports", migrated)
    legacy_exports = home / "Anexo-Reports"
    for name in _EXPORT_FILES:
        _copy_if_missing(legacy_exports / name,
                         root / "exports" / name, migrated)
    # Pre-fix relative reports/ under whatever cwd the app had.
    cwd_reports = cwd / "reports"
    try:
        same = cwd_reports.resolve() == (root / "reports").resolve()
    except OSError:
        same = False
    if not same:
        _migrate_report_tree(cwd_reports, root / "reports", migrated)
    return migrated

"""SQLite local persistence (blueprint §9): projects, runs, findings
with fingerprint lifecycle. Local file only.

Persist boundary policy: out-of-scope legacy (SEO/GEO/font) findings
are dropped and secrets are ALWAYS redacted before anything is
written; PII (email/phone) is redacted unless the caller passes
``redact_pii=False``. Reads apply the same scrub so rows written by
older versions never surface legacy findings or secrets again.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import app_paths
from .contracts import fingerprint
from .rules import filter_legacy_issues, is_legacy_issue
from .telemetry import redact_value

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(
  id INTEGER PRIMARY KEY, name TEXT, url TEXT, allowed_hosts TEXT,
  preset TEXT, max_pages INTEGER, created_at TEXT,
  UNIQUE(url, name));
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, project_id INTEGER, started_at TEXT,
  score INTEGER, final_url TEXT, pages_crawled INTEGER,
  comparable_pages TEXT);
CREATE TABLE IF NOT EXISTS findings(
  id INTEGER PRIMARY KEY, project_id INTEGER, fingerprint TEXT,
  rule_id TEXT, category TEXT, severity TEXT, status TEXT,
  title TEXT, page_url TEXT, first_seen TEXT, last_seen TEXT,
  last_verified TEXT, occurrence_count INTEGER DEFAULT 1,
  affected_pages TEXT DEFAULT '[]', detail TEXT DEFAULT '{}',
  UNIQUE(project_id, fingerprint));
CREATE TABLE IF NOT EXISTS occurrences(
  id INTEGER PRIMARY KEY, run_id INTEGER, fingerprint TEXT,
  page_url TEXT, status TEXT);
"""


def _now():
    return datetime.now(timezone.utc).isoformat()


def default_store_path(base=None):
    """Workspace DB inside per-user app-data (never cwd-relative,
    never the install dir — see app_paths, Bug3 WinError 5)."""
    return app_paths.default_store_path(base)


class Store:
    def __init__(self, path=None):
        if path:
            # A relative path from an older caller is re-rooted under
            # app-data, not resolved against a possibly read-only cwd.
            self.path = app_paths.resolve_store_path(path)
        else:
            # First use of the new location: copy any pre-fix
            # ~/AI-QA-Agent-Reports/workspace.db across (original
            # left in place) so history survives the move.
            app_paths.migrate_legacy()
            self.path = default_store_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self):
        self.db.close()

    # ---------------------------------------------------------- projects
    def create_project(self, name, url, allowed_hosts=None,
                       preset="Standard", max_pages=10):
        # Secrets/PII in a project URL (e.g. ?token=...) never persist.
        name, url = redact_value([name, url])
        hosts = redact_value(allowed_hosts or [])
        cur = self.db.execute(
            "INSERT OR IGNORE INTO projects(name,url,allowed_hosts,"
            "preset,max_pages,created_at) VALUES(?,?,?,?,?,?)",
            (name, url, json.dumps(hosts), preset, int(max_pages), _now()))
        self.db.commit()
        row = self.db.execute(
            "SELECT * FROM projects WHERE url=? AND name=?",
            (url, name)).fetchone()
        return dict(row)

    def list_projects(self):
        return [redact_value(dict(r)) for r in self.db.execute(
            "SELECT p.*, (SELECT score FROM runs WHERE project_id=p.id "
            "ORDER BY id DESC LIMIT 1) AS last_score, "
            "(SELECT started_at FROM runs WHERE project_id=p.id "
            "ORDER BY id DESC LIMIT 1) AS last_run_at, "
            "(SELECT COUNT(*) FROM findings WHERE project_id=p.id AND "
            "status IN ('confirmed','candidate','intermittent')) "
            "AS open_findings FROM projects p ORDER BY p.id")]

    def get_project(self, project_id):
        row = self.db.execute("SELECT * FROM projects WHERE id=?",
                              (project_id,)).fetchone()
        return redact_value(dict(row)) if row else None

    def list_runs(self, project_id, limit=20):
        return [redact_value(dict(r)) for r in self.db.execute(
            "SELECT * FROM runs WHERE project_id=? ORDER BY id DESC "
            "LIMIT ?", (project_id, limit))]

    def list_findings(self, project_id, status=None):
        q = "SELECT * FROM findings WHERE project_id=?"
        args = [project_id]
        if status:
            q += " AND status=?"
            args.append(status)
        q += " ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN "
        q += "'major' THEN 1 WHEN 'minor' THEN 2 ELSE 3 END, id"
        out = []
        for r in self.db.execute(q, args):
            d = dict(r)
            d["affected_pages"] = json.loads(d["affected_pages"] or "[]")
            d["detail"] = json.loads(d["detail"] or "{}")
            if is_legacy_issue({"category": d.get("category", ""),
                                "message": (d.get("detail") or {}).get(
                                    "message", "") or d.get("title", ""),
                                "ruleId": d.get("rule_id", "")}):
                continue  # pre-scrub legacy row: never surface it
            out.append(redact_value(d))
        return out

    def set_finding_status(self, project_id, fp, status):
        """User action: accept a finding (blueprint lifecycle)."""
        if status not in ("accepted", "candidate", "confirmed"):
            raise ValueError(f"Unsupported manual status: {status}")
        self.db.execute(
            "UPDATE findings SET status=? WHERE project_id=? AND "
            "fingerprint=?", (status, project_id, fp))
        self.db.commit()

    # -------------------------------------------------------------- runs
    def record_run(self, project, result, redact_pii=True):
        """Persist a run + findings; return changes vs previous run.

        Resolved ONLY when the finding's page was comparable in this run
        (homepage or crawled page fetched OK) and the assertion no longer
        fails. Page missing/unavailable -> inconclusive, never resolved.

        Legacy SEO/GEO/font findings are dropped and the whole result
        is redacted (secrets always; PII unless ``redact_pii=False``)
        BEFORE the first INSERT, so neither can reach the SQLite file.
        """
        result = redact_value(result or {}, include_pii=redact_pii)
        result["issues"] = filter_legacy_issues(result.get("issues"))
        pid = project["id"]
        comparable = {result.get("final_url", "")}
        for p in result.get("pages") or []:
            if p.get("status", 0) and p["status"] < 400:
                comparable.add(p.get("url", ""))
        prev = {r["fingerprint"]: dict(r) for r in self.db.execute(
            "SELECT * FROM findings WHERE project_id=?", (pid,))
            if not is_legacy_issue(
                {"category": r["category"] or "",
                 "message": r["title"] or "",
                 "ruleId": r["rule_id"] or ""})}
        cur = self.db.execute(
            "INSERT INTO runs(project_id,started_at,score,final_url,"
            "pages_crawled,comparable_pages) VALUES(?,?,?,?,?,?)",
            (pid, result.get("audited_at") or _now(), result.get("score"),
             result.get("final_url", ""),
             len(result.get("pages") or []),
             json.dumps(sorted(comparable))))
        run_id = cur.lastrowid
        now = _now()
        current = {}
        for issue in result.get("issues") or []:
            fp = issue.get("fingerprint") or fingerprint(issue)
            issue["fingerprint"] = fp
            current.setdefault(fp, []).append(issue)
        changes = {"new": [], "still_present": [], "resolved": [],
                   "inconclusive": [], "intermittent": []}
        for fp, items in current.items():
            first = items[0]
            pages = sorted({i.get("page_url", "") for i in items})
            status = first.get("status") or "confirmed"
            self.db.execute(
                "INSERT INTO occurrences(run_id,fingerprint,page_url,"
                "status) VALUES(?,?,?,?)",
                (run_id, fp, first.get("page_url", ""), status))
            if fp in prev:
                old = prev[fp]
                if old["status"] == "resolved":
                    status = "intermittent"
                    changes["intermittent"].append(fp)
                elif old["status"] == "accepted":
                    status = "accepted"
                    changes["still_present"].append(fp)
                else:
                    changes["still_present"].append(fp)
                merged = sorted(set(json.loads(
                    old["affected_pages"] or "[]")) | set(pages))
                self.db.execute(
                    "UPDATE findings SET status=?,severity=?,last_seen=?,"
                    "last_verified=?,occurrence_count=occurrence_count+1,"
                    "affected_pages=?,detail=? WHERE project_id=? AND "
                    "fingerprint=?",
                    (status, first.get("severity", ""), now, now,
                     json.dumps(merged),
                     json.dumps({k: first.get(k) for k in
                                 ("ruleId", "message", "location",
                                  "code_snippet", "evidence")}),
                     pid, fp))
            else:
                changes["new"].append(fp)
                self.db.execute(
                    "INSERT INTO findings(project_id,fingerprint,rule_id,"
                    "category,severity,status,title,page_url,first_seen,"
                    "last_seen,last_verified,occurrence_count,"
                    "affected_pages,detail) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,"
                    "?,?)",
                    (pid, fp, first.get("ruleId", ""),
                     first.get("category", ""),
                     first.get("severity", ""), status,
                     first.get("title", ""), first.get("page_url", ""),
                     now, now, now, 1, json.dumps(pages),
                     json.dumps({k: first.get(k) for k in
                                 ("ruleId", "message", "location",
                                  "code_snippet", "evidence")})))
            first["lifecycle_status"] = status
            first["affected_pages"] = pages
            first["occurrence_count"] = len(items)
        for fp, old in prev.items():
            if fp in current or old["status"] in ("resolved", "accepted"):
                continue
            if old["page_url"] in comparable:
                self.db.execute(
                    "UPDATE findings SET status='resolved',"
                    "last_verified=? WHERE project_id=? AND fingerprint=?",
                    (now, pid, fp))
                changes["resolved"].append(fp)
            else:
                self.db.execute(
                    "UPDATE findings SET status='inconclusive' WHERE "
                    "project_id=? AND fingerprint=?", (pid, fp))
                changes["inconclusive"].append(fp)
        self.db.commit()
        summary = {k: len(v) for k, v in changes.items()}
        return {"run_id": run_id, "changes": changes, "summary": summary,
                "comparable_pages": sorted(comparable)}

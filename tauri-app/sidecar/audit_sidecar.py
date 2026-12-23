#!/usr/bin/env python3
"""Python audit sidecar for Tauri app. Source of truth = ../../auditor.py.
Protocol: one JSON request on stdin {url, preset, max_pages, max_links,
out_dir}; JSON lines on stdout: {type:progress,...} then
{type:result, result:{...}} or {type:error, message}. Packaged builds ship
this as a PyInstaller sidecar binary (see docs/TAURI-MIGRATION.md)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def emit(obj):
    print(json.dumps(obj), flush=True)


def list_projects(req):
    from ai_qa.persistence import Store
    store = Store(req.get("store_path") or None)
    try:
        projects = store.list_projects()
        for proj in projects:
            proj["runs"] = store.list_runs(proj["id"], limit=5)
        return {"projects": projects, "store_path": str(store.path)}
    finally:
        store.close()


def main():
    req = json.loads(sys.stdin.readline() or "{}")
    if req.get("action") == "list_projects":
        emit({"type": "result", "result": list_projects(req)})
        return 0
    url = req.get("url", "").strip()
    if not url:
        emit({"type": "error", "message": "Enter a website URL first."})
        return 2
    import auditor
    from ai_qa import telemetry

    ring = telemetry.RingBuffer(capacity=100_000)

    def progress(message, fraction=None):
        ring.push({"severity": "info", "source": "audit",
                   "message": telemetry.redact_secrets(str(message))})
        emit({"type": "progress", "message": message, "fraction": fraction})

    try:
        result = auditor.run_audit(
            url, preset=req.get("preset", "Standard"),
            max_pages=req.get("max_pages"), max_links=req.get("max_links"),
            out_dir=req.get("out_dir"), progress_callback=progress,
            project={"name": req.get("project") or url, "url": url},
            store_path=req.get("store_path"))
    except Exception as e:  # AuditError + friendly fallback
        emit({"type": "error", "message": str(e)})
        return 2
    # Debugging pivot 2026-12-23: marketing-audit checks deprecated/hidden
    # from default product surface (code/tests kept in Python engine for
    # migration safety; separate later product). Debugging kept fully.
    hidden = {"SEO", "GEO/AEO", "Fonts"}
    result["issues"] = [i for i in result.get("issues", [])
                        if i.get("category") not in hidden]
    result["issues_by_category"] = {
        k: v for k, v in (result.get("issues_by_category") or {}).items()
        if k not in hidden}
    result["debug_focus"] = True
    result["telemetry"] = {
        "log_events": ring.snapshot(limit=200),
        "clusters": telemetry.cluster_logs(
            [e["message"] for e in ring.snapshot()]),
    }
    emit({"type": "result", "result": result})
    return 0


if __name__ == "__main__":
    sys.exit(main())

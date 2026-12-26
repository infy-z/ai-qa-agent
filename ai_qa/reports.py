"""Report section builders (blueprint §8/§20): coverage, changes,
manual-review tasks — shared by Markdown/HTML renderers in auditor.py.
"""
import html as _html

from .rules import FORBIDDEN_CATEGORIES
from .telemetry import redact_value


def _clean(result, redact_pii=True):
    """One redactor + legacy-category drop for every report section.

    Secrets are always redacted; PII follows the default (on). The
    auditor's export path applies the user's PII toggle before this,
    and re-redacting here is idempotent.
    """
    clean = redact_value(result or {}, include_pii=redact_pii)
    cov = clean.get("coverage") or {}
    cats = cov.get("categories") or {}
    for cat in list(cats):
        if cat in FORBIDDEN_CATEGORIES:
            del cats[cat]
    cov["skipped_checks"] = [
        s for s in cov.get("skipped_checks") or []
        if s.get("category") not in FORBIDDEN_CATEGORIES]
    return clean


def coverage_md(result, redact_pii=True):
    result = _clean(result, redact_pii)
    cov = result.get("coverage") or {}
    if not cov:
        return []
    lines = ["## Coverage (reported counts — skipped ≠ passed)", "",
             f"Rendering: {cov.get('rendering', '')}  ",
             f"Pages crawled: {cov.get('pages_crawled', '?')} · "
             f"Links checked: {cov.get('links_checked', '?')}/"
             f"{cov.get('links_discovered', '?')} · "
             f"Severe confirmed failures: "
             f"{cov.get('severe_confirmed_failures', 0)}", "",
             "| Category | Checked | Passed | Failed | Skipped | "
             "Inconclusive | Findings |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for cat, c in (cov.get("categories") or {}).items():
        lines.append(f"| {cat} | {c['checked']} | {c['passed']} | "
                     f"{c['failed']} | {c['skipped']} | "
                     f"{c['inconclusive']} | {c['findings']} |")
    lines += ["", "Skipped checks (excluded from denominators):"]
    for s in cov.get("skipped_checks") or []:
        lines.append(f"- {s['check']} ({s['category']}): {s['reason']}")
    lines.append("")
    return lines


def changes_md(result, redact_pii=True):
    result = _clean(result, redact_pii)
    ch = result.get("changes") or {}
    if not ch:
        return []
    s = ch.get("summary") or {}
    return ["## Changes since last run", "",
            f"New: {s.get('new', 0)} · Still present: "
            f"{s.get('still_present', 0)} · Resolved (verified by "
            f"comparable recheck): {s.get('resolved', 0)} · "
            f"Intermittent: {s.get('intermittent', 0)} · "
            f"Inconclusive (page not comparable): "
            f"{s.get('inconclusive', 0)}", ""]


def manual_md(result, redact_pii=True):
    result = _clean(result, redact_pii)
    tasks = result.get("manual_review_tasks") or []
    if not tasks:
        return []
    lines = ["## Manual-review tasks (automation limits)", ""]
    for t in tasks:
        lines.append(f"- **{t['id']} {t['area']}:** {t['task']} "
                     f"_({t['reason']})_")
    lines.append("")
    return lines


def platform_md(result, redact_pii=True):
    result = _clean(result, redact_pii)
    p = result.get("platform") or {}
    if not p:
        return []
    return [f"Platform detected: **{p.get('platform')}** "
            f"({p.get('confidence')} confidence) — "
            f"{'; '.join(p.get('evidence') or [])}", ""]


def coverage_html(result, redact_pii=True):
    result = _clean(result, redact_pii)
    cov = result.get("coverage") or {}
    if not cov:
        return ""
    rows = "".join(
        f"<tr><td>{_html.escape(cat)}</td><td>{c['checked']}</td>"
        f"<td>{c['passed']}</td><td>{c['failed']}</td>"
        f"<td>{c['skipped']}</td><td>{c['inconclusive']}</td>"
        f"<td>{c['findings']}</td></tr>"
        for cat, c in (cov.get("categories") or {}).items())
    skipped = "".join(
        f"<li>{_html.escape(s['check'])} "
        f"({_html.escape(s['category'])}): "
        f"{_html.escape(s['reason'])}</li>"
        for s in cov.get("skipped_checks") or [])
    ch = (result.get("changes") or {}).get("summary") or {}
    changes = ""
    if ch:
        changes = (f"<p><b>Changes since last run:</b> new "
                   f"{ch.get('new', 0)} · still present "
                   f"{ch.get('still_present', 0)} · resolved "
                   f"{ch.get('resolved', 0)} · intermittent "
                   f"{ch.get('intermittent', 0)} · inconclusive "
                   f"{ch.get('inconclusive', 0)}</p>")
    manual = "".join(
        f"<li><b>{_html.escape(t['id'])} "
        f"{_html.escape(t['area'])}:</b> {_html.escape(t['task'])} "
        f"<span class='muted'>({_html.escape(t['reason'])})</span></li>"
        for t in result.get("manual_review_tasks") or [])
    plat = result.get("platform") or {}
    plat_html = ""
    if plat:
        plat_html = (f"<p><b>Platform:</b> "
                     f"{_html.escape(str(plat.get('platform')))} "
                     f"({_html.escape(str(plat.get('confidence')))} "
                     f"confidence)</p>")
    return ("<section class='glass'><h2>Coverage — checked / passed / "
            "failed / skipped</h2>"
            f"<p class='muted'>{_html.escape(cov.get('rendering', ''))}"
            f" · Pages crawled {cov.get('pages_crawled', '?')} · "
            f"Severe confirmed failures "
            f"{cov.get('severe_confirmed_failures', 0)} · Skipped "
            "checks are excluded from denominators and never counted "
            "as passed.</p>"
            f"{plat_html}{changes}"
            "<table><tr><th>Category</th><th>Checked</th><th>Passed</th>"
            "<th>Failed</th><th>Skipped</th><th>Inconclusive</th>"
            f"<th>Findings</th></tr>{rows}</table>"
            f"<h3>Skipped checks</h3><ul>{skipped}</ul>"
            f"<h3>Manual-review tasks</h3><ul>{manual}</ul></section>")

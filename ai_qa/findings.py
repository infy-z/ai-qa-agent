"""Findings grouping + run comparison (blueprint §6/§22)."""
from collections import Counter

from .contracts import fingerprint
from .rules import filter_legacy_issues


def annotate(issues):
    """Add fingerprint + grouped occurrence info in place; return issues.

    Out-of-scope legacy findings are removed from the list in place so
    they can never be scored, persisted, or exported downstream.
    """
    issues[:] = filter_legacy_issues(issues)
    for i in issues:
        i["fingerprint"] = fingerprint(i)
    counts = Counter(i["fingerprint"] for i in issues)
    pages = {}
    for i in issues:
        pages.setdefault(i["fingerprint"], set()).add(i.get("page_url", ""))
    for i in issues:
        i["occurrence_count"] = counts[i["fingerprint"]]
        i["affected_pages"] = sorted(pages[i["fingerprint"]])
    return issues


def lifecycle_summary(issues):
    counts = Counter(i.get("status", "candidate")
                     for i in filter_legacy_issues(issues))
    return {k: counts.get(k, 0) for k in
            ("candidate", "confirmed", "intermittent", "resolved",
             "accepted", "inconclusive")}


def compare_issue_sets(previous, current, comparable_pages=None):
    """Pure comparison used by tests/UI previews.

    Resolved only if previous page is comparable in current run.
    """
    comparable = set(comparable_pages or [])
    prev = {fingerprint(i): i for i in filter_legacy_issues(previous)}
    curr = {fingerprint(i): i for i in filter_legacy_issues(current)}
    out = {"new": [], "still_present": [], "resolved": [],
           "inconclusive": []}
    for fp in curr:
        out["still_present" if fp in prev else "new"].append(fp)
    for fp, issue in prev.items():
        if fp in curr:
            continue
        if issue.get("page_url") in comparable:
            out["resolved"].append(fp)
        else:
            out["inconclusive"].append(fp)
    out["summary"] = {k: len(v) for k, v in out.items()
                      if isinstance(v, list)}
    return out

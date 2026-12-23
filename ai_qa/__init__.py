"""AI QA Agent modular package (blueprint structure in Python).

Modules: contracts, crawl, rules, findings, persistence, platform,
accessibility, coverage, reports. auditor.py + glass_app.py remain the
compatibility entry points (CLI + Liquid Glass desktop UI).
"""
from .contracts import (LIFECYCLE, MANUAL_REVIEW_TASKS, PRESETS,
                        SCHEMA_VERSION, fingerprint, normalize_route,
                        resolve_preset)
from .rules import RULES, classify, rules_by_category
from .findings import annotate, compare_issue_sets, lifecycle_summary
from .persistence import Store, default_store_path
from .platform import detect_platform, platform_checks
from .accessibility import accessibility_checks, contrast_ratio
from .coverage import build_coverage, skipped_checks
from .crawl import allowed_hosts_for, in_scope, scope_preview
from .telemetry import (EwmaAnomalyDetector, RingBuffer, cluster_logs,
                        detect_regressions, log_fingerprint, redact_secrets)

__all__ = ["LIFECYCLE", "MANUAL_REVIEW_TASKS", "PRESETS",
           "SCHEMA_VERSION", "fingerprint", "normalize_route",
           "resolve_preset", "RULES", "classify", "rules_by_category",
           "annotate", "compare_issue_sets", "lifecycle_summary",
           "Store", "default_store_path", "detect_platform",
           "platform_checks", "accessibility_checks", "contrast_ratio",
           "build_coverage", "skipped_checks", "allowed_hosts_for",
           "in_scope", "scope_preview", "RingBuffer", "redact_secrets",
           "cluster_logs", "log_fingerprint", "EwmaAnomalyDetector",
           "detect_regressions"]

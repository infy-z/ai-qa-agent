"""Anexo - Debug Agent Python engine package.

Modules: contracts, crawl, rules, findings, persistence, platform,
accessibility, coverage, reports, telemetry. Debugging scope only
(websites, web applications, software); the Tauri sidecar in
tauri-app/sidecar/main.py is the NDJSON v1 entry point.
"""
from .contracts import (LIFECYCLE, MANUAL_REVIEW_TASKS, PRESETS,
                        SCHEMA_VERSION, fingerprint, normalize_route,
                        resolve_preset)
from .rules import (FORBIDDEN_CATEGORIES, RULES, classify,
                    filter_legacy_issues, is_legacy_issue,
                    rules_by_category)
from .findings import annotate, compare_issue_sets, lifecycle_summary
from . import app_paths
from .app_paths import (app_data_dir, default_report_dir, exports_dir,
                        migrate_legacy, reports_dir, resolve_output_dir,
                        resolve_store_path, sanitize_domain)
from .persistence import Store, default_store_path
from .platform import detect_platform, platform_checks
from .accessibility import accessibility_checks, contrast_ratio
from .coverage import build_coverage, skipped_checks
from .crawl import allowed_hosts_for, in_scope, scope_preview
from .telemetry import (EwmaAnomalyDetector, RingBuffer, cluster_logs,
                        detect_regressions, log_fingerprint, redact_secrets,
                        redact_text, redact_value)

__all__ = ["LIFECYCLE", "MANUAL_REVIEW_TASKS", "PRESETS",
           "SCHEMA_VERSION", "fingerprint", "normalize_route",
           "resolve_preset", "RULES", "classify", "rules_by_category",
           "annotate", "compare_issue_sets", "lifecycle_summary",
           "Store", "default_store_path", "app_paths", "app_data_dir",
           "reports_dir", "exports_dir", "default_report_dir",
           "resolve_output_dir", "resolve_store_path", "sanitize_domain",
           "migrate_legacy", "detect_platform",
           "platform_checks", "accessibility_checks", "contrast_ratio",
           "build_coverage", "skipped_checks", "allowed_hosts_for",
           "in_scope", "scope_preview", "RingBuffer", "redact_secrets",
           "redact_text", "redact_value", "FORBIDDEN_CATEGORIES",
           "filter_legacy_issues", "is_legacy_issue",
           "cluster_logs", "log_fingerprint", "EwmaAnomalyDetector",
           "detect_regressions"]

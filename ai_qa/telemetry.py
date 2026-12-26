"""Telemetry primitives adapted from Web Debugger Blueprint v2.0.

Adopted (translated for website QA, see docs/WEB-DEBUGGER-BLUEPRINT-REVIEW.md):
- bounded ring buffer for audit log/console events (not lock-free: single
  producer, no contention; capacity-bounded deque is the right tool)
- secret/PII redaction before anything leaves the machine (BYOK prompts,
  shareable reports)
- Drain-style log clustering via fingerprint normalisation
- EWMA + z-score anomaly detection across recheck history (regression
  detection), never on a single audit

Interface is deliberately Rust-ready: pure functions, JSON-serialisable
inputs/outputs, no I/O. If profiling ever justifies a Rust sidecar, these
signatures map 1:1 to stdio JSON-RPC methods (x-telemetry/*).
"""
import math
import re
from collections import Counter, deque

# ---------------------------------------------------------------- ring buffer
class RingBuffer:
    """Bounded in-memory event buffer; oldest events drop when full."""

    def __init__(self, capacity=100_000):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.capacity = capacity
        self._buf = deque(maxlen=capacity)
        self.dropped = 0

    def push(self, event):
        if len(self._buf) == self.capacity:
            self.dropped += 1
        self._buf.append(event)

    def extend(self, events):
        for e in events:
            self.push(e)

    def snapshot(self, severity=None, pattern=None, limit=None):
        rx = re.compile(pattern) if pattern else None
        out = []
        for e in self._buf:
            if severity and e.get("severity") != severity:
                continue
            if rx and not rx.search(str(e.get("message", ""))):
                continue
            out.append(e)
        return out[-limit:] if limit else out

    def __len__(self):
        return len(self._buf)


# ------------------------------------------------------------------- redaction
# ONE redactor for every persist/export path (report.json/md/html,
# SQLite, sidecar payloads). Policy, clearly:
#   * secrets are ALWAYS redacted — there is no toggle that turns this
#     off, because a planted API key/password must never reach a file;
#   * PII (email/phone) is redacted by default and is the only part the
#     ``include_pii=False`` toggle may keep.
_SECRET_PATTERNS = [
    # PEM private-key blocks
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?"
                r"-----END [A-Z ]*PRIVATE KEY-----", re.S), "[REDACTED]"),
    # Authorization headers / bearer tokens
    (re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._\-+/=]{8,}"),
     r"\1 [REDACTED]"),
    # key=value / key: value / "key": "value" secrets (quoted or bare)
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|"
                r"auth[_-]?token|id[_-]?token|token|password|passwd|pwd|"
                r"secret|client[_-]?secret|private[_-]?key|session[_-]?id|"
                r"cookie|set-cookie|authorization)"
                r"([\"']?\s*[:=]\s*)([\"']?)([^\s\"',;}&]+)(\3)"),
     r"\1\2\3[REDACTED]\3"),
    # Well-known token shapes
    (re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{16,}\b"), "[REDACTED]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED]"),
    (re.compile(r"\bglpat-[A-Za-z0-9_\-]{16,}\b"), "[REDACTED]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"), "[REDACTED]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"), "[REDACTED]"),
    (re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b"), "[REDACTED]"),
    # JWTs
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\."
                r"[A-Za-z0-9_\-]{8,}\b"), "[REDACTED]"),
    # Card-like long digit runs (treated as secret, never toggleable)
    (re.compile(r"(?<!\d)(?:\d[ \-]?){13,19}(?!\d)"), "[CARD]"),
]

_PII_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
     "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+91[\s\-]?)?[6-9]\d{9}(?!\d)"), "[PHONE]"),
]

# Dict keys whose whole value is a secret whatever its shape, e.g.
# {"api_key": "FAKE..."} or {"Authorization": "..."} in evidence.
_SENSITIVE_KEY_RE = re.compile(
    r"(?i)^(api[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|"
    r"id[_-]?token|token|password|passwd|pwd|secret|client[_-]?secret|"
    r"private[_-]?key|session[_-]?id|cookie|set-cookie|authorization|"
    r".*[_-](token|secret|password|passwd|api[_-]?key))$")


_INPUT_TAG_RE = re.compile(r"(?i)<input\b[^>]*>")
_SENSITIVE_ATTR_RE = re.compile(
    r"(?i)\b(?:name|id|type)\s*=\s*[\"'][^\"']*"
    r"(?:password|passwd|api[_-]?key|token|secret)[^\"']*[\"']")
_VALUE_ATTR_RE = re.compile(
    r"(?i)(\bvalue\s*=\s*)([\"'])[^\"']*\2")


def _redact_input_values(text):
    """Mask value= on password/api-key/token/secret form inputs.

    Code snippets carry raw tags like
    ``<input name='api_key' value='...'>`` where the secret is not
    adjacent to its key name, so key=value patterns alone miss it.
    """
    count = 0

    def fix(match):
        nonlocal count
        tag = match.group(0)
        if not _SENSITIVE_ATTR_RE.search(tag):
            return tag
        tag, n = _VALUE_ATTR_RE.subn(r"\1\2[REDACTED]\2", tag)
        count += n
        return tag

    return _INPUT_TAG_RE.sub(fix, text), count


def redact_text(text, include_pii=True):
    """Redact one string. Returns (clean_text, redaction_count).

    Secrets are always redacted; ``include_pii=False`` (the report
    toggle off) keeps only email/phone PII. Best-effort pattern
    matching: callers sending data to an LLM must still show the
    payload preview to the user (blueprint review, BYOK security).
    """
    if not text:
        return text, 0
    out, count = _redact_input_values(str(text))
    patterns = _SECRET_PATTERNS + (_PII_PATTERNS if include_pii else [])
    for rx, repl in patterns:
        out, n = rx.subn(repl, out)
        count += n
    return out, count


def redact_secrets(text, include_pii=True):
    """Backward-compatible alias for :func:`redact_text`."""
    return redact_text(text, include_pii=include_pii)


def redact_value(obj, include_pii=True):
    """Deep-copy ``obj`` with every string redacted (dict keys too).

    Values under sensitive keys (api_key/password/token/...) are
    replaced wholesale. Non-string scalars pass through unchanged.
    This is the single entry point persist/export code must use.
    """
    if isinstance(obj, dict):
        out = {}
        for key, value in obj.items():
            clean_key = redact_text(key, include_pii)[0] \
                if isinstance(key, str) else key
            if isinstance(key, str) and _SENSITIVE_KEY_RE.match(key) \
                    and value not in (None, "", [], {}):
                out[clean_key] = "[REDACTED]"
            else:
                out[clean_key] = redact_value(value, include_pii)
        return out
    if isinstance(obj, (list, tuple)):
        cleaned = [redact_value(v, include_pii) for v in obj]
        return tuple(cleaned) if isinstance(obj, tuple) else cleaned
    if isinstance(obj, str):
        return redact_text(obj, include_pii)[0]
    return obj


# --------------------------------------------------------------- log clustering
_NORMALISERS = [
    (re.compile(r"https?://\S+"), "<URL>"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-"
                r"[0-9a-f]{12}\b", re.I), "<UUID>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<HEX>"),
    (re.compile(r"\b\d+(?:\.\d+)?(?:ms|s|kb|mb|%)?\b", re.I), "<N>"),
    (re.compile(r"'[^']*'|\"[^\"]*\""), "<STR>"),
    (re.compile(r"\s+"), " "),
]


def log_fingerprint(message):
    """Normalise a log/console message so repeats cluster together."""
    out = str(message)
    for rx, repl in _NORMALISERS:
        out = rx.sub(repl, out)
    return out.strip().lower()


def cluster_logs(messages):
    """Group messages by fingerprint. Returns list sorted by count desc:
    [{fingerprint, count, example}] — example is redacted."""
    counts = Counter()
    examples = {}
    for m in messages:
        fp = log_fingerprint(m)
        counts[fp] += 1
        examples.setdefault(fp, redact_secrets(m)[0])
    return [{"fingerprint": fp, "count": n, "example": examples[fp]}
            for fp, n in counts.most_common()]


# ------------------------------------------------------------- anomaly (EWMA)
class EwmaAnomalyDetector:
    """EWMA mean/variance with z-score flagging, for metric history across
    rechecks (score, load time, issue count). Needs a warm-up baseline;
    a single audit can never be an anomaly."""

    def __init__(self, alpha=0.3, z_threshold=3.0, min_samples=5):
        self.alpha = alpha
        self.z_threshold = z_threshold
        self.min_samples = min_samples
        self.mean = None
        self.var = 0.0
        self.n = 0

    def observe(self, value):
        """Feed one value; return dict with anomaly flag and z-score.
        The flag is computed against the baseline BEFORE this value."""
        value = float(value)
        result = {"value": value, "n": self.n, "anomaly": False,
                  "z": None, "baseline_mean": self.mean}
        if self.mean is not None and self.n >= self.min_samples:
            sd = math.sqrt(self.var)
            if sd > 0:
                z = (value - self.mean) / sd
                result["z"] = round(z, 3)
                result["anomaly"] = abs(z) >= self.z_threshold
        if self.mean is None:
            self.mean = value
        else:
            delta = value - self.mean
            self.mean += self.alpha * delta
            self.var = (1 - self.alpha) * (self.var + self.alpha * delta ** 2)
        self.n += 1
        return result


def detect_regressions(history, alpha=0.3, z_threshold=3.0, min_samples=5):
    """history: ordered metric values (oldest first). Returns observations
    for values flagged anomalous vs their preceding baseline."""
    det = EwmaAnomalyDetector(alpha, z_threshold, min_samples)
    return [r for r in (det.observe(v) for v in history) if r["anomaly"]]

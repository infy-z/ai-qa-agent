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
_SECRET_PATTERNS = [
    # key=value / key: value secrets
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|token|"
                r"password|passwd|secret|private[_-]?key|client[_-]?secret)"
                r"(\s*[:=]\s*)(\S+)"), r"\1\2[REDACTED]"),
    # Authorization headers / bearer tokens
    (re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._\-+/=]{8,}"),
     r"\1 [REDACTED]"),
    # Well-known token shapes
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}\b"), "[REDACTED]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "[REDACTED]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"), "[REDACTED]"),
    # JWTs
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\."
                r"[A-Za-z0-9_\-]{8,}\b"), "[REDACTED]"),
    # Emails and Indian/international phone-ish numbers (PII)
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
     "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+91[\s\-]?)?[6-9]\d{9}(?!\d)"), "[PHONE]"),
    # Card-like long digit runs
    (re.compile(r"(?<!\d)(?:\d[ \-]?){13,19}(?!\d)"), "[CARD]"),
]


def redact_secrets(text):
    """Best-effort redaction. Returns (clean_text, redaction_count).

    Best-effort only: callers sending data to an LLM must still show the
    payload preview to the user (blueprint review, BYOK security).
    """
    if not text:
        return text, 0
    count = 0
    out = str(text)
    for rx, repl in _SECRET_PATTERNS:
        out, n = rx.subn(repl, out)
        count += n
    return out, count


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

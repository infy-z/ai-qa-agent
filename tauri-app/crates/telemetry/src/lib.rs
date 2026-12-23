//! Telemetry primitives translated from Web Debugger Blueprint v2.0.
//! Ring buffer, secret/PII redaction, Drain-style log clustering,
//! EWMA + z-score anomaly / regression detection. Pure, JSON-friendly.
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, VecDeque};
use std::sync::OnceLock;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct LogEvent {
    pub ts_ms: u64,
    pub severity: String, // debug|info|warning|error|critical
    pub source: String,
    pub message: String,
}

/// Bounded ring buffer (blueprint: latest 100,000 entries).
pub struct RingBuffer {
    capacity: usize,
    buf: VecDeque<LogEvent>,
    pub dropped: u64,
}
impl RingBuffer {
    pub fn new(capacity: usize) -> Self {
        assert!(capacity > 0);
        Self { capacity, buf: VecDeque::with_capacity(capacity.min(4096)), dropped: 0 }
    }
    pub fn push(&mut self, e: LogEvent) {
        if self.buf.len() == self.capacity { self.buf.pop_front(); self.dropped += 1; }
        self.buf.push_back(e);
    }
    pub fn len(&self) -> usize { self.buf.len() }
    pub fn is_empty(&self) -> bool { self.buf.is_empty() }
    pub fn snapshot(&self, severity: Option<&str>, pattern: Option<&str>, limit: Option<usize>) -> Vec<LogEvent> {
        let rx = pattern.and_then(|p| Regex::new(p).ok());
        let mut out: Vec<_> = self.buf.iter()
            .filter(|e| severity.map_or(true, |s| e.severity == s))
            .filter(|e| rx.as_ref().map_or(true, |r| r.is_match(&e.message)))
            .cloned().collect();
        if let Some(l) = limit { if out.len() > l { out = out.split_off(out.len() - l); } }
        out
    }
}

fn patterns() -> &'static Vec<(Regex, &'static str)> {
    static P: OnceLock<Vec<(Regex, &'static str)>> = OnceLock::new();
    P.get_or_init(|| vec![
        (Regex::new(r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|secret|private[_-]?key|client[_-]?secret)(\s*[:=]\s*)(\S+)").unwrap(), "$1$2[REDACTED]"),
        (Regex::new(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._\-+/=]{8,}").unwrap(), "$1 [REDACTED]"),
        (Regex::new(r"\bsk-[A-Za-z0-9_\-]{16,}\b").unwrap(), "[REDACTED]"),
        (Regex::new(r"\bghp_[A-Za-z0-9]{20,}\b").unwrap(), "[REDACTED]"),
        (Regex::new(r"\bAKIA[0-9A-Z]{16}\b").unwrap(), "[REDACTED]"),
        (Regex::new(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b").unwrap(), "[REDACTED]"),
        (Regex::new(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b").unwrap(), "[REDACTED]"),
        (Regex::new(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b").unwrap(), "[EMAIL]"),
        (Regex::new(r"(?:\+91[\s\-]?)?[6-9]\d{9}\b").unwrap(), "[PHONE]"),
    ])
}

/// Redact secrets/PII before anything leaves the machine (BYOK prompts,
/// shareable reports). Mirrors ai_qa/telemetry.py.
pub fn redact_secrets(text: &str) -> String {
    let mut out = text.to_string();
    for (rx, rep) in patterns() { out = rx.replace_all(&out, *rep).into_owned(); }
    out
}

/// Drain-style fingerprint: numbers/urls/hex normalised away.
pub fn log_fingerprint(message: &str) -> String {
    let mut s = message.to_lowercase();
    for (pat, rep) in [(r"https?://\S+", "<url>"), (r"\b[0-9a-f]{8,}\b", "<hex>"),
                       (r"\d+(\.\d+)?", "<num>"), (r"\s+", " ")] {
        s = Regex::new(pat).unwrap().replace_all(&s, rep).into_owned();
    }
    s.trim().chars().take(160).collect()
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct LogCluster { pub fingerprint: String, pub count: usize, pub example: String, pub severity: String }

pub fn cluster_logs(events: &[LogEvent]) -> Vec<LogCluster> {
    let mut map: HashMap<String, LogCluster> = HashMap::new();
    for e in events {
        let fp = log_fingerprint(&e.message);
        let c = map.entry(fp.clone()).or_insert(LogCluster {
            fingerprint: fp, count: 0, example: e.message.clone(), severity: e.severity.clone() });
        c.count += 1;
    }
    let mut v: Vec<_> = map.into_values().collect();
    v.sort_by(|a, b| b.count.cmp(&a.count));
    v
}

/// EWMA + z-score anomaly detector (offline heuristic AI).
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct EwmaAnomalyDetector { pub alpha: f64, pub mean: f64, pub var: f64, pub count: u64 }
impl Default for EwmaAnomalyDetector { fn default() -> Self { Self::new(0.3) } }
impl EwmaAnomalyDetector {
    pub fn new(alpha: f64) -> Self { Self { alpha, mean: 0.0, var: 0.0, count: 0 } }
    /// Returns z-score of value vs history, then updates. None until warm.
    pub fn observe(&mut self, value: f64) -> Option<f64> {
        let z = if self.count >= 3 && self.var > 1e-9 {
            Some((value - self.mean) / self.var.sqrt())
        } else { None };
        if self.count == 0 { self.mean = value; }
        else {
            let delta = value - self.mean;
            self.mean += self.alpha * delta;
            self.var = (1.0 - self.alpha) * (self.var + self.alpha * delta * delta);
        }
        self.count += 1;
        z
    }
    pub fn is_anomaly(&mut self, value: f64, threshold: f64) -> bool {
        self.observe(value).map_or(false, |z| z.abs() >= threshold)
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Regression { pub metric: String, pub previous: f64, pub current: f64, pub delta_pct: f64, pub worse: bool }

/// Compare metric history (oldest..newest); flag EWMA anomalies + big moves.
/// higher_is_worse: e.g. load_ms true, score false.
pub fn detect_regressions(metric: &str, history: &[f64], higher_is_worse: bool) -> Vec<Regression> {
    if history.len() < 2 { return vec![]; }
    let mut det = EwmaAnomalyDetector::default();
    let mut out = vec![];
    for (i, &v) in history.iter().enumerate() {
        let z = det.observe(v);
        if i == history.len() - 1 {
            let prev = history[i - 1];
            let delta_pct = if prev.abs() > 1e-9 { (v - prev) / prev.abs() * 100.0 } else { 0.0 };
            let worse = if higher_is_worse { v > prev } else { v < prev };
            if worse && (delta_pct.abs() >= 10.0 || z.map_or(false, |z| z.abs() >= 2.0)) {
                out.push(Regression { metric: metric.into(), previous: prev, current: v, delta_pct, worse });
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    fn ev(sev: &str, msg: &str) -> LogEvent { LogEvent { ts_ms: 0, severity: sev.into(), source: "test".into(), message: msg.into() } }
    #[test] fn ring_buffer_bounds_and_filters() {
        let mut rb = RingBuffer::new(3);
        for i in 0..5 { rb.push(ev("info", &format!("m{i}"))); }
        rb.push(ev("error", "boom 404"));
        assert_eq!(rb.len(), 3); assert_eq!(rb.dropped, 3);
        assert_eq!(rb.snapshot(Some("error"), None, None).len(), 1);
        assert_eq!(rb.snapshot(None, Some("boom"), None).len(), 1);
    }
    #[test] fn redacts_secrets_and_pii() {
        let s = redact_secrets("api_key=abc123 Bearer abcdefgh1234 mail a@b.com phone 9876543210 sk-1234567890abcdef1234");
        assert!(!s.contains("abc123") && !s.contains("a@b.com") && s.contains("[REDACTED]"));
    }
    #[test] fn clusters_repetitive_logs() {
        let evs = vec![ev("error", "GET /a 404 in 12ms"), ev("error", "GET /a 500 in 99ms"), ev("info", "ok")];
        let c = cluster_logs(&evs);
        assert_eq!(c[0].count, 2);
    }
    #[test] fn ewma_flags_spike() {
        let mut d = EwmaAnomalyDetector::default();
        for v in [100.0, 102.0, 98.0, 101.0, 99.0] { d.observe(v); }
        assert!(d.is_anomaly(500.0, 2.0));
    }
    #[test] fn regression_detection() {
        assert_eq!(detect_regressions("load_ms", &[1000.0, 1050.0, 1020.0, 2000.0], true).len(), 1);
        assert!(detect_regressions("score", &[80.0, 82.0, 85.0], false).is_empty());
    }
}

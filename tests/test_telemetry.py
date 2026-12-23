import unittest

from ai_qa.telemetry import (EwmaAnomalyDetector, RingBuffer, cluster_logs,
                             detect_regressions, log_fingerprint,
                             redact_secrets)


class RingBufferTests(unittest.TestCase):
    def test_bounded_and_drops_oldest(self):
        rb = RingBuffer(capacity=3)
        for i in range(5):
            rb.push({"severity": "error", "message": f"e{i}"})
        self.assertEqual(len(rb), 3)
        self.assertEqual(rb.dropped, 2)
        self.assertEqual([e["message"] for e in rb.snapshot()],
                         ["e2", "e3", "e4"])

    def test_filter_severity_and_pattern(self):
        rb = RingBuffer(capacity=10)
        rb.extend([{"severity": "error", "message": "boom 404"},
                   {"severity": "info", "message": "ok"},
                   {"severity": "error", "message": "bang"}])
        self.assertEqual(len(rb.snapshot(severity="error")), 2)
        self.assertEqual(len(rb.snapshot(pattern=r"404")), 1)
        self.assertEqual(len(rb.snapshot(limit=1)), 1)


class RedactionTests(unittest.TestCase):
    def test_secrets_and_pii_redacted(self):
        text = ("api_key=abc123secret Authorization: Bearer tok_123456789 "
                "mail me at owner@shop.in or +91 9876543210 "
                "key sk-1234567890abcdefghij")
        clean, n = redact_secrets(text)
        self.assertGreaterEqual(n, 4)
        for leaked in ("abc123secret", "tok_123456789", "owner@shop.in",
                       "9876543210", "sk-1234567890"):
            self.assertNotIn(leaked, clean)

    def test_clean_text_untouched(self):
        clean, n = redact_secrets("Homepage title is missing")
        self.assertEqual(clean, "Homepage title is missing")
        self.assertEqual(n, 0)


class ClusterTests(unittest.TestCase):
    def test_repeats_cluster_despite_numbers_and_urls(self):
        msgs = ["Failed to load https://a.in/x.js 404 in 120ms",
                "Failed to load https://b.in/y.js 500 in 98ms",
                "TypeError: x is not a function"]
        clusters = cluster_logs(msgs)
        self.assertEqual(clusters[0]["count"], 2)
        self.assertEqual(len(clusters), 2)

    def test_fingerprint_normalises(self):
        self.assertEqual(log_fingerprint("Error 42 at 'home'"),
                         log_fingerprint("error 7 at 'cart'"))


class AnomalyTests(unittest.TestCase):
    def test_spike_after_baseline_flagged(self):
        det = EwmaAnomalyDetector(min_samples=5)
        for v in [100, 102, 99, 101, 100, 101]:
            self.assertFalse(det.observe(v)["anomaly"])
        self.assertTrue(det.observe(400)["anomaly"])

    def test_no_anomaly_without_baseline(self):
        self.assertEqual(detect_regressions([100, 5000]), [])

    def test_regressions_in_history(self):
        history = [50, 51, 49, 50, 52, 50, 51, 95]
        flagged = detect_regressions(history)
        self.assertEqual([f["value"] for f in flagged], [95.0])


if __name__ == "__main__":
    unittest.main()

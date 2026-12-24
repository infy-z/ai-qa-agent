//! Core engine (blueprint crates/core-engine adapted): no Tokio/Axum
//! localhost server (rejected: attack surface, no benefit in desktop app).
//! Tauri IPC commands call into here; Python audit engine is the sidecar
//! source of truth. Internal x-ai/* style events (not DAP wire protocol).
use serde::{Deserialize, Serialize};

pub const PRODUCT_NAME: &str = "Anexo - Debug Agent";
pub const PRODUCT_TAGLINE: &str = "AI Debugging Workspace";
pub const CATEGORIES: [&str; 7] = ["Bugs", "Console", "Network", "Performance",
    "Mobile", "Accessibility", "Security"]; // debugging pivot: marketing categories removed
pub const CONTACT_EMAIL: &str = "zahidmd248@gmail.com";
pub const CONTACT_MOBILE: &str = "+91 9315102817";
pub const CONTACT_NAME: &str = "Md Zahid";

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Preset { pub name: String, pub max_pages: u32, pub max_links: u32, pub description: String }
pub fn presets() -> Vec<Preset> {
    vec![
        Preset { name: "Quick".into(), max_pages: 3, max_links: 10, description: "Homepage + up to 3 inner pages, fast pass".into() },
        Preset { name: "Standard".into(), max_pages: 10, max_links: 25, description: "Homepage + up to 10 inner pages (default)".into() },
        Preset { name: "Deep".into(), max_pages: 25, max_links: 50, description: "Wider crawl for larger sites".into() },
        Preset { name: "Custom".into(), max_pages: 10, max_links: 25, description: "Your own page/link limits".into() },
    ]
}

/// Internal event names mirroring blueprint x-ai/* extensions, carried over
/// Tauri IPC events instead of a DAP/WebSocket wire protocol.
pub mod events {
    pub const ANOMALY_DETECTED: &str = "x-ai/anomalyDetected";
    pub const AGENT_FINDING: &str = "x-ai/agentFinding";
    pub const APPROVE_ACTION: &str = "x-ai/approveAction";
    pub const TELEMETRY_DELTA: &str = "x-telemetry/delta";
    pub const AUDIT_PROGRESS: &str = "x-audit/progress";
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct WaterfallItem { pub label: String, pub ms: f64, pub kind: String, pub detail: String }

/// "Slowest things" waterfall: owner-readable flame-graph translation.
/// Built from audit result deep.performance / pages data when present.
pub fn slowest_things(result: &serde_json::Value) -> Vec<WaterfallItem> {
    let mut items = vec![];
    if let Some(load) = result["load_ms"].as_f64() {
        items.push(WaterfallItem { label: "Homepage HTML".into(), ms: load, kind: "document".into(),
            detail: format!("TTFB {} ms", result["ttfb_ms"].as_f64().unwrap_or(0.0)) });
    }
    if let Some(pages) = result["pages_crawled"].as_array() {
        for p in pages {
            if let Some(ms) = p["load_ms"].as_f64() {
                items.push(WaterfallItem { label: p["url"].as_str().unwrap_or("page").into(),
                    ms, kind: "page".into(), detail: String::new() });
            }
        }
    }
    if let Some(perf) = result["deep"]["performance"].as_object() {
        if let Some(bytes) = perf.get("page_weight_sampled_bytes").and_then(|v| v.as_f64()) {
            items.push(WaterfallItem { label: "Page weight (sampled)".into(), ms: bytes / 1e6,
                kind: "weight_mb".into(), detail: format!("{:.2} MB", bytes / 1e6) });
        }
    }
    items.sort_by(|a, b| b.ms.partial_cmp(&a.ms).unwrap_or(std::cmp::Ordering::Equal));
    items
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn presets_and_contact() {
        assert_eq!(presets().len(), 4);
        assert_eq!(CATEGORIES.len(), 7);
        assert!(CONTACT_EMAIL.contains('@'));
    }
    #[test] fn waterfall_sorts_slowest_first() {
        let r = serde_json::json!({"load_ms": 900, "ttfb_ms": 200,
            "pages_crawled": [{"url": "https://x/a", "load_ms": 2500}]});
        let w = slowest_things(&r);
        assert_eq!(w[0].ms, 2500.0);
    }
}

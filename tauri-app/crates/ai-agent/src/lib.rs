//! Agentic AI layer translated from blueprint §3.
//! - Zero-config offline heuristics: root-cause DAG (temporal links),
//!   fix templates / fix packs, anomaly findings.
//! - BYOK LLM plugins: Claude, Gemini, OpenAI, OpenRouter, Ollama/local,
//!   any OpenAI-compatible / open model. Keys in OS keychain, payload
//!   preview + redaction before anything leaves the machine.
//! - Tool sandbox: read-only auto-allowed; write actions (apply_fix,
//!   set_breakpoint translated) require human approval.
use ai_qa_telemetry::redact_secrets;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

// ------------------------------------------------------------ BYOK providers
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum ProviderKind { Claude, Gemini, OpenAi, OpenRouter, Ollama, OpenAiCompatible }

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ProviderConfig {
    pub kind: ProviderKind,
    pub model: String,
    pub base_url: Option<String>, // Ollama / OpenAI-compatible / custom gateway
    pub has_key: bool,            // key itself lives only in OS keychain
}
impl ProviderConfig {
    pub fn presets() -> Vec<ProviderConfig> {
        vec![
            Self { kind: ProviderKind::Claude, model: "claude-sonnet-4-5".into(), base_url: None, has_key: false },
            Self { kind: ProviderKind::Gemini, model: "gemini-2.5-pro".into(), base_url: None, has_key: false },
            Self { kind: ProviderKind::OpenAi, model: "gpt-5".into(), base_url: None, has_key: false },
            Self { kind: ProviderKind::OpenRouter, model: "anthropic/claude-sonnet-4.5".into(),
                   base_url: Some("https://openrouter.ai/api/v1".into()), has_key: false },
            Self { kind: ProviderKind::Ollama, model: "llama3.1".into(),
                   base_url: Some("http://localhost:11434/v1".into()), has_key: false },
            Self { kind: ProviderKind::OpenAiCompatible, model: "your-open-model".into(),
                   base_url: Some("https://your-endpoint.example/v1".into()), has_key: false },
        ]
    }
    pub fn keychain_account(&self) -> String { format!("{:?}:{}", self.kind, self.model) }
}

/// Store/read BYOK key in OS keychain (macOS Keychain, Windows Credential
/// Manager, Linux Secret Service). Never written to disk/config by us.
pub fn store_api_key(cfg: &ProviderConfig, key: &str) -> Result<(), String> {
    keyring::Entry::new("ai-qa-agent-byok", &cfg.keychain_account())
        .and_then(|e| e.set_password(key)).map_err(|e| e.to_string())
}
pub fn has_api_key(cfg: &ProviderConfig) -> bool {
    keyring::Entry::new("ai-qa-agent-byok", &cfg.keychain_account())
        .map(|e| e.get_password().is_ok()).unwrap_or(false)
}
pub fn delete_api_key(cfg: &ProviderConfig) -> Result<(), String> {
    keyring::Entry::new("ai-qa-agent-byok", &cfg.keychain_account())
        .and_then(|e| e.delete_credential()).map_err(|e| e.to_string())
}

/// Exact payload that would leave the machine, secrets/PII redacted.
/// UI must show this preview and get consent before any cloud call.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct PayloadPreview { pub provider: String, pub model: String, pub endpoint: String, pub prompt: String, pub redacted: bool }
pub fn payload_preview(cfg: &ProviderConfig, prompt: &str) -> PayloadPreview {
    PayloadPreview {
        provider: format!("{:?}", cfg.kind), model: cfg.model.clone(),
        endpoint: cfg.base_url.clone().unwrap_or_else(|| match cfg.kind {
            ProviderKind::Claude => "https://api.anthropic.com".into(),
            ProviderKind::Gemini => "https://generativelanguage.googleapis.com".into(),
            _ => "https://api.openai.com/v1".into(),
        }),
        prompt: redact_secrets(prompt), redacted: true,
    }
}

// ------------------------------------------------------------ tool sandbox
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum ToolKind { QueryLogs, GetStackTrace, GetMemoryDiff, InspectVariable, ReadSourceSnippet,
                    SetBreakpoint, ApplyPatch, ApplyFix }
impl ToolKind {
    pub fn is_read_only(&self) -> bool {
        matches!(self, Self::QueryLogs | Self::GetStackTrace | Self::GetMemoryDiff
                 | Self::InspectVariable | Self::ReadSourceSnippet)
    }
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum ApprovalState { AutoAllowed, PendingHuman, Approved, Rejected }
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ToolRequest { pub id: String, pub tool: ToolKind, pub summary: String, pub state: ApprovalState }
impl ToolRequest {
    pub fn new(id: &str, tool: ToolKind, summary: &str) -> Self {
        let state = if tool.is_read_only() { ApprovalState::AutoAllowed } else { ApprovalState::PendingHuman };
        Self { id: id.into(), tool, summary: redact_secrets(summary), state }
    }
    pub fn approve(&mut self) { if self.state == ApprovalState::PendingHuman { self.state = ApprovalState::Approved; } }
    pub fn reject(&mut self) { if self.state == ApprovalState::PendingHuman { self.state = ApprovalState::Rejected; } }
    pub fn may_execute(&self) -> bool { matches!(self.state, ApprovalState::AutoAllowed | ApprovalState::Approved) }
}

// ------------------------------------------------------------ fix packs
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct FixTemplate { pub id: String, pub category: String, pub title: String,
    pub explanation: String, pub steps: Vec<String>, pub snippet: Option<String>, pub effort: String }

pub fn fix_pack_for(category: &str, message: &str) -> Option<FixTemplate> {
    let m = message.to_lowercase();
    let t = |id: &str, title: &str, expl: &str, steps: &[&str], snip: Option<&str>, effort: &str| FixTemplate {
        id: id.into(), category: category.into(), title: title.into(), explanation: expl.into(),
        steps: steps.iter().map(|s| s.to_string()).collect(), snippet: snip.map(|s| s.into()), effort: effort.into() };
    Some(match (category, m.as_str()) {
        ("Performance", x) if x.contains("image") => t("perf-images", "Compress & resize images",
            "Oversized images are the #1 cause of slow mobile pages.",
            &["Convert to WebP/AVIF", "Resize to display size", "loading=\"lazy\" below fold", "width/height to stop layout shift"],
            Some("<img src=\"hero.webp\" width=\"1200\" height=\"630\" loading=\"lazy\" alt=\"...\">"), "1 hour"),
        ("Performance", _) => t("perf-general", "Speed up page load",
            "Slow pages are a debugging signal: find the slowest thing.",
            &["Enable gzip/brotli + caching headers", "Minify CSS/JS, defer non-critical JS", "Reduce page weight, audit third-party scripts"],
            None, "half day"),
        ("Accessibility", x) if x.contains("alt") => t("a11y-alt", "Add image alt text",
            "Screen readers need alt text; missing alt is an accessibility bug.",
            &["Describe the image in plain words", "Empty alt=\"\" only for decoration"],
            Some("<img src=\"team.jpg\" alt=\"Our team in the Delhi office\">"), "30 min"),
        ("Security", x) if x.contains("https") || x.contains("ssl") => t("sec-https", "Force HTTPS everywhere",
            "Browsers warn on insecure pages; mixed content breaks features.",
            &["Install free Let's Encrypt certificate", "Redirect http→https", "Add HSTS header"],
            Some("Strict-Transport-Security: max-age=31536000"), "1 hour"),
        ("Mobile", x) if x.contains("viewport") => t("mobile-viewport", "Add viewport meta",
            "Without it phones render a shrunken desktop page.",
            &["Add viewport tag to <head>"], Some("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"), "5 min"),
        ("Bugs", x) if x.contains("broken") || x.contains("404") => t("bug-broken-link", "Fix broken links",
            "Dead links are broken behaviour users hit.",
            &["Update or remove each broken URL", "Redirect moved pages with 301"], None, "30 min"),
        _ => return None,
    })
}

// ------------------------------------------------------------ heuristic AI
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Finding { pub id: String, pub severity: String, pub category: String, pub title: String,
    pub root_cause: Option<String>, pub fix: Option<FixTemplate> }
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct CausalLink { pub from: String, pub to: String, pub reason: String }

/// Offline heuristic analysis: group issues, link likely root causes
/// (temporal/causal DAG translated: slow page ← heavy images ← no compression).
pub fn heuristic_analyze(issues: &[serde_json::Value]) -> (Vec<Finding>, Vec<CausalLink>) {
    let mut findings = vec![]; let mut links = vec![];
    let has = |needle: &str| issues.iter().any(|i| i["message"].as_str().unwrap_or("").to_lowercase().contains(needle));
    for (n, i) in issues.iter().enumerate() {
        let cat = i["category"].as_str().unwrap_or("Bugs").to_string();
        let msg = i["message"].as_str().unwrap_or("").to_string();
        let root = if cat == "Performance" && has("image") && !msg.to_lowercase().contains("image") {
            links.push(CausalLink { from: "heavy-images".into(), to: format!("finding-{n}"),
                reason: "Oversized images usually drive load time".into() });
            Some("Likely driven by oversized images".into())
        } else { None };
        findings.push(Finding { id: format!("finding-{n}"),
            severity: i["severity"].as_str().unwrap_or("minor").into(), category: cat.clone(),
            title: msg.clone(), root_cause: root, fix: fix_pack_for(&cat, &msg) });
    }
    (findings, links)
}

pub fn category_counts(issues: &[serde_json::Value]) -> HashMap<String, usize> {
    let mut m = HashMap::new();
    for i in issues { *m.entry(i["category"].as_str().unwrap_or("Bugs").to_string()).or_insert(0) += 1; }
    m
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn presets_cover_any_model() {
        let p = ProviderConfig::presets();
        assert_eq!(p.len(), 6);
        assert!(p.iter().any(|c| c.kind == ProviderKind::Ollama));
        assert!(p.iter().any(|c| c.kind == ProviderKind::OpenAiCompatible));
    }
    #[test] fn payload_preview_redacts() {
        let cfg = &ProviderConfig::presets()[0];
        let pv = payload_preview(cfg, "key api_key=secret123 mail a@b.com");
        assert!(pv.redacted && !pv.prompt.contains("secret123") && !pv.prompt.contains("a@b.com"));
    }
    #[test] fn sandbox_gates_writes() {
        assert!(ToolRequest::new("1", ToolKind::QueryLogs, "logs").may_execute());
        let mut w = ToolRequest::new("2", ToolKind::ApplyFix, "patch title");
        assert!(!w.may_execute()); w.approve(); assert!(w.may_execute());
        let mut r = ToolRequest::new("3", ToolKind::ApplyPatch, "x"); r.reject(); assert!(!r.may_execute());
    }
    #[test] fn fix_packs_and_heuristics() {
        assert!(fix_pack_for("Mobile", "Missing viewport meta").is_some());
        let issues = vec![serde_json::json!({"category":"Performance","severity":"major","message":"Homepage took 4000ms"}),
                          serde_json::json!({"category":"Performance","severity":"minor","message":"Large image hero.png"})];
        let (f, links) = heuristic_analyze(&issues);
        assert_eq!(f.len(), 2); assert_eq!(links.len(), 1);
    }
}

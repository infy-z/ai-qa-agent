//! BYOK (bring-your-own-key) provider configs, redacted payload preview,
//! and offline heuristic fixes.
//!
//! Std-only: no serde, no HTTP client, no keychain access here. This module
//! never stores an API key value — only whether one is present
//! (`key_present`) and the name of the environment variable / keychain entry
//! it should be resolved from at send time. Every prompt that goes into a
//! payload is passed through [`redact_secrets`] first, so the preview the
//! user approves is byte-for-byte the body that would leave the machine.
//!
//! Wiring (done by the caller, not here): `pub mod byok;` in `lib.rs`,
//! resolve the key from the OS keychain, then send `PayloadPreview::body_json`
//! to `PayloadPreview::endpoint` with the real header values substituted for
//! the `${ENV_VAR}` placeholders in `PayloadPreview::headers`.

use std::fmt;
use std::str::FromStr;

// ------------------------------------------------------------------ errors

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ByokError {
    EmptyModel,
    EmptyPrompt,
    MissingBaseUrl(&'static str),
    InvalidBaseUrl(String),
    /// Plain `http://` to a non-loopback host would leak the key + prompt.
    InsecureBaseUrl(String),
    MissingApiKey(&'static str),
    InvalidTemperature,
    InvalidMaxTokens,
    UnknownProvider(String),
}

impl fmt::Display for ByokError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ByokError::EmptyModel => write!(f, "model name must not be empty"),
            ByokError::EmptyPrompt => write!(f, "prompt must not be empty"),
            ByokError::MissingBaseUrl(p) => {
                write!(f, "provider {p} requires an explicit base_url")
            }
            ByokError::InvalidBaseUrl(u) => write!(f, "invalid base_url: {u}"),
            ByokError::InsecureBaseUrl(u) => write!(
                f,
                "refusing plain http:// base_url for non-loopback host: {u} (use https://)"
            ),
            ByokError::MissingApiKey(env) => {
                write!(f, "no API key configured (expected in keychain or ${env})")
            }
            ByokError::InvalidTemperature => {
                write!(f, "temperature must be a finite number in 0.0..=2.0")
            }
            ByokError::InvalidMaxTokens => write!(f, "max_tokens must be in 1..=200000"),
            ByokError::UnknownProvider(p) => write!(f, "unknown BYOK provider: {p}"),
        }
    }
}
impl std::error::Error for ByokError {}

// --------------------------------------------------------------- providers

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum ProviderKind {
    Anthropic,
    Gemini,
    OpenAi,
    OpenRouter,
    Ollama,
    OpenAiCompatible,
}

impl ProviderKind {
    pub const ALL: [ProviderKind; 6] = [
        ProviderKind::Anthropic,
        ProviderKind::Gemini,
        ProviderKind::OpenAi,
        ProviderKind::OpenRouter,
        ProviderKind::Ollama,
        ProviderKind::OpenAiCompatible,
    ];

    pub fn as_str(&self) -> &'static str {
        match self {
            ProviderKind::Anthropic => "anthropic",
            ProviderKind::Gemini => "gemini",
            ProviderKind::OpenAi => "openai",
            ProviderKind::OpenRouter => "openrouter",
            ProviderKind::Ollama => "ollama",
            ProviderKind::OpenAiCompatible => "openai-compatible",
        }
    }

    pub fn display_name(&self) -> &'static str {
        match self {
            ProviderKind::Anthropic => "Anthropic (Claude)",
            ProviderKind::Gemini => "Google Gemini",
            ProviderKind::OpenAi => "OpenAI",
            ProviderKind::OpenRouter => "OpenRouter",
            ProviderKind::Ollama => "Ollama (local)",
            ProviderKind::OpenAiCompatible => "OpenAI-compatible endpoint",
        }
    }

    /// Default API base. `None` only for `OpenAiCompatible`, which has no
    /// sensible default and must be configured by the user.
    pub fn default_base_url(&self) -> Option<&'static str> {
        match self {
            ProviderKind::Anthropic => Some("https://api.anthropic.com"),
            ProviderKind::Gemini => Some("https://generativelanguage.googleapis.com"),
            ProviderKind::OpenAi => Some("https://api.openai.com/v1"),
            ProviderKind::OpenRouter => Some("https://openrouter.ai/api/v1"),
            ProviderKind::Ollama => Some("http://localhost:11434/v1"),
            ProviderKind::OpenAiCompatible => None,
        }
    }

    pub fn default_model(&self) -> &'static str {
        match self {
            ProviderKind::Anthropic => "claude-sonnet-4-5",
            ProviderKind::Gemini => "gemini-2.5-pro",
            ProviderKind::OpenAi => "gpt-5",
            ProviderKind::OpenRouter => "anthropic/claude-sonnet-4.5",
            ProviderKind::Ollama => "llama3.1",
            ProviderKind::OpenAiCompatible => "your-open-model",
        }
    }

    /// Env var the key is conventionally read from. The value is resolved by
    /// the caller (keychain first); it is never stored in `ProviderConfig`.
    pub fn api_key_env(&self) -> &'static str {
        match self {
            ProviderKind::Anthropic => "ANTHROPIC_API_KEY",
            ProviderKind::Gemini => "GEMINI_API_KEY",
            ProviderKind::OpenAi => "OPENAI_API_KEY",
            ProviderKind::OpenRouter => "OPENROUTER_API_KEY",
            ProviderKind::Ollama => "OLLAMA_API_KEY",
            ProviderKind::OpenAiCompatible => "OPENAI_COMPATIBLE_API_KEY",
        }
    }

    /// Ollama runs locally and normally needs no key; every cloud provider
    /// does. An OpenAI-compatible endpoint may be a local server too, but we
    /// cannot know that, so a key is required unless the caller explicitly
    /// marks the config keyless via `ProviderConfig::key_optional`.
    pub fn requires_api_key(&self) -> bool {
        !matches!(self, ProviderKind::Ollama)
    }

    pub fn is_local_by_default(&self) -> bool {
        matches!(self, ProviderKind::Ollama)
    }
}

impl fmt::Display for ProviderKind {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

impl FromStr for ProviderKind {
    type Err = ByokError;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.trim().to_ascii_lowercase().as_str() {
            "anthropic" | "claude" => Ok(ProviderKind::Anthropic),
            "gemini" | "google" | "google-gemini" => Ok(ProviderKind::Gemini),
            "openai" => Ok(ProviderKind::OpenAi),
            "openrouter" => Ok(ProviderKind::OpenRouter),
            "ollama" => Ok(ProviderKind::Ollama),
            "openai-compatible" | "openai_compatible" | "compatible" | "custom" => {
                Ok(ProviderKind::OpenAiCompatible)
            }
            other => Err(ByokError::UnknownProvider(other.to_string())),
        }
    }
}

/// A BYOK provider configuration. Holds no secret material.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ProviderConfig {
    pub kind: ProviderKind,
    pub model: String,
    /// `None` = use `kind.default_base_url()`. Required for
    /// `OpenAiCompatible`; optional override (gateway/proxy) for the rest.
    pub base_url: Option<String>,
    /// Whether a key exists in the OS keychain / environment. The key value
    /// itself must never be put in this struct, config files, or logs.
    pub key_present: bool,
    /// Set for keyless local OpenAI-compatible servers (LM Studio, vLLM…).
    pub key_optional: bool,
}

impl ProviderConfig {
    pub fn preset(kind: ProviderKind) -> Self {
        Self {
            kind,
            model: kind.default_model().to_string(),
            base_url: None,
            key_present: false,
            key_optional: matches!(kind, ProviderKind::Ollama),
        }
    }

    pub fn presets() -> Vec<ProviderConfig> {
        ProviderKind::ALL.iter().map(|k| Self::preset(*k)).collect()
    }

    pub fn new(kind: ProviderKind, model: impl Into<String>) -> Self {
        let mut cfg = Self::preset(kind);
        cfg.model = model.into();
        cfg
    }

    pub fn with_base_url(mut self, base_url: impl Into<String>) -> Self {
        self.base_url = Some(base_url.into());
        self
    }

    pub fn with_key_present(mut self, present: bool) -> Self {
        self.key_present = present;
        self
    }

    pub fn keyless(mut self) -> Self {
        self.key_optional = true;
        self
    }

    /// Keychain account name (service is the caller's choice, e.g.
    /// `"anexo-byok"`). Contains no secret.
    pub fn keychain_account(&self) -> String {
        format!("{}:{}", self.kind.as_str(), self.model)
    }

    pub fn effective_base_url(&self) -> Result<String, ByokError> {
        match &self.base_url {
            Some(u) => Ok(u.trim_end_matches('/').to_string()),
            None => self
                .kind
                .default_base_url()
                .map(|u| u.to_string())
                .ok_or(ByokError::MissingBaseUrl(self.kind.as_str())),
        }
    }

    /// Full chat endpoint URL for this provider/model.
    pub fn endpoint(&self) -> Result<String, ByokError> {
        let base = self.effective_base_url()?;
        Ok(match self.kind {
            ProviderKind::Anthropic => join_url(&base, "/v1/messages"),
            ProviderKind::Gemini => {
                // Accept both "gemini-2.5-pro" and "models/gemini-2.5-pro".
                let model = self.model.trim().trim_start_matches("models/");
                format!("{base}/v1beta/models/{model}:generateContent")
            }
            ProviderKind::OpenAi
            | ProviderKind::OpenRouter
            | ProviderKind::Ollama
            | ProviderKind::OpenAiCompatible => {
                if base.ends_with("/chat/completions") {
                    base
                } else {
                    join_url(&base, "/chat/completions")
                }
            }
        })
    }

    /// Headers to send, with the secret as an `${ENV_VAR}` placeholder.
    /// The caller substitutes the real key (from keychain/env) at send
    /// time; previews and curl commands keep the placeholder.
    ///
    /// - Anthropic: `x-api-key` + pinned `anthropic-version`.
    /// - Gemini: `x-goog-api-key` header (never `?key=` in the URL, which
    ///   would leak into logs/history).
    /// - OpenAI / OpenRouter / compatible: `Authorization: Bearer …`.
    /// - Ollama: no auth header unless a key is present (proxied Ollama).
    pub fn auth_headers(&self) -> Vec<(String, String)> {
        let placeholder = format!("${{{}}}", self.kind.api_key_env());
        let mut h = vec![("Content-Type".to_string(), "application/json".to_string())];
        match self.kind {
            ProviderKind::Anthropic => {
                h.push(("x-api-key".into(), placeholder));
                h.push(("anthropic-version".into(), "2023-06-01".into()));
            }
            ProviderKind::Gemini => h.push(("x-goog-api-key".into(), placeholder)),
            ProviderKind::OpenAi | ProviderKind::OpenRouter | ProviderKind::OpenAiCompatible => {
                if self.key_present || !self.key_optional {
                    h.push(("Authorization".into(), format!("Bearer {placeholder}")));
                }
            }
            ProviderKind::Ollama => {
                if self.key_present {
                    h.push(("Authorization".into(), format!("Bearer {placeholder}")));
                }
            }
        }
        h
    }

    pub fn validate(&self) -> Result<(), ByokError> {
        if self.model.trim().is_empty() {
            return Err(ByokError::EmptyModel);
        }
        let base = self.effective_base_url()?;
        validate_base_url(&base)?;
        if self.kind.requires_api_key() && !self.key_optional && !self.key_present {
            return Err(ByokError::MissingApiKey(self.kind.api_key_env()));
        }
        Ok(())
    }
}

fn join_url(base: &str, path: &str) -> String {
    // Avoid duplicating a version segment the user already included, e.g.
    // base "https://api.anthropic.com/v1" + "/v1/messages".
    let base = base.trim_end_matches('/');
    if let Some(stripped) = path.strip_prefix("/v1/") {
        if base.ends_with("/v1") {
            return format!("{base}/{stripped}");
        }
    }
    format!("{base}{path}")
}

fn validate_base_url(url: &str) -> Result<(), ByokError> {
    if url.chars().any(|c| c.is_whitespace() || c.is_control()) {
        return Err(ByokError::InvalidBaseUrl(url.to_string()));
    }
    let (scheme, rest) = url
        .split_once("://")
        .ok_or_else(|| ByokError::InvalidBaseUrl(url.to_string()))?;
    if scheme != "https" && scheme != "http" {
        return Err(ByokError::InvalidBaseUrl(url.to_string()));
    }
    let authority = rest.split(['/', '?', '#']).next().unwrap_or("");
    if authority.is_empty() || authority.contains('@') {
        // Empty host, or embedded userinfo credentials — never allowed.
        return Err(ByokError::InvalidBaseUrl(url.to_string()));
    }
    if scheme == "http" && !is_loopback_authority(authority) {
        return Err(ByokError::InsecureBaseUrl(url.to_string()));
    }
    Ok(())
}

fn is_loopback_authority(authority: &str) -> bool {
    let host = if let Some(rest) = authority.strip_prefix('[') {
        rest.split(']').next().unwrap_or("")
    } else {
        authority.split(':').next().unwrap_or("")
    };
    matches!(host, "localhost" | "127.0.0.1" | "::1") || host.ends_with(".localhost")
}

// ---------------------------------------------------------------- requests

#[derive(Clone, Debug, PartialEq)]
pub struct ChatRequest {
    pub system: Option<String>,
    pub user_prompt: String,
    pub max_tokens: u32,
    pub temperature: Option<f32>,
}

impl ChatRequest {
    pub fn new(user_prompt: impl Into<String>) -> Self {
        Self {
            system: None,
            user_prompt: user_prompt.into(),
            max_tokens: 2048,
            temperature: None,
        }
    }

    pub fn with_system(mut self, system: impl Into<String>) -> Self {
        self.system = Some(system.into());
        self
    }

    fn validate(&self) -> Result<(), ByokError> {
        if self.user_prompt.trim().is_empty() {
            return Err(ByokError::EmptyPrompt);
        }
        if self.max_tokens == 0 || self.max_tokens > 200_000 {
            return Err(ByokError::InvalidMaxTokens);
        }
        if let Some(t) = self.temperature {
            if !t.is_finite() || !(0.0..=2.0).contains(&t) {
                return Err(ByokError::InvalidTemperature);
            }
        }
        Ok(())
    }
}

/// Provider-shaped JSON body. System/user text is redacted before it is
/// embedded — there is intentionally no unredacted variant of this builder.
pub fn build_payload_json(cfg: &ProviderConfig, req: &ChatRequest) -> Result<String, ByokError> {
    cfg.validate()?;
    req.validate()?;
    let system = req.system.as_deref().map(redact_secrets);
    let user = redact_secrets(&req.user_prompt);
    let model = json_escape(cfg.model.trim());
    let temp = req
        .temperature
        .map(|t| format!(",\"temperature\":{}", fmt_f32(t)))
        .unwrap_or_default();
    Ok(match cfg.kind {
        ProviderKind::Anthropic => {
            let sys = system
                .map(|s| format!(",\"system\":\"{}\"", json_escape(&s)))
                .unwrap_or_default();
            // Anthropic Messages API has no temperature-less requirement;
            // temperature is accepted, max_tokens is mandatory.
            format!(
                "{{\"model\":\"{model}\",\"max_tokens\":{}{sys}{temp},\"messages\":[{{\"role\":\"user\",\"content\":\"{}\"}}]}}",
                req.max_tokens,
                json_escape(&user)
            )
        }
        ProviderKind::Gemini => {
            let sys = system
                .map(|s| {
                    format!(
                        "\"systemInstruction\":{{\"parts\":[{{\"text\":\"{}\"}}]}},",
                        json_escape(&s)
                    )
                })
                .unwrap_or_default();
            let gen_temp = req
                .temperature
                .map(|t| format!(",\"temperature\":{}", fmt_f32(t)))
                .unwrap_or_default();
            format!(
                "{{{sys}\"contents\":[{{\"role\":\"user\",\"parts\":[{{\"text\":\"{}\"}}]}}],\"generationConfig\":{{\"maxOutputTokens\":{}{gen_temp}}}}}",
                json_escape(&user),
                req.max_tokens
            )
        }
        ProviderKind::OpenAi
        | ProviderKind::OpenRouter
        | ProviderKind::Ollama
        | ProviderKind::OpenAiCompatible => {
            let sys = system
                .map(|s| {
                    format!(
                        "{{\"role\":\"system\",\"content\":\"{}\"}},",
                        json_escape(&s)
                    )
                })
                .unwrap_or_default();
            format!(
                "{{\"model\":\"{model}\",\"messages\":[{sys}{{\"role\":\"user\",\"content\":\"{}\"}}],\"max_tokens\":{}{temp}}}",
                json_escape(&user),
                req.max_tokens
            )
        }
    })
}

fn fmt_f32(v: f32) -> String {
    let s = format!("{v:.3}");
    s.trim_end_matches('0').trim_end_matches('.').to_string()
}

/// Exact preview of what would leave the machine. Show this and get user
/// consent before any cloud call; `body_json` is the literal request body.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PayloadPreview {
    pub provider: ProviderKind,
    pub model: String,
    pub endpoint: String,
    /// Header names/values with `${ENV_VAR}` placeholders — never real keys.
    pub headers: Vec<(String, String)>,
    pub body_json: String,
    pub redacted: bool,
    pub warnings: Vec<String>,
}

impl PayloadPreview {
    pub fn byte_len(&self) -> usize {
        self.body_json.len()
    }

    /// Human-readable rendering for a consent dialog / log (secret-free).
    pub fn render(&self) -> String {
        let mut out = format!(
            "POST {}  ({} / {})\n",
            self.endpoint,
            self.provider.display_name(),
            self.model
        );
        for (k, v) in &self.headers {
            out.push_str(&format!("{k}: {v}\n"));
        }
        out.push_str(&format!("\n{}\n", self.body_json));
        for w in &self.warnings {
            out.push_str(&format!("warning: {w}\n"));
        }
        out
    }
}

pub fn payload_preview(
    cfg: &ProviderConfig,
    req: &ChatRequest,
) -> Result<PayloadPreview, ByokError> {
    let body_json = build_payload_json(cfg, req)?;
    let mut warnings = Vec::new();
    if cfg.kind.is_local_by_default() {
        warnings.push("local provider: prompt stays on this machine".to_string());
    } else {
        warnings.push(format!(
            "prompt leaves this machine to {} after redaction",
            cfg.kind.display_name()
        ));
    }
    if !cfg.key_present && cfg.kind.requires_api_key() && cfg.key_optional {
        warnings.push("no API key configured; endpoint must accept keyless requests".into());
    }
    Ok(PayloadPreview {
        provider: cfg.kind,
        model: cfg.model.clone(),
        endpoint: cfg.endpoint()?,
        headers: cfg.auth_headers(),
        body_json,
        redacted: true,
        warnings,
    })
}

// --------------------------------------------------------------- redaction

const SECRET_LABELS: &[&str] = &[
    "api_key",
    "api-key",
    "apikey",
    "access_token",
    "auth_token",
    "refresh_token",
    "client_secret",
    "private_key",
    "authorization",
    "password",
    "passwd",
    "secret",
    "token",
];

const SECRET_PREFIXES: &[&str] = &[
    "sk-ant-", "sk-proj-", "sk-", "ghp_", "gho_", "github_pat_", "xoxb-", "xoxp-", "xoxa-",
    "xoxr-", "xoxs-", "lin_api_", "AIza", "AKIA", "glpat-", "hf_",
];

/// Redact secrets and common PII from text before it leaves the machine.
/// Std-only (no regex): labelled `key=value` / `key: value` pairs,
/// `Bearer`/`Basic` credentials, well-known key prefixes, JWTs, email
/// addresses, and Indian mobile numbers (`+91 …` or bare 10-digit starting
/// 6–9 — a deliberate privacy-over-precision trade-off for shared logs).
pub fn redact_secrets(text: &str) -> String {
    let mut out = redact_labelled(text);
    out = redact_auth_schemes(&out);
    out = redact_prefixed_tokens(&out);
    out = redact_jwts(&out);
    out = redact_emails(&out);
    redact_phones(&out)
}

fn is_value_char(c: char) -> bool {
    !c.is_whitespace() && !matches!(c, ',' | ';' | '"' | '\'' | '<' | '>' | ')' | ']' | '}')
}

fn redact_labelled(text: &str) -> String {
    let lower = text.to_ascii_lowercase();
    let bytes = text.as_bytes();
    let mut out = String::with_capacity(text.len());
    let mut i = 0usize;
    while i < text.len() {
        let mut replaced = false;
        for label in SECRET_LABELS {
            if lower[i..].starts_with(label) {
                // Label must start at a word boundary (or after ? & " ').
                let boundary = i == 0
                    || !matches!(bytes[i - 1], b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'_');
                if !boundary {
                    continue;
                }
                let mut j = i + label.len();
                // Optional closing quote of a JSON key: "api_key": "…"
                if j < text.len() && (bytes[j] == b'"' || bytes[j] == b'\'') {
                    j += 1;
                }
                let mut k = j;
                while k < text.len() && (bytes[k] == b' ' || bytes[k] == b'\t') {
                    k += 1;
                }
                if k < text.len() && (bytes[k] == b'=' || bytes[k] == b':') {
                    k += 1;
                    while k < text.len() && (bytes[k] == b' ' || bytes[k] == b'\t') {
                        k += 1;
                    }
                    let quoted = k < text.len() && (bytes[k] == b'"' || bytes[k] == b'\'');
                    if quoted {
                        k += 1;
                    }
                    let start = k;
                    while k < text.len() {
                        let c = text[k..].chars().next().unwrap();
                        if quoted {
                            if c == '"' || c == '\'' {
                                break;
                            }
                        } else if !is_value_char(c) {
                            break;
                        }
                        k += c.len_utf8();
                    }
                    if k > start && !text[start..].starts_with("[REDACTED]") {
                        out.push_str(&text[i..start]);
                        out.push_str("[REDACTED]");
                        i = k;
                        replaced = true;
                        break;
                    }
                }
            }
        }
        if !replaced {
            let c = text[i..].chars().next().unwrap();
            out.push(c);
            i += c.len_utf8();
        }
    }
    out
}

fn redact_auth_schemes(text: &str) -> String {
    let lower = text.to_ascii_lowercase();
    let mut out = String::with_capacity(text.len());
    let mut i = 0usize;
    while i < text.len() {
        let scheme_len = ["bearer ", "basic "]
            .iter()
            .find(|s| lower[i..].starts_with(**s))
            .map(|s| s.len());
        if let Some(sl) = scheme_len {
            let start = i + sl;
            let mut k = start;
            while k < text.len() {
                let c = text[k..].chars().next().unwrap();
                if !is_value_char(c) {
                    break;
                }
                k += c.len_utf8();
            }
            if k > start && !text[start..].starts_with("[REDACTED]") {
                out.push_str(&text[i..start]);
                out.push_str("[REDACTED]");
                i = k;
                continue;
            }
        }
        let c = text[i..].chars().next().unwrap();
        out.push(c);
        i += c.len_utf8();
    }
    out
}

fn redact_prefixed_tokens(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut i = 0usize;
    while i < text.len() {
        let mut hit: Option<usize> = None;
        for prefix in SECRET_PREFIXES {
            if text[i..].starts_with(prefix) {
                let mut k = i + prefix.len();
                while k < text.len() {
                    let c = text[k..].chars().next().unwrap();
                    if !(c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.' | '/' | '+')) {
                        break;
                    }
                    k += c.len_utf8();
                }
                // Require a plausible key body so prose like "sk-" survives.
                if k - i >= prefix.len() + 8 {
                    hit = Some(k);
                    break;
                }
            }
        }
        if let Some(k) = hit {
            out.push_str("[REDACTED]");
            i = k;
        } else {
            let c = text[i..].chars().next().unwrap();
            out.push(c);
            i += c.len_utf8();
        }
    }
    out
}

fn redact_jwts(text: &str) -> String {
    // eyJ<header>.<payload>.<signature>, each segment base64url-ish.
    let mut out = String::with_capacity(text.len());
    let mut i = 0usize;
    while i < text.len() {
        if text[i..].starts_with("eyJ") {
            let mut k = i;
            let mut dots = 0;
            while k < text.len() {
                let c = text[k..].chars().next().unwrap();
                if c == '.' {
                    dots += 1;
                } else if !(c.is_ascii_alphanumeric() || c == '-' || c == '_') {
                    break;
                }
                k += c.len_utf8();
            }
            if dots == 2 && k - i >= 30 {
                out.push_str("[REDACTED]");
                i = k;
                continue;
            }
        }
        let c = text[i..].chars().next().unwrap();
        out.push(c);
        i += c.len_utf8();
    }
    out
}

fn redact_emails(text: &str) -> String {
    text.split_inclusive(|c: char| c.is_whitespace())
        .map(|chunk| {
            let trimmed = chunk.trim_end();
            let suffix = &chunk[trimmed.len()..];
            // Strip surrounding punctuation for the check, keep it in output.
            let core = trimmed.trim_matches(|c: char| matches!(c, '<' | '>' | '(' | ')' | ',' | ';' | '"' | '\''));
            let lead = &trimmed[..trimmed.len() - trimmed.trim_start_matches(|c: char| matches!(c, '<' | '>' | '(' | '"' | '\'')).len()];
            let trail_start = lead.len() + core.len();
            let trail = if trail_start <= trimmed.len() {
                &trimmed[trail_start..]
            } else {
                ""
            };
            let is_email = match core.split_once('@') {
                Some((local, domain)) => {
                    !local.is_empty()
                        && domain.contains('.')
                        && !domain.starts_with('.')
                        && !domain.ends_with('.')
                        && core.chars().all(|c| {
                            c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '%' | '+' | '-' | '@')
                        })
                }
                None => false,
            };
            if is_email {
                format!("{lead}[EMAIL]{trail}{suffix}")
            } else {
                chunk.to_string()
            }
        })
        .collect()
}

fn redact_phones(text: &str) -> String {
    let bytes = text.as_bytes();
    let mut out = String::with_capacity(text.len());
    let mut i = 0usize;
    while i < text.len() {
        // +91 followed by optional space/dash and 10 digits.
        if text[i..].starts_with("+91") {
            let mut k = i + 3;
            if k < text.len() && (bytes[k] == b' ' || bytes[k] == b'-') {
                k += 1;
            }
            let digits_start = k;
            while k < text.len() && bytes[k].is_ascii_digit() {
                k += 1;
            }
            if k - digits_start == 10 {
                out.push_str("[PHONE]");
                i = k;
                continue;
            }
        }
        // Bare 10-digit Indian mobile at a digit boundary.
        if bytes[i].is_ascii_digit()
            && (b'6'..=b'9').contains(&bytes[i])
            && (i == 0 || !bytes[i - 1].is_ascii_digit())
        {
            let mut k = i;
            while k < text.len() && bytes[k].is_ascii_digit() {
                k += 1;
            }
            if k - i == 10 {
                out.push_str("[PHONE]");
                i = k;
                continue;
            }
        }
        let c = text[i..].chars().next().unwrap();
        out.push(c);
        i += c.len_utf8();
    }
    out
}

/// Escape a string for embedding inside a JSON string literal.
pub fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{08}' => out.push_str("\\b"),
            '\u{0c}' => out.push_str("\\f"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out
}

// ---------------------------------------------------------- heuristic fix

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Confidence {
    Low,
    Medium,
    High,
}

impl Confidence {
    pub fn as_str(&self) -> &'static str {
        match self {
            Confidence::Low => "low",
            Confidence::Medium => "medium",
            Confidence::High => "high",
        }
    }
}

/// An offline, zero-config fix suggestion. No network, no key required —
/// this is what Anexo offers when BYOK is not configured.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HeuristicFix {
    pub id: &'static str,
    pub title: &'static str,
    pub likely_cause: &'static str,
    pub steps: Vec<&'static str>,
    pub snippet: Option<&'static str>,
    pub confidence: Confidence,
    pub effort: &'static str,
}

struct Rule {
    id: &'static str,
    needles: &'static [&'static str],
    title: &'static str,
    cause: &'static str,
    steps: &'static [&'static str],
    snippet: Option<&'static str>,
    confidence: Confidence,
    effort: &'static str,
}

/// Ordered most-specific first; `heuristic_fix` returns the first match,
/// `heuristic_fixes` returns every distinct match in rule order.
const RULES: &[Rule] = &[
    Rule { id: "tls-cert", needles: &["certificate has expired", "cert_has_expired", "self signed certificate", "self-signed certificate", "unable to verify the first certificate", "err_cert"],
        title: "Fix the TLS certificate",
        cause: "The server certificate is expired, self-signed, or its chain is incomplete.",
        steps: &["Check expiry and chain: openssl s_client -connect host:443 -servername host", "Renew (e.g. Let's Encrypt) and serve the full intermediate chain", "Never ship rejectUnauthorized:false / verify=False as the fix"],
        snippet: Some("openssl s_client -connect example.com:443 -servername example.com"), confidence: Confidence::High, effort: "1 hour" },
    Rule { id: "cors", needles: &["cors", "access-control-allow-origin", "blocked by cors policy"],
        title: "Fix CORS on the API server",
        cause: "The browser blocked a cross-origin response because the API sent no (or wrong) Access-Control-Allow-Origin header.",
        steps: &["Allow the exact frontend origin on the API (not * with credentials)", "Handle OPTIONS preflight and allow the headers/methods actually used", "Do not 'fix' this in the frontend — CORS is enforced by the browser, granted by the server"],
        snippet: Some("Access-Control-Allow-Origin: https://your-frontend.example"), confidence: Confidence::High, effort: "30 min" },
    Rule { id: "port-in-use", needles: &["eaddrinuse", "address already in use", "port is already allocated"],
        title: "Port already in use",
        cause: "Another process (often a previous run of the same app) is already listening on that port.",
        steps: &["Find the owner: lsof -i :PORT (macOS/Linux) or netstat -ano | findstr :PORT (Windows)", "Stop the stale process, or start this app on a different port", "Make the port configurable via env so collisions are a config change, not a code change"],
        snippet: Some("lsof -i :3000"), confidence: Confidence::High, effort: "5 min" },
    Rule { id: "conn-refused", needles: &["econnrefused", "connection refused"],
        title: "Connection refused — target service is down or wrong address",
        cause: "Nothing is listening at that host:port: the dependency is not running, crashed, or the URL/port is wrong.",
        steps: &["Verify the dependency process is running and listening on the expected port", "Check host/port/env config (localhost vs container service name is the classic trap)", "Add a startup health-check with a clear error naming the unreachable dependency"],
        snippet: None, confidence: Confidence::High, effort: "15 min" },
    Rule { id: "dns", needles: &["enotfound", "getaddrinfo", "name or service not known", "dns"],
        title: "DNS resolution failure",
        cause: "The hostname does not resolve: typo, missing DNS record, or no network/VPN route to it.",
        steps: &["Check the hostname for typos and confirm the record exists: dig +short host", "Confirm network/VPN access to internal names", "Distinguish NXDOMAIN (record missing) from timeout (resolver unreachable) in logs"],
        snippet: Some("dig +short example.com"), confidence: Confidence::Medium, effort: "15 min" },
    Rule { id: "oom", needles: &["out of memory", "heap out of memory", "oomkilled", "enomem", "memoryerror"],
        title: "Out of memory",
        cause: "The process exceeded its heap/container memory limit, usually from unbounded growth (cache, queue, loading whole files) or a leak.",
        steps: &["Capture heap/RSS over time to tell leak (steady growth) from spike (one big payload)", "Bound caches/queues and stream large files instead of loading them whole", "Raise the limit only after the growth curve is understood"],
        snippet: None, confidence: Confidence::Medium, effort: "half day" },
    Rule { id: "disk-full", needles: &["enospc", "no space left on device", "disk full"],
        title: "Disk full",
        cause: "The volume ran out of space — logs, temp files, or build artifacts are the usual culprits.",
        steps: &["Find the growth: du -sh /* sorted, check log/temp directories first", "Rotate/compress logs and cap retention", "Alert on disk usage before 100%, not after writes start failing"],
        snippet: Some("df -h && du -sh /var/log/* | sort -h"), confidence: Confidence::High, effort: "30 min" },
    Rule { id: "permission", needles: &["eacces", "permission denied", "eperm", "operation not permitted"],
        title: "Permission denied",
        cause: "The process user cannot read/write/execute the path, or a privileged port (<1024) was requested without rights.",
        steps: &["Check ownership/mode of the path vs the user the process runs as", "Prefer fixing ownership over chmod 777", "Use an unprivileged port behind a proxy instead of running as root"],
        snippet: Some("ls -l <path> && id"), confidence: Confidence::High, effort: "15 min" },
    Rule { id: "module-not-found", needles: &["module not found", "cannot find module", "modulenotfounderror", "no module named", "cannot find package"],
        title: "Module / package not found",
        cause: "A dependency is not installed, the wrong environment is active, or the import path is wrong.",
        steps: &["Install from the lockfile (npm ci / pip install -r requirements.txt) in the environment that actually runs the app", "Verify the import name vs package name (they often differ)", "Check case-sensitivity of paths — works on macOS/Windows, fails on Linux"],
        snippet: None, confidence: Confidence::High, effort: "15 min" },
    Rule { id: "null-deref", needles: &["cannot read properties of undefined", "cannot read properties of null", "cannot read property", "nullpointerexception", "nonetype", "object reference not set"],
        title: "Null / undefined dereference",
        cause: "Code reads a property of a value that is null/undefined — usually an API response, lookup, or optional field that was absent.",
        steps: &["Log/inspect the value right before the crash line to see which link in the chain is missing", "Guard with optional chaining / explicit null check at the boundary, not everywhere", "Fix the producer if the value should never be absent; add a test with the absent case"],
        snippet: Some("const name = user?.profile?.name ?? 'unknown';"), confidence: Confidence::High, effort: "30 min" },
    Rule { id: "unhandled-rejection", needles: &["unhandledpromiserejection", "unhandled promise rejection", "unhandled rejection"],
        title: "Unhandled promise rejection",
        cause: "An async operation failed with no catch handler, so the error surfaced late (or crashed the process).",
        steps: &["Add try/catch (or .catch) at the call site and log the original error with context", "Audit fire-and-forget async calls — every promise needs an owner", "Add a process-level unhandledRejection handler that logs and exits cleanly, as a safety net only"],
        snippet: Some("try { await doWork(); } catch (err) { log.error(err); throw err; }"), confidence: Confidence::High, effort: "30 min" },
    Rule { id: "stack-overflow", needles: &["maximum call stack", "stack overflow", "recursionerror", "too much recursion"],
        title: "Stack overflow / runaway recursion",
        cause: "A function calls itself (directly or in a cycle) without a reachable base case, or recurses over unbounded input depth.",
        steps: &["Find the repeating frame in the stack trace — that is the cycle", "Add/verify the base case and test with empty and deeply-nested input", "Convert deep recursion over user data to an explicit stack/loop"],
        snippet: None, confidence: Confidence::High, effort: "1 hour" },
    Rule { id: "deadlock", needles: &["deadlock", "lock wait timeout", "database is locked"],
        title: "Deadlock / lock contention",
        cause: "Two transactions/processes hold locks each other needs, or a long transaction blocks writers.",
        steps: &["Keep transactions short; never wait on network/user input inside one", "Acquire locks/rows in a consistent order across code paths", "Add retry with backoff for deadlock victims instead of failing the request"],
        snippet: None, confidence: Confidence::Medium, effort: "half day" },
    Rule { id: "db-pool", needles: &["connection pool", "too many connections", "pool exhausted", "remaining connection slots"],
        title: "Database connection pool exhausted",
        cause: "Connections are leaked (not released on error paths) or the pool is smaller than real concurrency.",
        steps: &["Ensure connections are released in finally/defer on every path", "Compare pool size with actual concurrent requests and DB max_connections", "Set a pool acquire timeout so exhaustion fails fast with a clear error"],
        snippet: None, confidence: Confidence::Medium, effort: "1 hour" },
    Rule { id: "slow-query", needles: &["slow query", "n+1", "full table scan", "seq scan"],
        title: "Slow database query",
        cause: "Missing index, N+1 query pattern, or fetching far more rows/columns than needed.",
        steps: &["EXPLAIN the query and check for sequential scans on large tables", "Add an index matching the WHERE/JOIN columns", "Batch N+1 lookups into one query / eager-load relations"],
        snippet: Some("EXPLAIN ANALYZE SELECT ...;"), confidence: Confidence::Medium, effort: "1 hour" },
    Rule { id: "rate-limit", needles: &["429", "too many requests", "rate limit", "rate-limit", "ratelimit"],
        title: "Rate limited (HTTP 429)",
        cause: "The upstream API throttled the client; retrying immediately makes it worse.",
        steps: &["Honour Retry-After if present; otherwise exponential backoff with jitter", "Cache responses and batch calls to reduce request volume", "Queue background work instead of bursting"],
        snippet: None, confidence: Confidence::High, effort: "1 hour" },
    Rule { id: "auth-401", needles: &["401", "unauthorized", "invalid api key", "invalid_api_key", "authentication failed"],
        title: "Authentication failed (HTTP 401)",
        cause: "The credential is missing, expired, revoked, or sent in the wrong header/format for this provider.",
        steps: &["Confirm the key exists in keychain/env and belongs to the right account/environment", "Check the provider's expected header (Bearer vs x-api-key vs x-goog-api-key)", "Rotate the key if it may have leaked; never log it while debugging"],
        snippet: None, confidence: Confidence::Medium, effort: "15 min" },
    Rule { id: "auth-403", needles: &["403", "forbidden", "permission denied for", "access denied"],
        title: "Forbidden (HTTP 403)",
        cause: "Authenticated, but this identity lacks permission for the resource — or a WAF/IP allowlist blocked the request.",
        steps: &["Check the token's scopes/role against what the endpoint requires", "Check IP allowlists / WAF rules for the calling host", "Verify you are hitting the right account/project, not a lookalike"],
        snippet: None, confidence: Confidence::Medium, effort: "30 min" },
    Rule { id: "not-found-404", needles: &["404", "not found"],
        title: "Not found (HTTP 404)",
        cause: "Wrong URL/path, deleted resource, or the route is not registered in this environment.",
        steps: &["Compare the exact requested URL (method + path + trailing slash) with the route table", "Check the resource ID exists in this environment (dev vs prod IDs differ)", "Log the full URL on 404s so the next one is self-explaining"],
        snippet: None, confidence: Confidence::Low, effort: "15 min" },
    Rule { id: "server-500", needles: &["500", "internal server error"],
        title: "Internal server error (HTTP 500)",
        cause: "An unhandled exception on the server; the response body deliberately hides the detail.",
        steps: &["Read the server log at the request timestamp — the stack trace is there, not in the response", "Reproduce with the same payload locally", "Add structured error logging with a request ID returned to the client"],
        snippet: None, confidence: Confidence::Low, effort: "30 min" },
    Rule { id: "timeout", needles: &["timeout", "timed out", "etimedout", "deadline exceeded", "gateway timeout", "504"],
        title: "Request timed out",
        cause: "The downstream took longer than the client's deadline: slow query, cold start, network path, or an overloaded service.",
        steps: &["Measure where time goes (DNS/connect/TLS/first-byte) before raising any timeout", "Set explicit connect + read timeouts; retry only idempotent requests with backoff", "Fix the slow dependency — a bigger timeout hides, not heals"],
        snippet: None, confidence: Confidence::Medium, effort: "1 hour" },
    Rule { id: "parse-error", needles: &["syntaxerror", "unexpected token", "parse error", "invalid json", "jsondecodeerror"],
        title: "Parse / syntax error",
        cause: "Input is not in the expected format — often an HTML error page parsed as JSON, or a truncated body.",
        steps: &["Log the first bytes of the raw body and the Content-Type before parsing", "Check for HTML error pages from proxies/gateways on non-200 responses", "Validate at the boundary and return a clear 400-style error for bad client input"],
        snippet: None, confidence: Confidence::Medium, effort: "30 min" },
    Rule { id: "memory-leak", needles: &["memory leak", "rss growing", "heap growing", "listener leak", "maxlistenersexceeded"],
        title: "Likely memory / listener leak",
        cause: "Something accumulates per request: unbounded cache, event listeners never removed, or retained closures.",
        steps: &["Graph RSS/heap against request count; a sawtooth is GC, a staircase is a leak", "Bound every cache and remove listeners/subscriptions on teardown", "Take two heap snapshots under load and diff retained objects"],
        snippet: None, confidence: Confidence::Medium, effort: "half day" },
    Rule { id: "flaky-race", needles: &["flaky", "race condition", "intermittent failure", "sometimes fails"],
        title: "Flaky / race-condition failure",
        cause: "Outcome depends on timing or shared state: parallel tests, async ordering, or time-of-check/time-of-use gaps.",
        steps: &["Reproduce in a loop and log ordering/timestamps around the failure", "Remove shared mutable state; make the operation atomic or idempotent", "Replace sleeps in tests with condition waits"],
        snippet: None, confidence: Confidence::Low, effort: "half day" },
];

fn rule_to_fix(r: &Rule) -> HeuristicFix {
    HeuristicFix {
        id: r.id,
        title: r.title,
        likely_cause: r.cause,
        steps: r.steps.to_vec(),
        snippet: r.snippet,
        confidence: r.confidence,
        effort: r.effort,
    }
}

/// Best offline fix for an error message / log line / finding text.
/// Returns `None` honestly when nothing matches — caller can then offer
/// BYOK analysis instead of a made-up suggestion.
pub fn heuristic_fix(text: &str) -> Option<HeuristicFix> {
    heuristic_fixes(text).into_iter().next()
}

/// All distinct heuristic matches, most specific first.
pub fn heuristic_fixes(text: &str) -> Vec<HeuristicFix> {
    let hay = text.to_ascii_lowercase();
    RULES
        .iter()
        .filter(|r| r.needles.iter().any(|n| hay.contains(n)))
        .map(rule_to_fix)
        .collect()
}

// ------------------------------------------------------------------- tests

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn presets_cover_all_providers() {
        let p = ProviderConfig::presets();
        assert_eq!(p.len(), 6);
        for kind in ProviderKind::ALL {
            assert!(p.iter().any(|c| c.kind == kind), "missing {kind}");
            assert_eq!(kind.as_str().parse::<ProviderKind>().unwrap(), kind);
        }
        assert_eq!("claude".parse::<ProviderKind>().unwrap(), ProviderKind::Anthropic);
        assert!("nope".parse::<ProviderKind>().is_err());
    }

    #[test]
    fn endpoints_per_provider() {
        let ep = |k: ProviderKind| ProviderConfig::preset(k).endpoint().unwrap();
        assert_eq!(ep(ProviderKind::Anthropic), "https://api.anthropic.com/v1/messages");
        assert_eq!(
            ep(ProviderKind::Gemini),
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent"
        );
        assert_eq!(ep(ProviderKind::OpenAi), "https://api.openai.com/v1/chat/completions");
        assert_eq!(ep(ProviderKind::OpenRouter), "https://openrouter.ai/api/v1/chat/completions");
        assert_eq!(ep(ProviderKind::Ollama), "http://localhost:11434/v1/chat/completions");
        // OpenAI-compatible needs an explicit base; no duplicate suffix.
        assert!(ProviderConfig::preset(ProviderKind::OpenAiCompatible).endpoint().is_err());
        let custom = ProviderConfig::preset(ProviderKind::OpenAiCompatible)
            .with_base_url("https://llm.example.com/v1/chat/completions/");
        assert_eq!(custom.endpoint().unwrap(), "https://llm.example.com/v1/chat/completions");
        // Anthropic base already ending in /v1 must not double it.
        let a = ProviderConfig::preset(ProviderKind::Anthropic)
            .with_base_url("https://api.anthropic.com/v1");
        assert_eq!(a.endpoint().unwrap(), "https://api.anthropic.com/v1/messages");
    }

    #[test]
    fn validation_rules() {
        // Cloud provider without a key is rejected; Ollama is fine keyless.
        assert!(matches!(
            ProviderConfig::preset(ProviderKind::OpenAi).validate(),
            Err(ByokError::MissingApiKey("OPENAI_API_KEY"))
        ));
        assert!(ProviderConfig::preset(ProviderKind::Ollama).validate().is_ok());
        assert!(ProviderConfig::preset(ProviderKind::OpenAi)
            .with_key_present(true)
            .validate()
            .is_ok());
        // Keyless local compatible server explicitly opted in.
        assert!(ProviderConfig::preset(ProviderKind::OpenAiCompatible)
            .with_base_url("http://127.0.0.1:1234/v1")
            .keyless()
            .validate()
            .is_ok());
        // Plain http to a remote host and embedded credentials are refused.
        assert!(matches!(
            ProviderConfig::preset(ProviderKind::OpenAiCompatible)
                .with_base_url("http://llm.example.com/v1")
                .keyless()
                .validate(),
            Err(ByokError::InsecureBaseUrl(_))
        ));
        assert!(ProviderConfig::preset(ProviderKind::OpenAi)
            .with_base_url("https://user:pass@api.openai.com/v1")
            .with_key_present(true)
            .validate()
            .is_err());
        assert!(ProviderConfig::new(ProviderKind::OpenAi, "  ")
            .with_key_present(true)
            .validate()
            .is_err());
    }

    #[test]
    fn auth_headers_use_placeholders_never_keys() {
        let a = ProviderConfig::preset(ProviderKind::Anthropic).auth_headers();
        assert!(a.contains(&("x-api-key".into(), "${ANTHROPIC_API_KEY}".into())));
        assert!(a.iter().any(|(k, _)| k == "anthropic-version"));
        let g = ProviderConfig::preset(ProviderKind::Gemini).auth_headers();
        assert!(g.contains(&("x-goog-api-key".into(), "${GEMINI_API_KEY}".into())));
        let o = ProviderConfig::preset(ProviderKind::OpenAi).auth_headers();
        assert!(o.contains(&("Authorization".into(), "Bearer ${OPENAI_API_KEY}".into())));
        // Ollama keyless: no auth header at all.
        let l = ProviderConfig::preset(ProviderKind::Ollama).auth_headers();
        assert!(!l.iter().any(|(k, _)| k == "Authorization"));
    }

    #[test]
    fn payload_shapes_and_redaction() {
        let req = ChatRequest::new("why 500? api_key=FAKESECRET123 mail a@b.com")
            .with_system("You are Anexo. token: FAKESECRET456");
        for kind in ProviderKind::ALL {
            let mut cfg = ProviderConfig::preset(kind).with_key_present(true);
            if kind == ProviderKind::OpenAiCompatible {
                cfg = cfg.with_base_url("https://llm.example.com/v1");
            }
            let body = build_payload_json(&cfg, &req).unwrap();
            assert!(!body.contains("FAKESECRET"), "{kind} leaked secret: {body}");
            assert!(!body.contains("a@b.com"), "{kind} leaked email: {body}");
            assert!(body.contains("[REDACTED]") && body.contains("[EMAIL]"));
        }
        let anthropic = build_payload_json(
            &ProviderConfig::preset(ProviderKind::Anthropic).with_key_present(true),
            &req,
        )
        .unwrap();
        assert!(anthropic.contains("\"max_tokens\":2048") && anthropic.contains("\"system\":"));
        let gemini = build_payload_json(
            &ProviderConfig::preset(ProviderKind::Gemini).with_key_present(true),
            &req,
        )
        .unwrap();
        assert!(gemini.contains("systemInstruction") && gemini.contains("maxOutputTokens"));
        // Bad request params are rejected, not silently sent.
        let mut bad = ChatRequest::new("x");
        bad.temperature = Some(9.0);
        assert!(build_payload_json(
            &ProviderConfig::preset(ProviderKind::Ollama),
            &bad
        )
        .is_err());
        assert!(build_payload_json(
            &ProviderConfig::preset(ProviderKind::Ollama),
            &ChatRequest::new("  ")
        )
        .is_err());
    }

    #[test]
    fn preview_is_secret_free_and_renderable() {
        let cfg = ProviderConfig::preset(ProviderKind::OpenRouter).with_key_present(true);
        let pv = payload_preview(&cfg, &ChatRequest::new("Bearer FAKEBEARERTOKEN123 debug this"))
            .unwrap();
        assert!(pv.redacted);
        assert_eq!(pv.byte_len(), pv.body_json.len());
        let rendered = pv.render();
        assert!(rendered.contains("${OPENROUTER_API_KEY}"));
        assert!(!rendered.contains("FAKEBEARERTOKEN123"));
        assert!(rendered.contains("openrouter.ai"));
    }

    #[test]
    fn redaction_covers_common_secrets() {
        let s = redact_secrets(
            "api_key=abc123 \"password\": \"hunter2\" Bearer abcdefgh1234 \
             sk-FAKEFAKEFAKE1234 ghp_FAKEFAKEFAKEFAKE1234 mail a@b.com \
             phone +91 9876543210 jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signaturepart",
        );
        for leaked in ["abc123", "hunter2", "abcdefgh1234", "FAKEFAKE", "a@b.com", "9876543210", "eyJhbG"] {
            assert!(!s.contains(leaked), "leaked {leaked} in: {s}");
        }
        assert!(s.contains("[REDACTED]") && s.contains("[EMAIL]") && s.contains("[PHONE]"));
        // Ordinary prose and short numbers survive.
        assert_eq!(redact_secrets("error 500 in 42ms"), "error 500 in 42ms");
        // Idempotent.
        assert_eq!(redact_secrets(&s), s);
    }

    #[test]
    fn heuristic_fixes_match_and_admit_unknown() {
        assert_eq!(heuristic_fix("TypeError: Cannot read properties of undefined (reading 'id')").unwrap().id, "null-deref");
        assert_eq!(heuristic_fix("listen EADDRINUSE: address already in use :::3000").unwrap().id, "port-in-use");
        assert_eq!(heuristic_fix("blocked by CORS policy: No 'Access-Control-Allow-Origin'").unwrap().id, "cors");
        assert_eq!(heuristic_fix("connect ECONNREFUSED 127.0.0.1:5432").unwrap().id, "conn-refused");
        // Multiple matches, specific before generic status codes.
        let many = heuristic_fixes("HTTP 429 too many requests, then request timeout");
        assert!(many.len() >= 2 && many[0].id == "rate-limit");
        // Honest None for the unknown.
        assert!(heuristic_fix("the vibes are off today").is_none());
        // Every rule is fully populated.
        for f in heuristic_fixes("500 timeout cors 404 401 403 deadlock dns") {
            assert!(!f.steps.is_empty() && !f.title.is_empty());
        }
    }

    #[test]
    fn json_escape_is_correct() {
        assert_eq!(json_escape("a\"b\\c\nd\u{01}"), "a\\\"b\\\\c\\nd\\u0001");
    }
}

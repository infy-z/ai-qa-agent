//! Opt-in delivery of debug findings: Slack Block Kit, Microsoft Teams
//! Workflows Adaptive Cards, Linear GraphQL, and GitHub Issues.
//!
//! Std-only: payloads are hand-built JSON strings (no serde), and the only
//! transport implemented here is plain `http://` over `std::net::TcpStream`.
//! `https://` endpoints — which is to say every real Slack/Teams/Linear/
//! GitHub endpoint — return an honest [`DeliveryError::HttpsRequiresReqwest`]
//! instead of pretending to send. The caller wires a `reqwest` (rustls)
//! sender behind the same [`HttpRequest`] shape; [`curl_command`] renders a
//! copy-pasteable equivalent for manual delivery/debugging.
//!
//! Secret hygiene:
//! - Finding text is redacted before it enters any payload.
//! - Auth headers carry `${ENV_VAR}` placeholders, never key values.
//! - Webhook URLs *are* secrets, so curl rendering replaces them with
//!   `${SLACK_WEBHOOK_URL}` / `${TEAMS_WEBHOOK_URL}` placeholders — no
//!   secret ever appears in argv or shell history via this module.
//! - [`send_http`] refuses to send unresolved `${…}` placeholders.
//!
//! Provider rules baked in (AGENTS.md §4): Teams Adaptive Card payload
//! `<= 28 KB`, Markdown-only (no HTML), ~4 req/s pacing with backoff;
//! Linear personal API keys go in `Authorization` with **no** `Bearer`
//! prefix, `teamId` is required, and GraphQL `errors` must be checked even
//! on HTTP 200; GitHub uses `X-GitHub-Api-Version: 2026-03-10`.

use std::fmt;
use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::time::Duration;

// ------------------------------------------------------------------ errors

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum DeliveryError {
    EmptyTitle,
    EmptyTeamId,
    InvalidRepo(String),
    InvalidUrl(String),
    UnsupportedScheme(String),
    /// Std has no TLS. Sending to https needs the reqwest/rustls sender.
    HttpsRequiresReqwest(String),
    /// A `${ENV_VAR}` placeholder reached the transport unresolved.
    SecretNotResolved(String),
    /// CR/LF or control characters in a header name/value or URL.
    HeaderInjection(String),
    Io(String),
    ResponseTooLarge(usize),
    MalformedResponse(String),
}

impl fmt::Display for DeliveryError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            DeliveryError::EmptyTitle => write!(f, "finding title must not be empty"),
            DeliveryError::EmptyTeamId => write!(f, "Linear teamId must not be empty"),
            DeliveryError::InvalidRepo(r) => write!(f, "invalid GitHub owner/repo: {r}"),
            DeliveryError::InvalidUrl(u) => write!(f, "invalid URL: {u}"),
            DeliveryError::UnsupportedScheme(s) => write!(f, "unsupported URL scheme: {s}"),
            DeliveryError::HttpsRequiresReqwest(host) => write!(
                f,
                "https://{host} cannot be sent with std TcpStream (no TLS); \
                 enable the reqwest (rustls) sender feature or use curl_command()"
            ),
            DeliveryError::SecretNotResolved(what) => write!(
                f,
                "refusing to send unresolved secret placeholder in {what}; \
                 resolve it from the OS keychain/environment first"
            ),
            DeliveryError::HeaderInjection(what) => {
                write!(f, "refusing CR/LF/control characters in {what}")
            }
            DeliveryError::Io(e) => write!(f, "HTTP I/O error: {e}"),
            DeliveryError::ResponseTooLarge(cap) => {
                write!(f, "HTTP response exceeded {cap} byte cap")
            }
            DeliveryError::MalformedResponse(e) => write!(f, "malformed HTTP response: {e}"),
        }
    }
}
impl std::error::Error for DeliveryError {}

// ----------------------------------------------------------------- finding

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Severity {
    Info,
    Low,
    Medium,
    High,
    Critical,
}

impl Severity {
    pub fn as_str(&self) -> &'static str {
        match self {
            Severity::Info => "info",
            Severity::Low => "low",
            Severity::Medium => "medium",
            Severity::High => "high",
            Severity::Critical => "critical",
        }
    }

    pub fn parse(s: &str) -> Severity {
        match s.trim().to_ascii_lowercase().as_str() {
            "critical" | "fatal" | "sev1" => Severity::Critical,
            "high" | "major" | "error" | "sev2" => Severity::High,
            "medium" | "warning" | "warn" | "sev3" => Severity::Medium,
            "low" | "minor" => Severity::Low,
            _ => Severity::Info,
        }
    }

    /// Linear priority: 1=Urgent, 2=High, 3=Medium, 4=Low, 0=None.
    fn linear_priority(&self) -> u8 {
        match self {
            Severity::Critical => 1,
            Severity::High => 2,
            Severity::Medium => 3,
            Severity::Low => 4,
            Severity::Info => 0,
        }
    }
}

/// One debug finding to deliver. Text fields are redacted by every payload
/// builder, so callers may pass raw log excerpts safely.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Finding {
    pub title: String,
    pub severity: Severity,
    pub summary: String,
    pub root_cause: Option<String>,
    pub suggested_fix: Option<String>,
    pub evidence: Vec<String>,
    pub url: Option<String>,
    pub labels: Vec<String>,
    pub fingerprint: Option<String>,
}

impl Finding {
    pub fn new(title: impl Into<String>, severity: Severity, summary: impl Into<String>) -> Self {
        Self {
            title: title.into(),
            severity,
            summary: summary.into(),
            root_cause: None,
            suggested_fix: None,
            evidence: Vec::new(),
            url: None,
            labels: Vec::new(),
            fingerprint: None,
        }
    }

    pub fn with_root_cause(mut self, v: impl Into<String>) -> Self {
        self.root_cause = Some(v.into());
        self
    }
    pub fn with_fix(mut self, v: impl Into<String>) -> Self {
        self.suggested_fix = Some(v.into());
        self
    }
    pub fn with_evidence(mut self, v: impl Into<String>) -> Self {
        self.evidence.push(v.into());
        self
    }
    pub fn with_url(mut self, v: impl Into<String>) -> Self {
        self.url = Some(v.into());
        self
    }
    pub fn with_label(mut self, v: impl Into<String>) -> Self {
        self.labels.push(v.into());
        self
    }
    pub fn with_fingerprint(mut self, v: impl Into<String>) -> Self {
        self.fingerprint = Some(v.into());
        self
    }

    fn validate(&self) -> Result<(), DeliveryError> {
        if self.title.trim().is_empty() {
            return Err(DeliveryError::EmptyTitle);
        }
        Ok(())
    }

    // Redacted views — the only text payload builders may use.
    fn r_title(&self) -> String {
        redact_secrets(self.title.trim())
    }
    fn r_summary(&self) -> String {
        redact_secrets(self.summary.trim())
    }
    fn r_root_cause(&self) -> Option<String> {
        self.root_cause.as_deref().map(|s| redact_secrets(s.trim()))
    }
    fn r_fix(&self) -> Option<String> {
        self.suggested_fix
            .as_deref()
            .map(|s| redact_secrets(s.trim()))
    }
    fn r_evidence(&self) -> Vec<String> {
        self.evidence.iter().map(|s| redact_secrets(s)).collect()
    }
}

/// Shared Markdown body (GitHub issue body, Linear description).
/// Evidence is fenced with backticks stripped so a log line cannot break
/// out of the code block.
pub fn markdown_body(f: &Finding) -> String {
    let mut out = String::new();
    out.push_str(&format!(
        "**Severity:** {}  \n**Source:** Anexo - Debug Agent\n\n",
        f.severity.as_str()
    ));
    if let Some(fp) = &f.fingerprint {
        out.push_str(&format!("**Fingerprint:** `{}`\n\n", redact_secrets(fp)));
    }
    out.push_str("## Summary\n\n");
    out.push_str(&f.r_summary());
    out.push_str("\n\n");
    if let Some(rc) = f.r_root_cause() {
        out.push_str("## Likely root cause\n\n");
        out.push_str(&rc);
        out.push_str("\n\n");
    }
    if let Some(fix) = f.r_fix() {
        out.push_str("## Suggested fix\n\n");
        out.push_str(&fix);
        out.push_str("\n\n");
    }
    let evidence = f.r_evidence();
    if !evidence.is_empty() {
        out.push_str("## Evidence\n\n```\n");
        for line in &evidence {
            out.push_str(&line.replace('`', "'"));
            out.push('\n');
        }
        out.push_str("```\n\n");
    }
    if let Some(url) = &f.url {
        out.push_str(&format!("**Link:** {}\n", redact_secrets(url)));
    }
    out
}

// ------------------------------------------------------------------- Slack

/// Slack Block Kit payload for an incoming webhook (or `chat.postMessage`
/// when `channel` is given). Respects Slack limits: header ≤150 chars,
/// section text ≤3000 chars. `text` is the notification fallback.
pub fn slack_block_kit_payload(f: &Finding, channel: Option<&str>) -> Result<String, DeliveryError> {
    f.validate()?;
    let title = truncate_chars(&f.r_title(), 150);
    let fallback = truncate_chars(
        &format!("[{}] {}", f.severity.as_str(), f.r_title()),
        300,
    );
    let mut blocks: Vec<String> = Vec::new();
    blocks.push(format!(
        "{{\"type\":\"header\",\"text\":{{\"type\":\"plain_text\",\"text\":\"{}\",\"emoji\":true}}}}",
        json_escape(&title)
    ));
    let mut fields = format!(
        "{{\"type\":\"mrkdwn\",\"text\":\"*Severity:*\\n{}\"}}",
        f.severity.as_str()
    );
    if let Some(fp) = &f.fingerprint {
        fields.push_str(&format!(
            ",{{\"type\":\"mrkdwn\",\"text\":\"*Fingerprint:*\\n`{}`}}",
            json_escape(&truncate_chars(&redact_secrets(fp), 200))
        ));
    }
    blocks.push(format!("{{\"type\":\"section\",\"fields\":[{fields}]}}"));
    blocks.push(slack_section(&format!("*Summary*\n{}", slack_escape(&f.r_summary()))));
    if let Some(rc) = f.r_root_cause() {
        blocks.push(slack_section(&format!(
            "*Likely root cause*\n{}",
            slack_escape(&rc)
        )));
    }
    if let Some(fix) = f.r_fix() {
        blocks.push(slack_section(&format!(
            "*Suggested fix*\n{}",
            slack_escape(&fix)
        )));
    }
    let evidence = f.r_evidence();
    if !evidence.is_empty() {
        let joined = evidence
            .iter()
            .map(|l| l.replace('`', "'"))
            .collect::<Vec<_>>()
            .join("\n");
        blocks.push(slack_section(&format!(
            "*Evidence*\n```\n{}\n```",
            slack_escape(&truncate_chars(&joined, 2500))
        )));
    }
    if let Some(url) = &f.url {
        blocks.push(slack_section(&format!("<{}|Open finding>", redact_secrets(url))));
    }
    blocks.push(
        "{\"type\":\"context\",\"elements\":[{\"type\":\"mrkdwn\",\"text\":\"Anexo - Debug Agent\"}]}"
            .to_string(),
    );
    let channel_json = channel
        .map(|c| format!("\"channel\":\"{}\",", json_escape(c)))
        .unwrap_or_default();
    Ok(format!(
        "{{{channel_json}\"text\":\"{}\",\"blocks\":[{}]}}",
        json_escape(&fallback),
        blocks.join(",")
    ))
}

fn slack_section(mrkdwn: &str) -> String {
    format!(
        "{{\"type\":\"section\",\"text\":{{\"type\":\"mrkdwn\",\"text\":\"{}\"}}}}",
        json_escape(&truncate_chars(mrkdwn, 3000))
    )
}

/// Slack mrkdwn requires escaping `&`, `<`, `>` in user text.
fn slack_escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

// ------------------------------------------------------------------- Teams

/// Hard cap for Teams Workflows webhook payloads.
pub const TEAMS_MAX_BYTES: usize = 28 * 1024;
/// Teams Workflows throttle: stay at/under ~4 requests/second.
pub const TEAMS_MIN_INTERVAL_MS: u64 = 250;

/// Delay before retrying a throttled/failed delivery. Honours
/// `Retry-After` (seconds) when given; otherwise exponential backoff
/// 250ms → 500ms → 1s … capped at 30s. `attempt` starts at 0.
pub fn retry_delay_ms(attempt: u32, retry_after_secs: Option<u64>) -> u64 {
    if let Some(secs) = retry_after_secs {
        return secs.saturating_mul(1000).min(120_000);
    }
    let base = TEAMS_MIN_INTERVAL_MS << attempt.min(7);
    base.min(30_000)
}

/// Teams Workflows Adaptive Card payload, guaranteed `<= TEAMS_MAX_BYTES`.
/// Markdown-only: HTML angle brackets in finding text are stripped, never
/// emitted. Long fields shrink progressively until the payload fits.
pub fn teams_adaptive_card_payload(f: &Finding) -> Result<String, DeliveryError> {
    f.validate()?;
    // Per-field character budgets, largest first. The last budget is small
    // enough that even pathological titles/evidence fit the 28 KB cap.
    for budget in [12000usize, 8000, 4000, 2000, 1000, 500, 200, 80] {
        let payload = teams_card(f, budget);
        if payload.len() <= TEAMS_MAX_BYTES {
            return Ok(payload);
        }
    }
    // Unreachable in practice (budget=80 is a few hundred bytes), but never
    // return an oversized payload silently.
    Ok(teams_card(f, 40))
}

fn teams_card(f: &Finding, budget: usize) -> String {
    let md = |s: &str| json_escape(&truncate_chars(&strip_html(&redact_secrets(s)), budget));
    let mut body: Vec<String> = Vec::new();
    body.push(format!(
        "{{\"type\":\"TextBlock\",\"text\":\"{}\",\"weight\":\"Bolder\",\"size\":\"Medium\",\"wrap\":true}}",
        md(&f.title)
    ));
    let mut facts = format!(
        "{{\"title\":\"Severity\",\"value\":\"{}\"}}",
        f.severity.as_str()
    );
    if let Some(fp) = &f.fingerprint {
        facts.push_str(&format!(
            ",{{\"title\":\"Fingerprint\",\"value\":\"{}\"}}",
            md(fp)
        ));
    }
    body.push(format!("{{\"type\":\"FactSet\",\"facts\":[{facts}]}}"));
    let section = |label: &str, text: &str| {
        format!(
            "{{\"type\":\"TextBlock\",\"text\":\"**{label}**\\n\\n{}\",\"wrap\":true}}",
            md(text)
        )
    };
    body.push(section("Summary", &f.summary));
    if let Some(rc) = &f.root_cause {
        body.push(section("Likely root cause", rc));
    }
    if let Some(fix) = &f.suggested_fix {
        body.push(section("Suggested fix", fix));
    }
    if !f.evidence.is_empty() {
        let joined = f
            .evidence
            .iter()
            .map(|l| l.replace('`', "'"))
            .collect::<Vec<_>>()
            .join("\n");
        body.push(section("Evidence", &joined));
    }
    if let Some(url) = &f.url {
        body.push(section("Link", url));
    }
    body.push(
        "{\"type\":\"TextBlock\",\"text\":\"Anexo - Debug Agent\",\"isSubtle\":true,\"wrap\":true}"
            .to_string(),
    );
    format!(
        "{{\"type\":\"message\",\"attachments\":[{{\"contentType\":\"application/vnd.microsoft.card.adaptive\",\"contentUrl\":null,\"content\":{{\"$schema\":\"http://adaptivecards.io/schemas/adaptive-card.json\",\"type\":\"AdaptiveCard\",\"version\":\"1.4\",\"body\":[{}]}}}}]}}",
        body.join(",")
    )
}

/// Markdown-only rule: remove `<…>` tag-like spans and stray angle brackets.
fn strip_html(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut in_tag = false;
    for c in s.chars() {
        match c {
            '<' => in_tag = true,
            '>' => in_tag = false,
            _ if !in_tag => out.push(c),
            _ => {}
        }
    }
    out
}

// ------------------------------------------------------------------ Linear

pub const LINEAR_ENDPOINT: &str = "https://api.linear.app/graphql";

/// Headers for Linear. Personal API keys (`lin_api_…`) are sent raw in
/// `Authorization` with **no `Bearer` prefix** — adding one is the classic
/// Linear integration bug. Placeholder only; resolve from keychain/env.
pub fn linear_headers() -> Vec<(String, String)> {
    vec![
        ("Authorization".into(), "${LINEAR_API_KEY}".into()),
        ("Content-Type".into(), "application/json".into()),
    ]
}

/// GraphQL `issueCreate` payload. `team_id` is required by Linear.
pub fn linear_issue_create_payload(f: &Finding, team_id: &str) -> Result<String, DeliveryError> {
    f.validate()?;
    if team_id.trim().is_empty() {
        return Err(DeliveryError::EmptyTeamId);
    }
    let mut description = markdown_body(f);
    if !f.labels.is_empty() {
        // Label *names* cannot be sent (Linear wants labelIds), so keep them
        // visible in the description instead of dropping them silently.
        let labels: Vec<String> = f.labels.iter().map(|l| redact_secrets(l)).collect();
        description.push_str(&format!("\n**Labels:** {}\n", labels.join(", ")));
    }
    Ok(format!(
        "{{\"query\":\"mutation IssueCreate($input: IssueCreateInput!) {{ issueCreate(input: $input) {{ success issue {{ id identifier url }} }} }}\",\"variables\":{{\"input\":{{\"teamId\":\"{}\",\"title\":\"{}\",\"description\":\"{}\",\"priority\":{}}}}}}}",
        json_escape(team_id.trim()),
        json_escape(&truncate_chars(&f.r_title(), 255)),
        json_escape(&description),
        f.severity.linear_priority()
    ))
}

/// Linear returns GraphQL `errors` with HTTP 200, so status alone proves
/// nothing. Returns a redacted error summary if the body reports failure
/// (`errors` present, or `"success":false`), else `None`.
pub fn linear_response_error(body: &str) -> Option<String> {
    let compact: String = body.chars().filter(|c| !c.is_whitespace()).collect();
    if compact.contains("\"success\":false") {
        return Some("Linear issueCreate returned success=false".to_string());
    }
    if compact.contains("\"errors\":[") && !compact.contains("\"errors\":[]") {
        return Some(format!(
            "Linear GraphQL errors: {}",
            truncate_chars(&redact_secrets(body.trim()), 500)
        ));
    }
    None
}

// ------------------------------------------------------------------ GitHub

pub const GITHUB_API_VERSION: &str = "2026-03-10";

pub fn github_headers() -> Vec<(String, String)> {
    vec![
        ("Authorization".into(), "Bearer ${GITHUB_TOKEN}".into()),
        ("Accept".into(), "application/vnd.github+json".into()),
        ("X-GitHub-Api-Version".into(), GITHUB_API_VERSION.into()),
        ("Content-Type".into(), "application/json".into()),
    ]
}

pub fn github_issue_endpoint(owner: &str, repo: &str) -> Result<String, DeliveryError> {
    let valid = |s: &str| {
        !s.is_empty()
            && s.len() <= 100
            && !s.contains("..")
            && s.chars()
                .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.'))
    };
    if !valid(owner) || !valid(repo) {
        return Err(DeliveryError::InvalidRepo(format!("{owner}/{repo}")));
    }
    Ok(format!("https://api.github.com/repos/{owner}/{repo}/issues"))
}

/// GitHub REST create-issue payload. Requires a PAT with `Issues: write`.
pub fn github_issue_payload(f: &Finding) -> Result<String, DeliveryError> {
    f.validate()?;
    let mut labels: Vec<String> = vec!["anexo-debug-agent".to_string()];
    for l in &f.labels {
        let l = redact_secrets(l.trim());
        if !l.is_empty() && !labels.contains(&l) {
            labels.push(l);
        }
    }
    let labels_json = labels
        .iter()
        .map(|l| format!("\"{}\"", json_escape(l)))
        .collect::<Vec<_>>()
        .join(",");
    Ok(format!(
        "{{\"title\":\"{}\",\"body\":\"{}\",\"labels\":[{}]}}",
        json_escape(&truncate_chars(&f.r_title(), 256)),
        json_escape(&markdown_body(f)),
        labels_json
    ))
}

// ------------------------------------------------------------- HTTP request

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum DeliveryTarget {
    /// Webhook URL is itself a secret — store in keychain, never log it.
    SlackWebhook { webhook_url: String },
    SlackChannel { channel: String },
    TeamsWebhook { webhook_url: String },
    Linear { team_id: String },
    GitHub { owner: String, repo: String },
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HttpRequest {
    pub method: String,
    pub url: String,
    /// Env var holding the real URL when the URL itself is a secret
    /// (webhooks). `curl_command` renders `${VAR}` instead of `url`.
    pub url_env: Option<String>,
    /// Values may contain `${ENV_VAR}` placeholders (see module docs).
    pub headers: Vec<(String, String)>,
    pub body: String,
}

impl HttpRequest {
    pub fn post_json(url: impl Into<String>, body: impl Into<String>) -> Self {
        Self {
            method: "POST".into(),
            url: url.into(),
            url_env: None,
            headers: vec![("Content-Type".into(), "application/json".into())],
            body: body.into(),
        }
    }
}

/// Assemble the full request for a target. Headers/URLs keep placeholders;
/// the caller resolves secrets from keychain/env immediately before send.
pub fn build_request(target: &DeliveryTarget, f: &Finding) -> Result<HttpRequest, DeliveryError> {
    Ok(match target {
        DeliveryTarget::SlackWebhook { webhook_url } => HttpRequest {
            method: "POST".into(),
            url: webhook_url.clone(),
            url_env: Some("SLACK_WEBHOOK_URL".into()),
            headers: vec![("Content-Type".into(), "application/json".into())],
            body: slack_block_kit_payload(f, None)?,
        },
        DeliveryTarget::SlackChannel { channel } => HttpRequest {
            method: "POST".into(),
            url: "https://slack.com/api/chat.postMessage".into(),
            url_env: None,
            headers: vec![
                ("Authorization".into(), "Bearer ${SLACK_BOT_TOKEN}".into()),
                ("Content-Type".into(), "application/json".into()),
            ],
            body: slack_block_kit_payload(f, Some(channel))?,
        },
        DeliveryTarget::TeamsWebhook { webhook_url } => HttpRequest {
            method: "POST".into(),
            url: webhook_url.clone(),
            url_env: Some("TEAMS_WEBHOOK_URL".into()),
            headers: vec![("Content-Type".into(), "application/json".into())],
            body: teams_adaptive_card_payload(f)?,
        },
        DeliveryTarget::Linear { team_id } => HttpRequest {
            method: "POST".into(),
            url: LINEAR_ENDPOINT.into(),
            url_env: None,
            headers: linear_headers(),
            body: linear_issue_create_payload(f, team_id)?,
        },
        DeliveryTarget::GitHub { owner, repo } => HttpRequest {
            method: "POST".into(),
            url: github_issue_endpoint(owner, repo)?,
            url_env: None,
            headers: github_headers(),
            body: github_issue_payload(f)?,
        },
    })
}

/// Render a copy-pasteable curl command with **no secrets in argv**.
///
/// - Secret-bearing headers become `${ENV_VAR}` placeholders (even if the
///   caller mistakenly put a real key in the header, it is replaced).
/// - Webhook URLs become `${SLACK_WEBHOOK_URL}` / `${TEAMS_WEBHOOK_URL}`.
/// - The body is redacted (payload builders already redact, so for built
///   requests the command is faithful). Note the body still appears in
///   shell history — it contains finding text, not credentials.
///
/// Args containing a placeholder are double-quoted so the shell expands it;
/// everything else is single-quoted.
pub fn curl_command(req: &HttpRequest) -> String {
    let url_arg = match &req.url_env {
        Some(var) => format!("${{{var}}}"),
        None if is_webhook_url(&req.url) => "${WEBHOOK_URL}".to_string(),
        None => redact_url_query(&req.url),
    };
    let mut parts: Vec<String> = vec![
        "curl".into(),
        "-sS".into(),
        "-X".into(),
        shell_quote(&req.method),
        shell_quote(&url_arg),
    ];
    for (name, value) in &req.headers {
        let safe_value = safe_header_value(name, value);
        parts.push("-H".into());
        parts.push(shell_quote(&format!("{name}: {safe_value}")));
    }
    if !req.body.is_empty() {
        parts.push("--data-raw".into());
        parts.push(shell_quote(&redact_secrets(&req.body)));
    }
    parts.join(" ")
}

fn is_webhook_url(url: &str) -> bool {
    let lower = url.to_ascii_lowercase();
    lower.contains("hooks.slack.com")
        || lower.contains("webhook.office.com")
        || lower.contains("logic.azure.com")
        || lower.contains("/webhook")
}

fn redact_url_query(url: &str) -> String {
    // Strip any credential-looking query params from a rendered URL.
    match url.split_once('?') {
        Some((base, _)) if url.to_ascii_lowercase().contains("token")
            || url.to_ascii_lowercase().contains("key")
            || url.to_ascii_lowercase().contains("secret") =>
        {
            format!("{base}?[REDACTED]")
        }
        _ => url.to_string(),
    }
}

fn safe_header_value(name: &str, value: &str) -> String {
    let lower = name.to_ascii_lowercase();
    let secret_bearing = matches!(
        lower.as_str(),
        "authorization" | "x-api-key" | "x-goog-api-key" | "api-key" | "cookie"
    );
    if !secret_bearing {
        return redact_secrets(value);
    }
    // Keep an existing ${PLACEHOLDER}; replace any real value wholesale.
    if let Some(start) = value.find("${") {
        if let Some(end) = value[start..].find('}') {
            let placeholder = &value[start..start + end + 1];
            let prefix = if value[..start].trim_end().eq_ignore_ascii_case("bearer") {
                "Bearer "
            } else {
                ""
            };
            return format!("{prefix}{placeholder}");
        }
    }
    let env = match lower.as_str() {
        "x-api-key" => "API_KEY",
        "x-goog-api-key" => "GEMINI_API_KEY",
        "cookie" => "COOKIE",
        _ => "API_TOKEN",
    };
    if value.trim_start().to_ascii_lowercase().starts_with("bearer ") {
        format!("Bearer ${{{env}}}")
    } else {
        format!("${{{env}}}")
    }
}

/// Single-quote normally; double-quote (with escapes) when the arg holds a
/// `${VAR}` placeholder the shell must expand.
fn shell_quote(arg: &str) -> String {
    if contains_env_placeholder(arg) {
        let mut out = String::from("\"");
        let mut chars = arg.chars().peekable();
        while let Some(c) = chars.next() {
            match c {
                '"' | '`' | '\\' | '!' => {
                    out.push('\\');
                    out.push(c);
                }
                '$' => {
                    // Preserve ${VAR}; escape any other $.
                    if chars.peek() == Some(&'{') {
                        out.push('$');
                    } else {
                        out.push_str("\\$");
                    }
                }
                _ => out.push(c),
            }
        }
        out.push('"');
        out
    } else {
        format!("'{}'", arg.replace('\'', "'\\''"))
    }
}

fn contains_env_placeholder(s: &str) -> bool {
    if let Some(start) = s.find("${") {
        if let Some(end) = s[start + 2..].find('}') {
            let name = &s[start + 2..start + 2 + end];
            return !name.is_empty()
                && name.chars().all(|c| c.is_ascii_alphanumeric() || c == '_');
        }
    }
    false
}

// ------------------------------------------------------------ HTTP transport

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct HttpResponse {
    pub status: u16,
    pub headers: Vec<(String, String)>,
    pub body: String,
}

impl HttpResponse {
    pub fn is_success(&self) -> bool {
        (200..300).contains(&self.status)
    }
    pub fn header(&self, name: &str) -> Option<&str> {
        self.headers
            .iter()
            .find(|(k, _)| k.eq_ignore_ascii_case(name))
            .map(|(_, v)| v.as_str())
    }
    /// `Retry-After` in seconds, if the server sent a numeric one.
    pub fn retry_after_secs(&self) -> Option<u64> {
        self.header("retry-after")?.trim().parse().ok()
    }
}

const MAX_RESPONSE_BYTES: usize = 2 * 1024 * 1024;

/// Send a request over plain HTTP using only `std::net::TcpStream`.
///
/// Honest limits: `https://` returns [`DeliveryError::HttpsRequiresReqwest`]
/// (std has no TLS — real Slack/Teams/Linear/GitHub delivery needs the
/// reqwest/rustls sender). Unresolved `${…}` secret placeholders and
/// CR/LF header injection are refused. Chunked and Content-Length
/// responses are decoded; bodies are capped at 2 MiB. Redirects are
/// returned as-is, not followed.
pub fn send_http(req: &HttpRequest, timeout: Duration) -> Result<HttpResponse, DeliveryError> {
    if contains_env_placeholder(&req.url) {
        return Err(DeliveryError::SecretNotResolved("url".into()));
    }
    for (name, value) in &req.headers {
        if contains_env_placeholder(value) {
            return Err(DeliveryError::SecretNotResolved(format!("header {name}")));
        }
        if name.is_empty()
            || name.chars().any(|c| c.is_control() || c == ':' || c.is_whitespace())
            || value.chars().any(|c| c == '\r' || c == '\n' || (c.is_control() && c != '\t'))
        {
            return Err(DeliveryError::HeaderInjection(format!("header {name}")));
        }
    }
    let parsed = parse_http_url(&req.url)?;
    let addrs: Vec<_> = (parsed.host.as_str(), parsed.port)
        .to_socket_addrs()
        .map_err(|e| DeliveryError::Io(format!("resolve {}: {e}", parsed.host)))?
        .collect();
    if addrs.is_empty() {
        return Err(DeliveryError::Io(format!("no addresses for {}", parsed.host)));
    }
    let mut last_err: Option<std::io::Error> = None;
    let mut stream: Option<TcpStream> = None;
    for addr in &addrs {
        match TcpStream::connect_timeout(addr, timeout) {
            Ok(s) => {
                stream = Some(s);
                break;
            }
            Err(e) => last_err = Some(e),
        }
    }
    let mut stream = stream.ok_or_else(|| {
        DeliveryError::Io(format!(
            "connect {}:{}: {}",
            parsed.host,
            parsed.port,
            last_err.map(|e| e.to_string()).unwrap_or_default()
        ))
    })?;
    stream
        .set_read_timeout(Some(timeout))
        .and_then(|_| stream.set_write_timeout(Some(timeout)))
        .map_err(|e| DeliveryError::Io(e.to_string()))?;

    let host_header = if parsed.port == 80 {
        parsed.host_header.clone()
    } else {
        format!("{}:{}", parsed.host_header, parsed.port)
    };
    let mut wire = format!("{} {} HTTP/1.1\r\nHost: {}\r\n", req.method, parsed.path, host_header);
    let has = |name: &str| req.headers.iter().any(|(k, _)| k.eq_ignore_ascii_case(name));
    if !has("user-agent") {
        wire.push_str("User-Agent: Anexo-Debug-Agent/1.0\r\n");
    }
    for (name, value) in &req.headers {
        wire.push_str(&format!("{name}: {value}\r\n"));
    }
    wire.push_str(&format!("Content-Length: {}\r\n", req.body.len()));
    wire.push_str("Connection: close\r\n\r\n");
    wire.push_str(&req.body);
    stream
        .write_all(wire.as_bytes())
        .map_err(|e| DeliveryError::Io(e.to_string()))?;

    let mut raw = Vec::new();
    let mut buf = [0u8; 8192];
    loop {
        let n = stream
            .read(&mut buf)
            .map_err(|e| DeliveryError::Io(e.to_string()))?;
        if n == 0 {
            break;
        }
        raw.extend_from_slice(&buf[..n]);
        if raw.len() > MAX_RESPONSE_BYTES {
            return Err(DeliveryError::ResponseTooLarge(MAX_RESPONSE_BYTES));
        }
    }
    parse_http_response(&raw)
}

/// Convenience: POST JSON to an `http://` URL (e.g. a local webhook sink).
pub fn post_json_http(
    url: &str,
    headers: &[(String, String)],
    body: &str,
    timeout: Duration,
) -> Result<HttpResponse, DeliveryError> {
    let mut req = HttpRequest::post_json(url, body);
    for h in headers {
        if !req.headers.iter().any(|(k, _)| k.eq_ignore_ascii_case(&h.0)) {
            req.headers.push(h.clone());
        }
    }
    send_http(&req, timeout)
}

struct ParsedUrl {
    host: String,
    host_header: String,
    port: u16,
    path: String,
}

fn parse_http_url(url: &str) -> Result<ParsedUrl, DeliveryError> {
    if url.chars().any(|c| c.is_whitespace() || c.is_control()) {
        return Err(DeliveryError::HeaderInjection("url".into()));
    }
    let (scheme, rest) = url
        .split_once("://")
        .ok_or_else(|| DeliveryError::InvalidUrl(url.to_string()))?;
    match scheme {
        "http" => {}
        "https" => {
            let host = rest.split(['/', '?', '#']).next().unwrap_or("").to_string();
            return Err(DeliveryError::HttpsRequiresReqwest(host));
        }
        other => return Err(DeliveryError::UnsupportedScheme(other.to_string())),
    }
    let (authority, path) = match rest.find('/') {
        Some(i) => (&rest[..i], &rest[i..]),
        None => (rest, "/"),
    };
    if authority.is_empty() || authority.contains('@') {
        return Err(DeliveryError::InvalidUrl(url.to_string()));
    }
    let (host, host_header, port) = if let Some(stripped) = authority.strip_prefix('[') {
        // IPv6 literal: [::1] or [::1]:8080
        let (h, tail) = stripped
            .split_once(']')
            .ok_or_else(|| DeliveryError::InvalidUrl(url.to_string()))?;
        let port = match tail.strip_prefix(':') {
            Some(p) => p
                .parse::<u16>()
                .map_err(|_| DeliveryError::InvalidUrl(url.to_string()))?,
            None if tail.is_empty() => 80,
            None => return Err(DeliveryError::InvalidUrl(url.to_string())),
        };
        (h.to_string(), format!("[{h}]"), port)
    } else {
        match authority.rsplit_once(':') {
            Some((h, p)) if !p.is_empty() && p.chars().all(|c| c.is_ascii_digit()) => (
                h.to_string(),
                h.to_string(),
                p.parse::<u16>()
                    .map_err(|_| DeliveryError::InvalidUrl(url.to_string()))?,
            ),
            _ => (authority.to_string(), authority.to_string(), 80),
        }
    };
    if host.is_empty() {
        return Err(DeliveryError::InvalidUrl(url.to_string()));
    }
    Ok(ParsedUrl {
        host,
        host_header,
        port,
        path: if path.is_empty() { "/".into() } else { path.to_string() },
    })
}

fn parse_http_response(raw: &[u8]) -> Result<HttpResponse, DeliveryError> {
    let split = raw
        .windows(4)
        .position(|w| w == b"\r\n\r\n")
        .ok_or_else(|| DeliveryError::MalformedResponse("no header terminator".into()))?;
    let head = String::from_utf8_lossy(&raw[..split]);
    let mut lines = head.lines();
    let status_line = lines
        .next()
        .ok_or_else(|| DeliveryError::MalformedResponse("empty response".into()))?;
    let status: u16 = status_line
        .split_whitespace()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .ok_or_else(|| DeliveryError::MalformedResponse(status_line.to_string()))?;
    let mut headers: Vec<(String, String)> = Vec::new();
    for line in lines {
        if let Some((k, v)) = line.split_once(':') {
            headers.push((k.trim().to_string(), v.trim().to_string()));
        }
    }
    let body_bytes = &raw[split + 4..];
    let get = |name: &str| {
        headers
            .iter()
            .find(|(k, _)| k.eq_ignore_ascii_case(name))
            .map(|(_, v)| v.as_str())
    };
    let decoded: Vec<u8> = if get("transfer-encoding")
        .map(|v| v.to_ascii_lowercase().contains("chunked"))
        .unwrap_or(false)
    {
        decode_chunked(body_bytes)?
    } else if let Some(len) = get("content-length").and_then(|v| v.parse::<usize>().ok()) {
        body_bytes.iter().take(len).copied().collect()
    } else {
        body_bytes.to_vec()
    };
    Ok(HttpResponse {
        status,
        headers,
        body: String::from_utf8_lossy(&decoded).into_owned(),
    })
}

fn decode_chunked(raw: &[u8]) -> Result<Vec<u8>, DeliveryError> {
    let mut out = Vec::new();
    let mut i = 0usize;
    loop {
        let line_end = raw[i..]
            .windows(2)
            .position(|w| w == b"\r\n")
            .map(|p| i + p)
            .ok_or_else(|| DeliveryError::MalformedResponse("chunk size line".into()))?;
        let size_str = String::from_utf8_lossy(&raw[i..line_end]);
        let size = usize::from_str_radix(size_str.trim().split(';').next().unwrap_or(""), 16)
            .map_err(|_| DeliveryError::MalformedResponse(format!("chunk size {size_str}")))?;
        i = line_end + 2;
        if size == 0 {
            break;
        }
        if i + size > raw.len() {
            return Err(DeliveryError::MalformedResponse("truncated chunk".into()));
        }
        out.extend_from_slice(&raw[i..i + size]);
        i += size;
        if raw[i..].starts_with(b"\r\n") {
            i += 2;
        }
    }
    Ok(out)
}

// ------------------------------------------------- redaction / JSON helpers
// Duplicated in miniature from byok.rs so each module stands alone until
// the crate wires a shared redaction module.

const SECRET_LABELS: &[&str] = &[
    "api_key", "api-key", "apikey", "access_token", "auth_token", "refresh_token",
    "client_secret", "private_key", "authorization", "password", "passwd", "secret", "token",
];
const SECRET_PREFIXES: &[&str] = &[
    "sk-ant-", "sk-proj-", "sk-", "ghp_", "gho_", "github_pat_", "xoxb-", "xoxp-", "xoxa-",
    "xoxr-", "xoxs-", "lin_api_", "AIza", "AKIA", "glpat-", "hf_",
];

/// Redact secrets/PII before text enters any delivery payload.
pub fn redact_secrets(text: &str) -> String {
    let mut out = redact_labelled(text);
    out = redact_auth_schemes(&out);
    out = redact_prefixed_tokens(&out);
    redact_emails(&out)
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
                let boundary = i == 0
                    || !matches!(bytes[i - 1], b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'_');
                if !boundary {
                    continue;
                }
                let mut j = i + label.len();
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

fn redact_emails(text: &str) -> String {
    text.split_inclusive(|c: char| c.is_whitespace())
        .map(|chunk| {
            let trimmed = chunk.trim_end();
            let suffix = &chunk[trimmed.len()..];
            let core = trimmed
                .trim_matches(|c: char| matches!(c, '<' | '>' | '(' | ')' | ',' | ';' | '"' | '\''));
            let is_email = match core.split_once('@') {
                Some((local, domain)) => {
                    !local.is_empty()
                        && domain.contains('.')
                        && !domain.starts_with('.')
                        && !domain.ends_with('.')
                        && core.chars().all(|c| {
                            c.is_ascii_alphanumeric()
                                || matches!(c, '.' | '_' | '%' | '+' | '-' | '@')
                        })
                }
                None => false,
            };
            if is_email {
                format!("[EMAIL]{suffix}")
            } else {
                chunk.to_string()
            }
        })
        .collect()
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

/// Truncate to at most `max_chars` characters (char-boundary safe),
/// appending `…` when truncated.
pub fn truncate_chars(s: &str, max_chars: usize) -> String {
    if s.chars().count() <= max_chars {
        return s.to_string();
    }
    if max_chars == 0 {
        return String::new();
    }
    let mut out: String = s.chars().take(max_chars - 1).collect();
    out.push('…');
    out
}

// ------------------------------------------------------------------- tests

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;
    use std::thread;

    fn finding() -> Finding {
        Finding::new(
            "Checkout 500s <script>alert(1)</script>",
            Severity::High,
            "POST /checkout returns 500 <b>bold</b>. api_key=FAKESECRET123 mail a@b.com",
        )
        .with_root_cause("Null deref on cart.total")
        .with_fix("Guard cart?.total ?? 0")
        .with_evidence("TypeError at checkout.js:42 token=FAKESECRET456")
        .with_fingerprint("fp-abc123")
        .with_label("bug")
    }

    #[test]
    fn slack_block_kit_shape_and_redaction() {
        let p = slack_block_kit_payload(&finding(), Some("#alerts")).unwrap();
        assert!(p.contains("\"channel\":\"#alerts\""));
        assert!(p.contains("\"type\":\"header\"") && p.contains("\"type\":\"section\""));
        assert!(p.contains("*Severity:*"));
        assert!(!p.contains("FAKESECRET") && !p.contains("a@b.com"));
        assert!(p.contains("[REDACTED]"));
        // mrkdwn sections escape angle brackets; the header block is
        // plain_text, where Slack renders the title literally (no mrkdwn).
        assert!(p.contains("&lt;b&gt;bold&lt;/b&gt;"), "{p}");
        assert!(p.contains("\"type\":\"plain_text\""));
        assert!(slack_block_kit_payload(&Finding::new("", Severity::Low, "x"), None).is_err());
    }

    #[test]
    fn teams_card_fits_28kb_and_is_markdown_only() {
        let mut big = finding();
        big.summary = "x".repeat(200_000);
        big.evidence = vec!["y".repeat(200_000)];
        big.title = "t".repeat(50_000);
        let p = teams_adaptive_card_payload(&big).unwrap();
        assert!(p.len() <= TEAMS_MAX_BYTES, "payload {} bytes", p.len());
        assert!(p.contains("application/vnd.microsoft.card.adaptive"));
        assert!(p.contains("\"type\":\"AdaptiveCard\""));
        let small = teams_adaptive_card_payload(&finding()).unwrap();
        assert!(!small.contains("<script>") && !small.contains("alert(1)</"));
        assert!(!small.contains("FAKESECRET"));
        // Backoff: 250ms floor, exponential, Retry-After honoured.
        assert_eq!(retry_delay_ms(0, None), 250);
        assert_eq!(retry_delay_ms(2, None), 1000);
        assert_eq!(retry_delay_ms(0, Some(5)), 5000);
        assert!(retry_delay_ms(30, None) <= 30_000);
    }

    #[test]
    fn linear_payload_and_no_bearer_rule() {
        let p = linear_issue_create_payload(&finding(), "team-123").unwrap();
        assert!(p.contains("issueCreate") && p.contains("\"teamId\":\"team-123\""));
        assert!(p.contains("\"priority\":2")); // High
        assert!(!p.contains("FAKESECRET"));
        assert!(linear_issue_create_payload(&finding(), "  ").is_err());
        let headers = linear_headers();
        let auth = headers.iter().find(|(k, _)| k == "Authorization").unwrap();
        assert_eq!(auth.1, "${LINEAR_API_KEY}");
        assert!(!auth.1.to_ascii_lowercase().contains("bearer"));
        // GraphQL errors on HTTP 200 must be caught.
        assert!(linear_response_error("{\"data\":{\"issueCreate\":{\"success\":true}}}").is_none());
        assert!(linear_response_error("{\"errors\":[{\"message\":\"bad team\"}]}").is_some());
        assert!(linear_response_error("{\"data\":{\"issueCreate\":{\"success\":false}}}").is_some());
    }

    #[test]
    fn github_payload_endpoint_headers() {
        let p = github_issue_payload(&finding()).unwrap();
        assert!(p.contains("\"labels\":[\"anexo-debug-agent\",\"bug\"]"));
        assert!(p.contains("## Summary") && !p.contains("FAKESECRET"));
        assert_eq!(
            github_issue_endpoint("infy-z", "debug-agent-ai").unwrap(),
            "https://api.github.com/repos/infy-z/debug-agent-ai/issues"
        );
        assert!(github_issue_endpoint("../etc", "x").is_err());
        assert!(github_issue_endpoint("a/b", "x").is_err());
        let h = github_headers();
        assert!(h.contains(&("X-GitHub-Api-Version".into(), "2026-03-10".into())));
        assert!(h.contains(&("Authorization".into(), "Bearer ${GITHUB_TOKEN}".into())));
    }

    #[test]
    fn curl_never_contains_secrets() {
        // Even if a caller put real secrets in the request, curl rendering
        // must replace them with env placeholders.
        let mut req = build_request(
            &DeliveryTarget::GitHub { owner: "infy-z".into(), repo: "debug-agent-ai".into() },
            &finding(),
        )
        .unwrap();
        req.headers = vec![("Authorization".into(), "Bearer ghp_FAKEFAKEFAKEFAKE1234".into())];
        let cmd = curl_command(&req);
        assert!(!cmd.contains("ghp_") && !cmd.contains("FAKESECRET"), "{cmd}");
        assert!(cmd.contains("Bearer ${API_TOKEN}"), "{cmd}");
        assert!(cmd.starts_with("curl -sS -X 'POST'"), "{cmd}");

        let slack = build_request(
            &DeliveryTarget::SlackWebhook {
                webhook_url: "https://hooks.slack.com/services/T000/B000/FAKESECRETWEBHOOK".into(),
            },
            &finding(),
        )
        .unwrap();
        let cmd = curl_command(&slack);
        assert!(!cmd.contains("hooks.slack.com") && !cmd.contains("FAKESECRETWEBHOOK"), "{cmd}");
        assert!(cmd.contains("\"${SLACK_WEBHOOK_URL}\""), "{cmd}");

        let linear = build_request(
            &DeliveryTarget::Linear { team_id: "team-123".into() },
            &finding(),
        )
        .unwrap();
        let cmd = curl_command(&linear);
        assert!(cmd.contains("\"Authorization: ${LINEAR_API_KEY}\""), "{cmd}");
        assert!(!cmd.to_ascii_lowercase().contains("bearer ${linear"), "{cmd}");
    }

    #[test]
    fn https_and_placeholders_are_honest_errors() {
        let req = HttpRequest::post_json("https://api.linear.app/graphql", "{}");
        match send_http(&req, Duration::from_secs(1)) {
            Err(DeliveryError::HttpsRequiresReqwest(host)) => {
                assert_eq!(host, "api.linear.app");
            }
            other => panic!("expected HttpsRequiresReqwest, got {other:?}"),
        }
        let mut req = HttpRequest::post_json("http://127.0.0.1:9/hook", "{}");
        req.headers.push(("Authorization".into(), "Bearer ${GITHUB_TOKEN}".into()));
        assert!(matches!(
            send_http(&req, Duration::from_secs(1)),
            Err(DeliveryError::SecretNotResolved(_))
        ));
        let mut req = HttpRequest::post_json("http://127.0.0.1:9/hook", "{}");
        req.headers.push(("X-Test".into(), "ok\r\nInjected: 1".into()));
        assert!(matches!(
            send_http(&req, Duration::from_secs(1)),
            Err(DeliveryError::HeaderInjection(_))
        ));
    }

    /// Spin a one-shot HTTP server; returns (url, captured-request receiver).
    fn one_shot_server(response: &'static str) -> (String, std::sync::mpsc::Receiver<String>) {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let (tx, rx) = std::sync::mpsc::channel();
        thread::spawn(move || {
            let (mut sock, _) = listener.accept().unwrap();
            sock.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
            let mut data = Vec::new();
            let mut buf = [0u8; 4096];
            // Read until headers + Content-Length body have arrived.
            loop {
                let n = sock.read(&mut buf).unwrap_or(0);
                if n == 0 {
                    break;
                }
                data.extend_from_slice(&buf[..n]);
                let text = String::from_utf8_lossy(&data);
                if let Some(split) = text.find("\r\n\r\n") {
                    let want: usize = text[..split]
                        .lines()
                        .find_map(|l| {
                            l.to_ascii_lowercase()
                                .strip_prefix("content-length:")
                                .and_then(|v| v.trim().parse().ok())
                        })
                        .unwrap_or(0);
                    if data.len() >= split + 4 + want {
                        break;
                    }
                }
            }
            let _ = tx.send(String::from_utf8_lossy(&data).into_owned());
            let _ = sock.write_all(response.as_bytes());
        });
        (format!("http://127.0.0.1:{port}/hook?x=1"), rx)
    }

    #[test]
    fn http_post_over_tcpstream() {
        let (url, rx) = one_shot_server(
            "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\n\r\nok",
        );
        let resp = post_json_http(&url, &[], "{\"a\":1}", Duration::from_secs(5)).unwrap();
        assert_eq!(resp.status, 200);
        assert!(resp.is_success());
        assert_eq!(resp.body, "ok");
        let captured = rx.recv_timeout(Duration::from_secs(5)).unwrap();
        assert!(captured.starts_with("POST /hook?x=1 HTTP/1.1\r\n"), "{captured}");
        assert!(captured.contains("Content-Length: 7"));
        assert!(captured.ends_with("{\"a\":1}"));
    }

    #[test]
    fn http_chunked_and_retry_after() {
        let (url, _rx) = one_shot_server(
            "HTTP/1.1 429 Too Many Requests\r\nRetry-After: 3\r\nTransfer-Encoding: chunked\r\n\r\n4\r\nslow\r\n5\r\n down\r\n0\r\n\r\n",
        );
        let resp = post_json_http(&url, &[], "{}", Duration::from_secs(5)).unwrap();
        assert_eq!(resp.status, 429);
        assert_eq!(resp.body, "slow down");
        assert_eq!(resp.retry_after_secs(), Some(3));
        assert_eq!(retry_delay_ms(0, resp.retry_after_secs()), 3000);
    }

    #[test]
    fn build_request_all_targets() {
        let f = finding();
        for target in [
            DeliveryTarget::SlackWebhook { webhook_url: "https://hooks.slack.com/x".into() },
            DeliveryTarget::SlackChannel { channel: "#a".into() },
            DeliveryTarget::TeamsWebhook { webhook_url: "https://example.webhook.office.com/x".into() },
            DeliveryTarget::Linear { team_id: "t1".into() },
            DeliveryTarget::GitHub { owner: "o".into(), repo: "r".into() },
        ] {
            let req = build_request(&target, &f).unwrap();
            assert_eq!(req.method, "POST");
            assert!(!req.body.contains("FAKESECRET"));
            let cmd = curl_command(&req);
            assert!(!cmd.contains("FAKESECRET"), "{cmd}");
        }
    }
}

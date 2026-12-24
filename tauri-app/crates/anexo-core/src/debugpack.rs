//! `.debugpack` manifest validation, reproduction exports, and report
//! builders. Std-only and self-contained: wire in with
//! `pub mod debugpack;` — no new dependencies required.
//!
//! Security contract (per project rules): reject Zip-Slip paths (`..`,
//! absolute, drive/UNC, backslash traversal), cap a pack at
//! [`MAX_TOTAL_BYTES`] (250 MiB) uncompressed and [`MAX_FILES`] (5000)
//! files, and escape every captured payload before it reaches HTML,
//! Markdown, JSON, a shell command, or a Playwright spec.

use std::collections::HashSet;
use std::fmt;

// ---------------------------------------------------------------------------
// Limits
// ---------------------------------------------------------------------------

/// 250 MiB uncompressed cap for a whole `.debugpack`.
pub const MAX_TOTAL_BYTES: u64 = 250 * 1024 * 1024;
/// Maximum number of files in a `.debugpack`.
pub const MAX_FILES: usize = 5_000;
/// Manifest format version this module writes.
pub const MANIFEST_VERSION: u32 = 1;

// ---------------------------------------------------------------------------
// Manifest types
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ManifestEntry {
    /// Pack-relative path, `/`-separated (e.g. `logs/app.log`).
    pub path: String,
    /// Uncompressed size in bytes.
    pub size: u64,
    /// Optional lowercase hex SHA-256 (64 chars).
    pub sha256: Option<String>,
    /// Optional entry kind (`file`, `log`, `screenshot`, ...).
    /// `symlink` / `hardlink` entries are always rejected.
    pub kind: Option<String>,
}

impl ManifestEntry {
    pub fn new(path: impl Into<String>, size: u64) -> Self {
        ManifestEntry {
            path: path.into(),
            size,
            sha256: None,
            kind: None,
        }
    }

    pub fn with_sha256(mut self, sha256: impl Into<String>) -> Self {
        self.sha256 = Some(sha256.into());
        self
    }

    pub fn with_kind(mut self, kind: impl Into<String>) -> Self {
        self.kind = Some(kind.into());
        self
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Manifest {
    pub name: String,
    pub version: u32,
    /// ISO-8601 creation timestamp, kept opaque.
    pub created_at: Option<String>,
    pub entries: Vec<ManifestEntry>,
}

impl Manifest {
    pub fn new(name: impl Into<String>) -> Self {
        Manifest {
            name: name.into(),
            version: MANIFEST_VERSION,
            created_at: None,
            entries: Vec::new(),
        }
    }

    pub fn add(&mut self, entry: ManifestEntry) {
        self.entries.push(entry);
    }

    pub fn total_bytes(&self) -> u64 {
        self.entries.iter().map(|e| e.size).sum()
    }

    pub fn validate(&self) -> Result<ValidationReport, Vec<ValidationError>> {
        validate_manifest(self)
    }

    /// Serialise to the canonical manifest JSON.
    pub fn to_json(&self) -> String {
        let mut out = String::new();
        out.push_str("{\n");
        out.push_str(&format!("  \"name\": {},\n", json_string(&self.name)));
        out.push_str(&format!("  \"version\": {},\n", self.version));
        if let Some(created) = &self.created_at {
            out.push_str(&format!("  \"created_at\": {},\n", json_string(created)));
        }
        out.push_str("  \"files\": [\n");
        for (i, e) in self.entries.iter().enumerate() {
            out.push_str("    {");
            out.push_str(&format!("\"path\": {}", json_string(&e.path)));
            out.push_str(&format!(", \"size\": {}", e.size));
            if let Some(sha) = &e.sha256 {
                out.push_str(&format!(", \"sha256\": {}", json_string(sha)));
            }
            if let Some(kind) = &e.kind {
                out.push_str(&format!(", \"kind\": {}", json_string(kind)));
            }
            out.push('}');
            if i + 1 < self.entries.len() {
                out.push(',');
            }
            out.push('\n');
        }
        out.push_str("  ]\n}\n");
        out
    }
}

// ---------------------------------------------------------------------------
// Validation
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ValidationReport {
    pub file_count: usize,
    pub total_bytes: u64,
    /// Non-fatal concerns (missing checksums, empty files, ...).
    pub warnings: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ValidationError {
    EmptyManifest,
    InvalidName,
    UnsupportedVersion(u32),
    TooManyFiles { count: usize, max: usize },
    TooLarge { total_bytes: u64, max_bytes: u64 },
    UnsafePath { path: String, reason: &'static str },
    DuplicatePath(String),
    InvalidChecksum { path: String },
    LinkEntry { path: String, kind: String },
}

impl fmt::Display for ValidationError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ValidationError::EmptyManifest => write!(f, "manifest contains no files"),
            ValidationError::InvalidName => write!(f, "manifest name is empty or unsafe"),
            ValidationError::UnsupportedVersion(v) => {
                write!(f, "unsupported manifest version {v}")
            }
            ValidationError::TooManyFiles { count, max } => {
                write!(f, "too many files: {count} > {max}")
            }
            ValidationError::TooLarge {
                total_bytes,
                max_bytes,
            } => write!(f, "pack too large: {total_bytes} bytes > {max_bytes} bytes"),
            ValidationError::UnsafePath { path, reason } => {
                write!(f, "unsafe path {path:?}: {reason}")
            }
            ValidationError::DuplicatePath(p) => write!(f, "duplicate path: {p}"),
            ValidationError::InvalidChecksum { path } => {
                write!(f, "invalid sha256 checksum for {path}")
            }
            ValidationError::LinkEntry { path, kind } => {
                write!(f, "link entries are not allowed: {path} ({kind})")
            }
        }
    }
}

impl std::error::Error for ValidationError {}

/// Why a pack-relative path is unsafe, or `None` when it is safe.
/// This is the Zip-Slip gate: run it on *every* archive entry name
/// before extraction, not only on manifest entries.
pub fn unsafe_path_reason(path: &str) -> Option<&'static str> {
    if path.is_empty() {
        return Some("empty path");
    }
    if path.chars().any(|c| c.is_control() || c == '\0') {
        return Some("control characters in path");
    }
    if path.starts_with('/') || path.starts_with('\\') {
        return Some("absolute path");
    }
    // Windows drive (C:...) or UNC (\\server\share, caught above).
    let bytes = path.as_bytes();
    if bytes.len() >= 2 && bytes[1] == b':' && bytes[0].is_ascii_alphabetic() {
        return Some("windows drive path");
    }
    if path.contains('\\') {
        return Some("backslash separators are not allowed");
    }
    if path.ends_with('/') {
        return Some("directory entries are not allowed");
    }
    for component in path.split('/') {
        match component {
            "" => return Some("empty path component"),
            "." => return Some("'.' path component"),
            ".." => return Some("'..' path traversal"),
            _ => {}
        }
    }
    None
}

/// True when `path` is a safe pack-relative file path.
pub fn is_safe_pack_path(path: &str) -> bool {
    unsafe_path_reason(path).is_none()
}

/// Validate a whole manifest. Collects *all* errors so the caller can
/// show them at once instead of failing one file at a time.
pub fn validate_manifest(manifest: &Manifest) -> Result<ValidationReport, Vec<ValidationError>> {
    let mut errors = Vec::new();
    let mut warnings = Vec::new();

    if manifest.name.trim().is_empty()
        || manifest.name.chars().any(|c| c.is_control())
        || manifest.name.contains('/')
        || manifest.name.contains('\\')
    {
        errors.push(ValidationError::InvalidName);
    }
    if manifest.version == 0 || manifest.version > MANIFEST_VERSION {
        errors.push(ValidationError::UnsupportedVersion(manifest.version));
    }
    if manifest.entries.is_empty() {
        errors.push(ValidationError::EmptyManifest);
    }
    if manifest.entries.len() > MAX_FILES {
        errors.push(ValidationError::TooManyFiles {
            count: manifest.entries.len(),
            max: MAX_FILES,
        });
    }
    let total = manifest.total_bytes();
    if total > MAX_TOTAL_BYTES {
        errors.push(ValidationError::TooLarge {
            total_bytes: total,
            max_bytes: MAX_TOTAL_BYTES,
        });
    }

    let mut seen: HashSet<String> = HashSet::new();
    for entry in &manifest.entries {
        if let Some(reason) = unsafe_path_reason(&entry.path) {
            errors.push(ValidationError::UnsafePath {
                path: entry.path.clone(),
                reason,
            });
        }
        // Case-insensitive duplicate check: packs may be extracted on
        // case-insensitive filesystems (Windows/macOS defaults).
        if !seen.insert(entry.path.to_lowercase()) {
            errors.push(ValidationError::DuplicatePath(entry.path.clone()));
        }
        if let Some(kind) = &entry.kind {
            let k = kind.to_lowercase();
            if k == "symlink" || k == "hardlink" || k == "link" {
                errors.push(ValidationError::LinkEntry {
                    path: entry.path.clone(),
                    kind: kind.clone(),
                });
            }
        }
        match &entry.sha256 {
            Some(sha) => {
                if sha.len() != 64 || !sha.chars().all(|c| c.is_ascii_hexdigit()) {
                    errors.push(ValidationError::InvalidChecksum {
                        path: entry.path.clone(),
                    });
                }
            }
            None => warnings.push(format!("no sha256 checksum for {}", entry.path)),
        }
        if entry.size == 0 {
            warnings.push(format!("empty file: {}", entry.path));
        }
    }

    if errors.is_empty() {
        Ok(ValidationReport {
            file_count: manifest.entries.len(),
            total_bytes: total,
            warnings,
        })
    } else {
        Err(errors)
    }
}

/// Validate a raw archive listing `(path, uncompressed_size)` before
/// extraction — the zip-bomb / zip-slip gate for untrusted packs where
/// no manifest is trusted yet.
pub fn validate_entry_list(
    entries: &[(String, u64)],
) -> Result<ValidationReport, Vec<ValidationError>> {
    let manifest = Manifest {
        name: "archive".to_string(),
        version: MANIFEST_VERSION,
        created_at: None,
        entries: entries
            .iter()
            .map(|(p, s)| ManifestEntry::new(p.clone(), *s))
            .collect(),
    };
    // Checksums are not expected at this stage; drop that warning noise.
    validate_manifest(&manifest).map(|mut report| {
        report.warnings.retain(|w| !w.starts_with("no sha256"));
        report
    })
}

// ---------------------------------------------------------------------------
// Manifest JSON parsing (minimal, std-only)
// ---------------------------------------------------------------------------

/// Parse manifest JSON. Accepts `files` or `entries` for the file list,
/// `size`/`bytes`, and `kind`/`type`, so packs from older builds load.
pub fn parse_manifest_json(input: &str) -> Result<Manifest, String> {
    let value = JsonParser::new(input).parse()?;
    let obj = value.as_object().ok_or("manifest must be a JSON object")?;
    let get = |key: &str| obj.iter().find(|(k, _)| k == key).map(|(_, v)| v);

    let name = get("name")
        .and_then(|v| v.as_str())
        .ok_or("manifest.name is required")?
        .to_string();
    let version = get("version").and_then(|v| v.as_u64()).unwrap_or(1) as u32;
    let created_at = get("created_at").and_then(|v| v.as_str()).map(str::to_string);
    let files = get("files")
        .or_else(|| get("entries"))
        .and_then(|v| v.as_array())
        .ok_or("manifest.files array is required")?;

    let mut entries = Vec::new();
    for file in files {
        let fo = file.as_object().ok_or("each file entry must be an object")?;
        let fget = |key: &str| fo.iter().find(|(k, _)| k == key).map(|(_, v)| v);
        let path = fget("path")
            .and_then(|v| v.as_str())
            .ok_or("file entry path is required")?
            .to_string();
        let size = fget("size")
            .or_else(|| fget("bytes"))
            .and_then(|v| v.as_u64())
            .ok_or("file entry size is required")?;
        entries.push(ManifestEntry {
            path,
            size,
            sha256: fget("sha256").and_then(|v| v.as_str()).map(str::to_string),
            kind: fget("kind")
                .or_else(|| fget("type"))
                .and_then(|v| v.as_str())
                .map(str::to_string),
        });
    }
    Ok(Manifest {
        name,
        version,
        created_at,
        entries,
    })
}

#[derive(Debug, Clone, PartialEq)]
enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>),
}

impl Json {
    fn as_object(&self) -> Option<&Vec<(String, Json)>> {
        match self {
            Json::Obj(o) => Some(o),
            _ => None,
        }
    }
    fn as_array(&self) -> Option<&Vec<Json>> {
        match self {
            Json::Arr(a) => Some(a),
            _ => None,
        }
    }
    fn as_str(&self) -> Option<&str> {
        match self {
            Json::Str(s) => Some(s),
            _ => None,
        }
    }
    fn as_u64(&self) -> Option<u64> {
        match self {
            Json::Num(n) if *n >= 0.0 && n.fract() == 0.0 => Some(*n as u64),
            _ => None,
        }
    }
}

struct JsonParser<'a> {
    chars: Vec<char>,
    pos: usize,
    _src: &'a str,
}

impl<'a> JsonParser<'a> {
    fn new(src: &'a str) -> Self {
        JsonParser {
            chars: src.chars().collect(),
            pos: 0,
            _src: src,
        }
    }

    fn parse(mut self) -> Result<Json, String> {
        let value = self.value(0)?;
        self.ws();
        if self.pos != self.chars.len() {
            return Err(format!("trailing characters at offset {}", self.pos));
        }
        Ok(value)
    }

    fn ws(&mut self) {
        while self.pos < self.chars.len() && self.chars[self.pos].is_whitespace() {
            self.pos += 1;
        }
    }

    fn peek(&mut self) -> Result<char, String> {
        self.ws();
        self.chars
            .get(self.pos)
            .copied()
            .ok_or_else(|| "unexpected end of JSON".to_string())
    }

    fn expect(&mut self, c: char) -> Result<(), String> {
        if self.peek()? == c {
            self.pos += 1;
            Ok(())
        } else {
            Err(format!("expected {c:?} at offset {}", self.pos))
        }
    }

    fn value(&mut self, depth: usize) -> Result<Json, String> {
        if depth > 64 {
            return Err("JSON nested too deeply".to_string());
        }
        match self.peek()? {
            '{' => {
                self.pos += 1;
                let mut obj = Vec::new();
                if self.peek()? == '}' {
                    self.pos += 1;
                    return Ok(Json::Obj(obj));
                }
                loop {
                    let key = match self.value(depth + 1)? {
                        Json::Str(s) => s,
                        _ => return Err("object key must be a string".to_string()),
                    };
                    self.expect(':')?;
                    let val = self.value(depth + 1)?;
                    obj.push((key, val));
                    match self.peek()? {
                        ',' => self.pos += 1,
                        '}' => {
                            self.pos += 1;
                            return Ok(Json::Obj(obj));
                        }
                        c => return Err(format!("expected ',' or '}}', found {c:?}")),
                    }
                }
            }
            '[' => {
                self.pos += 1;
                let mut arr = Vec::new();
                if self.peek()? == ']' {
                    self.pos += 1;
                    return Ok(Json::Arr(arr));
                }
                loop {
                    arr.push(self.value(depth + 1)?);
                    match self.peek()? {
                        ',' => self.pos += 1,
                        ']' => {
                            self.pos += 1;
                            return Ok(Json::Arr(arr));
                        }
                        c => return Err(format!("expected ',' or ']', found {c:?}")),
                    }
                }
            }
            '"' => Ok(Json::Str(self.string()?)),
            't' => self.literal("true", Json::Bool(true)),
            'f' => self.literal("false", Json::Bool(false)),
            'n' => self.literal("null", Json::Null),
            _ => self.number(),
        }
    }

    fn literal(&mut self, word: &str, value: Json) -> Result<Json, String> {
        for expected in word.chars() {
            if self.chars.get(self.pos) != Some(&expected) {
                return Err(format!("invalid literal, expected {word}"));
            }
            self.pos += 1;
        }
        Ok(value)
    }

    fn number(&mut self) -> Result<Json, String> {
        self.ws();
        let start = self.pos;
        while self.pos < self.chars.len()
            && matches!(self.chars[self.pos], '-' | '+' | '.' | 'e' | 'E' | '0'..='9')
        {
            self.pos += 1;
        }
        if start == self.pos {
            return Err(format!("invalid JSON value at offset {start}"));
        }
        let text: String = self.chars[start..self.pos].iter().collect();
        text.parse::<f64>()
            .map(Json::Num)
            .map_err(|_| format!("invalid number {text:?}"))
    }

    fn string(&mut self) -> Result<String, String> {
        self.expect('"')?;
        let mut out = String::new();
        loop {
            let c = *self
                .chars
                .get(self.pos)
                .ok_or("unterminated string")?;
            self.pos += 1;
            match c {
                '"' => return Ok(out),
                '\\' => {
                    let esc = *self.chars.get(self.pos).ok_or("unterminated escape")?;
                    self.pos += 1;
                    match esc {
                        '"' => out.push('"'),
                        '\\' => out.push('\\'),
                        '/' => out.push('/'),
                        'b' => out.push('\u{0008}'),
                        'f' => out.push('\u{000c}'),
                        'n' => out.push('\n'),
                        'r' => out.push('\r'),
                        't' => out.push('\t'),
                        'u' => {
                            let hex: String = self
                                .chars
                                .get(self.pos..self.pos + 4)
                                .ok_or("bad \\u escape")?
                                .iter()
                                .collect();
                            self.pos += 4;
                            let code = u32::from_str_radix(&hex, 16)
                                .map_err(|_| "bad \\u escape".to_string())?;
                            // Lone surrogates become U+FFFD; paired
                            // surrogates are not expected in manifests.
                            out.push(char::from_u32(code).unwrap_or('\u{fffd}'));
                        }
                        other => return Err(format!("invalid escape \\{other}")),
                    }
                }
                _ => out.push(c),
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Escaping helpers (shared by every export below)
// ---------------------------------------------------------------------------

/// JSON string literal, including the surrounding quotes.
pub fn json_string(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

/// Escape text for HTML content/attributes. Captured payloads must
/// never reach a report unescaped.
pub fn html_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&#39;"),
            c => out.push(c),
        }
    }
    out
}

/// Escape text for a Markdown table cell / inline context.
pub fn markdown_escape(s: &str) -> String {
    s.replace('\\', "\\\\")
        .replace('|', "\\|")
        .replace('\n', "<br>")
        .replace('\r', "")
}

/// POSIX single-quote shell escaping.
pub fn shell_quote(s: &str) -> String {
    format!("'{}'", s.replace('\'', "'\\''"))
}

/// Single-quoted TypeScript/JavaScript string literal.
pub fn ts_string(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('\'');
    for c in s.chars() {
        match c {
            '\'' => out.push_str("\\'"),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c => out.push(c),
        }
    }
    out.push('\'');
    out
}

// ---------------------------------------------------------------------------
// Reproduction exports: curl / Playwright / HAR / issue Markdown
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HttpRequest {
    pub method: String,
    pub url: String,
    pub headers: Vec<(String, String)>,
    pub body: Option<String>,
}

impl HttpRequest {
    pub fn new(method: impl Into<String>, url: impl Into<String>) -> Self {
        HttpRequest {
            method: method.into(),
            url: url.into(),
            headers: Vec::new(),
            body: None,
        }
    }

    pub fn header(mut self, name: impl Into<String>, value: impl Into<String>) -> Self {
        self.headers.push((name.into(), value.into()));
        self
    }

    pub fn body(mut self, body: impl Into<String>) -> Self {
        self.body = Some(body.into());
        self
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HttpResponse {
    pub status: u16,
    pub status_text: String,
    pub headers: Vec<(String, String)>,
    pub body: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ReproOptions {
    /// Redact credentials (Authorization, Cookie, api keys, token query
    /// params) in exports. Default: true — exports get shared.
    pub redact_secrets: bool,
}

impl Default for ReproOptions {
    fn default() -> Self {
        ReproOptions {
            redact_secrets: true,
        }
    }
}

const SENSITIVE_HEADERS: &[&str] = &[
    "authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "api-key",
    "x-auth-token",
    "proxy-authorization",
];

fn is_sensitive_header(name: &str) -> bool {
    SENSITIVE_HEADERS.contains(&name.to_lowercase().as_str())
}

fn export_headers(req: &HttpRequest, opts: &ReproOptions) -> Vec<(String, String)> {
    req.headers
        .iter()
        .map(|(name, value)| {
            if opts.redact_secrets && is_sensitive_header(name) {
                (name.clone(), "[REDACTED]".to_string())
            } else {
                (name.clone(), value.clone())
            }
        })
        .collect()
}

/// Redact `token=`/`password=`/`api_key=` style query values in a URL.
pub fn redact_url(url: &str) -> String {
    let Some((base, query)) = url.split_once('?') else {
        return url.to_string();
    };
    let (query, fragment) = match query.split_once('#') {
        Some((q, f)) => (q, Some(f)),
        None => (query, None),
    };
    let redacted: Vec<String> = query
        .split('&')
        .map(|pair| match pair.split_once('=') {
            Some((key, _))
                if matches!(
                    key.to_lowercase().as_str(),
                    "token" | "access_token" | "password" | "api_key" | "apikey" | "secret"
                ) =>
            {
                format!("{key}=[REDACTED]")
            }
            _ => pair.to_string(),
        })
        .collect();
    let mut out = format!("{}?{}", base, redacted.join("&"));
    if let Some(f) = fragment {
        out.push('#');
        out.push_str(f);
    }
    out
}

fn export_url(req: &HttpRequest, opts: &ReproOptions) -> String {
    if opts.redact_secrets {
        redact_url(&req.url)
    } else {
        req.url.clone()
    }
}

/// `curl` command reproducing the request.
pub fn to_curl(req: &HttpRequest, opts: &ReproOptions) -> String {
    let mut out = String::from("curl -i");
    let method = req.method.to_uppercase();
    if method != "GET" {
        out.push_str(&format!(" -X {}", method));
    }
    out.push_str(&format!(" {}", shell_quote(&export_url(req, opts))));
    for (name, value) in export_headers(req, opts) {
        out.push_str(&format!(" \\\n  -H {}", shell_quote(&format!("{name}: {value}"))));
    }
    if let Some(body) = &req.body {
        out.push_str(&format!(" \\\n  --data-raw {}", shell_quote(body)));
    }
    out
}

/// Playwright test spec (TypeScript) reproducing the request and, when
/// a response is supplied, asserting its status.
pub fn to_playwright_spec(
    title: &str,
    req: &HttpRequest,
    expected_status: Option<u16>,
    opts: &ReproOptions,
) -> String {
    let mut out = String::new();
    out.push_str("import { test, expect } from '@playwright/test';\n\n");
    out.push_str(&format!(
        "test({}, async ({{ request }}) => {{\n",
        ts_string(title)
    ));
    out.push_str(&format!(
        "  const response = await request.fetch({}, {{\n",
        ts_string(&export_url(req, opts))
    ));
    out.push_str(&format!(
        "    method: {},\n",
        ts_string(&req.method.to_uppercase())
    ));
    let headers = export_headers(req, opts);
    if !headers.is_empty() {
        out.push_str("    headers: {\n");
        for (name, value) in &headers {
            out.push_str(&format!(
                "      {}: {},\n",
                ts_string(name),
                ts_string(value)
            ));
        }
        out.push_str("    },\n");
    }
    if let Some(body) = &req.body {
        out.push_str(&format!("    data: {},\n", ts_string(body)));
    }
    out.push_str("  });\n");
    match expected_status {
        Some(status) => out.push_str(&format!(
            "  expect(response.status()).toBe({});\n",
            status
        )),
        None => out.push_str("  console.log(response.status(), await response.text());\n"),
    }
    out.push_str("});\n");
    out
}

/// HAR 1.2 document for one request/response pair.
pub fn to_har(
    req: &HttpRequest,
    resp: Option<&HttpResponse>,
    started_at: &str,
    opts: &ReproOptions,
) -> String {
    let url = export_url(req, opts);
    let query: Vec<(String, String)> = url
        .split_once('?')
        .map(|(_, q)| {
            q.split('&')
                .filter(|p| !p.is_empty())
                .map(|p| match p.split_once('=') {
                    Some((k, v)) => (k.to_string(), v.to_string()),
                    None => (p.to_string(), String::new()),
                })
                .collect()
        })
        .unwrap_or_default();

    let har_headers = |headers: &[(String, String)]| -> String {
        let items: Vec<String> = headers
            .iter()
            .map(|(n, v)| {
                format!(
                    "{{\"name\": {}, \"value\": {}}}",
                    json_string(n),
                    json_string(v)
                )
            })
            .collect();
        format!("[{}]", items.join(", "))
    };

    let mut entry = String::new();
    entry.push_str(&format!(
        "{{\"startedDateTime\": {}, \"time\": 0, ",
        json_string(started_at)
    ));
    entry.push_str("\"request\": {");
    entry.push_str(&format!(
        "\"method\": {}, \"url\": {}, \"httpVersion\": \"HTTP/1.1\", ",
        json_string(&req.method.to_uppercase()),
        json_string(&url)
    ));
    entry.push_str(&format!(
        "\"headers\": {}, \"queryString\": [{}], \"cookies\": [], \"headersSize\": -1, ",
        har_headers(&export_headers(req, opts)),
        query
            .iter()
            .map(|(k, v)| format!(
                "{{\"name\": {}, \"value\": {}}}",
                json_string(k),
                json_string(v)
            ))
            .collect::<Vec<_>>()
            .join(", ")
    ));
    match &req.body {
        Some(body) => {
            let mime = req
                .headers
                .iter()
                .find(|(n, _)| n.eq_ignore_ascii_case("content-type"))
                .map(|(_, v)| v.clone())
                .unwrap_or_else(|| "text/plain".to_string());
            entry.push_str(&format!(
                "\"postData\": {{\"mimeType\": {}, \"text\": {}}}, \"bodySize\": {}",
                json_string(&mime),
                json_string(body),
                body.len()
            ));
        }
        None => entry.push_str("\"bodySize\": 0"),
    }
    entry.push_str("}, ");

    entry.push_str("\"response\": {");
    match resp {
        Some(r) => {
            let body = r.body.clone().unwrap_or_default();
            let resp_headers: Vec<(String, String)> = if opts.redact_secrets {
                r.headers
                    .iter()
                    .map(|(n, v)| {
                        if is_sensitive_header(n) {
                            (n.clone(), "[REDACTED]".to_string())
                        } else {
                            (n.clone(), v.clone())
                        }
                    })
                    .collect()
            } else {
                r.headers.clone()
            };
            entry.push_str(&format!(
                "\"status\": {}, \"statusText\": {}, \"httpVersion\": \"HTTP/1.1\", \"headers\": {}, \"cookies\": [], \"content\": {{\"size\": {}, \"mimeType\": \"text/plain\", \"text\": {}}}, \"redirectURL\": \"\", \"headersSize\": -1, \"bodySize\": {}",
                r.status,
                json_string(&r.status_text),
                har_headers(&resp_headers),
                body.len(),
                json_string(&body),
                body.len()
            ));
        }
        None => entry.push_str(
            "\"status\": 0, \"statusText\": \"\", \"httpVersion\": \"HTTP/1.1\", \"headers\": [], \"cookies\": [], \"content\": {\"size\": 0, \"mimeType\": \"text/plain\", \"text\": \"\"}, \"redirectURL\": \"\", \"headersSize\": -1, \"bodySize\": 0",
        ),
    }
    entry.push_str("}, \"cache\": {}, \"timings\": {\"send\": 0, \"wait\": 0, \"receive\": 0}}");

    format!(
        "{{\"log\": {{\"version\": \"1.2\", \"creator\": {{\"name\": \"Anexo - Debug Agent\", \"version\": \"1.0\"}}, \"entries\": [{}]}}}}",
        entry
    )
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct ReproCase {
    pub title: String,
    pub description: String,
    pub steps: Vec<String>,
    pub expected: String,
    pub actual: String,
    pub request: Option<HttpRequest>,
    pub response: Option<HttpResponse>,
    pub environment: Vec<(String, String)>,
}

/// GitHub/Linear-ready issue Markdown for a reproduction case.
pub fn to_issue_markdown(case: &ReproCase, opts: &ReproOptions) -> String {
    let mut out = String::new();
    out.push_str(&format!("# {}\n\n", case.title.trim()));
    if !case.description.trim().is_empty() {
        out.push_str(&format!("{}\n\n", case.description.trim()));
    }
    if !case.steps.is_empty() {
        out.push_str("## Steps to reproduce\n\n");
        for (i, step) in case.steps.iter().enumerate() {
            out.push_str(&format!("{}. {}\n", i + 1, step.trim()));
        }
        out.push('\n');
    }
    if !case.expected.trim().is_empty() {
        out.push_str(&format!("## Expected\n\n{}\n\n", case.expected.trim()));
    }
    if !case.actual.trim().is_empty() {
        out.push_str(&format!("## Actual\n\n{}\n\n", case.actual.trim()));
    }
    if let Some(req) = &case.request {
        out.push_str("## Reproduce with curl\n\n```bash\n");
        out.push_str(&to_curl(req, opts));
        out.push_str("\n```\n\n");
    }
    if let Some(resp) = &case.response {
        out.push_str(&format!(
            "## Response\n\n`{} {}`\n\n",
            resp.status, resp.status_text
        ));
        if let Some(body) = &resp.body {
            out.push_str("```\n");
            out.push_str(&body.replace("```", "` ` `"));
            out.push_str("\n```\n\n");
        }
    }
    if !case.environment.is_empty() {
        out.push_str("## Environment\n\n| Key | Value |\n| --- | --- |\n");
        for (k, v) in &case.environment {
            out.push_str(&format!(
                "| {} | {} |\n",
                markdown_escape(k),
                markdown_escape(v)
            ));
        }
        out.push('\n');
    }
    out.push_str("---\nGenerated by Anexo - Debug Agent\n");
    out
}

// ---------------------------------------------------------------------------
// Report builders: Markdown / HTML / JSON
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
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
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Finding {
    pub title: String,
    pub severity: Severity,
    pub detail: String,
    /// e.g. `src/app.js:42`
    pub location: Option<String>,
}

impl Finding {
    pub fn new(title: impl Into<String>, severity: Severity, detail: impl Into<String>) -> Self {
        Finding {
            title: title.into(),
            severity,
            detail: detail.into(),
            location: None,
        }
    }

    pub fn at(mut self, location: impl Into<String>) -> Self {
        self.location = Some(location.into());
        self
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Report {
    pub title: String,
    pub summary: String,
    pub generated_at: Option<String>,
    pub findings: Vec<Finding>,
    /// Free-form `(heading, body)` sections, rendered after findings.
    pub sections: Vec<(String, String)>,
    pub metadata: Vec<(String, String)>,
}

impl Report {
    pub fn new(title: impl Into<String>, summary: impl Into<String>) -> Self {
        Report {
            title: title.into(),
            summary: summary.into(),
            ..Default::default()
        }
    }

    /// Findings sorted most-severe first (stable within a severity).
    fn sorted_findings(&self) -> Vec<&Finding> {
        let mut findings: Vec<&Finding> = self.findings.iter().collect();
        findings.sort_by(|a, b| b.severity.cmp(&a.severity));
        findings
    }

    pub fn severity_counts(&self) -> Vec<(Severity, usize)> {
        [
            Severity::Critical,
            Severity::High,
            Severity::Medium,
            Severity::Low,
            Severity::Info,
        ]
        .iter()
        .map(|sev| {
            (
                *sev,
                self.findings.iter().filter(|f| f.severity == *sev).count(),
            )
        })
        .collect()
    }

    pub fn to_markdown(&self) -> String {
        let mut out = String::new();
        out.push_str(&format!("# {}\n\n", self.title.trim()));
        if let Some(at) = &self.generated_at {
            out.push_str(&format!("_Generated: {}_\n\n", markdown_escape(at)));
        }
        if !self.summary.trim().is_empty() {
            out.push_str(&format!("{}\n\n", self.summary.trim()));
        }
        if !self.metadata.is_empty() {
            out.push_str("| Key | Value |\n| --- | --- |\n");
            for (k, v) in &self.metadata {
                out.push_str(&format!(
                    "| {} | {} |\n",
                    markdown_escape(k),
                    markdown_escape(v)
                ));
            }
            out.push('\n');
        }
        out.push_str(&format!("## Findings ({})\n\n", self.findings.len()));
        if self.findings.is_empty() {
            out.push_str("No findings.\n\n");
        }
        for finding in self.sorted_findings() {
            out.push_str(&format!(
                "### [{}] {}\n\n",
                finding.severity.as_str().to_uppercase(),
                finding.title.trim()
            ));
            if let Some(loc) = &finding.location {
                out.push_str(&format!("- Location: `{}`\n", loc.replace('`', "'")));
            }
            if !finding.detail.trim().is_empty() {
                out.push_str(&format!("\n{}\n", finding.detail.trim()));
            }
            out.push('\n');
        }
        for (heading, body) in &self.sections {
            out.push_str(&format!("## {}\n\n{}\n\n", heading.trim(), body.trim()));
        }
        out.push_str("---\nGenerated by Anexo - Debug Agent\n");
        out
    }

    /// Standalone HTML report. Every interpolated value is escaped —
    /// safe to render captured payloads.
    pub fn to_html(&self) -> String {
        let mut out = String::new();
        out.push_str("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n");
        out.push_str(&format!("<title>{}</title>\n", html_escape(&self.title)));
        out.push_str(
            "<style>body{font-family:system-ui,sans-serif;margin:2rem;line-height:1.5}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.35rem .6rem;text-align:left}.sev-critical{color:#b00020}.sev-high{color:#d35400}.sev-medium{color:#b7950b}code{background:#f2f2f2;padding:.1rem .3rem;border-radius:4px}pre{white-space:pre-wrap}</style>\n",
        );
        out.push_str("</head>\n<body>\n");
        out.push_str(&format!("<h1>{}</h1>\n", html_escape(&self.title)));
        if let Some(at) = &self.generated_at {
            out.push_str(&format!("<p><em>Generated: {}</em></p>\n", html_escape(at)));
        }
        if !self.summary.trim().is_empty() {
            out.push_str(&format!("<p>{}</p>\n", html_escape(&self.summary)));
        }
        if !self.metadata.is_empty() {
            out.push_str("<table>\n");
            for (k, v) in &self.metadata {
                out.push_str(&format!(
                    "<tr><th>{}</th><td>{}</td></tr>\n",
                    html_escape(k),
                    html_escape(v)
                ));
            }
            out.push_str("</table>\n");
        }
        out.push_str(&format!("<h2>Findings ({})</h2>\n", self.findings.len()));
        if self.findings.is_empty() {
            out.push_str("<p>No findings.</p>\n");
        }
        for finding in self.sorted_findings() {
            out.push_str(&format!(
                "<h3 class=\"sev-{}\">[{}] {}</h3>\n",
                finding.severity.as_str(),
                finding.severity.as_str().to_uppercase(),
                html_escape(&finding.title)
            ));
            if let Some(loc) = &finding.location {
                out.push_str(&format!("<p>Location: <code>{}</code></p>\n", html_escape(loc)));
            }
            if !finding.detail.trim().is_empty() {
                out.push_str(&format!("<pre>{}</pre>\n", html_escape(&finding.detail)));
            }
        }
        for (heading, body) in &self.sections {
            out.push_str(&format!(
                "<h2>{}</h2>\n<pre>{}</pre>\n",
                html_escape(heading),
                html_escape(body)
            ));
        }
        out.push_str("<hr>\n<p>Generated by Anexo - Debug Agent</p>\n</body>\n</html>\n");
        out
    }

    pub fn to_json(&self) -> String {
        let mut out = String::new();
        out.push_str("{\n");
        out.push_str(&format!("  \"title\": {},\n", json_string(&self.title)));
        out.push_str(&format!("  \"summary\": {},\n", json_string(&self.summary)));
        match &self.generated_at {
            Some(at) => out.push_str(&format!("  \"generated_at\": {},\n", json_string(at))),
            None => out.push_str("  \"generated_at\": null,\n"),
        }
        out.push_str("  \"metadata\": {");
        let meta: Vec<String> = self
            .metadata
            .iter()
            .map(|(k, v)| format!("{}: {}", json_string(k), json_string(v)))
            .collect();
        out.push_str(&meta.join(", "));
        out.push_str("},\n");
        out.push_str("  \"findings\": [\n");
        let findings = self.sorted_findings();
        for (i, f) in findings.iter().enumerate() {
            out.push_str("    {");
            out.push_str(&format!("\"title\": {}", json_string(&f.title)));
            out.push_str(&format!(", \"severity\": {}", json_string(f.severity.as_str())));
            out.push_str(&format!(", \"detail\": {}", json_string(&f.detail)));
            match &f.location {
                Some(loc) => out.push_str(&format!(", \"location\": {}", json_string(loc))),
                None => out.push_str(", \"location\": null"),
            }
            out.push('}');
            if i + 1 < findings.len() {
                out.push(',');
            }
            out.push('\n');
        }
        out.push_str("  ],\n  \"sections\": [\n");
        for (i, (heading, body)) in self.sections.iter().enumerate() {
            out.push_str(&format!(
                "    {{\"heading\": {}, \"body\": {}}}",
                json_string(heading),
                json_string(body)
            ));
            if i + 1 < self.sections.len() {
                out.push(',');
            }
            out.push('\n');
        }
        out.push_str("  ]\n}\n");
        out
    }
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn sha() -> String {
        "a".repeat(64)
    }

    #[test]
    fn safe_and_unsafe_paths() {
        assert!(is_safe_pack_path("logs/app.log"));
        assert!(is_safe_pack_path("report.json"));
        for bad in [
            "../etc/passwd",
            "logs/../../etc/passwd",
            "/etc/passwd",
            "C:\\windows\\evil.dll",
            "C:/windows/evil.dll",
            "\\\\server\\share\\evil",
            "logs\\..\\evil",
            "",
            "logs/",
            "logs//app.log",
            "./logs/app.log",
            "logs/./app.log",
        ] {
            assert!(!is_safe_pack_path(bad), "should reject {bad:?}");
        }
    }

    #[test]
    fn manifest_validation_ok_and_warnings() {
        let mut m = Manifest::new("crash-42");
        m.add(ManifestEntry::new("logs/app.log", 100).with_sha256(sha()));
        m.add(ManifestEntry::new("empty.txt", 0));
        let report = m.validate().unwrap();
        assert_eq!(report.file_count, 2);
        assert_eq!(report.total_bytes, 100);
        assert_eq!(report.warnings.len(), 2); // missing sha + empty file
    }

    #[test]
    fn manifest_validation_collects_errors() {
        let mut m = Manifest::new("bad/name");
        m.version = 99;
        m.add(ManifestEntry::new("../evil.sh", 10));
        m.add(ManifestEntry::new("a.txt", 10).with_sha256("nope"));
        m.add(ManifestEntry::new("A.txt", 10)); // case-insensitive duplicate
        m.add(ManifestEntry::new("link", 0).with_kind("symlink"));
        let errors = m.validate().unwrap_err();
        assert!(errors.iter().any(|e| matches!(e, ValidationError::InvalidName)));
        assert!(errors
            .iter()
            .any(|e| matches!(e, ValidationError::UnsupportedVersion(99))));
        assert!(errors
            .iter()
            .any(|e| matches!(e, ValidationError::UnsafePath { .. })));
        assert!(errors
            .iter()
            .any(|e| matches!(e, ValidationError::DuplicatePath(_))));
        assert!(errors
            .iter()
            .any(|e| matches!(e, ValidationError::InvalidChecksum { .. })));
        assert!(errors
            .iter()
            .any(|e| matches!(e, ValidationError::LinkEntry { .. })));
    }

    #[test]
    fn size_and_count_caps() {
        // 250 MiB cap.
        let mut m = Manifest::new("big");
        m.add(ManifestEntry::new("huge.bin", MAX_TOTAL_BYTES + 1));
        assert!(m
            .validate()
            .unwrap_err()
            .iter()
            .any(|e| matches!(e, ValidationError::TooLarge { .. })));
        // Exactly at the cap is allowed.
        let mut m = Manifest::new("exact");
        m.add(ManifestEntry::new("huge.bin", MAX_TOTAL_BYTES).with_sha256(sha()));
        assert!(m.validate().is_ok());
        // 5000-file cap.
        let entries: Vec<(String, u64)> = (0..=MAX_FILES)
            .map(|i| (format!("f{i}.txt"), 1))
            .collect();
        assert!(validate_entry_list(&entries)
            .unwrap_err()
            .iter()
            .any(|e| matches!(e, ValidationError::TooManyFiles { .. })));
        let entries: Vec<(String, u64)> = (0..MAX_FILES)
            .map(|i| (format!("f{i}.txt"), 1))
            .collect();
        assert!(validate_entry_list(&entries).is_ok());
        // Zip-slip in a raw listing.
        let entries = vec![("../evil".to_string(), 1u64)];
        assert!(validate_entry_list(&entries).is_err());
    }

    #[test]
    fn manifest_json_round_trip() {
        let mut m = Manifest::new("crash \"42\"");
        m.created_at = Some("2026-12-24T20:00:00Z".to_string());
        m.add(
            ManifestEntry::new("logs/app.log", 123)
                .with_sha256(sha())
                .with_kind("log"),
        );
        let parsed = parse_manifest_json(&m.to_json()).unwrap();
        assert_eq!(parsed, m);
        assert!(parsed.validate().is_ok());

        // Legacy aliases: entries / bytes / type.
        let legacy = r#"{"name":"old","entries":[{"path":"a.txt","bytes":5,"type":"file"}]}"#;
        let parsed = parse_manifest_json(legacy).unwrap();
        assert_eq!(parsed.entries[0].size, 5);
        assert_eq!(parsed.entries[0].kind.as_deref(), Some("file"));

        assert!(parse_manifest_json("not json").is_err());
        assert!(parse_manifest_json(r#"{"name":"x"}"#).is_err());
        assert!(parse_manifest_json(r#"{"name":"x","files":[]} trailing"#).is_err());
    }

    fn sample_request() -> HttpRequest {
        HttpRequest::new("POST", "https://api.example.com/login?token=sekret&next=/home")
            .header("Content-Type", "application/json")
            .header("Authorization", "Bearer sekret")
            .body("{\"user\":\"it's me\"}")
    }

    #[test]
    fn curl_export_redacts_and_escapes() {
        let curl = to_curl(&sample_request(), &ReproOptions::default());
        assert!(curl.starts_with("curl -i -X POST"));
        assert!(curl.contains("token=[REDACTED]"));
        assert!(curl.contains("next=/home"));
        assert!(curl.contains("Authorization: [REDACTED]"));
        assert!(!curl.contains("sekret"));
        assert!(curl.contains("it'\\''s me"), "shell escaping: {curl}");

        let raw = to_curl(
            &sample_request(),
            &ReproOptions {
                redact_secrets: false,
            },
        );
        assert!(raw.contains("Bearer sekret"));

        let get = to_curl(
            &HttpRequest::new("GET", "https://example.com/"),
            &ReproOptions::default(),
        );
        assert_eq!(get, "curl -i 'https://example.com/'");
    }

    #[test]
    fn playwright_spec_export() {
        let spec = to_playwright_spec(
            "login fails",
            &sample_request(),
            Some(500),
            &ReproOptions::default(),
        );
        assert!(spec.contains("import { test, expect } from '@playwright/test';"));
        assert!(spec.contains("test('login fails'"));
        assert!(spec.contains("method: 'POST'"));
        assert!(spec.contains("'Authorization': '[REDACTED]'"));
        assert!(spec.contains("expect(response.status()).toBe(500);"));
        assert!(!spec.contains("sekret"));
    }

    #[test]
    fn har_export_is_valid_shape() {
        let resp = HttpResponse {
            status: 500,
            status_text: "Internal Server Error".to_string(),
            headers: vec![("Set-Cookie".to_string(), "session=sekret".to_string())],
            body: Some("{\"error\":\"boom\"}".to_string()),
        };
        let har = to_har(
            &sample_request(),
            Some(&resp),
            "2026-12-24T20:00:00.000Z",
            &ReproOptions::default(),
        );
        assert!(har.contains("\"version\": \"1.2\""));
        assert!(har.contains("\"method\": \"POST\""));
        assert!(har.contains("\"status\": 500"));
        assert!(har.contains("token=[REDACTED]"));
        assert!(!har.contains("sekret"));
        // Our own JSON parser can read it back.
        assert!(JsonParser::new(&har).parse().is_ok());
    }

    #[test]
    fn issue_markdown_export() {
        let case = ReproCase {
            title: "Login returns 500".to_string(),
            description: "Happens every time.".to_string(),
            steps: vec!["Open /login".to_string(), "Submit form".to_string()],
            expected: "200 OK".to_string(),
            actual: "500 error".to_string(),
            request: Some(sample_request()),
            response: Some(HttpResponse {
                status: 500,
                status_text: "Internal Server Error".to_string(),
                headers: vec![],
                body: Some("boom".to_string()),
            }),
            environment: vec![("OS".to_string(), "Linux | x64".to_string())],
        };
        let md = to_issue_markdown(&case, &ReproOptions::default());
        assert!(md.starts_with("# Login returns 500"));
        assert!(md.contains("1. Open /login"));
        assert!(md.contains("## Expected"));
        assert!(md.contains("```bash\ncurl -i -X POST"));
        assert!(md.contains("`500 Internal Server Error`"));
        assert!(md.contains("Linux \\| x64"), "table escaping");
        assert!(!md.contains("sekret"));
    }

    #[test]
    fn report_builders_escape_and_sort() {
        let mut report = Report::new("Crash <Report>", "Summary & more");
        report.generated_at = Some("2026-12-24".to_string());
        report.metadata.push(("App".to_string(), "demo|app".to_string()));
        report.findings.push(
            Finding::new("Minor", Severity::Low, "small").at("src/a.js:1"),
        );
        report.findings.push(Finding::new(
            "XSS <script>alert(1)</script>",
            Severity::Critical,
            "payload <img src=x onerror=alert(1)>",
        ));
        report
            .sections
            .push(("Logs".to_string(), "line1\nline2".to_string()));

        let md = report.to_markdown();
        assert!(md.contains("# Crash <Report>"));
        assert!(md.find("CRITICAL").unwrap() < md.find("LOW").unwrap());
        assert!(md.contains("demo\\|app"));

        let html = report.to_html();
        assert!(html.contains("<title>Crash &lt;Report&gt;</title>"));
        assert!(!html.contains("<script>alert(1)</script>"));
        assert!(html.contains("&lt;script&gt;"));
        assert!(html.find("CRITICAL").unwrap() < html.find("LOW").unwrap());

        let json = report.to_json();
        assert!(JsonParser::new(&json).parse().is_ok());
        assert!(json.contains("\"severity\": \"critical\""));

        let counts = report.severity_counts();
        assert_eq!(counts[0], (Severity::Critical, 1));
        assert_eq!(counts[3], (Severity::Low, 1));
    }

    #[test]
    fn escaping_helpers() {
        assert_eq!(json_string("a\"b\nc"), "\"a\\\"b\\nc\"");
        assert_eq!(html_escape("<a href=\"x\">&'</a>"), "&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;");
        assert_eq!(shell_quote("it's"), "'it'\\''s'");
        assert_eq!(ts_string("it's"), "'it\\'s'");
        assert_eq!(
            redact_url("https://x.test/?a=1&password=hunter2#frag"),
            "https://x.test/?a=1&password=[REDACTED]#frag"
        );
        assert_eq!(redact_url("https://x.test/path"), "https://x.test/path");
    }
}

//! Multi-language stack-trace parsing and `git blame` helpers.
//!
//! Std-only. This module is intentionally self-contained so it can be
//! wired into `lib.rs` with `pub mod stack;` without new dependencies.
//!
//! Supported frame formats:
//! - JavaScript / TypeScript (V8 `at fn (file:line:col)`, bare
//!   `at file:line:col`, and Firefox/Safari `fn@file:line:col`)
//! - Python (`File "path", line N, in fn`)
//! - Rust (`at src/main.rs:line:col`, panic locations, and numbered
//!   backtrace frames whose function is on the preceding line)
//! - Go (function line followed by a tab-indented `file:line +0x..` line)
//! - Java / Kotlin / Scala (`at pkg.Class.method(File.java:line)`)
//! - C# (`at Ns.Class.Method() in C:\path\File.cs:line N`)
//! - PHP (`#0 /path/file.php(line): Class->method()`)

use std::collections::hash_map::DefaultHasher;
use std::fmt;
use std::hash::{Hash, Hasher};

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Language {
    JavaScript,
    Python,
    Rust,
    Go,
    Java,
    CSharp,
    Php,
    Unknown,
}

impl Language {
    pub fn as_str(&self) -> &'static str {
        match self {
            Language::JavaScript => "javascript",
            Language::Python => "python",
            Language::Rust => "rust",
            Language::Go => "go",
            Language::Java => "java",
            Language::CSharp => "csharp",
            Language::Php => "php",
            Language::Unknown => "unknown",
        }
    }
}

impl fmt::Display for Language {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StackFrame {
    pub language: Language,
    /// Function / method name when the format carries one.
    pub function: Option<String>,
    /// File path exactly as written in the trace (not normalised).
    pub file: String,
    pub line: Option<u32>,
    pub column: Option<u32>,
    /// The original trace line (trimmed) this frame came from.
    pub raw: String,
    /// Heuristic: false for runtime/stdlib/vendor frames.
    pub in_app: bool,
}

impl StackFrame {
    /// `file:line` or `file:line:column` (parts omitted when unknown).
    pub fn location(&self) -> String {
        match (self.line, self.column) {
            (Some(l), Some(c)) => format!("{}:{}:{}", self.file, l, c),
            (Some(l), None) => format!("{}:{}", self.file, l),
            _ => self.file.clone(),
        }
    }

    /// One-line human rendering, e.g. `main (src/app.js:10:5)`.
    pub fn display(&self) -> String {
        match &self.function {
            Some(fun) if !fun.is_empty() => format!("{} ({})", fun, self.location()),
            _ => self.location(),
        }
    }
}

impl fmt::Display for StackFrame {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.display())
    }
}

// ---------------------------------------------------------------------------
// Public parsing API
// ---------------------------------------------------------------------------

/// Parse every recognisable frame in `input`, auto-detecting the language
/// per frame (mixed traces, e.g. a JS error wrapping a Python log, work).
pub fn parse_stack_trace(input: &str) -> Vec<StackFrame> {
    parse_inner(input, None)
}

/// Parse assuming a known language. Frames that do not match that
/// language's format are skipped (useful to avoid false positives).
pub fn parse_stack_trace_as(input: &str, language: Language) -> Vec<StackFrame> {
    parse_inner(input, Some(language))
}

/// Best-guess language for a whole trace, by counting format markers.
pub fn detect_language(input: &str) -> Language {
    let frames = parse_stack_trace(input);
    let mut counts = [0usize; 7];
    for frame in &frames {
        let idx = match frame.language {
            Language::JavaScript => 0,
            Language::Python => 1,
            Language::Rust => 2,
            Language::Go => 3,
            Language::Java => 4,
            Language::CSharp => 5,
            Language::Php => 6,
            Language::Unknown => continue,
        };
        counts[idx] += 1;
    }
    let langs = [
        Language::JavaScript,
        Language::Python,
        Language::Rust,
        Language::Go,
        Language::Java,
        Language::CSharp,
        Language::Php,
    ];
    let mut best = Language::Unknown;
    let mut best_n = 0;
    for (i, n) in counts.iter().enumerate() {
        if *n > best_n {
            best_n = *n;
            best = langs[i];
        }
    }
    best
}

/// First frame that looks like application code, else the first frame.
pub fn top_frame(frames: &[StackFrame]) -> Option<&StackFrame> {
    frames.iter().find(|f| f.in_app).or_else(|| frames.first())
}

/// Only the application-code frames, in trace order.
pub fn in_app_frames(frames: &[StackFrame]) -> Vec<&StackFrame> {
    frames.iter().filter(|f| f.in_app).collect()
}

/// Stable fingerprint for grouping identical crashes: hashes the
/// language, function and file of in-app frames (line numbers excluded
/// so the same crash survives small edits). Falls back to all frames.
pub fn fingerprint(frames: &[StackFrame]) -> String {
    let chosen: Vec<&StackFrame> = {
        let app = in_app_frames(frames);
        if app.is_empty() {
            frames.iter().collect()
        } else {
            app
        }
    };
    let mut hasher = DefaultHasher::new();
    for frame in chosen.iter().take(10) {
        frame.language.as_str().hash(&mut hasher);
        frame.function.hash(&mut hasher);
        // Basename only: absolute checkout paths differ per machine.
        basename(&frame.file).hash(&mut hasher);
    }
    format!("{:016x}", hasher.finish())
}

fn basename(path: &str) -> &str {
    path.rsplit(|c| c == '/' || c == '\\').next().unwrap_or(path)
}

// ---------------------------------------------------------------------------
// Parser internals
// ---------------------------------------------------------------------------

fn parse_inner(input: &str, only: Option<Language>) -> Vec<StackFrame> {
    let mut frames = Vec::new();
    // Function name seen on a preceding line (Rust numbered frames, Go).
    let mut pending_function: Option<String> = None;

    for raw_line in input.lines() {
        let line = raw_line.trim();
        if line.is_empty() {
            continue;
        }
        if let Some(frame) = parse_line(line, pending_function.as_deref()) {
            if only.is_none() || only == Some(frame.language) {
                frames.push(frame);
            }
            pending_function = None;
            continue;
        }
        // Remember candidate function lines for Rust/Go two-line frames.
        if let Some(fun) = candidate_function_line(line) {
            pending_function = Some(fun);
        }
    }
    frames
}

fn make_frame(
    language: Language,
    function: Option<String>,
    file: &str,
    line: Option<u32>,
    column: Option<u32>,
    raw: &str,
) -> StackFrame {
    let file = file.trim().to_string();
    let in_app = is_in_app(language, &file, function.as_deref());
    StackFrame {
        language,
        function: function.filter(|f| !f.trim().is_empty()),
        file,
        line,
        column,
        raw: raw.to_string(),
        in_app,
    }
}

fn is_in_app(language: Language, file: &str, function: Option<&str>) -> bool {
    let f = file.replace('\\', "/").to_lowercase();
    let fun = function.unwrap_or("");
    match language {
        Language::JavaScript => {
            !f.contains("node_modules/")
                && !f.starts_with("node:")
                && !f.contains("/internal/")
                && f != "<anonymous>"
        }
        Language::Python => {
            !f.contains("/site-packages/")
                && !f.contains("/lib/python")
                && !f.contains("\\lib\\python")
                && !f.starts_with("<frozen")
        }
        Language::Rust => {
            !f.contains("/.cargo/registry/")
                && !f.contains("/rustc/")
                && !fun.starts_with("std::")
                && !fun.starts_with("core::")
                && !fun.starts_with("alloc::")
        }
        Language::Go => {
            !f.contains("/go/src/")
                && !f.starts_with("runtime/")
                && !fun.starts_with("runtime.")
        }
        Language::Java => {
            !fun.starts_with("java.")
                && !fun.starts_with("javax.")
                && !fun.starts_with("jdk.")
                && !fun.starts_with("sun.")
                && !fun.starts_with("org.springframework.")
        }
        Language::CSharp => {
            !fun.starts_with("System.")
                && !fun.starts_with("Microsoft.")
                && !f.contains("/dotnet/")
        }
        Language::Php => !f.contains("/vendor/"),
        Language::Unknown => true,
    }
}

/// Split `path:line` / `path:line:col` from the right. Handles Windows
/// drive letters (`C:\src\app.js:10:5`) because only trailing numeric
/// segments are consumed.
fn split_file_line_col(s: &str) -> Option<(&str, Option<u32>, Option<u32>)> {
    let s = s.trim().trim_end_matches(|c| c == ')' || c == ']' || c == ',');
    let (rest, last) = rsplit_number(s)?;
    if let Some((file, line)) = rsplit_number(rest) {
        if !file.is_empty() {
            return Some((file, Some(line), Some(last)));
        }
    }
    if rest.is_empty() {
        return None;
    }
    Some((rest, Some(last), None))
}

/// If `s` ends with `:digits`, return (prefix, digits).
fn rsplit_number(s: &str) -> Option<(&str, u32)> {
    let idx = s.rfind(':')?;
    let digits = &s[idx + 1..];
    if digits.is_empty() || !digits.chars().all(|c| c.is_ascii_digit()) {
        return None;
    }
    Some((&s[..idx], digits.parse().ok()?))
}

fn looks_like_path(s: &str) -> bool {
    s.contains('/')
        || s.contains('\\')
        || s.contains('.')
        || s.starts_with('<')
        || s.starts_with("node:")
}

fn parse_line(line: &str, pending: Option<&str>) -> Option<StackFrame> {
    parse_python(line)
        .or_else(|| parse_php(line))
        .or_else(|| parse_csharp(line))
        .or_else(|| parse_java(line))
        .or_else(|| parse_js_paren(line))
        .or_else(|| parse_at_path(line, pending))
        .or_else(|| parse_go_file(line, pending))
        .or_else(|| parse_js_at_sign(line))
        .or_else(|| parse_rust_panic(line))
        .or_else(|| parse_php_thrown(line))
}

// --- Python: File "path", line 42, in function ---------------------------

fn parse_python(line: &str) -> Option<StackFrame> {
    let rest = line.strip_prefix("File \"")?;
    let end_quote = rest.find('"')?;
    let file = &rest[..end_quote];
    let after = rest[end_quote + 1..].trim_start();
    let after = after.strip_prefix(',')?.trim_start();
    let after = after.strip_prefix("line ")?;
    let (num, tail) = split_leading_number(after)?;
    let function = tail
        .trim_start()
        .strip_prefix(", in ")
        .map(|f| f.trim().to_string());
    Some(make_frame(
        Language::Python,
        function,
        file,
        Some(num),
        None,
        line,
    ))
}

fn split_leading_number(s: &str) -> Option<(u32, &str)> {
    let end = s.find(|c: char| !c.is_ascii_digit()).unwrap_or(s.len());
    if end == 0 {
        return None;
    }
    Some((s[..end].parse().ok()?, &s[end..]))
}

// --- PHP: #0 /path/file.php(42): Class->method() --------------------------

fn parse_php(line: &str) -> Option<StackFrame> {
    let rest = line.strip_prefix('#')?;
    let (idx, tail) = split_leading_number(rest)?;
    let _ = idx;
    let tail = tail.trim_start();
    let open = tail.find('(')?;
    let close = tail[open..].find(')')? + open;
    let file = tail[..open].trim();
    if file.is_empty() || !file.to_lowercase().ends_with(".php") {
        return None;
    }
    let line_no: u32 = tail[open + 1..close].trim().parse().ok()?;
    let function = tail[close + 1..]
        .trim_start()
        .strip_prefix(':')
        .map(|f| f.trim().trim_end_matches("()").trim().to_string())
        .filter(|f| !f.is_empty() && f != "{main}");
    Some(make_frame(
        Language::Php,
        function,
        file,
        Some(line_no),
        None,
        line,
    ))
}

/// `... thrown in /path/file.php on line 42`
fn parse_php_thrown(line: &str) -> Option<StackFrame> {
    // "... thrown in /path/file.php on line 42" and the fatal-error
    // form "Fatal error: msg in /path/file.php on line 42".
    let (before, rest) = line.rsplit_once(" on line ")?;
    let idx = before.rfind(" in ")?;
    let file = &before[idx + 4..];
    if !file.trim().to_lowercase().ends_with(".php") {
        return None;
    }
    let line_no: u32 = rest.trim().trim_end_matches('.').parse().ok()?;
    Some(make_frame(Language::Php, None, file.trim(), Some(line_no), None, line))
}

// --- C#: at Ns.Class.Method(args) in C:\src\File.cs:line 42 ---------------

fn parse_csharp(line: &str) -> Option<StackFrame> {
    let rest = line.strip_prefix("at ")?;
    // Form with source location.
    if let Some(in_idx) = rest.rfind(" in ") {
        let (func_part, loc) = (&rest[..in_idx], &rest[in_idx + 4..]);
        if let Some((file, line_no)) = loc.rsplit_once(":line ") {
            let line_no: u32 = line_no.trim().parse().ok()?;
            return Some(make_frame(
                Language::CSharp,
                Some(clean_call(func_part)),
                file.trim(),
                Some(line_no),
                None,
                line,
            ));
        }
    }
    // No location: only accept an unmistakably C# frame (PascalCase dotted
    // call ending in `()` with no file), and record file as unknown.
    // We skip these: a frame without file:line is not actionable here.
    None
}

fn clean_call(s: &str) -> String {
    let s = s.trim();
    match s.find('(') {
        Some(i) => s[..i].trim().to_string(),
        None => s.to_string(),
    }
}

// --- Java: at pkg.Class.method(File.java:42) ------------------------------

fn parse_java(line: &str) -> Option<StackFrame> {
    let rest = line.strip_prefix("at ")?;
    let open = rest.rfind('(')?;
    if !rest.ends_with(')') {
        return None;
    }
    let function = rest[..open].trim();
    let inside = &rest[open + 1..rest.len() - 1];
    if inside == "Native Method" || inside == "Unknown Source" {
        // Still a frame, but no file:line. Keep file empty-ish marker.
        return Some(make_frame(
            Language::Java,
            Some(function.to_string()),
            inside,
            None,
            None,
            line,
        ));
    }
    let (file, line_no, col) = split_file_line_col(inside)?;
    let lower = file.to_lowercase();
    let java_like = lower.ends_with(".java")
        || lower.ends_with(".kt")
        || lower.ends_with(".scala")
        || lower.ends_with(".groovy");
    // Java frames have no column and a bare filename (no directories).
    if !java_like || col.is_some() || file.contains('/') || file.contains('\\') {
        return None;
    }
    // Function must look like a qualified method (contains a dot, no spaces).
    if !function.contains('.') || function.contains(' ') {
        return None;
    }
    Some(make_frame(
        Language::Java,
        Some(function.to_string()),
        file,
        line_no,
        None,
        line,
    ))
}

// --- JS: at fn (path:line:col) / at async fn (path:line:col) -------------

fn parse_js_paren(line: &str) -> Option<StackFrame> {
    let rest = line.strip_prefix("at ")?;
    let open = rest.rfind('(')?;
    if !rest.ends_with(')') {
        return None;
    }
    let mut function = rest[..open].trim();
    if let Some(stripped) = function.strip_prefix("async ") {
        function = stripped.trim();
    }
    let inside = &rest[open + 1..rest.len() - 1];
    let (file, line_no, col) = split_file_line_col(inside)?;
    if !looks_like_path(file) {
        return None;
    }
    let function = if function.is_empty() || function == "<anonymous>" {
        None
    } else {
        Some(function.to_string())
    };
    Some(make_frame(
        Language::JavaScript,
        function,
        file,
        line_no,
        col,
        line,
    ))
}

// --- at path:line:col  (JS bare, Rust backtrace location) ----------------

fn parse_at_path(line: &str, pending: Option<&str>) -> Option<StackFrame> {
    let rest = line.strip_prefix("at ")?;
    if rest.contains('(') || rest.contains(' ') {
        return None;
    }
    let (file, line_no, col) = split_file_line_col(rest)?;
    if !looks_like_path(file) {
        return None;
    }
    let lower = file.to_lowercase();
    let language = if lower.ends_with(".rs") {
        Language::Rust
    } else if lower.ends_with(".go") {
        Language::Go
    } else {
        Language::JavaScript
    };
    Some(make_frame(
        language,
        pending.map(|p| p.to_string()),
        file,
        line_no,
        col,
        line,
    ))
}

// --- Go: \t/path/file.go:42 +0x1a -----------------------------------------

fn parse_go_file(line: &str, pending: Option<&str>) -> Option<StackFrame> {
    let (loc, _offset) = match line.split_once(" +0x") {
        Some((loc, off)) => (loc.trim(), Some(off)),
        None => (line, None),
    };
    if loc.contains(' ') {
        return None;
    }
    let (file, line_no, col) = split_file_line_col(loc)?;
    if !file.to_lowercase().ends_with(".go") {
        return None;
    }
    // Require either the +0x offset or a pending Go function line, so a
    // stray "file.go:1" mention in prose is not treated as a frame.
    if _offset.is_none() && pending.is_none() {
        return None;
    }
    Some(make_frame(
        Language::Go,
        pending.map(|p| p.to_string()),
        file,
        line_no,
        col,
        line,
    ))
}

// --- Firefox JS: fn@path:line:col ------------------------------------------

fn parse_js_at_sign(line: &str) -> Option<StackFrame> {
    let (function, loc) = line.split_once('@')?;
    if function.contains(' ') || loc.contains(' ') {
        return None;
    }
    let (file, line_no, col) = split_file_line_col(loc)?;
    let lower = file.to_lowercase();
    let js_like = lower.ends_with(".js")
        || lower.ends_with(".mjs")
        || lower.ends_with(".cjs")
        || lower.ends_with(".ts")
        || lower.ends_with(".tsx")
        || lower.ends_with(".jsx")
        || file.contains("://");
    if !js_like {
        return None;
    }
    let function = if function.is_empty() {
        None
    } else {
        Some(function.to_string())
    };
    Some(make_frame(
        Language::JavaScript,
        function,
        file,
        line_no,
        col,
        line,
    ))
}

// --- Rust panic: thread 'main' panicked at src/main.rs:2:5: ---------------

fn parse_rust_panic(line: &str) -> Option<StackFrame> {
    let idx = line.find("panicked at ")?;
    let tail = line[idx + "panicked at ".len()..].trim();
    // Newer Rust: panicked at src/main.rs:2:5:
    // Older Rust: panicked at 'msg', src/main.rs:2:5
    let loc = if let Some(comma) = tail.rfind(", ") {
        &tail[comma + 2..]
    } else {
        tail.trim_end_matches(':')
    };
    let (file, line_no, col) = split_file_line_col(loc.trim())?;
    if !file.to_lowercase().ends_with(".rs") {
        return None;
    }
    Some(make_frame(Language::Rust, None, file, line_no, col, line))
}

/// Lines that carry only a function name, for two-line Rust/Go frames:
/// Rust `  12: my_crate::module::func` and Go `main.main()` /
/// `github.com/x/y/pkg.Func(0x1, ...)`.
fn candidate_function_line(line: &str) -> Option<String> {
    // Rust numbered frame.
    if let Some((num, rest)) = line.split_once(':') {
        if !num.is_empty()
            && num.chars().all(|c| c.is_ascii_digit())
            && rest.trim().contains("::")
            && !rest.trim().contains(' ')
        {
            return Some(rest.trim().to_string());
        }
    }
    // Go function line: dotted path ending in a call, no spaces before '('.
    if line.ends_with(')') {
        if let Some(open) = line.find('(') {
            let name = &line[..open];
            if name.contains('.')
                && !name.contains(' ')
                && !name.starts_with("at ")
                && name
                    .chars()
                    .all(|c| c.is_alphanumeric() || matches!(c, '.' | '/' | '_' | '-' | '*'))
            {
                return Some(name.trim_start_matches('*').to_string());
            }
        }
    }
    None
}

// ---------------------------------------------------------------------------
// git blame: command builder
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BlameRequest {
    /// Repository working-tree path (passed via `git -C`).
    pub repo: String,
    /// Path relative to the repository root.
    pub file: String,
    pub line_start: u32,
    pub line_end: u32,
    /// Optional revision (branch, tag, or commit). `None` = working tree.
    pub rev: Option<String>,
}

impl BlameRequest {
    pub fn new(repo: impl Into<String>, file: impl Into<String>, line: u32) -> Self {
        BlameRequest {
            repo: repo.into(),
            file: file.into(),
            line_start: line,
            line_end: line,
            rev: None,
        }
    }

    pub fn range(
        repo: impl Into<String>,
        file: impl Into<String>,
        line_start: u32,
        line_end: u32,
    ) -> Self {
        BlameRequest {
            repo: repo.into(),
            file: file.into(),
            line_start,
            line_end,
            rev: None,
        }
    }

    pub fn with_rev(mut self, rev: impl Into<String>) -> Self {
        self.rev = Some(rev.into());
        self
    }

    pub fn validate(&self) -> Result<(), BlameError> {
        if self.repo.trim().is_empty() || self.repo.chars().any(|c| c.is_control()) {
            return Err(BlameError::InvalidRepo);
        }
        validate_repo_relative_path(&self.file)?;
        if self.line_start == 0 || self.line_end < self.line_start {
            return Err(BlameError::InvalidLineRange {
                start: self.line_start,
                end: self.line_end,
            });
        }
        if let Some(rev) = &self.rev {
            if rev.is_empty()
                || rev.starts_with('-')
                || rev.chars().any(|c| c.is_whitespace() || c.is_control())
                || rev.contains("..")
            {
                return Err(BlameError::InvalidRev(rev.clone()));
            }
        }
        Ok(())
    }

    /// `(program, args)` ready for `std::process::Command` — no shell,
    /// so no quoting/injection concerns. Always `--porcelain` so the
    /// output can be fed to [`parse_blame_porcelain`].
    pub fn command(&self) -> Result<(String, Vec<String>), BlameError> {
        self.validate()?;
        let mut args: Vec<String> = vec![
            "-C".into(),
            self.repo.clone(),
            "blame".into(),
            "--porcelain".into(),
            "-L".into(),
            format!("{},{}", self.line_start, self.line_end),
        ];
        if let Some(rev) = &self.rev {
            args.push(rev.clone());
        }
        args.push("--".into());
        args.push(self.file.clone());
        Ok(("git".to_string(), args))
    }

    /// POSIX-shell rendering of [`BlameRequest::command`], for display
    /// in reports / copy-paste. Every argument is single-quote escaped.
    pub fn shell_command(&self) -> Result<String, BlameError> {
        let (program, args) = self.command()?;
        let mut out = program;
        for arg in &args {
            out.push(' ');
            out.push_str(&shell_quote(arg));
        }
        Ok(out)
    }
}

/// Convenience: blame the exact location a stack frame points at.
pub fn blame_for_frame(repo: &str, frame: &StackFrame) -> Result<BlameRequest, BlameError> {
    let line = frame.line.ok_or(BlameError::FrameHasNoLine)?;
    let req = BlameRequest::new(repo.to_string(), frame.file.clone(), line);
    req.validate()?;
    Ok(req)
}

fn validate_repo_relative_path(file: &str) -> Result<(), BlameError> {
    if file.trim().is_empty()
        || file.starts_with('-')
        || file.starts_with('/')
        || file.starts_with('\\')
        || file.chars().any(|c| c.is_control() || c == '\0')
        || file.split(|c| c == '/' || c == '\\').any(|p| p == "..")
        // Windows drive / UNC
        || (file.len() >= 2 && file.as_bytes()[1] == b':' && file.as_bytes()[0].is_ascii_alphabetic())
    {
        return Err(BlameError::InvalidFile(file.to_string()));
    }
    Ok(())
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BlameError {
    InvalidRepo,
    InvalidFile(String),
    InvalidLineRange { start: u32, end: u32 },
    InvalidRev(String),
    FrameHasNoLine,
}

impl fmt::Display for BlameError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            BlameError::InvalidRepo => write!(f, "invalid repository path"),
            BlameError::InvalidFile(p) => write!(f, "invalid repo-relative file path: {p}"),
            BlameError::InvalidLineRange { start, end } => {
                write!(f, "invalid line range {start},{end}")
            }
            BlameError::InvalidRev(r) => write!(f, "invalid revision: {r}"),
            BlameError::FrameHasNoLine => write!(f, "stack frame has no line number"),
        }
    }
}

impl std::error::Error for BlameError {}

/// POSIX single-quote escaping: `it's` -> `'it'\''s'`.
pub fn shell_quote(s: &str) -> String {
    if !s.is_empty()
        && s.chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.' | '/' | ':' | ',' | '=' | '@'))
    {
        return s.to_string();
    }
    format!("'{}'", s.replace('\'', "'\\''"))
}

// ---------------------------------------------------------------------------
// git blame: porcelain parser
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct BlameEntry {
    pub commit: String,
    pub author: String,
    pub author_email: String,
    /// Unix timestamp (seconds) of authoring, when present.
    pub author_time: Option<i64>,
    pub committer: String,
    pub summary: String,
    pub filename: String,
    pub original_line: u32,
    pub final_line: u32,
    /// The blamed source line itself.
    pub content: String,
    /// True when the line is not yet committed (all-zero commit).
    pub uncommitted: bool,
}

/// Parse `git blame --porcelain` (also accepts `--line-porcelain`).
/// Repeated commit blocks omit author fields; they are carried over
/// from the first block for that commit, as git intends.
pub fn parse_blame_porcelain(input: &str) -> Vec<BlameEntry> {
    let mut entries: Vec<BlameEntry> = Vec::new();
    let mut seen: Vec<BlameEntry> = Vec::new(); // first block per commit
    let mut current: Option<BlameEntry> = None;

    for line in input.lines() {
        if let Some(content) = line.strip_prefix('\t') {
            if let Some(mut entry) = current.take() {
                entry.content = content.to_string();
                entry.uncommitted = entry.commit.chars().all(|c| c == '0');
                if entry.author.is_empty() {
                    if let Some(prev) = seen.iter().find(|e| e.commit == entry.commit) {
                        entry.author = prev.author.clone();
                        entry.author_email = prev.author_email.clone();
                        entry.author_time = prev.author_time;
                        entry.committer = prev.committer.clone();
                        entry.summary = prev.summary.clone();
                        if entry.filename.is_empty() {
                            entry.filename = prev.filename.clone();
                        }
                    }
                } else if !seen.iter().any(|e| e.commit == entry.commit) {
                    seen.push(entry.clone());
                }
                entries.push(entry);
            }
            continue;
        }

        if let Some(header) = parse_blame_header(line) {
            current = Some(header);
            continue;
        }

        if let Some(entry) = current.as_mut() {
            let (key, value) = match line.split_once(' ') {
                Some((k, v)) => (k, v),
                None => (line, ""),
            };
            match key {
                "author" => entry.author = value.to_string(),
                "author-mail" => {
                    entry.author_email = value.trim_matches(|c| c == '<' || c == '>').to_string()
                }
                "author-time" => entry.author_time = value.parse().ok(),
                "committer" => entry.committer = value.to_string(),
                "summary" => entry.summary = value.to_string(),
                "filename" => entry.filename = value.to_string(),
                _ => {}
            }
        }
    }
    entries
}

/// Header: `<40-hex> <orig-line> <final-line> [<num-lines>]`
fn parse_blame_header(line: &str) -> Option<BlameEntry> {
    let mut parts = line.split_whitespace();
    let commit = parts.next()?;
    if commit.len() < 40
        || !commit.chars().take(40).all(|c| c.is_ascii_hexdigit())
        || commit.chars().nth(40).is_some_and(|c| c.is_ascii_hexdigit())
    {
        return None;
    }
    let original_line: u32 = parts.next()?.parse().ok()?;
    let final_line: u32 = parts.next()?.parse().ok()?;
    Some(BlameEntry {
        commit: commit.to_string(),
        original_line,
        final_line,
        ..Default::default()
    })
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn js_v8_frames() {
        let trace = "TypeError: boom\n    at doWork (/app/src/work.js:42:13)\n    at async main (/app/src/main.ts:10:5)\n    at /app/node_modules/lib/index.js:1:1\n    at node:internal/modules/run_main:23:47";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 4);
        assert_eq!(frames[0].language, Language::JavaScript);
        assert_eq!(frames[0].function.as_deref(), Some("doWork"));
        assert_eq!(frames[0].file, "/app/src/work.js");
        assert_eq!(frames[0].line, Some(42));
        assert_eq!(frames[0].column, Some(13));
        assert!(frames[0].in_app);
        assert_eq!(frames[1].function.as_deref(), Some("main"));
        assert!(!frames[2].in_app, "node_modules is not in-app");
        assert!(!frames[3].in_app, "node: internal is not in-app");
        assert_eq!(detect_language(trace), Language::JavaScript);
        assert_eq!(top_frame(&frames).unwrap().line, Some(42));
    }

    #[test]
    fn js_firefox_and_windows_path() {
        let frames = parse_stack_trace("doWork@https://example.com/app.js:42:13\n    at run (C:\\src\\app.js:7:3)");
        assert_eq!(frames.len(), 2);
        assert_eq!(frames[0].function.as_deref(), Some("doWork"));
        assert_eq!(frames[0].line, Some(42));
        assert_eq!(frames[1].file, "C:\\src\\app.js");
        assert_eq!(frames[1].line, Some(7));
        assert_eq!(frames[1].column, Some(3));
    }

    #[test]
    fn python_frames() {
        let trace = "Traceback (most recent call last):\n  File \"/app/main.py\", line 10, in <module>\n    run()\n  File \"/usr/lib/python3.12/json/__init__.py\", line 293, in load\nValueError: bad";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 2);
        assert_eq!(frames[0].language, Language::Python);
        assert_eq!(frames[0].function.as_deref(), Some("<module>"));
        assert_eq!(frames[0].line, Some(10));
        assert!(frames[0].in_app);
        assert!(!frames[1].in_app);
        assert_eq!(detect_language(trace), Language::Python);
    }

    #[test]
    fn rust_frames_and_panic() {
        let trace = "thread 'main' panicked at src/main.rs:2:5:\nboom\nstack backtrace:\n   0: rust_begin_unwind\n   3: my_app::worker::run\n             at src/worker.rs:88:9\n   4: std::rt::lang_start\n             at /rustc/abc/library/std/src/rt.rs:100:1";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 3);
        assert_eq!(frames[0].language, Language::Rust);
        assert_eq!(frames[0].file, "src/main.rs");
        assert_eq!(frames[0].line, Some(2));
        assert_eq!(frames[1].function.as_deref(), Some("my_app::worker::run"));
        assert_eq!(frames[1].file, "src/worker.rs");
        assert!(frames[1].in_app);
        assert!(!frames[2].in_app);
    }

    #[test]
    fn go_frames() {
        let trace = "panic: boom\n\ngoroutine 1 [running]:\nmain.doWork(0x1)\n\t/home/u/app/main.go:42 +0x1a\ngithub.com/x/y/pkg.Run()\n\t/home/u/go/pkg/mod/github.com/x/y/pkg/run.go:7 +0x2b\nruntime.main()\n\t/usr/local/go/src/runtime/proc.go:250 +0x3c";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 3);
        assert_eq!(frames[0].language, Language::Go);
        assert_eq!(frames[0].function.as_deref(), Some("main.doWork"));
        assert_eq!(frames[0].line, Some(42));
        assert!(frames[0].in_app);
        assert_eq!(frames[1].function.as_deref(), Some("github.com/x/y/pkg.Run"));
        assert!(!frames[2].in_app, "runtime frame is not in-app");
        assert_eq!(detect_language(trace), Language::Go);
    }

    #[test]
    fn java_frames() {
        let trace = "java.lang.NullPointerException\n\tat com.example.App.run(App.java:42)\n\tat java.base/java.lang.Thread.run(Thread.java:840)\n\tat com.example.Native.call(Native Method)";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 3);
        assert_eq!(frames[0].language, Language::Java);
        assert_eq!(frames[0].function.as_deref(), Some("com.example.App.run"));
        assert_eq!(frames[0].file, "App.java");
        assert_eq!(frames[0].line, Some(42));
        assert!(frames[0].in_app);
        assert!(!frames[1].in_app);
        assert_eq!(frames[2].line, None);
    }

    #[test]
    fn csharp_frames() {
        let trace = "System.NullReferenceException\n   at MyApp.Services.Worker.Run(String input) in C:\\src\\MyApp\\Worker.cs:line 42\n   at System.Threading.Thread.Start() in /dotnet/runtime/Thread.cs:line 10";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 2);
        assert_eq!(frames[0].language, Language::CSharp);
        assert_eq!(frames[0].function.as_deref(), Some("MyApp.Services.Worker.Run"));
        assert_eq!(frames[0].file, "C:\\src\\MyApp\\Worker.cs");
        assert_eq!(frames[0].line, Some(42));
        assert!(frames[0].in_app);
        assert!(!frames[1].in_app);
    }

    #[test]
    fn php_frames() {
        let trace = "#0 /var/www/app/src/Worker.php(42): App\\Worker->run()\n#1 /var/www/app/vendor/lib/Router.php(10): App\\Worker->dispatch()\n#2 {main}\nFatal error: boom in /var/www/app/src/Worker.php on line 42";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 3);
        assert_eq!(frames[0].language, Language::Php);
        assert_eq!(frames[0].line, Some(42));
        assert!(frames[0].in_app);
        assert!(!frames[1].in_app, "vendor is not in-app");
        assert_eq!(frames[2].file, "/var/www/app/src/Worker.php");
    }

    #[test]
    fn language_filter_and_fingerprint() {
        let trace = "at run (/app/a.js:1:1)\n  File \"/app/b.py\", line 2, in run";
        assert_eq!(parse_stack_trace_as(trace, Language::Python).len(), 1);
        let a = parse_stack_trace("at run (/home/x/app/a.js:1:1)");
        let b = parse_stack_trace("at run (/other/app/a.js:99:9)");
        assert_eq!(fingerprint(&a), fingerprint(&b), "line/path independent");
        let c = parse_stack_trace("at other (/home/x/app/a.js:1:1)");
        assert_ne!(fingerprint(&a), fingerprint(&c));
    }

    #[test]
    fn blame_command_builder() {
        let req = BlameRequest::range("/home/u/repo", "src/main.rs", 10, 12).with_rev("HEAD");
        let (program, args) = req.command().unwrap();
        assert_eq!(program, "git");
        assert_eq!(
            args,
            vec!["-C", "/home/u/repo", "blame", "--porcelain", "-L", "10,12", "HEAD", "--", "src/main.rs"]
        );
        assert!(req.shell_command().unwrap().contains("git -C /home/u/repo blame"));

        // Injection / traversal attempts are rejected.
        assert!(BlameRequest::new("/repo", "../etc/passwd", 1).command().is_err());
        assert!(BlameRequest::new("/repo", "-rf", 1).command().is_err());
        assert!(BlameRequest::new("/repo", "/abs/path.rs", 1).command().is_err());
        assert!(BlameRequest::new("/repo", "a.rs", 0).command().is_err());
        assert!(BlameRequest::range("/repo", "a.rs", 5, 4).command().is_err());
        assert!(BlameRequest::new("/repo", "a.rs", 1).with_rev("--upload-pack=x").command().is_err());
        assert_eq!(shell_quote("it's"), "'it'\\''s'");
    }

    #[test]
    fn blame_request_for_frame() {
        let frames = parse_stack_trace("at run (/app/src/a.js:42:1)");
        // Absolute frame paths are rejected rather than guessed at.
        assert!(blame_for_frame("/repo", &frames[0]).is_err());
        let frames = parse_stack_trace("             at src/worker.rs:88:9");
        let req = blame_for_frame("/repo", &frames[0]).unwrap();
        assert_eq!(req.file, "src/worker.rs");
        assert_eq!(req.line_start, 88);
    }

    #[test]
    fn blame_porcelain_parser() {
        let sha = "a".repeat(40);
        let input = format!(
            "{sha} 10 10 2\nauthor Example Dev\nauthor-mail <dev@example.com>\nauthor-time 1700000000\nauthor-tz +0530\ncommitter Example Dev\nsummary fix bug\nfilename src/main.rs\n\tlet x = 1;\n{sha} 11 11\nfilename src/main.rs\n\tlet y = 2;\n{} 1 12 1\nauthor Not Committed Yet\nauthor-mail <not.committed.yet>\nsummary Version of src/main.rs from src/main.rs\nfilename src/main.rs\n\tlet z = 3;\n",
            "0".repeat(40)
        );
        let entries = parse_blame_porcelain(&input);
        assert_eq!(entries.len(), 3);
        assert_eq!(entries[0].author, "Example Dev");
        assert_eq!(entries[0].author_email, "dev@example.com");
        assert_eq!(entries[0].author_time, Some(1_700_000_000));
        assert_eq!(entries[0].summary, "fix bug");
        assert_eq!(entries[0].content, "let x = 1;");
        assert_eq!(entries[0].final_line, 10);
        // Second block omits author fields: carried over.
        assert_eq!(entries[1].author, "Example Dev");
        assert_eq!(entries[1].content, "let y = 2;");
        assert!(entries[2].uncommitted);
        assert!(!entries[0].uncommitted);
    }
}

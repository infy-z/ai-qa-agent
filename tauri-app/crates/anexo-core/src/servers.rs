//! Minimal, std-only local servers for Anexo - Debug Agent.
//!
//! Honest scope: this is *not* a full OTLP protobuf decoder and *not* a
//! full JSON parser. It accepts OTLP/HTTP JSON (or plain text) bodies on
//! `POST /v1/logs` and `POST /v1/traces`, stores each non-empty line
//! redacted in a shared buffer, and serves a small MCP-style JSON-RPC 2.0
//! surface (`tools/list`, `tools/call` with `query_logs` / `get_findings`)
//! over HTTP and stdio. Field extraction from JSON-RPC requests is a
//! deliberately small string scanner suitable for well-formed requests
//! from local tools; it is not a general JSON implementation.
//!
//! Everything binds loopback only by default:
//! - OTLP: `127.0.0.1:4318`
//! - MCP:  `127.0.0.1:4319/mcp`

use std::io::{self, BufRead, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::Duration;

/// Default OTLP/HTTP bind address (loopback only).
pub const OTLP_ADDR: &str = "127.0.0.1:4318";
/// Default MCP HTTP bind address (loopback only); path is `/mcp`.
pub const MCP_ADDR: &str = "127.0.0.1:4319";
/// Maximum accepted HTTP request body, in bytes.
pub const MAX_BODY_BYTES: usize = 1 << 20;
/// Maximum lines kept in a shared buffer; oldest lines are dropped.
pub const MAX_STORED_LINES: usize = 10_000;

/// Shared, thread-safe line buffer used for logs and for findings.
pub type SharedLines = Arc<Mutex<Vec<String>>>;

/// Create an empty [`SharedLines`] buffer.
pub fn new_shared_lines() -> SharedLines {
    Arc::new(Mutex::new(Vec::new()))
}

/// Push one redacted line, dropping oldest lines past [`MAX_STORED_LINES`].
pub fn push_line(lines: &SharedLines, line: &str) {
    if let Ok(mut guard) = lines.lock() {
        guard.push(redact_line(line));
        if guard.len() > MAX_STORED_LINES {
            let excess = guard.len() - MAX_STORED_LINES;
            guard.drain(..excess);
        }
    }
}

/// Snapshot of the last `limit` lines containing `query`
/// (case-insensitive; empty query matches all). `limit` is clamped to 500.
pub fn query_lines(lines: &SharedLines, query: &str, limit: usize) -> Vec<String> {
    let limit = limit.clamp(1, 500);
    let needle = query.to_ascii_lowercase();
    let guard = match lines.lock() {
        Ok(g) => g,
        Err(p) => p.into_inner(),
    };
    let mut out: Vec<String> = guard
        .iter()
        .filter(|l| needle.is_empty() || l.to_ascii_lowercase().contains(&needle))
        .cloned()
        .collect();
    if out.len() > limit {
        out.drain(..out.len() - limit);
    }
    out
}

/// Redact common secret values (`token=...`, `Bearer ...`, `"password": "..."`, …).
///
/// This is a best-effort line scrubber, not a guarantee: values are cut at
/// the first whitespace or JSON delimiter after a known key.
pub fn redact_line(input: &str) -> String {
    const KEYS: [&str; 9] = [
        "bearer ",
        "api_key",
        "apikey",
        "access_token",
        "token",
        "password",
        "passwd",
        "secret",
        "authorization",
    ];
    let mut out = input.to_string();
    for key in KEYS {
        let mut search_from = 0usize;
        loop {
            let lower = out.to_ascii_lowercase();
            let Some(rel) = lower[search_from..].find(key) else { break };
            let key_end = search_from + rel + key.len();
            // Skip separators between key and value: space, =, :, quotes.
            let mut vstart = key_end;
            let bytes = out.as_bytes();
            while vstart < out.len()
                && matches!(bytes[vstart], b' ' | b'\t' | b'=' | b':' | b'"' | b'\'')
            {
                vstart += 1;
            }
            if vstart >= out.len() {
                break;
            }
            let mut vend = vstart;
            while vend < out.len()
                && !matches!(
                    bytes[vend],
                    b' ' | b'\t' | b'\r' | b'\n' | b'&' | b',' | b';' | b'"' | b'\''
                        | b'}' | b']'
                )
            {
                vend += 1;
            }
            if vend == vstart {
                search_from = key_end;
                continue;
            }
            out.replace_range(vstart..vend, "[REDACTED]");
            search_from = vstart + "[REDACTED]".len();
        }
    }
    out
}

/// Escape a string for embedding inside a JSON string literal.
pub fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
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
    out
}

// ---------------------------------------------------------------------------
// MCP JSON-RPC
// ---------------------------------------------------------------------------

/// Handle one MCP JSON-RPC 2.0 request string and return the response string.
///
/// Supported methods: `initialize`, `ping`, `tools/list`, `tools/call`
/// (tools: `query_logs`, `get_findings`). Notifications (no `id`) return an
/// empty string. Unknown methods/tools return JSON-RPC errors, never panic.
pub fn handle_mcp_jsonrpc(request: &str, logs: &SharedLines, findings: &SharedLines) -> String {
    let Some(method) = json_string_field(request, "method") else {
        return rpc_error("null", -32700, "parse error: missing method");
    };
    let id = json_id_raw(request);
    if id.is_none() {
        return String::new(); // notification: no response
    }
    let id = id.unwrap();
    match method.as_str() {
        "initialize" => format!(
            "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"protocolVersion\":\"2024-11-05\",\"capabilities\":{{\"tools\":{{}}}},\"serverInfo\":{{\"name\":\"anexo-debug-agent\",\"version\":\"1.0.0\"}}}}}}"
        ),
        "ping" => format!("{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{}}}}"),
        "tools/list" => format!(
            "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"tools\":[\
             {{\"name\":\"query_logs\",\"description\":\"Query redacted ingested log/trace lines\",\"inputSchema\":{{\"type\":\"object\",\"properties\":{{\"query\":{{\"type\":\"string\"}},\"limit\":{{\"type\":\"integer\"}}}}}}}},\
             {{\"name\":\"get_findings\",\"description\":\"Return current debugging findings\",\"inputSchema\":{{\"type\":\"object\",\"properties\":{{\"query\":{{\"type\":\"string\"}},\"limit\":{{\"type\":\"integer\"}}}}}}}}\
             ]}}}}"
        ),
        "tools/call" => {
            let name = json_string_field(request, "name").unwrap_or_default();
            let query = json_string_field(request, "query").unwrap_or_default();
            let limit = json_number_field(request, "limit").unwrap_or(50.0) as usize;
            let lines = match name.as_str() {
                "query_logs" => query_lines(logs, &query, limit),
                "get_findings" => query_lines(findings, &query, limit),
                _ => return rpc_error(&id, -32602, "unknown tool"),
            };
            let text = lines.join("\n");
            format!(
                "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"result\":{{\"content\":[{{\"type\":\"text\",\"text\":\"{}\"}}],\"isError\":false}}}}",
                json_escape(&text)
            )
        }
        _ => rpc_error(&id, -32601, "method not found"),
    }
}

fn rpc_error(id: &str, code: i64, message: &str) -> String {
    format!(
        "{{\"jsonrpc\":\"2.0\",\"id\":{id},\"error\":{{\"code\":{code},\"message\":\"{}\"}}}}",
        json_escape(message)
    )
}

/// Serve MCP JSON-RPC over stdio-style streams: one request per line,
/// one response per line. Returns at EOF. Notifications produce no output.
pub fn run_mcp_stdio<R: BufRead, W: Write>(
    mut reader: R,
    mut writer: W,
    logs: &SharedLines,
    findings: &SharedLines,
) -> io::Result<()> {
    let mut line = String::new();
    loop {
        line.clear();
        if reader.read_line(&mut line)? == 0 {
            return Ok(());
        }
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let response = handle_mcp_jsonrpc(trimmed, logs, findings);
        if !response.is_empty() {
            writer.write_all(response.as_bytes())?;
            writer.write_all(b"\n")?;
            writer.flush()?;
        }
    }
}

/// Extract a top-level-ish string field by scanning for `"field": "..."`.
/// Minimal scanner (see module docs); handles `\"`, `\\`, `\n`, `\t`, `\r`.
fn json_string_field(json: &str, field: &str) -> Option<String> {
    let needle = format!("\"{field}\"");
    let mut from = 0usize;
    loop {
        let rel = json[from..].find(&needle)?;
        let after = from + rel + needle.len();
        let rest = json[after..].trim_start();
        if let Some(rest) = rest.strip_prefix(':') {
            let rest = rest.trim_start();
            if let Some(rest) = rest.strip_prefix('"') {
                let mut out = String::new();
                let mut chars = rest.chars();
                while let Some(c) = chars.next() {
                    match c {
                        '"' => return Some(out),
                        '\\' => match chars.next() {
                            Some('n') => out.push('\n'),
                            Some('t') => out.push('\t'),
                            Some('r') => out.push('\r'),
                            Some(other) => out.push(other),
                            None => return None,
                        },
                        c => out.push(c),
                    }
                }
                return None;
            }
            // Field exists but is not a string; keep scanning for another.
        }
        from = after;
    }
}

fn json_number_field(json: &str, field: &str) -> Option<f64> {
    let needle = format!("\"{field}\"");
    let rel = json.find(&needle)?;
    let rest = json[rel + needle.len()..].trim_start().strip_prefix(':')?.trim_start();
    let token: String = rest
        .chars()
        .take_while(|c| c.is_ascii_digit() || matches!(c, '-' | '.' | 'e' | 'E' | '+'))
        .collect();
    token.parse().ok()
}

/// Raw JSON token for `id` (number, quoted string, or `null`), if present.
fn json_id_raw(json: &str) -> Option<String> {
    let rel = json.find("\"id\"")?;
    let rest = json[rel + 4..].trim_start().strip_prefix(':')?.trim_start();
    if let Some(stripped) = rest.strip_prefix('"') {
        let end = stripped.find('"')?;
        return Some(format!("\"{}\"", &stripped[..end]));
    }
    let token: String = rest
        .chars()
        .take_while(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '.'))
        .collect();
    if token.is_empty() { None } else { Some(token) }
}

// ---------------------------------------------------------------------------
// HTTP servers (shared accept loop)
// ---------------------------------------------------------------------------

struct HttpServer {
    addr: SocketAddr,
    stop: Arc<AtomicBool>,
    handle: Option<JoinHandle<()>>,
}

impl HttpServer {
    fn start<F>(bind: &str, handler: F) -> io::Result<Self>
    where
        F: Fn(&str, &str, &str) -> (u16, String) + Send + Sync + 'static,
    {
        let listener = TcpListener::bind(bind)?;
        listener.set_nonblocking(true)?;
        let addr = listener.local_addr()?;
        let stop = Arc::new(AtomicBool::new(false));
        let stop_flag = Arc::clone(&stop);
        let handler = Arc::new(handler);
        let handle = thread::spawn(move || {
            while !stop_flag.load(Ordering::Relaxed) {
                match listener.accept() {
                    Ok((stream, _)) => {
                        let h = Arc::clone(&handler);
                        thread::spawn(move || {
                            let _ = serve_connection(stream, &*h);
                        });
                    }
                    Err(e) if e.kind() == io::ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(10));
                    }
                    Err(_) => break,
                }
            }
        });
        Ok(Self { addr, stop, handle: Some(handle) })
    }

    fn shutdown(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(h) = self.handle.take() {
            let _ = h.join();
        }
    }
}

impl Drop for HttpServer {
    fn drop(&mut self) {
        self.shutdown();
    }
}

fn serve_connection<F>(mut stream: TcpStream, handler: &F) -> io::Result<()>
where
    F: Fn(&str, &str, &str) -> (u16, String),
{
    stream.set_read_timeout(Some(Duration::from_secs(5)))?;
    let mut buf: Vec<u8> = Vec::new();
    let mut chunk = [0u8; 4096];
    let header_end = loop {
        if let Some(pos) = find_subslice(&buf, b"\r\n\r\n") {
            break pos + 4;
        }
        if buf.len() > 16 * 1024 {
            return respond(&mut stream, 431, "{\"error\":\"headers too large\"}");
        }
        let n = stream.read(&mut chunk)?;
        if n == 0 {
            return Ok(());
        }
        buf.extend_from_slice(&chunk[..n]);
    };
    let head = String::from_utf8_lossy(&buf[..header_end]).into_owned();
    let mut parts = head.split_whitespace();
    let method = parts.next().unwrap_or("").to_string();
    let path = parts.next().unwrap_or("/").to_string();
    let content_length = head
        .lines()
        .find_map(|l| {
            let (k, v) = l.split_once(':')?;
            if k.trim().eq_ignore_ascii_case("content-length") {
                v.trim().parse::<usize>().ok()
            } else {
                None
            }
        })
        .unwrap_or(0);
    if content_length > MAX_BODY_BYTES {
        return respond(&mut stream, 413, "{\"error\":\"body too large\"}");
    }
    let mut body = buf[header_end..].to_vec();
    while body.len() < content_length {
        let n = stream.read(&mut chunk)?;
        if n == 0 {
            break;
        }
        body.extend_from_slice(&chunk[..n]);
    }
    body.truncate(content_length);
    let body = String::from_utf8_lossy(&body).into_owned();
    let path_only = path.split('?').next().unwrap_or("/").to_string();
    let (status, payload) = handler(&method, &path_only, &body);
    respond(&mut stream, status, &payload)
}

fn respond(stream: &mut TcpStream, status: u16, payload: &str) -> io::Result<()> {
    let reason = match status {
        200 => "OK",
        404 => "Not Found",
        405 => "Method Not Allowed",
        413 => "Payload Too Large",
        431 => "Request Header Fields Too Large",
        _ => "Error",
    };
    let msg = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{payload}",
        payload.len()
    );
    stream.write_all(msg.as_bytes())?;
    stream.flush()
}

fn find_subslice(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    haystack.windows(needle.len()).position(|w| w == needle)
}

// ---------------------------------------------------------------------------
// Public server types
// ---------------------------------------------------------------------------

/// OTLP/HTTP ingestion server. `POST /v1/logs` and `POST /v1/traces`
/// store each non-empty body line, prefixed `logs:` / `traces:` and
/// redacted, into the shared buffer. `GET /health` returns `{"ok":true}`.
/// Dropping the server stops it.
pub struct OtlpServer {
    inner: HttpServer,
    lines: SharedLines,
}

impl OtlpServer {
    /// Bind the default loopback address [`OTLP_ADDR`] (`127.0.0.1:4318`).
    pub fn start_default(lines: SharedLines) -> io::Result<Self> {
        Self::start(OTLP_ADDR, lines)
    }

    /// Bind `bind` (use `127.0.0.1:0` for an ephemeral port in tests).
    pub fn start(bind: &str, lines: SharedLines) -> io::Result<Self> {
        let stored = Arc::clone(&lines);
        let inner = HttpServer::start(bind, move |method, path, body| {
            match (method, path) {
                ("GET", "/health") => (200, "{\"ok\":true}".to_string()),
                ("POST", "/v1/logs") | ("POST", "/v1/traces") => {
                    let kind = if path.ends_with("logs") { "logs" } else { "traces" };
                    let mut count = 0usize;
                    for line in body.lines().filter(|l| !l.trim().is_empty()) {
                        push_line(&stored, &format!("{kind}: {line}"));
                        count += 1;
                    }
                    (200, format!("{{\"accepted\":{count}}}"))
                }
                (_, "/v1/logs") | (_, "/v1/traces") | (_, "/health") => {
                    (405, "{\"error\":\"method not allowed\"}".to_string())
                }
                _ => (404, "{\"error\":\"not found\"}".to_string()),
            }
        })?;
        Ok(Self { inner, lines })
    }

    /// Actual bound address (useful with an ephemeral port).
    pub fn addr(&self) -> SocketAddr {
        self.inner.addr
    }

    /// The shared buffer this server writes into.
    pub fn lines(&self) -> &SharedLines {
        &self.lines
    }

    /// Stop accepting and join the accept thread.
    pub fn shutdown(&mut self) {
        self.inner.shutdown();
    }
}

/// MCP JSON-RPC HTTP server: `POST /mcp`, plus `GET /health`.
/// Dropping the server stops it.
pub struct McpServer {
    inner: HttpServer,
}

impl McpServer {
    /// Bind the default loopback address [`MCP_ADDR`] (`127.0.0.1:4319`).
    pub fn start_default(logs: SharedLines, findings: SharedLines) -> io::Result<Self> {
        Self::start(MCP_ADDR, logs, findings)
    }

    /// Bind `bind` (use `127.0.0.1:0` for an ephemeral port in tests).
    pub fn start(bind: &str, logs: SharedLines, findings: SharedLines) -> io::Result<Self> {
        let inner = HttpServer::start(bind, move |method, path, body| match (method, path) {
            ("GET", "/health") => (200, "{\"ok\":true}".to_string()),
            ("POST", "/mcp") => {
                let response = handle_mcp_jsonrpc(body, &logs, &findings);
                if response.is_empty() {
                    (200, "{}".to_string())
                } else {
                    (200, response)
                }
            }
            (_, "/mcp") | (_, "/health") => {
                (405, "{\"error\":\"method not allowed\"}".to_string())
            }
            _ => (404, "{\"error\":\"not found\"}".to_string()),
        })?;
        Ok(Self { inner })
    }

    /// Actual bound address (useful with an ephemeral port).
    pub fn addr(&self) -> SocketAddr {
        self.inner.addr
    }

    /// Stop accepting and join the accept thread.
    pub fn shutdown(&mut self) {
        self.inner.shutdown();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    fn http(addr: SocketAddr, method: &str, path: &str, body: &str) -> String {
        let mut stream = TcpStream::connect(addr).unwrap();
        let req = format!(
            "{method} {path} HTTP/1.1\r\nHost: localhost\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
            body.len()
        );
        stream.write_all(req.as_bytes()).unwrap();
        let mut out = String::new();
        stream.read_to_string(&mut out).unwrap();
        out
    }

    #[test]
    fn redact_covers_common_secrets() {
        let line = redact_line("token=abc123 password: hunter2 Bearer xyz789 ok");
        assert!(!line.contains("abc123"));
        assert!(!line.contains("hunter2"));
        assert!(!line.contains("xyz789"));
        assert!(line.contains("[REDACTED]"));
        assert!(line.contains("ok"));
    }

    #[test]
    fn otlp_ephemeral_ingests_redacted_logs_and_traces() {
        let lines = new_shared_lines();
        let server = OtlpServer::start("127.0.0.1:0", Arc::clone(&lines)).unwrap();
        let addr = server.addr();
        assert_ne!(addr.port(), 0);

        let resp = http(addr, "POST", "/v1/logs", "hello token=sekrit\nsecond line\n");
        assert!(resp.contains("200"), "{resp}");
        assert!(resp.contains("\"accepted\":2"), "{resp}");
        let resp = http(addr, "POST", "/v1/traces", "span-1");
        assert!(resp.contains("\"accepted\":1"), "{resp}");
        assert!(http(addr, "GET", "/health", "").contains("\"ok\":true"));
        assert!(http(addr, "POST", "/nope", "x").contains("404"));
        assert!(http(addr, "GET", "/v1/logs", "").contains("405"));

        let stored = query_lines(&lines, "", 50);
        assert_eq!(stored.len(), 3);
        assert!(stored[0].starts_with("logs: hello"));
        assert!(!stored[0].contains("sekrit"));
        assert!(stored[2].starts_with("traces: span-1"));
    }

    #[test]
    fn mcp_http_tools_list_and_call() {
        let logs = new_shared_lines();
        let findings = new_shared_lines();
        push_line(&logs, "error: disk full");
        push_line(&logs, "info: started");
        push_line(&findings, "root cause: disk full");
        let server = McpServer::start("127.0.0.1:0", Arc::clone(&logs), findings).unwrap();
        let addr = server.addr();

        let resp = http(
            addr,
            "POST",
            "/mcp",
            "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}",
        );
        assert!(resp.contains("query_logs"), "{resp}");
        assert!(resp.contains("get_findings"), "{resp}");

        let resp = http(
            addr,
            "POST",
            "/mcp",
            "{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"query_logs\",\"arguments\":{\"query\":\"disk\",\"limit\":10}}}",
        );
        assert!(resp.contains("disk full"), "{resp}");
        assert!(!resp.contains("started"), "{resp}");

        let resp = http(
            addr,
            "POST",
            "/mcp",
            "{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/call\",\"params\":{\"name\":\"get_findings\",\"arguments\":{}}}",
        );
        assert!(resp.contains("root cause"), "{resp}");
        assert!(http(addr, "GET", "/mcp", "").contains("405"));
    }

    #[test]
    fn mcp_stdio_and_errors() {
        let logs = new_shared_lines();
        let findings = new_shared_lines();
        push_line(&logs, "hello world");
        let input = concat!(
            "{\"jsonrpc\":\"2.0\",\"id\":\"a\",\"method\":\"tools/call\",\"params\":{\"name\":\"query_logs\",\"arguments\":{\"query\":\"hello\"}}}\n",
            "{\"jsonrpc\":\"2.0\",\"method\":\"notifications/initialized\"}\n",
            "{\"jsonrpc\":\"2.0\",\"id\":9,\"method\":\"nope\"}\n",
            "not json\n",
        );
        let mut out: Vec<u8> = Vec::new();
        run_mcp_stdio(Cursor::new(input.as_bytes()), &mut out, &logs, &findings).unwrap();
        let text = String::from_utf8(out).unwrap();
        let lines: Vec<&str> = text.lines().collect();
        assert_eq!(lines.len(), 3, "{text}");
        assert!(lines[0].contains("\"id\":\"a\"") && lines[0].contains("hello world"));
        assert!(lines[1].contains("-32601"));
        assert!(lines[2].contains("-32700"));
    }
}

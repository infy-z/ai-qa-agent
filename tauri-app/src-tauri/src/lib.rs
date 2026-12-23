use ai_qa_agent::{heuristic_analyze, payload_preview, ProviderConfig, ToolKind, ToolRequest};
use ai_qa_telemetry::{cluster_logs, detect_regressions, redact_secrets, LogEvent, RingBuffer};
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::process::{Command, Stdio};
use std::sync::Mutex;
use tauri::{Emitter, Manager, State};

pub struct AppState {
    pub ring: Mutex<RingBuffer>,
    pub tools: Mutex<Vec<ToolRequest>>,
    pub child_pid: Mutex<Option<u32>>,
}

#[tauri::command]
fn get_presets() -> Value { json!(ai_qa_core::presets()) }

#[tauri::command]
fn get_contact() -> Value {
    json!({"name": ai_qa_core::CONTACT_NAME, "email": ai_qa_core::CONTACT_EMAIL,
           "mobile": ai_qa_core::CONTACT_MOBILE, "categories": ai_qa_core::CATEGORIES})
}

#[tauri::command]
fn get_providers() -> Value {
    let mut presets = ProviderConfig::presets();
    for p in &mut presets { p.has_key = ai_qa_agent::has_api_key(p); }
    json!(presets)
}

#[tauri::command]
fn store_provider_key(config: ProviderConfig, key: String) -> Result<Value, String> {
    if key.trim().is_empty() { return Err("Enter an API key first.".into()); }
    ai_qa_agent::store_api_key(&config, key.trim())?;
    Ok(json!({"stored": true, "where": "OS keychain"}))
}

#[tauri::command]
fn delete_provider_key(config: ProviderConfig) -> Result<Value, String> {
    ai_qa_agent::delete_api_key(&config)?;
    Ok(json!({"deleted": true}))
}

#[tauri::command]
fn preview_payload(config: ProviderConfig, prompt: String) -> Value {
    json!(payload_preview(&config, &prompt))
}

#[tauri::command]
fn redact(text: String) -> String { redact_secrets(&text) }

#[tauri::command]
fn analyze_issues(issues: Vec<Value>) -> Value {
    let (findings, links) = heuristic_analyze(&issues);
    json!({"findings": findings, "causal_links": links,
           "category_counts": ai_qa_agent::category_counts(&issues)})
}

#[tauri::command]
fn slowest(result: Value) -> Value { json!(ai_qa_core::slowest_things(&result)) }

#[tauri::command]
fn parse_stack(trace: String) -> Value {
    let mut frames = ai_qa_symbolicator::parse_stack_trace(&trace);
    // Source-map-ready: resolver hook; real maps attach with rendered traces.
    ai_qa_symbolicator::symbolicate(&mut frames, |_, _, _| None);
    json!({"frames": frames, "user_frames": ai_qa_symbolicator::user_frames(&frames)})
}

#[tauri::command]
fn regressions(metric: String, history: Vec<f64>, higher_is_worse: bool) -> Value {
    json!(detect_regressions(&metric, &history, higher_is_worse))
}

#[tauri::command]
fn request_tool(state: State<AppState>, tool: ToolKind, summary: String) -> Value {
    let mut tools = state.tools.lock().unwrap();
    let req = ToolRequest::new(&format!("tool-{}", tools.len() + 1), tool, &summary);
    let out = json!(req);
    tools.push(req);
    out
}

#[tauri::command]
fn decide_tool(state: State<AppState>, id: String, approve: bool) -> Result<Value, String> {
    let mut tools = state.tools.lock().unwrap();
    let req = tools.iter_mut().find(|t| t.id == id).ok_or("unknown tool request")?;
    if approve { req.approve(); } else { req.reject(); }
    Ok(json!({"id": req.id, "state": req.state, "may_execute": req.may_execute()}))
}

#[tauri::command]
fn log_snapshot(state: State<AppState>, severity: Option<String>, pattern: Option<String>) -> Value {
    let ring = state.ring.lock().unwrap();
    let events = ring.snapshot(severity.as_deref(), pattern.as_deref(), Some(500));
    json!({"events": events, "clusters": cluster_logs(&events), "dropped": ring.dropped})
}

fn run_sidecar(app: &tauri::AppHandle, req: &Value) -> Result<Value, String> {
    let python = std::env::var("AI_QA_PYTHON").unwrap_or_else(|_| {
        if cfg!(windows) { "python".into() } else { "python3".into() } });
    let script = sidecar_path(app);
    let mut child = Command::new(&python).arg(&script)
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not start sidecar: {e}"))?;
    child.stdin.take().unwrap().write_all(format!("{req}\n").as_bytes()).map_err(|e| e.to_string())?;
    let stdout = child.stdout.take().unwrap();
    let mut result = None;
    for line in BufReader::new(stdout).lines() {
        let line = line.map_err(|e| e.to_string())?;
        let Ok(v) = serde_json::from_str::<Value>(&line) else { continue };
        match v["type"].as_str() {
            Some("result") => result = Some(v["result"].clone()),
            Some("error") => return Err(v["message"].as_str().unwrap_or("Sidecar failed").into()),
            _ => {}
        }
    }
    let _ = child.wait();
    result.ok_or_else(|| "Sidecar exited without a result.".into())
}

#[tauri::command]
fn list_projects(app: tauri::AppHandle) -> Result<Value, String> {
    run_sidecar(&app, &json!({"action": "list_projects"}))
}

#[tauri::command]
fn cancel_audit(state: State<AppState>) -> Result<Value, String> {
    let pid = state.child_pid.lock().unwrap().take()
        .ok_or("No debug scan is running.")?;
    #[cfg(windows)]
    let ok = Command::new("taskkill").args(["/PID", &pid.to_string(), "/T", "/F"])
        .status().map(|s| s.success()).unwrap_or(false);
    #[cfg(not(windows))]
    let ok = Command::new("kill").args(["-TERM", &pid.to_string()])
        .status().map(|s| s.success()).unwrap_or(false);
    Ok(json!({"cancelled": ok, "pid": pid}))
}

fn report_markdown(result: &Value) -> String {
    let mut out = format!("# DebugAgent report\n\nScore {}/100 — {}\n\n",
        result["score"], result["final_url"].as_str().unwrap_or(""));
    if let Some(issues) = result["issues"].as_array() {
        for i in issues {
            out += &format!("- [{}] {}: {}\n", i["severity"].as_str().unwrap_or(""),
                i["category"].as_str().unwrap_or(""), i["message"].as_str().unwrap_or(""));
            if let Some(steps) = i["fix_steps"].as_array() {
                for st in steps { out += &format!("  - Fix: {}\n", st.as_str().unwrap_or("")); }
            }
        }
    }
    out += "\nContact: Md Zahid zahidmd248@gmail.com +91 9315102817\n";
    out
}

#[tauri::command]
fn export_report(result: Value, format: String) -> Result<Value, String> {
    let home = std::env::var("HOME").or_else(|_| std::env::var("USERPROFILE"))
        .map_err(|_| "Home directory not found")?;
    let dir = std::path::PathBuf::from(home).join("DebugAgent-Reports");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let (name, body) = match format.as_str() {
        "json" => ("report.json", serde_json::to_string_pretty(&result).unwrap()),
        "html" => ("report.html", format!("<!doctype html><meta charset=utf-8><title>DebugAgent report</title><pre>{}</pre>",
            report_markdown(&result).replace('<', "&lt;"))),
        _ => ("report.md", report_markdown(&result)),
    };
    let path = dir.join(name);
    std::fs::write(&path, body).map_err(|e| e.to_string())?;
    Ok(json!({"path": path.to_string_lossy()}))
}

#[tauri::command]
fn open_report(path: String) -> Result<Value, String> {
    #[cfg(target_os = "macos")]
    let mut cmd = { let mut c = Command::new("open"); c.arg(&path); c };
    #[cfg(windows)]
    let mut cmd = { let mut c = Command::new("cmd"); c.args(["/C", "start", "", &path]); c };
    #[cfg(not(any(target_os = "macos", windows)))]
    let mut cmd = { let mut c = Command::new("xdg-open"); c.arg(&path); c };
    cmd.spawn().map_err(|e| e.to_string())?;
    Ok(json!({"opened": path}))
}

fn sidecar_path(app: &tauri::AppHandle) -> std::path::PathBuf {
    if let Ok(p) = std::env::var("AI_QA_SIDECAR") { return p.into(); }
    // Dev: tauri-app/sidecar/audit_sidecar.py ; packaged: bundled resource.
    let dev = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../sidecar/audit_sidecar.py");
    if dev.exists() { return dev; }
    app.path().resource_dir().map(|d| d.join("sidecar/audit_sidecar.py")).unwrap_or(dev)
}

/// Run Python audit engine sidecar (source of truth), stream progress as
/// x-audit/progress + x-telemetry/delta events, return structured result.
#[tauri::command]
async fn run_audit(app: tauri::AppHandle, state: State<'_, AppState>,
                   url: String, preset: String, max_pages: Option<u32>) -> Result<Value, String> {
    let python = std::env::var("AI_QA_PYTHON").unwrap_or_else(|_| {
        if cfg!(windows) { "python".into() } else { "python3".into() } });
    let script = sidecar_path(&app);
    let mut child = Command::new(&python).arg(&script)
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not start Python audit sidecar ({python} {}): {e}", script.display()))?;
    *state.child_pid.lock().unwrap() = Some(child.id());
    let req = json!({"url": url, "preset": preset, "max_pages": max_pages});
    child.stdin.take().unwrap().write_all(format!("{req}\n").as_bytes()).map_err(|e| e.to_string())?;
    let stdout = child.stdout.take().unwrap();
    let mut result: Option<Value> = None;
    for line in BufReader::new(stdout).lines() {
        let line = line.map_err(|e| e.to_string())?;
        let Ok(v) = serde_json::from_str::<Value>(&line) else { continue };
        match v["type"].as_str() {
            Some("progress") => {
                if let Ok(mut ring) = state.ring.lock() {
                    ring.push(LogEvent { ts_ms: 0, severity: "info".into(), source: "audit".into(),
                        message: redact_secrets(v["message"].as_str().unwrap_or("")) });
                }
                let _ = app.emit(ai_qa_core::events::AUDIT_PROGRESS, &v);
                let _ = app.emit(ai_qa_core::events::TELEMETRY_DELTA, &v);
            }
            Some("result") => result = Some(v["result"].clone()),
            Some("error") => return Err(v["message"].as_str().unwrap_or("Audit failed").into()),
            _ => {}
        }
    }
    let status = child.wait().map_err(|e| e.to_string())?;
    *state.child_pid.lock().unwrap() = None;
    result.ok_or_else(|| format!("Audit sidecar exited ({status}) without a result."))
}

pub fn run() {
    tauri::Builder::default()
        .manage(AppState { ring: Mutex::new(RingBuffer::new(100_000)), tools: Mutex::new(vec![]), child_pid: Mutex::new(None) })
        .invoke_handler(tauri::generate_handler![get_presets, get_contact, get_providers,
            store_provider_key, delete_provider_key, preview_payload, redact,
            analyze_issues, slowest, parse_stack, regressions, request_tool,
            decide_tool, log_snapshot, run_audit,
            list_projects, cancel_audit, export_report, open_report])
        .run(tauri::generate_context!())
        .expect("error while running DebugAgent");
}

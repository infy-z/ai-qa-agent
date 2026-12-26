mod window_chrome;
use ai_qa_agent::{heuristic_analyze, payload_preview, ProviderConfig, ToolKind, ToolRequest};
use ai_qa_telemetry::{cluster_logs, detect_regressions, redact_secrets, LogEvent, RingBuffer};
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Read, Write};
use std::process::{Command, Stdio};
use std::sync::Mutex;
use tauri::{Emitter, State};

pub struct AppState {
    pub ring: Mutex<RingBuffer>,
    pub tools: Mutex<Vec<ToolRequest>>,
    pub child_pid: Mutex<Option<u32>>,
    pub servers: Mutex<Option<(anexo_core::servers::OtlpServer, anexo_core::servers::McpServer, anexo_core::servers::SharedLines)>>,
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

/// Hide the console window a console-subsystem sidecar would flash on
/// Windows when spawned from the GUI (stdio pipes still work).
fn hide_console(cmd: &mut Command) {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    #[cfg(not(windows))]
    let _ = cmd;
}

fn is_python_script(path: &std::path::Path) -> bool {
    path.extension().map(|e| e == "py").unwrap_or(false)
}

/// Command that runs the sidecar one-shot (--legacy) protocol.
///
/// Packaged builds MUST use the bundled externalBin binary: no system
/// Python, and never the unbundled `audit_sidecar.py` resource shim
/// (its `main.py`/`auditor`/`ai_qa` imports are not shipped as loose
/// files). The Python-script path is a development fallback only,
/// taken when the source tree next to this crate actually exists —
/// on a clean user machine it does not, so a missing bundled binary
/// is an clear reinstall error instead of a broken Python spawn.
fn sidecar_command(app: &tauri::AppHandle) -> Result<Command, String> {
    if let Ok(p) = std::env::var("AI_QA_SIDECAR") {
        let path = std::path::PathBuf::from(&p);
        if is_python_script(&path) {
            let python = std::env::var("AI_QA_PYTHON").unwrap_or_else(|_| {
                if cfg!(windows) { "python".into() } else { "python3".into() } });
            let mut c = Command::new(python);
            c.arg(&path).arg("--legacy");
            hide_console(&mut c);
            return Ok(c);
        }
        let mut c = Command::new(&path);
        c.arg("--legacy");
        hide_console(&mut c);
        return Ok(c);
    }
    if let Some(bin) = sidecar_binary_path(app) {
        let mut c = Command::new(bin);
        c.arg("--legacy");
        hide_console(&mut c);
        return Ok(c);
    }
    let dev_script = dev_sidecar_script();
    if dev_script.exists() {
        let python = std::env::var("AI_QA_PYTHON").unwrap_or_else(|_| {
            if cfg!(windows) { "python".into() } else { "python3".into() } });
        let mut c = Command::new(python);
        c.arg(&dev_script).arg("--legacy");
        hide_console(&mut c);
        return Ok(c);
    }
    Err("Anexo sidecar is missing from this package. Reinstall Anexo \
         from the official release — the sidecar ships inside the \
         package and no system Python is required.".into())
}

/// Drain child stderr on a thread so a chatty sidecar can never
/// deadlock on a full pipe; returns the collected text for errors.
fn drain_stderr(child: &mut std::process::Child) -> std::thread::JoinHandle<String> {
    let stderr = child.stderr.take();
    std::thread::spawn(move || {
        let mut buf = String::new();
        if let Some(mut s) = stderr { let _ = s.read_to_string(&mut buf); }
        buf
    })
}

fn stderr_tail(text: &str) -> String {
    let tail: String = text.chars().rev().take(500).collect::<String>()
        .chars().rev().collect();
    let tail = tail.trim();
    if tail.is_empty() { String::new() } else { format!(" Sidecar stderr: {tail}") }
}

fn run_sidecar(app: &tauri::AppHandle, req: &Value) -> Result<Value, String> {
    let mut cmd = sidecar_command(app)?;
    let mut child = cmd
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not start sidecar: {e}"))?;
    let stderr_thread = drain_stderr(&mut child);
    child.stdin.take().unwrap().write_all(format!("{req}\n").as_bytes()).map_err(|e| e.to_string())?;
    let stdout = child.stdout.take().unwrap();
    let mut result = None;
    let mut error = None;
    for line in BufReader::new(stdout).lines() {
        let line = line.map_err(|e| e.to_string())?;
        let Ok(v) = serde_json::from_str::<Value>(&line) else { continue };
        match v["type"].as_str() {
            Some("result") => result = Some(v["result"].clone()),
            Some("error") => error = Some(v["message"].as_str().unwrap_or("Sidecar failed").to_string()),
            _ => {}
        }
    }
    let _ = child.wait();
    let stderr = stderr_thread.join().unwrap_or_default();
    if let Some(e) = error { return Err(format!("{e}{}", stderr_tail(&stderr))); }
    result.ok_or_else(|| format!("Sidecar exited without a result.{}", stderr_tail(&stderr)))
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
    let mut out = format!("# Anexo - Debug Agent report\n\nScore {}/100 — {}\n\n",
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
    let dir = std::path::PathBuf::from(home).join("Anexo-Reports");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    let (name, body) = match format.as_str() {
        "json" => ("report.json", serde_json::to_string_pretty(&result).unwrap()),
        "html" => ("report.html", format!("<!doctype html><meta charset=utf-8><title>Anexo - Debug Agent report</title><pre>{}</pre>",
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

/// Dev-only sidecar entry (source tree). Packaged builds use the
/// bundled externalBin binary via `sidecar_command`; there is no
/// packaged loose-script path.
fn dev_sidecar_script() -> std::path::PathBuf {
    std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../sidecar/main.py")
}

/// Run Python audit engine sidecar (source of truth), stream progress as
/// x-audit/progress + x-telemetry/delta events, return structured result.
#[tauri::command]
async fn run_audit(app: tauri::AppHandle, state: State<'_, AppState>,
                   url: String, preset: String, max_pages: Option<u32>) -> Result<Value, String> {
    // Bundled sidecar first (no system Python needed); dev fallback only.
    let mut cmd = sidecar_command(&app)?;
    // The exact browser the dependency check verifies is the one
    // Playwright launches: pass its path through ANEXO_BROWSER, which
    // auditor.playwright_extras uses as executable_path. No browser
    // is an clear stop here, never a hunt for a downloaded Chromium.
    let (browser_name, browser_path) = anexo_core::deps::find_browser()
        .ok_or_else(|| "No Chrome / Edge / Brave / Arc / Chromium browser found. Install Google Chrome (google.com/chrome) or Microsoft Edge, then run again — Anexo uses your installed browser and never downloads one.".to_string())?;
    cmd.env("ANEXO_BROWSER", &browser_path);
    let mut child = cmd
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not start Anexo sidecar: {e}"))?;
    let stderr_thread = drain_stderr(&mut child);
    *state.child_pid.lock().unwrap() = Some(child.id());
    let req = json!({"url": url, "preset": preset, "max_pages": max_pages});
    child.stdin.take().unwrap().write_all(format!("{req}\n").as_bytes()).map_err(|e| e.to_string())?;
    let stdout = child.stdout.take().unwrap();
    let mut result: Option<Value> = None;
    let mut error: Option<String> = None;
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
            Some("error") => error = Some(v["message"].as_str().unwrap_or("Audit failed").to_string()),
            _ => {}
        }
    }
    let status = child.wait().map_err(|e| e.to_string())?;
    *state.child_pid.lock().unwrap() = None;
    let stderr = stderr_thread.join().unwrap_or_default();
    if let Some(e) = error { return Err(format!("{e}{}", stderr_tail(&stderr))); }
    let mut result = result.ok_or_else(||
        format!("Audit sidecar exited ({status}) without a result.{}", stderr_tail(&stderr)))?;
    if let Some(obj) = result.as_object_mut() {
        obj.insert("browser_verified".into(), json!({
            "name": browser_name, "path": browser_path.to_string_lossy(),
            "env": "ANEXO_BROWSER"}));
    }
    Ok(result)
}

#[tauri::command]
fn dependency_check(app: tauri::AppHandle) -> Value {
    let dev = sidecar_binary_path(&app);
    let deps = anexo_core::deps::dependency_check(dev.as_deref());
    let ready = anexo_core::deps::web_capture_ready(&deps);
    // Same find_browser() run_audit passes to the sidecar as
    // ANEXO_BROWSER: what is verified here is what Playwright launches.
    let browser = match anexo_core::deps::find_browser() {
        Some((name, path)) => json!({"name": name,
            "path": path.to_string_lossy(), "env": "ANEXO_BROWSER",
            "note": "This exact path is passed to the sidecar and launched via Playwright executable_path."}),
        None => Value::Null,
    };
    json!({"web_capture_ready": ready, "os": std::env::consts::OS,
        "browser": browser,
        "deps": deps.iter().map(|d| json!({"id": d.id, "name": d.name, "status": d.status,
            "bundled": d.bundled, "detail": d.detail, "required_for": d.required_for,
            "install": d.install})).collect::<Vec<_>>()})
}

/// Pick the dev sidecar binary for this arch from `binaries/` entries.
/// Pure for tests: ignores placeholders/other files, prefers a name
/// containing the host arch (stale other-arch builds must not win).
fn pick_sidecar_candidate(paths: Vec<std::path::PathBuf>, arch: &str)
    -> Option<std::path::PathBuf> {
    let mut candidates: Vec<std::path::PathBuf> = paths.into_iter()
        .filter(|p| p.file_name()
            .map(|n| n.to_string_lossy().starts_with("anexo-sidecar"))
            .unwrap_or(false))
        .collect();
    candidates.sort_by_key(|p| {
        let name = p.file_name().map(|n| n.to_string_lossy().to_string())
            .unwrap_or_default();
        (!name.contains(arch), name)
    });
    candidates.into_iter().next()
}

/// Bundled sidecar binary (Tauri externalBin, beside the executable);
/// dev fallback: src-tauri/binaries/anexo-sidecar-<host-triple>.
fn sidecar_binary_path(app: &tauri::AppHandle) -> Option<std::path::PathBuf> {
    let _ = app;
    if let Some(p) = anexo_core::deps::bundled_sidecar() { return Some(p); }
    let dir = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("binaries");
    let entries: Vec<std::path::PathBuf> = std::fs::read_dir(dir).ok()?
        .flatten().map(|e| e.path()).filter(|p| p.is_file()).collect();
    pick_sidecar_candidate(entries, std::env::consts::ARCH)
}

#[cfg(test)]
mod packaging_tests {
    use super::*;
    use std::path::PathBuf;

    #[test]
    fn pick_sidecar_prefers_host_arch_and_ignores_placeholders() {
        let paths = vec![
            PathBuf::from("binaries/.gitkeep"),
            PathBuf::from("binaries/anexo-sidecar-aarch64-apple-darwin"),
            PathBuf::from("binaries/anexo-sidecar-x86_64-unknown-linux-gnu"),
            PathBuf::from("binaries/README.md"),
        ];
        assert_eq!(pick_sidecar_candidate(paths.clone(), "x86_64"),
            Some(PathBuf::from("binaries/anexo-sidecar-x86_64-unknown-linux-gnu")));
        assert_eq!(pick_sidecar_candidate(paths, "aarch64"),
            Some(PathBuf::from("binaries/anexo-sidecar-aarch64-apple-darwin")));
        assert_eq!(pick_sidecar_candidate(vec![PathBuf::from("binaries/.gitkeep")], "x86_64"),
            None);
    }

    #[test]
    fn python_script_detection() {
        assert!(is_python_script(&PathBuf::from("sidecar/main.py")));
        assert!(!is_python_script(&PathBuf::from("anexo-sidecar.exe")));
        assert!(!is_python_script(&PathBuf::from("anexo-sidecar")));
    }

    #[test]
    fn stderr_tail_truncates_and_omits_empty() {
        assert_eq!(stderr_tail("  \n"), "");
        assert_eq!(stderr_tail("boom"), " Sidecar stderr: boom");
        assert!(stderr_tail(&"x".repeat(2000)).len() < 600);
    }
}

#[tauri::command]
fn start_local_servers(state: State<AppState>) -> Result<Value,String> {
  let mut g=state.servers.lock().unwrap();
  if g.is_none() {
    let logs=anexo_core::servers::new_shared_lines();
    let findings=anexo_core::servers::new_shared_lines();
    let otlp=anexo_core::servers::OtlpServer::start_default(logs.clone()).map_err(|e|e.to_string())?;
    let mcp=anexo_core::servers::McpServer::start_default(logs.clone(),findings).map_err(|e|e.to_string())?;
    *g=Some((otlp,mcp,logs));
  }
  Ok(json!({"otlp":"http://127.0.0.1:4318","mcp":"http://127.0.0.1:4319/mcp","running":true}))
}
#[tauri::command]
fn pid_info(pid: u32) -> Result<Value,String> {
  let i=anexo_core::pid::process_info(pid).map_err(|e|format!("{e:?}"))?;
  Ok(json!({"pid":i.pid,"name":i.name,"rss_kb":i.rss_kb,"state":i.state,"cpu_ticks":i.cpu_ticks}))
}
#[tauri::command]
fn run_software(target: String) -> Result<Value,String> {
  if let Ok(pid)=target.trim().parse::<u32>() { return pid_info(pid); }
  let parts:Vec<&str>=target.split_whitespace().collect();
  if parts.is_empty(){return Err("Enter a command or PID".into());}
  let o=anexo_core::pid::run_capture_timeout(parts[0],&parts[1..],std::time::Duration::from_secs(30)).map_err(|e|format!("{e:?}"))?;
  Ok(json!({"pid":o.pid,"status_code":o.status_code,"success":o.success,"timed_out":o.timed_out,"stdout":anexo_core::redact(&o.stdout),"stderr":anexo_core::redact(&o.stderr),"duration_ms":o.duration_ms}))
}
#[tauri::command]
fn tail_log(path: String) -> Result<Value,String> {
  let body=std::fs::read_to_string(&path).map_err(|e|e.to_string())?;
  let lines:Vec<String>=body.lines().rev().take(500).map(|s|anexo_core::redact(s)).collect();
  Ok(json!({"path":path,"lines":lines.into_iter().rev().collect::<Vec<_>>()}))
}
pub fn run() {
    tauri::Builder::default()
        .setup(|app| { window_chrome::apply_platform_window_chrome(app)?; Ok(()) })
        .manage(AppState { ring: Mutex::new(RingBuffer::new(100_000)), tools: Mutex::new(vec![]), child_pid: Mutex::new(None), servers: Mutex::new(None) })
        .invoke_handler(tauri::generate_handler![get_presets, get_contact, get_providers,
            store_provider_key, delete_provider_key, preview_payload, redact,
            analyze_issues, slowest, parse_stack, regressions, request_tool,
            decide_tool, log_snapshot, run_audit,
            list_projects, cancel_audit, export_report, open_report, dependency_check, start_local_servers, pid_info, run_software, tail_log])
        .run(tauri::generate_context!())
        .expect("error while running Anexo - Debug Agent");
}

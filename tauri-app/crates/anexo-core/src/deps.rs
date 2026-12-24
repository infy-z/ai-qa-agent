//! Startup dependency check: what Anexo needs from the system vs what is
//! bundled. Bundled: Rust core/UI, Python sidecar binary (externalBin,
//! PyInstaller onefile incl. Playwright driver — no system Python needed).
//! External: a Chromium-family browser (Chrome/Edge/Brave/Arc/Chromium)
//! for web capture; its download is never bundled. System Python +
//! Playwright are only a dev fallback when the bundled sidecar is absent.
use std::path::{Path, PathBuf};
use std::process::Command;

#[derive(Debug, Clone, PartialEq)]
pub struct Dep {
    pub id: &'static str,
    pub name: &'static str,
    pub status: &'static str, // ok | missing | optional-missing
    pub bundled: bool,
    pub detail: String,
    pub required_for: &'static str,
    pub install: String,
}

pub fn find_in_path(names: &[&str]) -> Option<PathBuf> {
    let path = std::env::var_os("PATH")?;
    for dir in std::env::split_paths(&path) {
        for n in names {
            let p = dir.join(n);
            if p.is_file() { return Some(p); }
            #[cfg(windows)]
            { let e = dir.join(format!("{n}.exe")); if e.is_file() { return Some(e); } }
        }
    }
    None
}

pub fn browser_candidates() -> Vec<(&'static str, PathBuf)> {
    let mut v: Vec<(&'static str, PathBuf)> = vec![];
    #[cfg(target_os = "macos")]
    for (n, p) in [
        ("Google Chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        ("Microsoft Edge", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        ("Brave", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
        ("Arc", "/Applications/Arc.app/Contents/MacOS/Arc"),
        ("Chromium", "/Applications/Chromium.app/Contents/MacOS/Chromium"),
    ] { v.push((n, p.into())); }
    #[cfg(windows)]
    for base in ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"] {
        if let Ok(b) = std::env::var(base) {
            for (n, rel) in [
                ("Google Chrome", r"Google\Chrome\Application\chrome.exe"),
                ("Microsoft Edge", r"Microsoft\Edge\Application\msedge.exe"),
                ("Brave", r"BraveSoftware\Brave-Browser\Application\brave.exe"),
            ] { v.push((n, PathBuf::from(&b).join(rel))); }
        }
    }
    #[cfg(target_os = "linux")]
    for (n, p) in [
        ("Google Chrome", "/usr/bin/google-chrome"), ("Google Chrome", "/usr/bin/google-chrome-stable"),
        ("Chromium", "/usr/bin/chromium"), ("Chromium", "/usr/bin/chromium-browser"),
        ("Microsoft Edge", "/usr/bin/microsoft-edge"), ("Brave", "/usr/bin/brave-browser"),
    ] { v.push((n, p.into())); }
    v
}

pub fn find_browser() -> Option<(&'static str, PathBuf)> {
    if let Ok(p) = std::env::var("ANEXO_BROWSER") {
        let pb = PathBuf::from(&p);
        if pb.is_file() { return Some(("Custom browser (ANEXO_BROWSER)", pb)); }
    }
    for (n, p) in browser_candidates() { if p.is_file() { return Some((n, p)); } }
    find_in_path(&["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                   "microsoft-edge", "msedge", "brave-browser", "brave", "chrome"])
        .map(|p| ("Chromium-family browser", p))
}

fn run_ok(cmd: &str, args: &[&str]) -> Option<String> {
    let o = Command::new(cmd).args(args).output().ok()?;
    if !o.status.success() { return None; }
    let s = format!("{}{}", String::from_utf8_lossy(&o.stdout), String::from_utf8_lossy(&o.stderr));
    Some(s.trim().lines().next().unwrap_or("").to_string())
}

/// Bundled sidecar sits beside the app executable (Tauri externalBin).
pub fn bundled_sidecar() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let dir = exe.parent()?;
    let name = if cfg!(windows) { "anexo-sidecar.exe" } else { "anexo-sidecar" };
    [dir.join(name), dir.join("binaries").join(name),
     dir.join("../Resources").join(name)]
        .into_iter().find(|p| p.is_file())
}

pub fn install_hint(id: &str) -> String {
    match (id, std::env::consts::OS) {
        ("browser", "windows") => "Install Google Chrome (google.com/chrome) or Microsoft Edge — Anexo uses your installed browser, it does not download one.".into(),
        ("browser", "macos") => "Install Google Chrome (google.com/chrome), Microsoft Edge, Brave or Arc into /Applications.".into(),
        ("browser", _) => "Install Chrome/Chromium/Edge/Brave, e.g. sudo apt install chromium-browser, or set ANEXO_BROWSER=/path/to/browser.".into(),
        ("sidecar", _) => "Reinstall Anexo from the official release — the sidecar ships inside the package. Dev fallback: python3 + pip install playwright.".into(),
        ("python", "windows") => "Optional (dev fallback only): install Python 3.11+ from python.org, tick 'Add to PATH'.".into(),
        ("python", "macos") => "Optional (dev fallback only): brew install python@3.12.".into(),
        ("python", _) => "Optional (dev fallback only): sudo apt install python3 python3-pip.".into(),
        ("playwright", _) => "Optional (dev fallback only): pip install playwright. The bundled sidecar already includes the Playwright driver; no browser download is needed.".into(),
        _ => String::new(),
    }
}

/// Full check. `sidecar_override` lets the Tauri layer pass a dev path.
pub fn dependency_check(sidecar_override: Option<&Path>) -> Vec<Dep> {
    let mut out = vec![];
    // 1. Bundled sidecar (required for web capture)
    let sidecar = sidecar_override.filter(|p| p.is_file()).map(|p| p.to_path_buf())
        .or_else(bundled_sidecar);
    let sidecar_ok = sidecar.as_ref().map(|p| {
        run_ok(&p.to_string_lossy(), &["--healthcheck"]).is_some()
    }).unwrap_or(false);
    out.push(Dep { id: "sidecar", name: "Python capture sidecar (bundled)",
        status: if sidecar_ok { "ok" } else { "missing" }, bundled: true,
        detail: match &sidecar { Some(p) if sidecar_ok => format!("{} — healthcheck passed, includes Playwright driver", p.display()),
            Some(p) => format!("{} found but healthcheck failed", p.display()),
            None => "Not found beside the app — this package was built without externalBin".into() },
        required_for: "Web capture, live attach, page inspection",
        install: install_hint("sidecar") });
    // 2. Browser (external, required for web capture)
    let browser = find_browser();
    out.push(Dep { id: "browser", name: "Chrome / Edge / Brave / Arc / Chromium",
        status: if browser.is_some() { "ok" } else { "missing" }, bundled: false,
        detail: match &browser { Some((n, p)) => format!("{n} — {}", p.display()),
            None => "No Chromium-family browser found on this system".into() },
        required_for: "Web capture and live attach (Anexo never downloads a browser)",
        install: install_hint("browser") });
    // 3/4. System Python + Playwright: dev fallback only
    let python = ["python3", "python"].iter()
        .find_map(|c| run_ok(c, &["--version"]).map(|v| (*c, v)));
    out.push(Dep { id: "python", name: "System Python 3 (dev fallback)",
        status: if python.is_some() { "ok" } else { "optional-missing" }, bundled: false,
        detail: match &python { Some((c, v)) => format!("{c}: {v}"),
            None => "Not installed — not needed when the bundled sidecar is present".into() },
        required_for: "Only if the bundled sidecar is missing (development)",
        install: install_hint("python") });
    let pw = python.as_ref().and_then(|(c, _)| run_ok(c, &["-c",
        "import playwright,sys;sys.stdout.write('playwright ok')"]));
    out.push(Dep { id: "playwright", name: "Playwright for Python (dev fallback)",
        status: if pw.is_some() { "ok" } else { "optional-missing" }, bundled: true,
        detail: if pw.is_some() { "Installed for system Python".into() }
            else { "Driver is inside the bundled sidecar; system install not needed".into() },
        required_for: "Only for the Python dev fallback",
        install: install_hint("playwright") });
    out
}

pub fn web_capture_ready(deps: &[Dep]) -> bool {
    deps.iter().filter(|d| d.id == "sidecar" || d.id == "browser")
        .all(|d| d.status == "ok")
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn hints_are_platform_specific_and_actionable() {
        assert!(install_hint("browser").len() > 30);
        assert!(install_hint("sidecar").contains("sidecar"));
    }
    #[test]
    fn check_reports_all_four_with_bundled_flags() {
        let deps = dependency_check(None);
        assert_eq!(deps.len(), 4);
        assert!(deps[0].bundled && !deps[1].bundled);
        assert!(deps.iter().all(|d| ["ok", "missing", "optional-missing"].contains(&d.status)));
        // missing required deps must carry install guidance
        assert!(deps.iter().filter(|d| d.status == "missing").all(|d| !d.install.is_empty()));
    }
    #[test]
    fn ready_requires_sidecar_and_browser() {
        let mk = |id, status| Dep { id, name: id, status, bundled: false,
            detail: String::new(), required_for: "", install: String::new() };
        assert!(web_capture_ready(&[mk("sidecar", "ok"), mk("browser", "ok")]));
        assert!(!web_capture_ready(&[mk("sidecar", "ok"), mk("browser", "missing")]));
        assert!(!web_capture_ready(&[mk("sidecar", "missing"), mk("browser", "ok")]));
    }
    #[test]
    fn missing_sidecar_override_is_reported_missing() {
        let deps = dependency_check(Some(Path::new("/nonexistent/anexo-sidecar")));
        // override ignored when absent; bundled lookup decides, never fakes ok
        if bundled_sidecar().is_none() { assert_eq!(deps[0].status, "missing"); }
    }
}

//! Symbolicator (blueprint §2D) adapted: source-map-ready stack view.
//! Full source-map decoding lands with rendered (Playwright/CDP) traces;
//! DWARF rejected (no native debuggee in a website audit — see
//! docs/TAURI-MIGRATION.md). This crate parses JS stack frames, separates
//! user vs runtime frames, and resolves frames when a source map is given
//! via the `mappings` VLQ decoder stub interface.
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq)]
pub struct StackFrame {
    pub function: String,
    pub file: String,
    pub line: u32,
    pub column: u32,
    pub is_user_code: bool,
    pub original: Option<String>, // resolved original source position
}

pub fn parse_stack_trace(trace: &str) -> Vec<StackFrame> {
    trace.lines().filter_map(|line| {
        let line = line.trim().trim_start_matches("at ").trim();
        if line.is_empty() { return None; }
        // forms: "fn (file:line:col)" or "file:line:col"
        let (func, loc) = match (line.rfind('('), line.rfind(')')) {
            (Some(a), Some(b)) if b > a => (line[..a].trim().to_string(), &line[a + 1..b]),
            _ => ("<anonymous>".to_string(), line),
        };
        let parts: Vec<&str> = loc.rsplitn(3, ':').collect();
        if parts.len() < 3 { return None; }
        let column: u32 = parts[0].parse().ok()?;
        let line_no: u32 = parts[1].parse().ok()?;
        let file = parts[2].to_string();
        let is_user_code = !file.contains("node_modules") && !file.starts_with("node:")
            && !file.contains("webpack/runtime") && !file.contains("<anonymous>");
        Some(StackFrame { function: func, file, line: line_no, column, is_user_code, original: None })
    }).collect()
}

/// Source-map-ready: attach original position if a resolver is supplied.
/// Resolver = (file,line,column) -> Option<"src/file.ts:line:col">.
pub fn symbolicate<F: Fn(&str, u32, u32) -> Option<String>>(frames: &mut [StackFrame], resolver: F) {
    for f in frames.iter_mut() { f.original = resolver(&f.file, f.line, f.column); }
}

pub fn user_frames(frames: &[StackFrame]) -> Vec<StackFrame> {
    frames.iter().filter(|f| f.is_user_code).cloned().collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn parses_and_separates_frames() {
        let trace = "Error: boom\n    at checkout (https://shop.example/app.js:10:15)\n    at Object.<anonymous> (node:internal/modules/cjs:100:1)\n    at lib (https://shop.example/node_modules/react/index.js:5:5)";
        let frames = parse_stack_trace(trace);
        assert_eq!(frames.len(), 3);
        assert_eq!(user_frames(&frames).len(), 1);
        assert_eq!(frames[0].function, "checkout");
    }
    #[test] fn symbolicate_attaches_original() {
        let mut frames = parse_stack_trace("at f (app.min.js:1:100)");
        symbolicate(&mut frames, |_, _, _| Some("src/app.ts:42:7".into()));
        assert_eq!(frames[0].original.as_deref(), Some("src/app.ts:42:7"));
    }
}

import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { demoResult, type AuditResult, type Provider } from "./types";

export const inTauri = () => "__TAURI_INTERNALS__" in window;

/** Browser preview falls back to demo data; desktop uses Rust -> Python sidecar. */
export async function runAudit(url: string, preset: string, maxPages: number,
    onProgress: (m: string) => void): Promise<AuditResult> {
  if (!inTauri()) { onProgress("Demo mode (browser preview) — desktop app runs the real Python engine via Rust."); return demoResult; }
  const un = await listen<{ message: string }>("x-audit/progress", (e) => onProgress(e.payload.message));
  try { return await invoke<AuditResult>("run_audit", { url, preset, maxPages }); }
  finally { un(); }
}
export async function getProviders(): Promise<Provider[]> {
  if (!inTauri()) return [
    { kind: "claude", model: "claude-sonnet-4-5", has_key: false },
    { kind: "gemini", model: "gemini-2.5-pro", has_key: false },
    { kind: "open_ai", model: "gpt-5", has_key: false },
    { kind: "open_router", model: "anthropic/claude-sonnet-4.5", base_url: "https://openrouter.ai/api/v1", has_key: false },
    { kind: "ollama", model: "llama3.1", base_url: "http://localhost:11434/v1", has_key: false },
    { kind: "open_ai_compatible", model: "your-open-model", base_url: "https://your-endpoint.example/v1", has_key: false }];
  return invoke("get_providers");
}
export const storeKey = (config: Provider, key: string) =>
  inTauri() ? invoke("store_provider_key", { config, key }) : Promise.resolve({ stored: "demo" });
export const previewPayload = (config: Provider, prompt: string) =>
  inTauri() ? invoke<any>("preview_payload", { config, prompt })
            : Promise.resolve({ provider: config.kind, model: config.model, endpoint: config.base_url ?? "provider API",
                                prompt: prompt.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, "[EMAIL]"), redacted: true });
export const analyzeIssues = (issues: unknown[]) =>
  inTauri() ? invoke<any>("analyze_issues", { issues }) : Promise.resolve(null);
export const parseStack = (trace: string) =>
  inTauri() ? invoke<any>("parse_stack", { trace }) : Promise.resolve(null);
export const requestTool = (tool: string, summary: string) =>
  inTauri() ? invoke<any>("request_tool", { tool, summary })
            : Promise.resolve({ id: "demo", tool, summary, state: "pending_human" });
export const decideTool = (id: string, approve: boolean) =>
  inTauri() ? invoke<any>("decide_tool", { id, approve })
            : Promise.resolve({ id, state: approve ? "approved" : "rejected", may_execute: approve });

export const cancelAudit = () =>
  inTauri() ? invoke<any>("cancel_audit") : Promise.resolve({ cancelled: true });
export async function listProjects(): Promise<any> {
  if (!inTauri()) return { projects: [], store_path: "demo (browser preview)" };
  return invoke("list_projects");
}
export async function exportReport(result: AuditResult, format: string): Promise<any> {
  if (!inTauri()) {
    const body = format === "json" ? JSON.stringify(result, null, 2)
      : `# Anexo - Debug Agent report\n\nScore ${result.score}/100 — ${result.final_url}\n` +
        result.issues.map(i => `- [${i.severity}] ${i.category}: ${i.message}`).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body], { type: "text/plain" }));
    a.download = `anexo-report.${format === "json" ? "json" : format}`; a.click();
    return { path: a.download };
  }
  return invoke("export_report", { result, format });
}
export const openReport = (path: string) =>
  inTauri() ? invoke<any>("open_report", { path }) : Promise.resolve({ opened: path });

export const startLocalServers = () => inTauri() ? invoke<any>("start_local_servers") : Promise.resolve({otlp:"http://127.0.0.1:4318",mcp:"http://127.0.0.1:4319/mcp",running:false,demo:true});
export const runSoftware = (target:string) => inTauri() ? invoke<any>("run_software",{target}) : Promise.resolve({demo:true,target,stdout:"Desktop app runs the command / reads the PID locally."});
export const tailLog = (path:string) => inTauri() ? invoke<any>("tail_log",{path}) : Promise.resolve({demo:true,path,lines:[]});

export interface DepStatus { id: string; name: string; status: "ok" | "missing" | "optional-missing";
  bundled: boolean; detail: string; required_for: string; install: string; }
export interface DependencyReport { web_capture_ready: boolean; os: string; deps: DepStatus[]; }
export const dependencyCheck = (): Promise<DependencyReport> =>
  inTauri() ? invoke("dependency_check") : Promise.resolve({ web_capture_ready: false, os: "browser",
    deps: [{ id: "browser", name: "Chrome / Edge / Brave / Arc / Chromium", status: "missing",
      bundled: false, detail: "Browser preview cannot check this system — open the desktop app.",
      required_for: "Web capture", install: "Install Google Chrome or Microsoft Edge." }] });
export const missingRequired = (r: DependencyReport | null) =>
  (r?.deps ?? []).filter(d => d.status === "missing");

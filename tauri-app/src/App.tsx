import { useEffect, useMemo, useState } from "react";
import { runAudit, analyzeIssues, cancelAudit, listProjects, exportReport, openReport } from "./api";
import { CATEGORIES, CONTACT, type AuditResult, type Issue } from "./types";
import Logs from "./components/Logs/Logs";
import Waterfall from "./components/Waterfall/Waterfall";
import Performance from "./components/Performance/Performance";
import AICopilot from "./components/AICopilot/AICopilot";
import Debug from "./components/Debug/Debug";

const VIEWS = ["Audit", "Projects", "Findings", "Debug", "Reports", "Settings"] as const;

export default function App() {
  const [view, setView] = useState<(typeof VIEWS)[number]>("Audit");
  const [url, setUrl] = useState("https://example.com");
  const [preset, setPreset] = useState("Standard");
  const [pages, setPages] = useState(10);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<AuditResult | null>(null);
  const [analysis, setAnalysis] = useState<any>(null);
  const [selected, setSelected] = useState<Issue | null>(null);
  const [filter, setFilter] = useState("All categories");
  const [projects, setProjects] = useState<any[]>([]);
  const [reportPath, setReportPath] = useState("");
  useEffect(() => { if (view === "Projects") listProjects()
    .then(r => setProjects(r.projects ?? [])).catch(e => setError(String(e))); }, [view, result]);

  const counts = useMemo(() => Object.fromEntries(CATEGORIES.map(c =>
    [c, result?.issues.filter(i => i.category === c).length ?? 0])), [result]);
  const findings = (result?.issues ?? []).filter(i => filter === "All categories" || i.category === filter);

  async function start() {
    setRunning(true); setError(""); setProgress("Starting debug scan…");
    try {
      const r = await runAudit(url, preset, pages, setProgress);
      setResult(r); setSelected(r.issues[0] ?? null);
      setAnalysis(await analyzeIssues(r.issues).catch(() => null));
      setProgress(`Done — score ${r.score}/100, ${r.issues.length} issues.`);
    } catch (e: any) { setError(String(e?.message ?? e)); }
    finally { setRunning(false); }
  }
  const mailto = `mailto:${CONTACT.email}?subject=${encodeURIComponent(`Debug my software / website — ${result?.final_url ?? url} (Score ${result?.score ?? "?"}/100)`)}`;

  return <div className="shell">
    <aside className="glass sidebar">
      <div className="brand">🔍 DebugAgent</div>
      <div className="muted small">Tauri + React + Rust · v0.9</div>
      {VIEWS.map(v => <button key={v} className={view === v ? "nav active" : "nav"} onClick={() => setView(v)}>{v}</button>)}
      <div className="contact">
        <b>Need this debugged & fixed?</b><br />{CONTACT.name}<br />{CONTACT.email}<br />{CONTACT.mobile}
        <div className="row"><a href={mailto}>Email</a><a href={`tel:${CONTACT.mobile.replace(/\s/g, "")}`}>Call</a>
        <a href={`https://wa.me/${CONTACT.mobile.replace(/[^0-9]/g, "")}`} target="_blank" rel="noreferrer">WhatsApp</a></div>
      </div>
    </aside>
    <main>
      <header className="glass hero"><h1>Debug any software, website or web application — in one desktop app</h1>
        <p>Windows · Linux · macOS Intel · macOS Apple Silicon. Agentic BYOK: Claude, Gemini, OpenAI, OpenRouter, Ollama/local, any open model.</p></header>

      {view === "Audit" && <>
        <section className="card"><h2>Debug a website / web application</h2>
          <div className="row"><input className="grow" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://yourwebsite.com" />
            <select value={preset} onChange={e => setPreset(e.target.value)}>
              {["Quick", "Standard", "Deep", "Custom"].map(p => <option key={p}>{p}</option>)}</select>
            <label>Pages <input type="number" min={1} max={50} value={pages} onChange={e => setPages(+e.target.value)} /></label>
            <button className="primary" disabled={running} onClick={start}>{running ? "Running…" : "Run debug scan"}</button>
            {running && <button onClick={() => cancelAudit().then(() => setProgress("Cancelling…")).catch(e => setError(String(e)))}>Cancel</button>}</div>
          <p className="muted">Scope: homepage + up to {pages} same-domain pages ({preset}).</p>
          {progress && <p>{progress}</p>}{error && <p className="error-text">{error}</p>}
        </section>
        {result && <>
          <section className="grid">
            <div className="card score"><div className="ring" style={{ ["--p" as any]: result.score }}>{result.score}</div>
              <div>Debug health /100<br /><span className="muted">{result.final_url} · HTTP {result.status}</span></div></div>
            {CATEGORIES.map(c => <div key={c} className="card cat"><span>{c}</span><b>{counts[c]}</b></div>)}
          </section>
          <Waterfall result={result} /><Performance result={result} />
        </>}
      </>}

      {view === "Findings" && <section className="card"><h2>Findings ({findings.length})</h2>
        <select value={filter} onChange={e => setFilter(e.target.value)}>
          {["All categories", ...CATEGORIES].map(c => <option key={c}>{c}</option>)}</select>
        <div className="split"><div>{findings.map((i, n) =>
          <button key={n} className="finding" onClick={() => setSelected(i)}>
            <b className={i.severity}>{i.severity}</b> [{i.category}] {i.message}</button>)}
          {!findings.length && <p className="muted">Run an audit first.</p>}</div>
          <div>{selected ? <><h3>{selected.message}</h3>
            <p><b>Page:</b> {selected.page_url ?? result?.final_url}</p>
            {selected.why && <p><b>Why it matters:</b> {selected.why}</p>}
            {selected.code_snippet && <pre className="code">{selected.code_snippet}</pre>}
            {selected.fix_steps && <><b>Fix steps</b><ol>{selected.fix_steps.map((s, i) => <li key={i}>{s}</li>)}</ol></>}
            {selected.reproduction_steps && <><b>Reproduction</b><ol>{selected.reproduction_steps.map((s, i) => <li key={i}>{s}</li>)}</ol></>}
            <button onClick={() => navigator.clipboard?.writeText(JSON.stringify(selected, null, 2))}>Copy detail</button></>
            : <p className="muted">Select a finding.</p>}</div></div></section>}

      {view === "Debug" && <><Debug result={result} analysis={analysis} /><Logs result={result} /></>}
      {view === "Projects" && <section className="card"><h2>Projects (SQLite workspace)</h2>
        {!projects.length && <p className="muted">No projects yet — run a debug scan to create history.</p>}
        {projects.map((p: any) => <button key={p.id} className="finding" onClick={() => { setUrl(p.url); setView("Audit"); }}>
          <b>{p.name}</b> — {p.url} · last score {p.last_score ?? "—"}/100 · open findings {p.open_findings ?? 0}
          {p.last_run_at ? ` · ${p.last_run_at}` : ""}</button>)}
        <p className="muted">Click a project to load its URL. History, finding lifecycle and before/after rechecks are stored locally in SQLite.</p></section>}
      {view === "Reports" && <section className="card"><h2>Reports</h2>
        <p className="muted">Evidence report: console/network errors, stack traces, root cause, reproduction steps, fix packs and recheck proof — contact {CONTACT.email}.</p>
        {result && <><pre className="code">{`Score ${result.score}/100 — ${result.final_url}\n` +
          result.issues.slice(0, 5).map(i => `- [${i.severity}] ${i.category}: ${i.message}`).join("\n")}</pre>
          <div className="row">{["md", "html", "json"].map(fmt =>
            <button key={fmt} onClick={() => exportReport(result, fmt)
              .then(r => setReportPath(r.path)).catch(e => setError(String(e)))}>Export {fmt.toUpperCase()}</button>)}
            {reportPath && <button onClick={() => openReport(reportPath)}>Open exported report</button>}</div>
          {reportPath && <p className="muted">Exported: {reportPath}</p>}</>}</section>}
      {view === "Settings" && <AICopilot result={result} />}
    </main>
  </div>;
}

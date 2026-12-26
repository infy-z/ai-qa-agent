import { useCallback, useEffect, useMemo, useRef, useState, type SyntheticEvent } from "react";
import { runAudit, analyzeIssues, cancelAudit, listProjects, exportReport, openReport, getProviders, inTauri, startLocalServers, runSoftware, tailLog, dependencyCheck, missingRequired, type DependencyReport } from "./api";
import { CATEGORIES, CONTACT, MODES, PRODUCT, SCREENS, type AuditResult, type Issue, type ModeId, type Screen } from "./types";
import Logs from "./components/Logs/Logs";
import Waterfall from "./components/Waterfall/Waterfall";
import Performance from "./components/Performance/Performance";
import AICopilot from "./components/AICopilot/AICopilot";
import Debug from "./components/Debug/Debug";

const ICONS: Record<Screen, string> = {
  Launchpad: "⌂", Diagnostics: "◎", Telemetry: "≋", Reports: "▤", Capabilities: "⬡", About: "ⓘ",
};
const STAGES = ["Connect & Capture", "Analyse Findings", "Root-Cause Links", "Report"];
/* Bundled logo: 176px PNG in public/assets (Vite copies it to dist/assets).
   PNG because WebKitGTK on Linux often has no WebP decoder — the old
   1600px /anexo-logo.webp rendered as a broken-image icon there and was
   slow to decode everywhere. Preloaded from index.html, so every use
   below is a cache hit. onError hides the box instead of ever showing
   a broken-image glyph. */
const LOGO_SRC = "/assets/anexo-logo.png";
const hideBrokenLogo = (e: SyntheticEvent<HTMLImageElement>) => { e.currentTarget.style.visibility = "hidden"; };
const isMac = () => /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
const modKey = () => (isMac() ? "⌘" : "Ctrl+");
const copy = (text: string) => navigator.clipboard?.writeText(text).catch(() => {});

export default function App() {
  const [booted, setBooted] = useState(false);
  const [bootLines, setBootLines] = useState<string[]>(["Rust core handshake…"]);
  const [bootError, setBootError] = useState("");
  const [screen, setScreen] = useState<Screen>("Launchpad");
  const [mode, setMode] = useState<ModeId>("web");
  const [url, setUrl] = useState("https://example.com");
  const [target, setTarget] = useState("");
  const [preset, setPreset] = useState("Standard");
  const [pages, setPages] = useState(10);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [result, setResult] = useState<AuditResult | null>(null);
  const [analysis, setAnalysis] = useState<any>(null);
  const [selected, setSelected] = useState<Issue | null>(null);
  const [filter, setFilter] = useState("All categories");
  const [query, setQuery] = useState("");
  const [projects, setProjects] = useState<any[]>([]);
  const [reportPath, setReportPath] = useState("");
  const [palette, setPalette] = useState(false);
  const [inspectorTab, setInspectorTab] = useState("Overview");
  const [telemetryTab, setTelemetryTab] = useState("Log Stream");
  const [deps, setDeps] = useState<DependencyReport | null>(null);
  const [reportOpts, setReportOpts] = useState({ findings: true, evidence: true, code: true, redact: true });
  const bootRef = useRef(false);
  const projectsFreshRef = useRef(false);

  /* Screen 0 — Boot: real startup handshake, no artificial timer.
     Only the workspace open gates the Launchpad. The dependency check
     spawns the bundled sidecar (--healthcheck) and system-Python probes
     — seconds on a cold start — so it (and the provider probe) run in
     the background and update the banner / Capabilities when they
     settle, instead of holding the boot screen hostage. */
  const boot = useCallback(async () => {
    setBootError("");
    setBootLines([inTauri() ? "Rust core connected" : "Browser preview — desktop core not attached", "Opening local workspace (SQLite)…"]);
    void dependencyCheck().then(setDeps).catch(() => {});
    void getProviders().catch(() => []);
    try {
      const proj = await listProjects();
      setProjects(proj.projects ?? []);
      projectsFreshRef.current = true;
      setBootLines(l => [...l, "Workspace ready"]);
      setBooted(true);
    } catch (e: any) {
      setBootError(String(e?.message ?? e));
    }
  }, []);
  useEffect(() => {
    /* Hand over from the pre-React splash in index.html. */
    document.getElementById("boot-splash")?.remove();
    if (!bootRef.current) { bootRef.current = true; void boot(); }
  }, [boot]);
  useEffect(() => {
    if (screen !== "Launchpad" || !booted) return;
    /* Boot just loaded projects — don't immediately re-fetch them. */
    if (projectsFreshRef.current) { projectsFreshRef.current = false; return; }
    listProjects().then(r => setProjects(r.projects ?? [])).catch(() => {});
  }, [screen, booted, result]);

  const counts = useMemo(() => Object.fromEntries(CATEGORIES.map(c =>
    [c, result?.issues.filter(i => i.category === c).length ?? 0])), [result]);
  const findings = (result?.issues ?? []).filter(i =>
    (filter === "All categories" || i.category === filter) &&
    i.message.toLowerCase().includes(query.toLowerCase()));
  const logCount = result?.telemetry?.log_events?.length ?? 0;

  const start = useCallback(async () => {
    if (mode !== "web") {
      setRunning(true); setError("");
      try {
        const srv = await startLocalServers();
        if (mode === "software") {
          const r = await runSoftware(target.trim());
          setNotice(`Software: ${JSON.stringify(r).slice(0,600)}`);
        } else if (mode === "logs" && target.trim()) {
          const r = await tailLog(target.trim());
          setNotice(`Log ${target}: ${(r.lines??[]).length} lines captured (redacted). OTLP ${srv.otlp} · MCP ${srv.mcp}`);
        } else {
          setNotice(mode==="attach"
            ? "Live Browser Attach is Preview (coming in v1.2) — it does not capture your running browser yet. Use a Web URL session against the page instead."
            : `Local servers running — OTLP ${srv.otlp} · MCP ${srv.mcp}. Point your app at OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 (received lines are not shown in Telemetry yet — v1.2).`);
        }
        setScreen("Telemetry");
      } catch(e:any){ setError(String(e?.message??e)); }
      finally{ setRunning(false); }
      return;
    }
    setRunning(true); setError(""); setNotice(""); setProgress("Starting debug session…");
    try {
      const r = await runAudit(url, preset, pages, setProgress);
      setResult(r); setSelected(r.issues[0] ?? null);
      setAnalysis(await analyzeIssues(r.issues).catch(() => null));
      setProgress(`Done — health ${r.score}/100, ${r.issues.length} findings.`);
      setScreen("Diagnostics");
    } catch (e: any) { setError(String(e?.message ?? e)); }
    finally { setRunning(false); }
  }, [mode, url, preset, pages, target]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette(p => !p); }
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter" && screen === "Launchpad" && !running) { e.preventDefault(); void start(); }
      if (e.key === "Escape") setPalette(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [screen, running, start]);

  const mailto = `mailto:${CONTACT.email}?subject=${encodeURIComponent(`Debug my software / website — ${result?.final_url ?? url} (Health ${result?.score ?? "?"}/100)`)}`;
  const stop = () => cancelAudit().then(() => setProgress("Stopping — partial results stay inspectable.")).catch(e => setError(String(e)));

  if (!booted) return (
    <div className="boot" role="status" aria-label="Anexo is starting">
      <img className="boot-logo" src={LOGO_SRC} alt="" width={72} height={72} fetchPriority="high" decoding="async" onError={hideBrokenLogo} />
      <h1>{PRODUCT.name}</h1>
      <p className="muted">{PRODUCT.tagline}</p>
      <div className="boot-bar"><span className={bootError ? "boot-fill err" : "boot-fill"} /></div>
      <ul className="boot-lines">{bootLines.map((l, i) => <li key={i}>{l}</li>)}</ul>
      {bootError && <section className="card boot-recovery">
        <h2>Workspace could not open</h2><p className="error-text">{bootError}</p>
        <div className="row">
          <button className="primary" onClick={() => void boot()}>Retry</button>
          <button onClick={() => setBooted(true)}>Continue in Rust-only software &amp; log mode</button>
        </div></section>}
      {!inTauri() && !bootError && <p className="muted small">Demo data in browser preview · real capture runs in the desktop app.</p>}
    </div>
  );

  return <div className="shell">
    <header className="titlebar">
      <div className="title-brand"><img src={LOGO_SRC} alt="" width={22} height={22} decoding="async" onError={hideBrokenLogo} />
        <b>Anexo</b><span className="muted">Debug Agent</span><span className="pill">v{PRODUCT.version}</span></div>
      <div className="title-target mono">{running ? progress || "Session running…" : result ? `${result.final_url} · health ${result.score}/100` : "No active session"}</div>
      <div className="row tight">
        {running && <button className="danger" onClick={stop}>■ Stop</button>}
        <button onClick={() => setScreen("Reports")}>Start Report</button>
        <button onClick={() => setPalette(true)} aria-label="Open command palette">{modKey()}K</button>
      </div>
    </header>

    <nav className="rail" aria-label="Anexo screens">
      {SCREENS.map(s => <button key={s} title={s} aria-label={s} aria-current={screen === s ? "page" : undefined}
        className={screen === s ? "rail-btn active" : "rail-btn"} onClick={() => setScreen(s)}>
        <span aria-hidden>{ICONS[s]}</span><small>{s}</small></button>)}
      <div className="rail-contact">
        <b>Need it fixed?</b><span>{CONTACT.name}</span>
        <a href={mailto}>{CONTACT.email}</a><a href={`tel:${CONTACT.mobile.replace(/\s/g, "")}`}>{CONTACT.mobile}</a>
      </div>
    </nav>

    <main className="canvas">
      {missingRequired(deps).length > 0 && <section className="card dep-banner" role="alert">
        <b>⚠ Web capture needs attention</b>
        {missingRequired(deps).map(d => <p key={d.id} className="small">
          <b>{d.name}:</b> {d.detail}<br /><span className="muted">{d.install}</span></p>)}
        <div className="row tight"><button onClick={() => setScreen("Capabilities")}>Open system check</button>
        <button onClick={() => dependencyCheck().then(setDeps).catch(() => {})}>Re-check</button></div>
        <p className="muted small">Software/PID snapshot, log read and the local OTLP/MCP listeners work without these.</p></section>}
      {notice && <p className="notice" role="status">{notice}</p>}
      {error && <p className="error-text" role="alert">{error}</p>}

      {screen === "Launchpad" && <>
        <section className="hero-card">
          <h1>Debug websites, web apps &amp; software — locally, with proof.</h1>
          <p className="muted">Capture evidence, group the noise, see heuristic root-cause links, export the report. In v1.1 nothing is sent anywhere — BYOK sending and team delivery are Preview (v1.2).</p>
          <div className="mode-tabs" role="tablist" aria-label="Session mode">
            {MODES.map(m => <button key={m.id} role="tab" aria-selected={mode === m.id}
              className={mode === m.id ? "mode active" : "mode"} onClick={() => setMode(m.id)}>
              <b>{m.label}</b><small>{m.hint}</small></button>)}
          </div>
          {mode === "web" ? <div className="row">
            <input className="grow mono" value={url} onChange={e => setUrl(e.target.value)}
              placeholder="https://yourwebsite.com" aria-label="Target URL" />
            <select value={preset} onChange={e => setPreset(e.target.value)} aria-label="Depth preset">
              {["Quick", "Standard", "Deep", "Custom"].map(p => <option key={p}>{p}</option>)}</select>
            <label className="muted">Pages <input className="num" type="number" min={1} max={50} value={pages}
              onChange={e => setPages(Math.max(1, Math.min(50, +e.target.value || 1)))} /></label>
          </div> : <div className="row">
            <input className="grow mono" value={target} onChange={e => setTarget(e.target.value)} aria-label="Target"
              placeholder={mode === "attach" ? "Preview — live attach arrives in v1.2" : mode === "software" ? "Command to run (30s capture), or a PID for a one-shot snapshot" : "/path/to/app.log (last 500 lines)  ·  or OTLP on 127.0.0.1:4318"} />
          </div>}
          <div className="row">
            <button className="primary big" disabled={running} onClick={() => void start()}>
              {running ? "Running…" : mode === "attach" ? "Preview — coming in v1.2" : "Start Session"}</button>
            <button className="big" onClick={() => setScreen("Reports")}>Start Report</button>
            {running && <button className="danger" onClick={stop}>Stop &amp; Inspect Partial Results</button>}
            <span className="muted small">{modKey()}Enter to start</span>
          </div>
          {mode === "web" && <p className="muted small">Scope: homepage + up to {pages} same-domain pages ({preset}).</p>}
          {progress && <p className="mono small" role="status">{progress}</p>}
        </section>

        {running && <section className="card"><h2>Live run</h2>
          <ol className="stages">{STAGES.map((s, i) => <li key={s} className={i === 0 ? "stage active" : "stage"}>{s}</li>)}</ol>
        </section>}

        <section className="grid cards4">
          {[
            ["Full Web App Audit", "Console, network, stack traces and root cause in one pass.", () => { setMode("web"); }],
            ["Live Interactive Attach (Preview)", "Coming in v1.2 — not wired yet; use a Web URL session today.", () => { setMode("attach"); }],
            ["Debug Local Software / PID", "Run a command with captured output, or snapshot a PID. Live CPU/memory watching: v1.2.", () => { setMode("software"); }],
            ["Start an Engineering Report", "Evidence-first Markdown / HTML / JSON. PDF & .debugpack: Preview, v1.2.", () => setScreen("Reports")],
          ].map(([t, d, fn]: any) => <button key={t} className="card quick" onClick={fn}><b>{t}</b><span className="muted">{d}</span></button>)}
        </section>

        <section className="card"><h2>Recent sessions</h2>
          {!projects.length && <p className="muted">No sessions yet — start one above and it will be kept in the local SQLite workspace.</p>}
          <div className="grid cards4">{projects.slice(0, 4).map((p: any) =>
            <div key={p.id} className="session-card"><b>{p.name}</b>
              <span className="muted mono small">{p.url}</span>
              <span>Health <b className="num">{p.last_score ?? "—"}/100</b> · open <b className="num">{p.open_findings ?? 0}</b></span>
              {p.last_run_at && <span className="muted small">{p.last_run_at}</span>}
              <div className="row tight">
                <button onClick={() => { setUrl(p.url); setMode("web"); }}>Open</button>
                <button onClick={() => { setUrl(p.url); setScreen("Reports"); }}>Report</button>
              </div></div>)}</div>
        </section>

        {result && <section className="grid">
          <div className="card score"><div className="ring" style={{ ["--p" as any]: result.score }}>{result.score}</div>
            <div>Debug health /100<br /><span className="muted mono small">{result.final_url} · HTTP {result.status}</span></div></div>
          {CATEGORIES.map(c => <button key={c} className="card cat" onClick={() => { setFilter(c); setScreen("Diagnostics"); }}>
            <span>{c}</span><b className="num">{counts[c]}</b></button>)}
        </section>}
      </>}

      {screen === "Diagnostics" && <>
        <section className="card">
          <div className="row spread"><h2>Diagnostics {result ? `— ${findings.length} findings` : ""}</h2>
            {result && <span className="pill">health {result.score}/100</span>}</div>
          {!result && <p className="muted">Run a session from the Launchpad — findings, evidence and root cause land here.</p>}
          {result && <>
            <div className="row">
              {["All categories", ...CATEGORIES].map(c =>
                <button key={c} className={filter === c ? "chip active" : "chip"} onClick={() => setFilter(c)}>{c}</button>)}
              <input className="grow" placeholder="Search findings…" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search findings" />
            </div>
            <div className="split">
              <div className="feed">{findings.map((i, n) =>
                <button key={n} className={selected === i ? "finding selected" : "finding"} onClick={() => setSelected(i)}>
                  <span className={`sev ${i.severity}`}>{i.severity}</span>
                  <span><b>{i.message}</b><br /><small className="muted">[{i.category}] {i.page_url ?? result.final_url}</small></span>
                </button>)}
                {!findings.length && <p className="muted">No findings match this filter.</p>}</div>
              <div className="inspector">
                {selected ? <>
                  <div className="row tight">{["Overview", "Evidence & Stack", "AI Fix & Diff", "Export"].map(t =>
                    <button key={t} className={inspectorTab === t ? "chip active" : "chip"} onClick={() => setInspectorTab(t)}>{t}</button>)}</div>
                  {inspectorTab === "Overview" && <>
                    <h3>{selected.message}</h3>
                    <p><b>Where:</b> <span className="mono small">{selected.page_url ?? result.final_url}</span></p>
                    {selected.why && <p><b>Why it matters:</b> {selected.why}</p>}
                    {selected.expected && <p><b>Expected:</b> {selected.expected}</p>}
                    {selected.observed && <p><b>Observed:</b> {selected.observed}</p>}
                    <p className="muted small">Heuristic root-cause links are listed in Debug below. EWMA/Drain analysis on live logs is Preview (v1.2).</p>
                  </>}
                  {inspectorTab === "Evidence & Stack" && <>
                    {selected.code_snippet && <pre className="code">{selected.code_snippet}</pre>}
                    {selected.reproduction_steps && <><b>Reproduction</b><ol>{selected.reproduction_steps.map((s, i) => <li key={i}>{s}</li>)}</ol></>}
                    {!selected.code_snippet && !selected.reproduction_steps && <p className="muted">Evidence timeline is in Telemetry.</p>}
                  </>}
                  {inspectorTab === "AI Fix & Diff" && <>
                    {selected.fix_steps
                      ? <><b>Offline heuristic fix pack</b><ol>{selected.fix_steps.map((s, i) => <li key={i}>{s}</li>)}</ol></>
                      : <p className="muted">No heuristic fix pack for this finding yet.</p>}
                    <p className="muted small">BYOK in v1.1 stores your key and previews the redacted payload only — nothing is sent to a model yet (sending: v1.2). See Capabilities.</p>
                  </>}
                  {inspectorTab === "Export" && <div className="row">
                    <button onClick={() => copy(JSON.stringify(selected, null, 2))}>Copy detail JSON</button>
                    <button onClick={() => copy(`- [${selected.severity}] ${selected.category}: ${selected.message}`)}>Copy issue Markdown</button>
                    <button onClick={() => setScreen("Reports")}>Add to report</button>
                  </div>}
                </> : <p className="muted">Select a finding to inspect its root cause.</p>}
              </div>
            </div>
          </>}
        </section>
        <Debug result={result} analysis={analysis} />
      </>}

      {screen === "Telemetry" && <>
        <div className="row">{["Log Stream", "Clusters", "Waterfall", "Performance"].map(t =>
          <button key={t} className={telemetryTab === t ? "chip active" : "chip"} onClick={() => setTelemetryTab(t)}>{t}</button>)}
          <span className="muted small num">{logCount.toLocaleString()} session events · OTLP :4318 · MCP :4319</span></div>
        {(telemetryTab === "Log Stream" || telemetryTab === "Clusters") && <Logs result={result} />}
        {telemetryTab === "Waterfall" && <Waterfall result={result} />}
        {telemetryTab === "Performance" && <Performance result={result} />}
        {!result && <p className="muted">Telemetry shows the last web session. OTLP lines received on 127.0.0.1:4318 are accepted by the local listener but do not appear here yet (v1.2).</p>}
      </>}

      {screen === "Reports" && <section className="card">
        <h2>Report Studio</h2>
        <p className="muted">Evidence report: console/network errors, stack traces, heuristic root-cause links, reproduction steps and fix suggestions. Local Markdown/HTML/JSON export works today; PDF, .debugpack and team delivery are Preview (v1.2).</p>
        <div className="split">
          <div>
            {(Object.keys(reportOpts) as (keyof typeof reportOpts)[]).map(k =>
              <label key={k} className="toggle"><input type="checkbox" checked={reportOpts[k]}
                disabled={k === "redact"}
                onChange={e => setReportOpts(o => ({ ...o, [k]: e.target.checked }))} />
                {k === "redact" ? "Strict PII redaction (always on)" : `Include ${k}`}</label>)}
            <h3>Export locally</h3>
            {result ? <div className="row">{["md", "html", "json"].map(fmt =>
              <button key={fmt} className="primary" onClick={() => exportReport(result, fmt)
                .then(r => setReportPath(r.path)).catch(e => setError(String(e)))}>Export {fmt.toUpperCase()}</button>)}
              {reportPath && <button onClick={() => openReport(reportPath)}>Open exported report</button>}</div>
              : <p className="muted">Run a session first, then export its evidence here.</p>}
            {reportPath && <p className="muted mono small">Exported: {reportPath}</p>}
            <h3>Opt-in delivery <span className="pill warn">Preview · coming in v1.2</span></h3>
            <p className="muted small">Slack / Teams / Linear / GitHub delivery is <b>not wired in v1.1</b> — nothing can be sent from this screen. The payload builders exist as a library; the TLS sender and UI arrive in v1.2. Export locally and share the file meanwhile.</p>
            <div className="row tight"><a className="btnlink" href={mailto}>Email {CONTACT.name}</a>
              <a className="btnlink" href={`https://wa.me/${CONTACT.mobile.replace(/[^0-9]/g, "")}`} target="_blank" rel="noreferrer">WhatsApp</a></div>
          </div>
          <div><h3>Live preview</h3>
            <pre className="code">{result
              ? `# Anexo - Debug Agent report\nHealth ${result.score}/100 — ${result.final_url}\n\n` +
                (reportOpts.findings ? result.issues.slice(0, 8).map(i => `- [${i.severity}] ${i.category}: ${i.message}`).join("\n") : "(findings hidden)")
              : "No session yet — preview appears after a run."}</pre></div>
        </div>
      </section>}

      {screen === "Capabilities" && <>
        <section className="card"><div className="row spread"><h2>System check</h2>
          <button onClick={() => dependencyCheck().then(setDeps).catch(e => setError(String(e)))}>Re-check now</button></div>
          <p className="muted small">Bundled in the package: Rust core, UI and the Python sidecar with the Playwright driver — no system Python needed.
          Not bundled: your Chrome / Edge / Brave / Arc browser, which Anexo uses for web capture and never downloads.</p>
          {(deps?.deps ?? []).map(d => <div key={d.id} className="row spread dep-row">
            <span>{d.status === "ok" ? "✓" : d.status === "missing" ? "✕" : "○"} <b>{d.name}</b>
              <span className="pill">{d.bundled ? "bundled" : "your system"}</span><br />
              <small className="muted">{d.detail} · Needed for: {d.required_for}</small>
              {d.status !== "ok" && <><br /><small>{d.install}</small></>}</span>
            <span className={d.status === "ok" ? "pill" : "pill warn"}>{d.status}</span></div>)}
          {!deps && <p className="muted">Checking…</p>}
        </section>
        <section className="grid cards3">
          {[
            ["Local MCP Server", "127.0.0.1:4319/mcp answers query_logs / get_findings, but findings are not populated from sessions yet (v1.2) — expect empty results today.", `{"mcpServers":{"anexo":{"url":"http://127.0.0.1:4319/mcp"}}}`],
            ["Live Browser Attach (Preview)", "Coming in v1.2. CDP attach code exists in the sidecar but the app does not call it yet — no rolling capture in v1.1.", ""],
            ["Software Process & PID", "Run a command (30s, output captured + redacted) or take a one-shot PID snapshot (name, RSS, state). Live CPU/memory monitoring: v1.2.", ""],
            ["Log Read & OTLP Listener", "Read the last 500 lines of a log file (redacted), or receive OpenTelemetry JSON on the local endpoint. Live tailing and Telemetry display of OTLP lines: v1.2.", "OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318"],
            ["Privacy & PII Shield", "Secrets are redacted in log reads, command output and the BYOK payload preview. Nothing is sent to a model or team tool in v1.1.", ""],
            ["Headless CI CLI (Preview)", "anexo-cli is not included in the installer yet — build it from source (tauri-app/crates/anexo-cli). Bundled CLI: v1.2.", "cargo run -p anexo-cli -- --help"],
          ].map(([t, d, snippet]) => <div key={t} className="card cap">
            <b><span className="dot" />{t}</b><p className="muted">{d}</p>
            {snippet && <div className="row tight"><code className="mono small grow">{snippet}</code>
              <button onClick={() => copy(snippet)}>Copy</button></div>}
          </div>)}
        </section>
        <AICopilot result={result} />
      </>}

      {screen === "About" && <section className="card about">
        <img src={LOGO_SRC} alt="Anexo logo" width={88} height={88} loading="lazy" decoding="async" onError={hideBrokenLogo} />
        <h2>{PRODUCT.name} <span className="pill">v{PRODUCT.version}</span></h2>
        <p className="muted">{PRODUCT.tagline}. Local-first: capture, fingerprint grouping and heuristic root-cause linking happen on this machine. Preview (v1.2): live attach, BYOK sending, delivery, PDF/.debugpack, source maps, EWMA/Drain on live logs, bundled CLI.</p>
        <div className="grid cards3">
          <div className="session-card"><b>Created by {PRODUCT.creator}</b><span className="muted">{PRODUCT.studio}</span>
            <a href={mailto}>{CONTACT.email}</a><a href={`tel:${CONTACT.mobile.replace(/\s/g, "")}`}>{CONTACT.mobile}</a></div>
          <div className="session-card"><b>This machine</b>
            <span className="muted">{isMac() ? "macOS" : /Win/.test(navigator.platform) ? "Windows" : "Linux"} · {navigator.hardwareConcurrency ?? "?"} cores</span>
            <span className="muted mono small">{inTauri() ? "Tauri desktop core attached" : "Browser preview (demo data)"}</span></div>
          <div className="session-card"><b>Stack</b>
            <span className="muted">Tauri 2 · React 19 · Rust core · Python capture sidecar · local SQLite history</span></div>
        </div>
        <div className="row">
          <button onClick={() => copy(`${PRODUCT.name} v${PRODUCT.version}\n${navigator.userAgent}\ncore: ${inTauri() ? "tauri" : "browser-preview"}`)}>Copy diagnostic info</button>
          <a className="btnlink" href="https://github.com/infy-z/anexo-debug-agent/releases" target="_blank" rel="noreferrer">Release notes</a>
          <a className="btnlink" href="https://github.com/infy-z/anexo-debug-agent/issues" target="_blank" rel="noreferrer">Report a bug</a>
        </div>
      </section>}
    </main>

    <footer className="statusbar">
      <span><span className="dot" />{inTauri() ? "Rust + Python ready" : "Browser preview — demo data"}</span>
      <span className="num">OTLP :4318</span><span className="num">MCP :4319</span>
      <span className="num">{logCount.toLocaleString()} events</span>
      <span className="muted">{modKey()}K commands · {modKey()}Enter start</span>
    </footer>

    {palette && <div className="palette-backdrop" onClick={() => setPalette(false)}>
      <div className="palette" role="dialog" aria-label="Command palette" onClick={e => e.stopPropagation()}>
        <b>Go to</b>
        {SCREENS.map(s => <button key={s} className="finding" onClick={() => { setScreen(s); setPalette(false); }}>{ICONS[s]} {s}</button>)}
        <button className="finding" onClick={() => { setPalette(false); void start(); }}>▶ Start Session ({MODES.find(m => m.id === mode)?.label})</button>
        <button className="finding" onClick={() => { setScreen("Reports"); setPalette(false); }}>▤ Start Report</button>
      </div></div>}
  </div>;
}

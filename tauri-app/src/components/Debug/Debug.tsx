import { useState } from "react";
import { parseStack } from "../../api";

/** Debugging focus: console/network errors, stack-trace parsing (source-map
 * symbolication is Preview/v1.2 — resolver is not wired), root-cause links, evidence timeline, reproduction steps,
 * audit checkpoints (breakpoints translated to human-approved actions). */
export default function Debug({ result, analysis }: { result: any; analysis: any }) {
  const [trace, setTrace] = useState("Error: checkout failed\n    at checkout (https://shop.example/app.min.js:1:4821)\n    at Object.<anonymous> (node:internal/modules/cjs:100:1)");
  const [frames, setFrames] = useState<any>(null);
  const consoleErrors: string[] = result?.browser?.console_errors ?? [];
  const network = (result?.issues ?? []).filter((i: any) => /404|broken|http|load|resource/i.test(i.message));
  const timeline = [...(result?.telemetry?.log_events ?? []),
    ...consoleErrors.map(m => ({ severity: "error", source: "console", message: m }))];
  return <section className="card"><h2>Debug — evidence, root cause, reproduction</h2>
    <h3>Console errors ({consoleErrors.length})</h3>
    {consoleErrors.map((m, i) => <div key={i} className="logline"><b className="error">console</b> {m}</div>)}
    {result?.browser?.browser_error && <pre className="code">{result.browser.browser_error}</pre>}
    {!consoleErrors.length && <p className="muted">No console errors captured. Rendered capture via Playwright/CDP in Python engine.</p>}
    <h3>Network / resource errors ({network.length})</h3>
    {network.map((i: any, n: number) => <div key={n} className="logline"><b className={i.severity}>{i.severity}</b> {i.message}</div>)}
    <h3>Root-cause DAG</h3>
    {(analysis?.causal_links ?? []).map((l: any, i: number) =>
      <div key={i} className="logline">{l.from} → {l.to}: {l.reason}</div>)}
    {!analysis?.causal_links?.length && <p className="muted">Heuristic root-cause links appear after analysis (e.g. heavy images → slow page).</p>}
    <h3>Stack trace parsing <span className="pill warn">Source maps: Preview · v1.2</span></h3>
    <p className="muted small">Frames are parsed and classified user vs runtime. Minified frames are <b>not</b> mapped back to original source yet.</p>
    <textarea rows={4} value={trace} onChange={e => setTrace(e.target.value)} />
    <button onClick={async () => setFrames(await parseStack(trace))}>Parse stack trace</button>
    {frames?.frames?.map((f: any, i: number) => <div key={i} className="logline">
      {f.is_user_code ? "● user" : "○ runtime"} {f.function} — {f.original ?? `${f.file}:${f.line}:${f.column}`}</div>)}
    <h3>Evidence timeline</h3>
    {timeline.map((e: any, i: number) => <div key={i} className="logline">{i + 1}. <b className={e.severity}>{e.severity}</b> [{e.source}] {e.message}</div>)}
    <h3>Audit checkpoints</h3>
    <p className="muted">Breakpoints translated: pause before write actions (apply_fix), approve/reject in AI Copilot. Read-only debugging never blocks.</p>
  </section>;
}

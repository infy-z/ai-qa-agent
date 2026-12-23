import { useState } from "react";
export default function Logs({ result }: { result: any }) {
  const [sev, setSev] = useState("all"); const [q, setQ] = useState("");
  const events = result?.telemetry?.log_events ?? [];
  const clusters = result?.telemetry?.clusters ?? [];
  const shown = events.filter((e: any) => (sev === "all" || e.severity === sev) &&
    e.message.toLowerCase().includes(q.toLowerCase()));
  return <section className="card"><h2>Logs — ring buffer + clustering</h2>
    <p className="muted">Latest 100,000 audit/console events in Rust ring buffer; repetitive errors grouped Drain-style. Secrets redacted.</p>
    <div className="row"><select value={sev} onChange={e => setSev(e.target.value)}>
      {["all","info","warning","error","critical"].map(s => <option key={s}>{s}</option>)}</select>
      <input placeholder="Filter logs…" value={q} onChange={e => setQ(e.target.value)} /></div>
    {shown.map((e: any, i: number) => <div key={i} className="logline"><b className={e.severity}>{e.severity}</b> [{e.source}] {e.message}</div>)}
    {clusters.length > 0 && <><h3>Clusters</h3>{clusters.map((c: any, i: number) =>
      <div key={i} className="logline">{c.count}× {c.example ?? c.fingerprint}</div>)}</>}
    {!events.length && <p className="muted">Run an audit to capture logs.</p>}</section>;
}

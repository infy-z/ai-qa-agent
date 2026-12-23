export default function Waterfall({ result }: { result: any }) {
  const items = [...(result?.pages_crawled ?? []).map((p: any) => ({ label: p.url, ms: p.load_ms ?? 0 })),
                 ...(result?.load_ms ? [{ label: "Homepage HTML", ms: result.load_ms }] : [])]
    .sort((a, b) => b.ms - a.ms);
  const max = Math.max(1, ...items.map(i => i.ms));
  return <section className="card"><h2>Slowest things — waterfall</h2>
    <p className="muted">Flame graph translated for owners: what is slow, by how much.</p>
    {items.map((i, n) => <div key={n} className="wf"><span className="wflabel">{i.label}</span>
      <div className="wfbar" style={{ width: `${Math.max(4, i.ms / max * 100)}%` }} /><b>{Math.round(i.ms)} ms</b></div>)}
    {!items.length && <p className="muted">Run an audit first.</p>}</section>;
}

export default function Performance({ result }: { result: any }) {
  const perf = result?.deep?.performance ?? {};
  const rows: [string, string][] = [
    ["Load", `${result?.load_ms ?? "—"} ms`], ["TTFB", `${result?.ttfb_ms ?? "—"} ms`],
    ["Page weight (sampled)", perf.page_weight_sampled_bytes ? `${(perf.page_weight_sampled_bytes / 1e6).toFixed(2)} MB` : "—"],
    ["Requests (est.)", String(perf.request_estimate ?? "—")], ["DOM elements", String(perf.dom_elements ?? "—")],
    ["Compression", perf.compression ?? "none detected"],
    ["Scripts / stylesheets", `${result?.deep?.scripts ?? "—"} / ${result?.deep?.stylesheets ?? "—"}`],
    ["Debug signal", "slowest things + EWMA regressions only"]];
  return <section className="card"><h2>Performance & state inspection</h2>
    <p className="muted">Variable/state view of the audited page (blueprint variable tracking, translated). EWMA regression detection runs across rechecks in Rust.</p>
    <table><tbody>{rows.map(([k, v]) => <tr key={k}><td>{k}</td><td><b>{v}</b></td></tr>)}</tbody></table></section>;
}

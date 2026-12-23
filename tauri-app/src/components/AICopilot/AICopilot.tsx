import { useEffect, useState } from "react";
import { getProviders, storeKey, previewPayload, requestTool, decideTool } from "../../api";
import type { Provider } from "../../types";

export default function AICopilot({ result }: { result: any }) {
  const [providers, setProviders] = useState<Provider[]>([]);
  const [sel, setSel] = useState(0); const [key, setKey] = useState("");
  const [preview, setPreview] = useState<any>(null); const [msg, setMsg] = useState("");
  const [tool, setTool] = useState<any>(null);
  useEffect(() => { getProviders().then(setProviders).catch(() => {}); }, []);
  const cfg = providers[sel];
  const prompt = `Analyze these website audit findings and suggest fixes:\n${JSON.stringify(result?.issues ?? [], null, 1).slice(0, 3000)}`;
  return <section className="card"><h2>AI Copilot — agentic BYOK, any model</h2>
    <p className="muted">Claude · Gemini · OpenAI · OpenRouter · Ollama/local · any OpenAI-compatible / open model.
      Offline heuristic AI works with no key. Keys go to the OS keychain only; payload is redacted and previewed before anything leaves this machine.</p>
    <div className="row"><select value={sel} onChange={e => setSel(+e.target.value)}>
      {providers.map((p, i) => <option key={i} value={i}>{p.kind} — {p.model}{p.has_key ? " ✓ key saved" : ""}</option>)}</select>
      <input type="password" placeholder="API key (stored in OS keychain)" value={key} onChange={e => setKey(e.target.value)} />
      <button disabled={!cfg || !key} onClick={async () => { await storeKey(cfg, key); setKey(""); setMsg("Key stored in OS keychain."); }}>Save key</button></div>
    {cfg && <div className="row"><input value={cfg.model} onChange={e => { const c = [...providers]; c[sel] = { ...cfg, model: e.target.value }; setProviders(c); }} />
      <input placeholder="Base URL (Ollama / OpenAI-compatible)" value={cfg.base_url ?? ""}
        onChange={e => { const c = [...providers]; c[sel] = { ...cfg, base_url: e.target.value }; setProviders(c); }} />
      <button onClick={async () => setPreview(await previewPayload(cfg, prompt))}>Preview redacted payload</button></div>}
    {preview && <pre className="code">{preview.provider} {preview.model} → {preview.endpoint}{"\n"}{preview.prompt}</pre>}
    {msg && <p className="ok">{msg}</p>}
    <h3>Tool sandbox</h3>
    <p className="muted">Read-only tools (query_logs, get_stack_trace, inspect_variable) auto-allowed.
      Write actions (apply_fix / apply_patch / set_breakpoint checkpoint) need your approval.</p>
    <div className="row"><button onClick={async () => setTool(await requestTool("apply_fix", "Apply top fix pack to site"))}>Request apply_fix</button>
      {tool && <><span>{tool.id}: {tool.state}</span>
        <button onClick={async () => setTool({ ...tool, ...(await decideTool(tool.id, true)) })}>Approve</button>
        <button onClick={async () => setTool({ ...tool, ...(await decideTool(tool.id, false)) })}>Reject</button></>}</div>
  </section>;
}

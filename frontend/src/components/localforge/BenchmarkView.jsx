import React from "react";
import { toast } from "sonner";
import { Gauge, Play, Cpu } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner } from "./primitives";
import OllamaOfflinePanel from "./OllamaOfflinePanel";

export default function BenchmarkView({ ollama, refreshOllama }) {
  const [result, setResult] = React.useState(null);
  const [history, setHistory] = React.useState([]);
  const [busy, setBusy] = React.useState(false);
  const [retrying, setRetrying] = React.useState(false);

  React.useEffect(() => { api.benchmarkHistory().then((r) => setHistory(r.results || [])).catch(() => {}); }, []);

  const run = async () => {
    setBusy(true);
    try {
      const r = await api.benchmark([]);
      setResult(r);
      if (!r.available) toast.error("Ollama offline — cannot benchmark");
      else { toast.success("Benchmark complete"); const h = await api.benchmarkHistory(); setHistory(h.results || []); }
    } catch (e) { toast.error("Benchmark failed"); }
    setBusy(false);
  };

  const retry = async () => { setRetrying(true); await refreshOllama(); setRetrying(false); };

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="lf-heading text-xl font-semibold text-slate-100">Model Benchmark</h2>
          <p className="text-sm text-slate-500">Real latency & tokens/sec on your installed models — never invented.</p>
        </div>
        <button onClick={run} disabled={busy || !ollama?.available} data-testid="run-benchmark-btn"
                className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-40" style={{ background: "var(--lf-accent)" }}>
          {busy ? <Spinner size={14} /> : <Play size={14} />} Run benchmark
        </button>
      </div>

      {!ollama?.available && (
        <div className="mb-6"><OllamaOfflinePanel endpoint={ollama?.endpoint || "http://localhost:11434"} onRetry={retry} retrying={retrying} /></div>
      )}

      {result?.results && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mb-6">
          {result.results.map((r) => (
            <Panel key={r.model} className="p-4">
              <div className="flex items-center justify-between mb-2"><span className="lf-mono text-sm text-slate-100">{r.model}</span><Badge color={r.success ? "online" : "offline"}>{r.success ? "ok" : "fail"}</Badge></div>
              {r.success ? (
                <div className="space-y-1.5">
                  <Row k="Tokens/sec" v={r.tokens_per_sec ?? "—"} />
                  <Row k="Latency" v={`${r.latency_s}s`} />
                  <Row k="Output tokens" v={r.output_tokens} />
                </div>
              ) : <div className="text-xs text-rose-400">{r.error}</div>}
            </Panel>
          ))}
        </div>
      )}

      <Overline className="mb-2">Benchmark history</Overline>
      {history.length === 0 ? <div className="text-sm text-slate-500">No benchmark runs recorded yet.</div> : (
        <Panel className="overflow-hidden">
          <table className="w-full text-sm">
            <thead><tr className="text-left text-xs text-slate-500 border-b" style={{ borderColor: "var(--lf-border)" }}>
              <th className="px-4 py-2 font-medium">Model</th><th className="px-4 py-2 font-medium">Task</th><th className="px-4 py-2 font-medium">Latency</th><th className="px-4 py-2 font-medium">Tokens/s</th><th className="px-4 py-2 font-medium">Tokens</th>
            </tr></thead>
            <tbody>
              {history.map((h, i) => (
                <tr key={i} className="border-b lf-mono text-xs" style={{ borderColor: "var(--lf-border)" }}>
                  <td className="px-4 py-2 text-slate-200">{h.model}</td><td className="px-4 py-2 text-slate-500">{h.task}</td>
                  <td className="px-4 py-2 text-slate-300">{h.latency_ms ? `${Math.round(h.latency_ms)}ms` : "—"}</td>
                  <td className="px-4 py-2 text-slate-300">{h.tokens_per_sec ?? "—"}</td><td className="px-4 py-2 text-slate-300">{h.tokens ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      )}
    </div>
  );
}

const Row = ({ k, v }) => (
  <div className="flex justify-between text-xs"><span className="text-slate-500">{k}</span><span className="lf-mono text-slate-200">{v}</span></div>
);

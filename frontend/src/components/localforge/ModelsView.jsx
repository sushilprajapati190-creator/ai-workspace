import React from "react";
import { toast } from "sonner";
import { RefreshCw, Cpu, HardDrive, Eye, Zap, Brain, Code2 } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, StatusDot, Overline, Empty } from "./primitives";
import OllamaOfflinePanel from "./OllamaOfflinePanel";

const ROUTING = [
  { bucket: "Fast / simple", model: "qwen3:4b", icon: Zap, color: "#10B981", ex: "rename, CSS tweak, explain code" },
  { bucket: "Normal coding (default)", model: "qwen2.5-coder:7b", icon: Code2, color: "#6366F1", ex: "React, FastAPI, CRUD, auth" },
  { bucket: "Reasoning", model: "deepseek-r1:7b", icon: Brain, color: "#8B5CF6", ex: "architecture, root-cause debugging" },
  { bucket: "Complex coding", model: "qwen2.5-coder:14b", icon: Code2, color: "#06B6D4", ex: "large refactors, complex features" },
  { bucket: "Very complex", model: "deepseek-coder-v2:16b", icon: Cpu, color: "#F59E0B", ex: "production-grade engineering" },
];

export default function ModelsView({ ollama, refreshOllama }) {
  const [retrying, setRetrying] = React.useState(false);

  const retry = async () => {
    setRetrying(true);
    await refreshOllama();
    setRetrying(false);
    toast(ollama?.available ? "Connected" : "Still offline");
  };

  if (!ollama?.available) {
    return (
      <div className="flex-1 overflow-y-auto lf-scroll p-6 flex items-start justify-center">
        <div className="w-full pt-8">
          <OllamaOfflinePanel endpoint={ollama?.endpoint || "http://localhost:11434"} onRetry={retry} retrying={retrying} />
          <div className="max-w-2xl mx-auto mt-6">
            <Overline className="mb-2">Routing strategy (activates when models are installed)</Overline>
            <RoutingGrid available={[]} />
          </div>
        </div>
      </div>
    );
  }

  const models = ollama.models || [];
  const available = models.map((m) => m.name);

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="lf-heading text-xl font-semibold text-slate-100">Model Registry</h2>
          <p className="text-sm text-slate-500">Ollama {ollama.version} · {models.length} models · {ollama.endpoint}</p>
        </div>
        <button onClick={retry} data-testid="models-refresh" className="inline-flex items-center gap-2 h-8 px-3 rounded-md text-sm text-slate-300 border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3 mb-6">
        {models.map((m) => (
          <Panel key={m.name} className="p-4" data-testid={`model-card-${m.name}`}>
            <div className="flex items-start justify-between">
              <div className="lf-mono text-sm text-slate-100 font-medium">{m.name}</div>
              <StatusDot color="online" />
            </div>
            <div className="text-xs text-slate-500 mt-1">{m.parameter_size || "?"} · {m.quantization || "?"} · {m.size_gb ? `${m.size_gb} GB` : "?"}</div>
            <div className="flex flex-wrap gap-1 mt-3">
              {m.capabilities?.coding && <Badge color="indigo"><Code2 size={11} />coding</Badge>}
              {m.capabilities?.reasoning && <Badge color="violet"><Brain size={11} />reasoning</Badge>}
              {m.capabilities?.vision ? <Badge color="cyan"><Eye size={11} />vision</Badge>
                : <Badge color="slate"><Eye size={11} />no vision</Badge>}
            </div>
          </Panel>
        ))}
      </div>

      {ollama.running?.length > 0 && (
        <div className="mb-6">
          <Overline className="mb-2">Loaded in memory</Overline>
          <div className="flex flex-wrap gap-2">
            {ollama.running.map((r) => <Badge key={r.name} color="amber"><HardDrive size={11} />{r.name}</Badge>)}
          </div>
        </div>
      )}

      <Overline className="mb-2">Smart routing strategy</Overline>
      <RoutingGrid available={available} />
    </div>
  );
}

function RoutingGrid({ available }) {
  return (
    <div className="space-y-2">
      {ROUTING.map((r) => {
        const installed = available.includes(r.model);
        return (
          <Panel key={r.bucket} className="p-3 flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ background: `${r.color}1f` }}>
              <r.icon size={15} style={{ color: r.color }} />
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-sm text-slate-200">{r.bucket}</div>
              <div className="text-xs text-slate-500 truncate">{r.ex}</div>
            </div>
            <div className="text-right">
              <div className="lf-mono text-xs text-slate-300">{r.model}</div>
              <Badge color={installed ? "online" : "slate"}>{installed ? "installed" : "not installed"}</Badge>
            </div>
          </Panel>
        );
      })}
    </div>
  );
}

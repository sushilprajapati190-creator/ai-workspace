import React from "react";
import { toast } from "sonner";
import { Cpu, Copy, RefreshCw, ExternalLink, Check } from "lucide-react";
import { Panel, Badge, StatusDot, Spinner, cx } from "./primitives";

const CMDS = [
  { label: "Start the Ollama server", cmd: "ollama serve" },
  { label: "Pull the default coding model", cmd: "ollama pull qwen2.5-coder:7b" },
  { label: "Pull the fast model", cmd: "ollama pull qwen3:4b" },
];

function CopyRow({ label, cmd }) {
  const [done, setDone] = React.useState(false);
  const copy = () => {
    navigator.clipboard?.writeText(cmd);
    setDone(true); setTimeout(() => setDone(false), 1400);
    toast.success("Copied to clipboard");
  };
  return (
    <div>
      <div className="text-xs text-slate-500 mb-1">{label}</div>
      <div className="flex items-center justify-between rounded-md px-3 py-2 border"
           style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
        <code className="lf-mono text-[13px] text-emerald-400">$ {cmd}</code>
        <button onClick={copy} data-testid={`copy-${cmd.split(" ")[1]}`}
                className="text-slate-500 hover:text-slate-200 shrink-0 ml-3">
          {done ? <Check size={14} className="text-emerald-400" /> : <Copy size={14} />}
        </button>
      </div>
    </div>
  );
}

export default function OllamaOfflinePanel({ endpoint, onRetry, retrying }) {
  return (
    <div className="max-w-2xl w-full mx-auto lf-fade-up">
      <Panel className="p-6">
        <div className="flex items-start gap-4">
          <div className="w-11 h-11 rounded-xl flex items-center justify-center shrink-0"
               style={{ background: "#EF44441f", border: "1px solid #EF444433" }}>
            <Cpu size={20} className="text-rose-400" />
          </div>
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <h2 className="lf-heading text-lg font-semibold text-slate-100">Ollama runtime is offline</h2>
              <Badge color="offline" data-testid="ollama-offline-badge"><StatusDot color="offline" pulse />Offline</Badge>
            </div>
            <p className="text-sm text-slate-400 mt-1.5 leading-relaxed">
              LocalForge could not reach the local AI runtime at{" "}
              <code className="lf-mono text-rose-300">{endpoint}</code>. Core AI features
              (code generation, build, tests) need a running Ollama server. Everything else
              — requirements, planning, inspection, audits — keeps working.
            </p>
          </div>
        </div>

        <div className="mt-5 space-y-3">
          {CMDS.map((c) => <CopyRow key={c.cmd} {...c} />)}
        </div>

        <div className="flex items-center gap-2 mt-6">
          <button data-testid="ollama-retry-button" onClick={onRetry} disabled={retrying}
                  className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-60 transition-colors duration-150"
                  style={{ background: "var(--lf-accent)" }}>
            {retrying ? <Spinner size={14} /> : <RefreshCw size={14} />} Retry connection
          </button>
          <a href="https://ollama.com/download" target="_blank" rel="noreferrer"
             data-testid="ollama-docs-link"
             className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm text-slate-300 border hover:bg-white/5 transition-colors duration-150"
             style={{ borderColor: "var(--lf-border)" }}>
            <ExternalLink size={14} /> Install Ollama
          </a>
        </div>
      </Panel>
      <p className="text-center text-xs text-slate-600 mt-3 lf-mono">
        Detected automatically at startup · never fakes AI responses
      </p>
    </div>
  );
}

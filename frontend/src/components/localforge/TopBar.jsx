import React from "react";
import { Command, Settings, GitBranch, Cpu, ChevronDown, Hammer } from "lucide-react";
import { Badge, StatusDot, cx } from "./primitives";

const MODES = [
  { id: "FAST", label: "Fast", hint: "qwen3:4b" },
  { id: "BALANCED", label: "Balanced", hint: "qwen2.5-coder:7b" },
  { id: "SMART", label: "Smart", hint: "deepseek-r1:7b" },
  { id: "PRODUCTION", label: "Production", hint: "deepseek-coder-v2:16b" },
];

export default function TopBar({ ollama, projects, activeProject, onSelectProject, mode, setMode, agentBusy, onOpenPalette, gitBranch, onRefreshProjects }) {
  const [pOpen, setPOpen] = React.useState(false);
  const [mOpen, setMOpen] = React.useState(false);
  const online = ollama?.available;

  const toggleProjects = () => {
    setPOpen((v) => {
      if (!v && onRefreshProjects) onRefreshProjects();
      return !v;
    });
  };

  return (
    <div className="h-12 flex items-center justify-between px-3 border-b shrink-0 z-30"
         style={{ background: "var(--lf-sidebar)", borderColor: "var(--lf-border)" }}>
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 pr-3 mr-1 border-r" style={{ borderColor: "var(--lf-border)" }}>
          <div className="w-7 h-7 rounded-lg flex items-center justify-center"
               style={{ background: "linear-gradient(135deg,#6366F1,#8B5CF6)" }}>
            <Hammer size={15} className="text-white" />
          </div>
          <div className="lf-heading font-bold text-[15px] text-slate-100 tracking-tight">LocalForge<span className="text-indigo-400"> AI</span></div>
        </div>

        {/* Project selector */}
        <div className="relative">
          <button data-testid="project-selector" onClick={toggleProjects}
                  className="flex items-center gap-2 h-8 px-2.5 rounded-md text-sm text-slate-300 hover:bg-white/5 transition-colors duration-150">
            <span className="text-slate-500 text-xs">Project:</span>
            <span className="font-medium text-slate-200">{activeProject?.name || "None"}</span>
            <ChevronDown size={14} className="text-slate-500" />
          </button>
          {pOpen && (
            <div className="absolute top-9 left-0 w-64 rounded-lg border p-1.5 z-50 lf-fade-up"
                 style={{ background: "var(--lf-panel)", borderColor: "var(--lf-border-active)" }}>
              {projects.length === 0 && <div className="px-2 py-2 text-xs text-slate-500">No projects yet</div>}
              {projects.map((p) => (
                <button key={p.id} data-testid={`project-option-${p.id}`}
                        onClick={() => { onSelectProject(p); setPOpen(false); }}
                        className="w-full flex flex-col items-start px-2.5 py-1.5 rounded-md hover:bg-white/5 text-left">
                  <span className="text-sm text-slate-200">{p.name}</span>
                  <span className="text-[11px] text-slate-500 lf-mono">{p.language || "?"} · {p.framework || "—"}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Mode selector */}
        <div className="relative">
          <button data-testid="build-mode-select" onClick={() => setMOpen((v) => !v)}
                  className="flex items-center gap-1.5 h-8 px-2.5 rounded-md text-sm hover:bg-white/5 transition-colors duration-150">
            <span className="w-1.5 h-1.5 rounded-full" style={{ background: "var(--lf-accent)" }} />
            <span className="text-slate-200 font-medium">{MODES.find((m) => m.id === mode)?.label}</span>
            <ChevronDown size={14} className="text-slate-500" />
          </button>
          {mOpen && (
            <div className="absolute top-9 left-0 w-56 rounded-lg border p-1.5 z-50 lf-fade-up"
                 style={{ background: "var(--lf-panel)", borderColor: "var(--lf-border-active)" }}>
              {MODES.map((m) => (
                <button key={m.id} data-testid={`mode-${m.id}`} onClick={() => { setMode(m.id); setMOpen(false); }}
                        className={cx("w-full flex items-center justify-between px-2.5 py-1.5 rounded-md hover:bg-white/5 text-left",
                          mode === m.id && "bg-white/5")}>
                  <span className="text-sm text-slate-200">{m.label}</span>
                  <span className="text-[10px] text-slate-500 lf-mono">{m.hint}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button data-testid="command-palette-trigger" onClick={onOpenPalette}
                className="flex items-center gap-2 h-8 px-2.5 rounded-md text-xs text-slate-400 hover:bg-white/5 border transition-colors duration-150"
                style={{ borderColor: "var(--lf-border)" }}>
          <Command size={13} /> <span className="lf-mono">⌘K</span>
        </button>
        <Badge color={agentBusy ? "amber" : "slate"} data-testid="agent-status-badge">
          <StatusDot color={agentBusy ? "amber" : "slate"} pulse={agentBusy} />
          {agentBusy ? "Agent running" : "Agent idle"}
        </Badge>
        <Badge color="slate"><GitBranch size={12} />{gitBranch || "no-git"}</Badge>
        <Badge color={online ? "online" : "offline"} data-testid="ollama-status-badge">
          <StatusDot color={online ? "online" : "offline"} pulse={!online} />
          <Cpu size={12} />
          {online ? `Ollama ${ollama.version || "on"} · ${ollama.model_count} models` : "Ollama Offline"}
        </Badge>
        <button data-testid="settings-topbar" className="w-8 h-8 flex items-center justify-center rounded-md text-slate-500 hover:text-slate-200 hover:bg-white/5">
          <Settings size={16} />
        </button>
      </div>
    </div>
  );
}

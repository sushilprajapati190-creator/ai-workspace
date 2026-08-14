import React from "react";
import { Cpu, MemoryStick, Zap, Server, Activity } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, cx } from "./primitives";

function Bar({ pct, color }) {
  return (
    <div className="h-1.5 rounded-full overflow-hidden" style={{ background: "var(--lf-hover)" }}>
      <div className="h-full rounded-full transition-all duration-500" style={{ width: `${Math.min(100, pct)}%`, background: color }} />
    </div>
  );
}

function Metric({ icon: Icon, label, value, unit, pct, color, sub }) {
  return (
    <Panel className="p-4" data-testid={`metric-${label}`}>
      <div className="flex items-center gap-2 mb-3">
        <Icon size={15} style={{ color }} />
        <Overline>{label}</Overline>
      </div>
      <div className="flex items-baseline gap-1">
        <span className="lf-heading text-2xl font-bold text-slate-100 lf-mono">{value}</span>
        <span className="text-sm text-slate-500">{unit}</span>
      </div>
      {pct != null && <div className="mt-3"><Bar pct={pct} color={color} /></div>}
      {sub && <div className="text-xs text-slate-500 mt-2">{sub}</div>}
    </Panel>
  );
}

export default function MetricsView({ ollama }) {
  const [m, setM] = React.useState(null);
  React.useEffect(() => {
    let alive = true;
    const tick = async () => { try { const d = await api.metrics(); if (alive) setM(d); } catch (_) {} };
    tick();
    const id = setInterval(tick, 2500);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const gpu = m?.gpu;
  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="mb-4">
        <h2 className="lf-heading text-xl font-semibold text-slate-100">Local Performance Dashboard</h2>
        <p className="text-sm text-slate-500">Live system telemetry — measured, not simulated. Refreshes every 2.5s.</p>
      </div>

      {!m && <div className="text-slate-500 text-sm">Loading telemetry…</div>}
      {m && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mb-4">
            <Metric icon={Cpu} label="CPU" value={m.cpu.percent} unit="%" pct={m.cpu.percent} color="#6366F1"
                    sub={`${m.cpu.cores_physical} physical · ${m.cpu.cores_logical} logical cores`} />
            <Metric icon={MemoryStick} label="RAM" value={m.ram.used_gb} unit={`/ ${m.ram.total_gb} GB`} pct={m.ram.percent} color="#8B5CF6"
                    sub={`${m.ram.available_gb} GB available`} />
            <Panel className="p-4">
              <div className="flex items-center gap-2 mb-3"><Activity size={15} className="text-cyan-400" /><Overline>Memory pressure</Overline></div>
              <Badge color={m.memory_pressure === "high" ? "offline" : m.memory_pressure === "medium" ? "amber" : "online"} className="!text-sm">{m.memory_pressure}</Badge>
              <div className="text-xs text-slate-500 mt-3">Under high pressure LocalForge prefers smaller models, reduces context and avoids parallel large-model runs.</div>
            </Panel>
          </div>

          <Overline className="mb-2">GPU / VRAM (RTX 3060 target)</Overline>
          {gpu?.available ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {gpu.gpus.map((g, i) => (
                <Panel key={i} className="p-4">
                  <div className="flex items-center gap-2 mb-3"><Server size={15} className="text-emerald-400" /><span className="text-sm text-slate-200">{g.name}</span></div>
                  <div className="space-y-3">
                    <div><div className="flex justify-between text-xs mb-1"><span className="text-slate-500">GPU util</span><span className="lf-mono text-slate-300">{g.utilization_pct}%</span></div><Bar pct={g.utilization_pct} color="#10B981" /></div>
                    <div><div className="flex justify-between text-xs mb-1"><span className="text-slate-500">VRAM</span><span className="lf-mono text-slate-300">{Math.round(g.vram_used_mb)}/{Math.round(g.vram_total_mb)} MB</span></div><Bar pct={g.vram_pct} color="#06B6D4" /></div>
                    <div className="text-xs text-slate-500">Temp {g.temperature_c}°C</div>
                  </div>
                </Panel>
              ))}
            </div>
          ) : (
            <Panel className="p-4 flex items-center gap-3">
              <Server size={16} className="text-slate-500" />
              <div className="text-sm text-slate-400">{gpu?.reason || "No GPU detected"}</div>
            </Panel>
          )}

          <Overline className="mb-2 mt-5">AI runtime</Overline>
          <Panel className="p-4 flex items-center gap-3">
            <Zap size={16} className={ollama?.available ? "text-emerald-400" : "text-rose-400"} />
            <div className="text-sm text-slate-300">
              {ollama?.available ? `Ollama ${ollama.version} online · ${ollama.model_count} models · ${ollama.running?.length || 0} loaded` : "Ollama offline — tokens/sec metrics appear once a model runs a generation."}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}

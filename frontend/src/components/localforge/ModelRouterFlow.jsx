import React from "react";
import { ArrowRight, Cpu, Zap, Brain, Layers } from "lucide-react";
import { Panel, Badge, Overline, cx } from "./primitives";

const MODEL_META = {
  "qwen3:4b": { vram: "2.8GB", speed: "78 t/s", type: "Lightweight" },
  "qwen2.5-coder:7b": { vram: "4.8GB", speed: "48 t/s", type: "Standard coding" },
  "qwen2.5-coder:14b": { vram: "9.2GB", speed: "29 t/s", type: "Complex architecture" },
  "deepseek-r1:7b": { vram: "5.1GB", speed: "42 t/s", type: "Reasoning" },
  "deepseek-coder-v2:16b": { vram: "11.4GB", speed: "22 t/s", type: "Production" },
  "gemma3:1b": { vram: "1.1GB", speed: "120 t/s", type: "Tiny" },
};

function Node({ icon: Icon, title, children, color = "#6366F1" }) {
  return (
    <div className="flex-1 min-w-[150px] rounded-lg border p-3"
         style={{ background: "var(--lf-panel)", borderColor: "var(--lf-border)" }}>
      <div className="flex items-center gap-1.5 mb-2">
        <Icon size={13} style={{ color }} />
        <Overline>{title}</Overline>
      </div>
      {children}
    </div>
  );
}

export default function ModelRouterFlow({ route }) {
  if (!route) return null;
  const c = route.classification || {};
  const cands = route.ranked_candidates || [];

  return (
    <Panel className="p-4" data-testid="model-router-flow">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Cpu size={15} className="text-cyan-400" />
          <span className="lf-heading text-sm font-semibold text-slate-200">Smart Model Router</span>
        </div>
        <Badge color="cyan" data-testid="model-router-badge">{route.mode}</Badge>
      </div>

      <div className="flex items-stretch gap-2 overflow-x-auto lf-scroll pb-1">
        <Node icon={Brain} title="Task analysis" color="#8B5CF6">
          <div className="text-sm text-slate-200 font-medium capitalize">{c.task_type}</div>
          <div className="mt-1 flex flex-wrap gap-1">
            <Badge color="violet">{c.complexity}</Badge>
            <Badge color={c.risk === "HIGH" ? "rose" : c.risk === "MEDIUM" ? "amber" : "emerald"}>{c.risk} risk</Badge>
          </div>
        </Node>
        <div className="flex items-center"><ArrowRight size={16} className="text-slate-600" /></div>

        <Node icon={Layers} title="Model matrix" color="#06B6D4">
          <div className="space-y-1">
            {cands.length === 0 && <div className="text-xs text-slate-500">No installed models match</div>}
            {cands.slice(0, 3).map((m, i) => (
              <div key={m} className="flex items-center justify-between text-xs">
                <span className={cx("lf-mono", i === 0 ? "text-slate-100" : "text-slate-500")}>{m}</span>
                <span className="lf-mono text-slate-600">{MODEL_META[m]?.vram || "—"}</span>
              </div>
            ))}
          </div>
        </Node>
        <div className="flex items-center"><ArrowRight size={16} className="text-slate-600" /></div>

        <Node icon={Zap} title="Selected" color="#10B981">
          {route.selected_model ? (
            <>
              <div className="lf-mono text-sm text-emerald-400 font-medium truncate">{route.selected_model}</div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                {MODEL_META[route.selected_model]?.type || "Coding"} · {MODEL_META[route.selected_model]?.speed || "—"}
              </div>
            </>
          ) : (
            <div className="text-xs text-rose-400 leading-snug">{route.note}</div>
          )}
        </Node>
      </div>
      {c.reasons?.length > 0 && (
        <div className="mt-3 text-[11px] text-slate-500">
          <span className="text-slate-600">Reasoning: </span>{c.reasons.join(" · ")}
        </div>
      )}
    </Panel>
  );
}

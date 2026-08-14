import React from "react";
import { Check, X, ChevronRight, MinusCircle, AlertTriangle, Loader } from "lucide-react";
import { Spinner, cx } from "./primitives";

const STATUS_ICON = {
  done: { icon: Check, color: "#10B981" },
  running: { icon: Loader, color: "#F59E0B" },
  blocked: { icon: X, color: "#EF4444" },
  error: { icon: X, color: "#EF4444" },
  skipped: { icon: MinusCircle, color: "#6B7280" },
  warning: { icon: AlertTriangle, color: "#F59E0B" },
};

function DetailBlock({ detail }) {
  const entries = Object.entries(detail || {});
  if (entries.length === 0) return null;
  return (
    <div className="mt-2 ml-8 rounded-md border p-2.5 space-y-1.5 lf-fade-up"
         style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
      {entries.map(([k, v]) => (
        <div key={k} className="flex gap-2 text-xs">
          <span className="text-slate-500 lf-mono shrink-0 min-w-[90px]">{k}</span>
          <span className="text-slate-300 break-words">
            {Array.isArray(v)
              ? (typeof v[0] === "object" ? `${v.length} items` : v.join(", ") || "—")
              : typeof v === "object" && v !== null
                ? JSON.stringify(v).slice(0, 240)
                : String(v)}
          </span>
        </div>
      ))}
    </div>
  );
}

export default function AgentTimeline({ events, busy }) {
  const [open, setOpen] = React.useState({});
  // collapse the running/paired events: only show "leaf" state per stage.
  const merged = React.useMemo(() => {
    const map = new Map();
    for (const e of events) {
      const key = `${e.type}`;
      const prev = map.get(key);
      if (!prev || e.seq > prev.seq) map.set(key, e);
    }
    return Array.from(map.values()).sort((a, b) => a.seq - b.seq);
  }, [events]);

  if (merged.length === 0) return null;

  return (
    <div className="space-y-1" data-testid="agent-timeline">
      {merged.map((e) => {
        const st = STATUS_ICON[e.status] || STATUS_ICON.skipped;
        const Icon = st.icon;
        const hasDetail = e.detail && Object.keys(e.detail).length > 0;
        const isOpen = open[e.seq];
        return (
          <div key={e.seq} className="lf-fade-up">
            <button onClick={() => hasDetail && setOpen((o) => ({ ...o, [e.seq]: !o[e.seq] }))}
                    data-testid={`agent-step-${e.type}`}
                    className={cx("w-full flex items-center gap-3 px-2 py-1.5 rounded-md text-left transition-colors duration-150",
                      hasDetail && "hover:bg-white/5")}>
              <span className="w-5 h-5 rounded-full flex items-center justify-center shrink-0"
                    style={{ background: `${st.color}1f` }}>
                {e.status === "running"
                  ? <Spinner size={12} />
                  : <Icon size={12} style={{ color: st.color }} />}
              </span>
              <span className={cx("text-sm flex-1", e.status === "running" ? "text-amber-300" : "text-slate-200")}>
                {e.title}
              </span>
              {e.status !== "done" && e.status !== "running" && (
                <span className="text-[10px] uppercase tracking-wide lf-mono" style={{ color: st.color }}>{e.status}</span>
              )}
              {hasDetail && <ChevronRight size={14} className={cx("text-slate-600 transition-transform duration-150", isOpen && "rotate-90")} />}
            </button>
            {isOpen && <DetailBlock detail={e.detail} />}
          </div>
        );
      })}
    </div>
  );
}

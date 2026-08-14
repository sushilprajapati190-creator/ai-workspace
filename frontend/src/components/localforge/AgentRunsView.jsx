import React from "react";
import { Bot, Clock } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty } from "./primitives";

export default function AgentRunsView({ onOpenRun }) {
  const [runs, setRuns] = React.useState([]);
  React.useEffect(() => { api.agentRuns().then((r) => setRuns(r.runs || [])).catch(() => {}); }, []);

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <h2 className="lf-heading text-xl font-semibold text-slate-100 mb-1">Agent Runs</h2>
      <p className="text-sm text-slate-500 mb-4">History of autonomous workflow executions.</p>
      {runs.length === 0 ? <Empty icon={Bot} title="No agent runs yet" sub="Head to Forge and describe something to build — every run is recorded here with its full event trace." />
        : (
          <div className="space-y-2">
            {runs.map((r) => (
              <Panel key={r.id} className="p-3.5 flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" style={{ background: "var(--lf-panel)" }}><Bot size={16} className="text-indigo-400" /></div>
                <div className="flex-1 min-w-0">
                  <div className="text-sm text-slate-200 truncate">{r.request}</div>
                  <div className="flex items-center gap-2 mt-1 text-[11px] text-slate-500">
                    <Clock size={11} /> {new Date(r.created_at).toLocaleString()}
                  </div>
                </div>
                <Badge color="indigo">{r.mode}</Badge>
                <Badge color="cyan">{r.model || "no model"}</Badge>
                <Badge color={r.status === "completed" ? "online" : "amber"}>{r.status}</Badge>
              </Panel>
            ))}
          </div>
        )}
    </div>
  );
}

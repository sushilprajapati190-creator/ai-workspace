import React from "react";
import { GitBranch, RefreshCw, GitCommit, FileDiff } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty } from "./primitives";

export default function GitView({ activeProject }) {
  const cwd = activeProject?.path || ".";
  const [status, setStatus] = React.useState(null);
  const [log, setLog] = React.useState([]);
  const [diff, setDiff] = React.useState("");

  const load = React.useCallback(async () => {
    try {
      const [s, l, d] = await Promise.all([api.gitStatus(cwd), api.gitLog(cwd), api.gitDiff(cwd)]);
      setStatus(s); setLog(l.log || []); setDiff(d.diff || "");
    } catch (_) {}
  }, [cwd]);
  React.useEffect(() => { load(); }, [load]);

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="lf-heading text-xl font-semibold text-slate-100">Git</h2>
          <p className="text-sm text-slate-500 lf-mono">{cwd}</p>
        </div>
        <button onClick={load} data-testid="git-refresh" className="inline-flex items-center gap-2 h-8 px-3 rounded-md text-sm text-slate-300 border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}><RefreshCw size={14} /> Refresh</button>
      </div>

      {status?.is_repo === false ? (
        <Empty icon={GitBranch} title="Not a git repository" sub={status.error || "This workspace path is not under git version control."} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          <Panel className="p-4">
            <div className="flex items-center gap-2 mb-3"><GitBranch size={15} className="text-indigo-400" /><Overline>Status</Overline>{status?.branch && <Badge color="cyan">{status.branch}</Badge>}{status?.dirty ? <Badge color="amber">dirty</Badge> : <Badge color="online">clean</Badge>}</div>
            <div className="space-y-1 max-h-64 overflow-y-auto lf-scroll">
              {status?.changes?.length === 0 && <div className="text-sm text-emerald-400">Working tree clean ✓</div>}
              {status?.changes?.map((c, i) => (
                <div key={i} className="flex items-center gap-2 text-xs"><Badge color="amber">{c.status}</Badge><span className="lf-mono text-slate-400 truncate">{c.file}</span></div>
              ))}
            </div>
          </Panel>

          <Panel className="p-4">
            <div className="flex items-center gap-2 mb-3"><GitCommit size={15} className="text-emerald-400" /><Overline>Recent commits</Overline></div>
            <div className="space-y-1 max-h-64 overflow-y-auto lf-scroll">
              {log.length === 0 && <div className="text-sm text-slate-500">No commits</div>}
              {log.map((l, i) => <div key={i} className="text-xs lf-mono text-slate-400 truncate">{l}</div>)}
            </div>
          </Panel>

          <Panel className="p-4 lg:col-span-2">
            <div className="flex items-center gap-2 mb-3"><FileDiff size={15} className="text-cyan-400" /><Overline>Diff</Overline></div>
            {diff ? <pre className="text-[11px] lf-mono whitespace-pre-wrap max-h-80 overflow-y-auto lf-scroll leading-5">{diff.split("\n").map((ln, i) => (
              <div key={i} style={{ color: ln.startsWith("+") && !ln.startsWith("+++") ? "#10B981" : ln.startsWith("-") && !ln.startsWith("---") ? "#EF4444" : ln.startsWith("@@") ? "#06B6D4" : "#6B7280" }}>{ln}</div>
            ))}</pre> : <div className="text-sm text-slate-500">No unstaged changes.</div>}
          </Panel>
        </div>
      )}
    </div>
  );
}

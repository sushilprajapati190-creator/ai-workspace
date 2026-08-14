import React from "react";
import { toast } from "sonner";
import { Wrench, Play, History, RotateCcw, Sparkles, ShieldCheck, Check, X, AlertTriangle } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner, ScoreRing, cx } from "./primitives";
import ReviewGate from "./ReviewGate";

const SEV = { CRITICAL: "rose", HIGH: "amber", MEDIUM: "amber", LOW: "cyan" };

export default function BuildHealView({ activeProject }) {
  const [command, setCommand] = React.useState("");
  const [heal, setHeal] = React.useState(null);
  const [healing, setHealing] = React.useState(false);
  const [checkpoints, setCheckpoints] = React.useState([]);
  const [improve, setImprove] = React.useState(null);
  const [analyzing, setAnalyzing] = React.useState(false);
  const [applying, setApplying] = React.useState(false);
  const [gateCheckpoint, setGateCheckpoint] = React.useState(null);

  const loadCp = React.useCallback(async () => {
    if (!activeProject) return;
    try { const r = await api.checkpoints(activeProject.id); setCheckpoints(r.checkpoints || []); } catch (_) {}
  }, [activeProject]);

  React.useEffect(() => {
    if (!activeProject) return;
    api.buildCommand(activeProject.id).then((r) => setCommand(r.command)).catch(() => {});
    loadCp();
  }, [activeProject, loadCp]);

  if (!activeProject) return <Empty icon={Wrench} title="No project selected" sub="Activate a project to run self-healing builds, manage checkpoints and one-click improvements." />;

  const runHeal = async () => {
    setHealing(true); setHeal(null);
    try { const r = await api.heal(activeProject.id, command || null); setHeal(r); toast(r.final); }
    catch (e) { toast.error("Heal failed"); }
    setHealing(false);
  };

  const makeCheckpoint = async () => {
    try { const r = await api.createCheckpoint(activeProject.id, "manual"); toast.success(`Checkpoint · ${r.files_captured} files`); loadCp(); }
    catch (_) { toast.error("Checkpoint failed"); }
  };

  const doRollback = async (cid) => {
    try { const r = await api.rollback(activeProject.id, cid); if (r.error) return toast.error(r.error); toast.success(`Rolled back · ${r.restored} files restored`); }
    catch (_) { toast.error("Rollback failed"); }
  };

  const analyze = async () => {
    setAnalyzing(true);
    try { const r = await api.improveAnalyze(activeProject.id); setImprove(r); }
    catch (_) { toast.error("Analyze failed"); }
    setAnalyzing(false);
  };

  const applyFixes = async () => {
    setApplying(true);
    try {
      const r = await api.improveApply(activeProject.id);
      toast.success(`Removed ${r.console_statements_removed} stray logs · checkpoint saved`);
      setGateCheckpoint(r.checkpoint_id);
      loadCp(); analyze();
    } catch (_) { toast.error("Apply failed"); }
    setApplying(false);
  };

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6 space-y-5">
      <div>
        <h2 className="lf-heading text-xl font-semibold text-slate-100">Self-Heal & Ops — {activeProject.name}</h2>
        <p className="text-sm text-slate-500 lf-mono">{activeProject.path}</p>
      </div>

      {/* Self-healing build */}
      <Panel className="p-4" data-testid="selfheal-panel">
        <div className="flex items-center gap-2 mb-3"><Wrench size={15} className="text-indigo-400" /><span className="lf-heading text-sm font-semibold text-slate-200">Self-Healing Build</span></div>
        <div className="flex flex-col sm:flex-row gap-2 mb-3">
          <input value={command} onChange={(e) => setCommand(e.target.value)} data-testid="heal-command-input"
                 className="flex-1 h-9 px-3 rounded-md bg-transparent border outline-none text-sm text-slate-100 lf-mono focus:border-indigo-500/50" style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }} />
          <button onClick={runHeal} disabled={healing} data-testid="run-heal-btn"
                  className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-60 shrink-0" style={{ background: "var(--lf-accent)" }}>
            {healing ? <Spinner size={14} /> : <Play size={14} />} Run & Heal
          </button>
        </div>
        <p className="text-xs text-slate-600 mb-2">Runs the real build, classifies failures, checks debug memory, and (with Ollama) generates fixes — up to 5 attempts.</p>
        {heal && (
          <div className="mt-2">
            <div className="flex items-center gap-2 mb-2">
              <Badge color={heal.status === "passed" || heal.status === "healed" ? "online" : heal.status === "blocked" ? "amber" : "rose"}>{heal.status}</Badge>
              <span className="text-xs text-slate-400">{heal.final}</span>
            </div>
            <div className="space-y-1.5">
              {heal.attempts?.map((a) => (
                <div key={a.attempt} className="rounded-md border p-2.5" style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
                  <div className="flex items-center gap-2 text-xs">
                    <Badge color="slate">attempt {a.attempt}</Badge>
                    {a.exit_code === 0 ? <Badge color="online"><Check size={11} />passed</Badge> : <Badge color="rose">{a.error_class}</Badge>}
                  </div>
                  {a.output && <pre className="text-[11px] text-slate-500 lf-mono whitespace-pre-wrap mt-1.5 max-h-32 overflow-y-auto lf-scroll">{a.output}</pre>}
                  {a.patched_files?.length > 0 && (
                    <div className="text-xs text-emerald-300 mt-1.5"><span className="text-slate-500">Patched: </span>{a.patched_files.join(", ")}</div>
                  )}
                  {a.blocked_files?.length > 0 && (
                    <div className="text-xs text-amber-300 mt-1"><span className="text-slate-500">Needs approval: </span>{a.blocked_files.map((b) => b.path).join(", ")}</div>
                  )}
                  {a.fix_suggested && <div className="text-xs text-emerald-300 mt-1.5"><span className="text-slate-500">Fix ({a.model}): </span>{a.fix_suggested}</div>}
                </div>
              ))}
            </div>
          </div>
        )}
        {heal?.checkpoint_id && <ReviewGate project={activeProject} checkpointId={heal.checkpoint_id} label="Review auto-patch" onResolved={() => loadCp()} />}
      </Panel>

      {/* One-click improve */}
      <Panel className="p-4" data-testid="improve-panel">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2"><Sparkles size={15} className="text-violet-400" /><span className="lf-heading text-sm font-semibold text-slate-200">Improve Project</span></div>
          <div className="flex items-center gap-2">
            <button onClick={analyze} disabled={analyzing} data-testid="improve-analyze-btn" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-sm text-slate-200 border hover:bg-white/5 disabled:opacity-60" style={{ borderColor: "var(--lf-border)" }}>
              {analyzing ? <Spinner size={13} /> : <ShieldCheck size={14} />} Analyze
            </button>
            {improve && <button onClick={applyFixes} disabled={applying || improve.safe_fixable_count === 0} data-testid="apply-safe-fixes-btn" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-sm font-medium text-white disabled:opacity-40" style={{ background: "var(--lf-accent)" }}>
              {applying ? <Spinner size={13} /> : <Wrench size={14} />} Apply safe fixes ({improve.safe_fixable_count})
            </button>}
          </div>
        </div>
        {!improve && <p className="text-sm text-slate-500">Run a full audit across security, performance and accessibility, categorized by severity. Safe fixes create a checkpoint automatically.</p>}
        {improve && (
          <div>
            <div className="flex items-center gap-4 mb-3">
              <div className="relative flex items-center justify-center"><ScoreRing score={improve.overall_score} size={52} /><span className="absolute lf-mono text-sm font-semibold text-slate-100">{Math.round(improve.overall_score)}</span></div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(improve.counts).map(([sev, n]) => n > 0 && <Badge key={sev} color={SEV[sev]}>{n} {sev.toLowerCase()}</Badge>)}
                {Object.values(improve.counts).every((n) => n === 0) && <Badge color="online">No issues found</Badge>}
              </div>
            </div>
            <div className="space-y-1 max-h-64 overflow-y-auto lf-scroll">
              {["CRITICAL", "HIGH", "MEDIUM", "LOW"].flatMap((sev) => improve.buckets[sev] || []).slice(0, 40).map((f, i) => (
                <div key={i} className="flex items-center gap-2 text-xs py-1">
                  <Badge color={SEV[f.severity]}>{f.severity}</Badge>
                  <span className="text-slate-300 flex-1 truncate">{f.title}</span>
                  <span className="lf-mono text-slate-600 truncate max-w-[40%]">{f.file}:{f.line}</span>
                  {f.safe_fix ? <Badge color="online">auto</Badge> : <span className="text-[10px] text-slate-600">review</span>}
                </div>
              ))}
            </div>
          </div>
        )}
        {gateCheckpoint && <ReviewGate project={activeProject} checkpointId={gateCheckpoint} label="Review safe fixes" onResolved={() => { setGateCheckpoint(null); loadCp(); }} />}
      </Panel>
      <Panel className="p-4" data-testid="checkpoints-panel">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2"><History size={15} className="text-cyan-400" /><span className="lf-heading text-sm font-semibold text-slate-200">Checkpoints & Rollback</span></div>
          <button onClick={makeCheckpoint} data-testid="create-checkpoint-btn" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-sm text-slate-200 border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}>
            <History size={14} /> Create checkpoint
          </button>
        </div>
        {checkpoints.length === 0 ? <p className="text-sm text-slate-500">No checkpoints yet. One is created automatically before applying safe fixes.</p> : (
          <div className="space-y-1.5">
            {checkpoints.map((c) => (
              <div key={c.id} className="flex items-center justify-between rounded-md border px-3 py-2" style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
                <div className="min-w-0">
                  <div className="text-sm text-slate-200">{c.label} <span className="text-slate-600 lf-mono text-[11px]">· {c.files?.count ?? 0} files</span></div>
                  <div className="text-[11px] text-slate-600">{new Date(c.ts).toLocaleString()}</div>
                </div>
                <button onClick={() => doRollback(c.id)} data-testid={`rollback-${c.id}`} className="inline-flex items-center gap-1.5 h-7 px-2.5 rounded text-xs text-amber-300 hover:bg-white/5 border" style={{ borderColor: "var(--lf-border)" }}>
                  <RotateCcw size={12} /> Rollback
                </button>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

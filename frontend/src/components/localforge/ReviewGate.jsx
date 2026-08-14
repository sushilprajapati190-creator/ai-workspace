import React from "react";
import { toast } from "sonner";
import { FlaskConical, Check, X, ShieldCheck, RotateCcw, Play } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Spinner, cx } from "./primitives";

// Accept-gate: run the regression suite, block "Accept" until green, allow
// "Reject" which rolls back to the pre-change checkpoint.
export default function ReviewGate({ project, checkpointId, label = "Review changes", onResolved }) {
  const [gate, setGate] = React.useState(null);
  const [busy, setBusy] = React.useState(false);
  const [resolved, setResolved] = React.useState(null);

  const runGate = async () => {
    setBusy(true);
    try { const r = await api.regressionGate(project.id, null); setGate(r); }
    catch (_) { toast.error("Regression run failed"); }
    setBusy(false);
  };

  const accept = async () => {
    await api.acceptChanges(project.id, checkpointId);
    setResolved("accepted");
    toast.success("Changes accepted");
    onResolved?.("accepted");
  };

  const reject = async () => {
    const r = await api.rejectChanges(project.id, checkpointId);
    if (r.error) return toast.error(r.error);
    setResolved("rejected");
    toast.success(`Rolled back · ${r.restored} files restored`);
    onResolved?.("rejected");
  };

  const green = gate?.green;
  return (
    <Panel className="p-3 mt-3" data-testid="review-gate" style={{ borderColor: green ? "#10B98155" : "var(--lf-border)" }}>
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck size={15} className="text-indigo-400" />
          <span className="text-sm text-slate-200 font-medium">{label}</span>
          {checkpointId && <Badge color="cyan">checkpoint saved</Badge>}
          {gate && <Badge color={green ? "online" : "rose"}>{gate.result?.status === "no_tests" ? "no tests" : green ? "tests green" : "tests red"}</Badge>}
        </div>
        {resolved ? (
          <Badge color={resolved === "accepted" ? "online" : "amber"}>{resolved}</Badge>
        ) : (
          <div className="flex items-center gap-2">
            <button onClick={runGate} disabled={busy} data-testid="gate-run-tests" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-xs text-slate-200 border hover:bg-white/5 disabled:opacity-60" style={{ borderColor: "var(--lf-border)" }}>
              {busy ? <Spinner size={12} /> : <Play size={12} />} Run tests
            </button>
            <button onClick={reject} data-testid="gate-reject" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-xs text-rose-300 border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}>
              <RotateCcw size={12} /> Reject
            </button>
            <button onClick={accept} disabled={!green} data-testid="gate-accept" title={green ? "" : "Run tests and get green first"}
                    className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-xs font-medium text-white disabled:opacity-40" style={{ background: "#10B981" }}>
              <Check size={12} /> Accept
            </button>
          </div>
        )}
      </div>
      {gate && gate.result?.status !== "no_tests" && (
        <div className="flex items-center gap-2 mt-2 text-xs">
          <Badge color="online">{gate.result.passed} passed</Badge>
          {gate.result.failed > 0 && <Badge color="rose">{gate.result.failed} failed</Badge>}
          {!green && <span className="text-rose-400">Accept is blocked until the suite is green.</span>}
        </div>
      )}
    </Panel>
  );
}

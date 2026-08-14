import React from "react";
import { toast } from "sonner";
import { ShieldCheck, Play, ShieldAlert, Gauge, Accessibility, FileWarning } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, ScoreRing, Spinner, cx } from "./primitives";

const SEV_COLOR = { CRITICAL: "rose", HIGH: "amber", MEDIUM: "amber", LOW: "cyan" };
const CAT_ICON = { security: ShieldAlert, performance: Gauge, accessibility: Accessibility };

export default function AuditsView({ activeProject }) {
  const path = activeProject?.path || ".";
  const [data, setData] = React.useState(null);
  const [health, setHealth] = React.useState(null);
  const [busy, setBusy] = React.useState(false);

  const run = async () => {
    setBusy(true);
    try {
      const [a, h] = await Promise.all([api.audit(path, "all"), activeProject ? api.health(activeProject.id) : Promise.resolve(null)]);
      setData(a); setHealth(h);
      toast.success(`Audit complete · score ${a.overall_score}`);
    } catch (e) { toast.error("Audit failed"); }
    setBusy(false);
  };

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="lf-heading text-xl font-semibold text-slate-100">Audits & Project Health</h2>
          <p className="text-sm text-slate-500">Real static analysis of <span className="lf-mono">{path}</span> — no fabricated scores.</p>
        </div>
        <button onClick={run} disabled={busy} data-testid="run-audit-btn"
                className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-60" style={{ background: "var(--lf-accent)" }}>
          {busy ? <Spinner size={14} /> : <Play size={14} />} Run audit
        </button>
      </div>

      {!data && !busy && <Empty icon={ShieldCheck} title="Run a security, performance & accessibility scan" sub="LocalForge scans real files for hardcoded secrets, injection risks, XSS, slow patterns, and WCAG issues." />}
      {busy && !data && <div className="flex items-center gap-2 text-slate-400 text-sm mt-8"><Spinner /> Scanning files…</div>}

      {health && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 mb-5">
          {Object.entries(health).filter(([k]) => k !== "stats").map(([k, v]) => (
            <Panel key={k} className="p-3 flex flex-col items-center">
              <ScoreRing score={v} />
              <div className="text-lg font-semibold lf-mono -mt-8 text-slate-100">{Math.round(v)}</div>
              <div className="text-[10px] uppercase tracking-wider text-slate-500 mt-4 text-center">{k.replace("_", " ")}</div>
            </Panel>
          ))}
        </div>
      )}

      {data && (
        <div className="space-y-4">
          {Object.entries(data.categories).map(([cat, c]) => {
            const Icon = CAT_ICON[cat] || FileWarning;
            return (
              <Panel key={cat} className="overflow-hidden" data-testid={`audit-cat-${cat}`}>
                <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: "var(--lf-border)" }}>
                  <div className="flex items-center gap-2">
                    <Icon size={16} className="text-indigo-400" />
                    <span className="lf-heading text-sm font-semibold text-slate-200 capitalize">{cat}</span>
                    <span className="text-xs text-slate-500">· {c.files_scanned} files scanned</span>
                  </div>
                  <div className="flex items-center gap-2">
                    {["CRITICAL", "HIGH", "MEDIUM", "LOW"].map((s) => c.by_severity[s] > 0 && (
                      <Badge key={s} color={SEV_COLOR[s]}>{c.by_severity[s]} {s.toLowerCase()}</Badge>
                    ))}
                    <Badge color={c.score >= 80 ? "online" : c.score >= 55 ? "amber" : "offline"}>score {c.score}</Badge>
                  </div>
                </div>
                <div className="divide-y" style={{ borderColor: "var(--lf-border)" }}>
                  {c.findings.length === 0 && <div className="px-4 py-3 text-sm text-emerald-400">No issues found ✓</div>}
                  {c.findings.slice(0, 30).map((f, i) => (
                    <div key={i} className="px-4 py-2.5 flex items-start gap-3">
                      <Badge color={SEV_COLOR[f.severity]}>{f.severity}</Badge>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm text-slate-200">{f.title}</div>
                        <div className="text-xs text-slate-500 lf-mono truncate">{f.file}:{f.line}</div>
                        {f.snippet && <code className="text-[11px] text-slate-600 lf-mono block truncate mt-0.5">{f.snippet}</code>}
                      </div>
                    </div>
                  ))}
                  {c.findings.length > 30 && <div className="px-4 py-2 text-xs text-slate-600">+{c.findings.length - 30} more findings</div>}
                </div>
              </Panel>
            );
          })}
        </div>
      )}
    </div>
  );
}

import React from "react";
import Editor from "@monaco-editor/react";
import { toast } from "sonner";
import { Rocket, Play, Check, AlertTriangle, X, Container, Save, ShieldCheck } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner, ScoreRing, cx } from "./primitives";

const ICON = { pass: Check, warn: AlertTriangle, fail: X };
const COLOR = { pass: "#10B981", warn: "#F59E0B", fail: "#EF4444" };

export default function DeploymentView({ activeProject }) {
  const [check, setCheck] = React.useState(null);
  const [busy, setBusy] = React.useState(false);
  const [docker, setDocker] = React.useState(null);
  const [saving, setSaving] = React.useState(false);

  if (!activeProject) return <Empty icon={Rocket} title="No project selected" sub="Activate a project to run a production-readiness check and generate deployment config." />;

  const run = async () => {
    setBusy(true);
    try { const r = await api.deploymentCheck(activeProject.id); setCheck(r); }
    catch (_) { toast.error("Check failed"); }
    setBusy(false);
  };

  const genDocker = async () => {
    try { const r = await api.dockerfile(activeProject.id); setDocker(r); toast.success("Dockerfile generated"); }
    catch (_) { toast.error("Generation failed"); }
  };

  const saveDocker = async () => {
    setSaving(true);
    try { const r = await api.saveDockerfile(activeProject.id, docker.dockerfile, "Dockerfile"); if (r.error) toast.error(r.error); else toast.success("Dockerfile saved (checkpoint created)"); }
    catch (_) { toast.error("Save failed"); }
    setSaving(false);
  };

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="lf-heading text-xl font-semibold text-slate-100">Deployment Assistant — {activeProject.name}</h2>
          <p className="text-sm text-slate-500">Real production-readiness checks. LocalForge never deploys without your explicit action.</p>
        </div>
        <button onClick={run} disabled={busy} data-testid="run-deploy-check-btn"
                className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-60" style={{ background: "var(--lf-accent)" }}>
          {busy ? <Spinner size={14} /> : <Play size={14} />} Run readiness check
        </button>
      </div>

      {!check && !busy && <Empty icon={ShieldCheck} title="Run a production-readiness check" sub="Scans env config, secrets, CORS, build, Docker, docs, tests and git state — then suggests deployment targets." />}

      {check && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 space-y-3">
            <Panel className="p-4">
              <div className="flex items-center gap-4 mb-4">
                <div className="relative flex items-center justify-center"><ScoreRing score={check.readiness_score} size={64} /><span className="absolute lf-mono text-base font-bold text-slate-100">{Math.round(check.readiness_score)}</span></div>
                <div>
                  <Badge color={check.ready ? "online" : "amber"} data-testid="deploy-readiness-badge">{check.ready ? "Ready to deploy" : "Needs attention"}</Badge>
                  <div className="text-xs text-slate-500 mt-1">{check.stack.language} · {(check.stack.frameworks || []).join(", ") || "—"} · {check.stack.package_manager}</div>
                </div>
              </div>
              <div className="space-y-1.5">
                {check.checks.map((c, i) => {
                  const Icon = ICON[c.status];
                  return (
                    <div key={i} className="flex items-start gap-2.5 py-1.5 border-b last:border-0" style={{ borderColor: "var(--lf-border)" }}>
                      <span className="w-5 h-5 rounded-full flex items-center justify-center shrink-0 mt-0.5" style={{ background: `${COLOR[c.status]}1f` }}>
                        <Icon size={12} style={{ color: COLOR[c.status] }} />
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-sm text-slate-200">{c.label}</div>
                        <div className="text-xs text-slate-500">{c.detail}</div>
                        {c.fix && <div className="text-[11px] text-amber-400/80 mt-0.5">→ {c.fix}</div>}
                      </div>
                    </div>
                  );
                })}
              </div>
            </Panel>

            <Panel className="p-4" data-testid="dockerfile-panel">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2"><Container size={15} className="text-cyan-400" /><span className="lf-heading text-sm font-semibold text-slate-200">Docker</span>{check.has_dockerfile && <Badge color="online">exists</Badge>}</div>
                <div className="flex items-center gap-2">
                  <button onClick={genDocker} data-testid="generate-dockerfile-btn" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-sm text-slate-200 border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}><Container size={14} /> Generate</button>
                  {docker && <button onClick={saveDocker} disabled={saving} data-testid="save-dockerfile-btn" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-sm font-medium text-white disabled:opacity-60" style={{ background: "var(--lf-accent)" }}>{saving ? <Spinner size={13} /> : <Save size={14} />} Save to project</button>}
                </div>
              </div>
              {docker ? (
                <div className="h-64 rounded-md overflow-hidden border" style={{ borderColor: "var(--lf-border)" }}>
                  <Editor value={docker.dockerfile} language="dockerfile" theme="vs-dark" options={{ readOnly: true, fontSize: 12, minimap: { enabled: false } }} />
                </div>
              ) : <p className="text-sm text-slate-500">Generate a Dockerfile tailored to your detected stack. Saving creates a checkpoint first.</p>}
            </Panel>
          </div>

          <div>
            <Overline className="mb-2">Deployment targets</Overline>
            <div className="space-y-2">
              {check.targets.map((t) => (
                <Panel key={t.id} className="p-3" data-testid={`deploy-target-${t.id}`}>
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-slate-200 font-medium">{t.name}</span>
                    {t.needs_docker && <Badge color="cyan">Docker</Badge>}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">{t.best_for}</div>
                </Panel>
              ))}
            </div>
            <p className="text-[11px] text-slate-600 mt-3">Deployment requires explicit approval and is performed outside LocalForge. This assistant only prepares and checks.</p>
          </div>
        </div>
      )}
    </div>
  );
}

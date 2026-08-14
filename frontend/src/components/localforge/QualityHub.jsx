import React from "react";
import Editor from "@monaco-editor/react";
import { toast } from "sonner";
import {
  Plug, FileText, FlaskConical, Check, X, AlertTriangle, ArrowRight,
  Save, Play, Download,
} from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner, cx } from "./primitives";

export default function QualityHub({ activeProject }) {
  const [tab, setTab] = React.useState("contract");
  if (!activeProject) return <Empty icon={FlaskConical} title="No project selected" sub="Activate a project to run the API contract checker, generate docs and run the regression suite." />;

  const TABS = [["contract", "API Contract", Plug], ["docs", "Docs Generator", FileText], ["regression", "Regression Suite", FlaskConical]];
  return (
    <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
      <div className="flex gap-1 px-6 pt-4 border-b shrink-0" style={{ borderColor: "var(--lf-border)" }}>
        {TABS.map(([id, label, Icon]) => (
          <button key={id} onClick={() => setTab(id)} data-testid={`quality-tab-${id}`}
                  className={cx("flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 -mb-px transition-colors duration-150",
                    tab === id ? "text-slate-100 border-indigo-500" : "text-slate-500 border-transparent hover:text-slate-300")}>
            <Icon size={14} /> {label}
          </button>
        ))}
      </div>
      <div className="flex-1 overflow-y-auto lf-scroll p-6">
        {tab === "contract" && <ContractTab project={activeProject} />}
        {tab === "docs" && <DocsTab project={activeProject} />}
        {tab === "regression" && <RegressionTab project={activeProject} />}
      </div>
    </div>
  );
}

function ContractTab({ project }) {
  const [data, setData] = React.useState(null);
  const [busy, setBusy] = React.useState(false);
  const [fixed, setFixed] = React.useState({});
  const run = async () => {
    setBusy(true);
    try { setData(await api.contractCheck(project.id)); }
    catch (_) { toast.error("Check failed"); }
    setBusy(false);
  };
  const fixStub = async (m) => {
    try {
      const r = await api.contractFix(project.id, m.call.method, m.call.path);
      if (!r.ok) return toast.error(r.reason || "Could not create stub");
      setFixed((f) => ({ ...f, [m.call.method + m.call.path]: r.file }));
      toast.success(`Stub created in ${r.file}`);
    } catch (_) { toast.error("Stub creation failed"); }
  };
  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <p className="text-sm text-slate-500">Static match of frontend axios/fetch calls against backend routes.</p>
        <button onClick={run} disabled={busy} data-testid="run-contract-btn" className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-60" style={{ background: "var(--lf-accent)" }}>
          {busy ? <Spinner size={14} /> : <Plug size={14} />} Check contracts
        </button>
      </div>
      {!data && <Empty icon={Plug} title="Verify frontend ↔ backend contracts" sub="Detects calls to endpoints that don't exist and method mismatches." />}
      {data && (
        <>
          <div className="grid grid-cols-4 gap-3 mb-4">
            {[["Backend routes", data.counts.backend, "indigo"], ["Frontend calls", data.counts.frontend, "cyan"], ["Matched", data.counts.matched, "online"], ["Mismatches", data.counts.mismatches, data.counts.mismatches ? "rose" : "online"]].map(([l, v, c]) => (
              <Panel key={l} className="p-3"><div className="lf-mono text-2xl font-bold text-slate-100">{v}</div><div className="text-xs text-slate-500">{l}</div></Panel>
            ))}
          </div>
          {data.mismatches.length > 0 ? (
            <Panel className="overflow-hidden mb-4" data-testid="contract-mismatches">
              <div className="px-4 py-2.5 border-b flex items-center gap-2" style={{ borderColor: "var(--lf-border)" }}><AlertTriangle size={15} className="text-rose-400" /><span className="lf-heading text-sm font-semibold text-slate-200">Mismatches ({data.mismatches.length})</span></div>
              <div className="divide-y" style={{ borderColor: "var(--lf-border)" }}>
                {data.mismatches.map((m, i) => (
                  <div key={i} className="px-4 py-2.5 flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2"><Badge color={m.type === "missing_route" ? "rose" : "amber"}>{m.type.replace("_", " ")}</Badge><span className="text-sm text-slate-300">{m.detail}</span></div>
                      <div className="text-[11px] text-slate-600 lf-mono mt-0.5">{m.call.file}{fixed[m.call.method + m.call.path] && <span className="text-emerald-400"> → stub: {fixed[m.call.method + m.call.path]}</span>}</div>
                    </div>
                    {m.type === "missing_route" && (
                      fixed[m.call.method + m.call.path]
                        ? <Badge color="online"><Check size={11} />stubbed</Badge>
                        : <button onClick={() => fixStub(m)} data-testid="contract-fix-btn" className="shrink-0 inline-flex items-center gap-1.5 h-7 px-2.5 rounded text-xs text-white" style={{ background: "var(--lf-accent)" }}><ArrowRight size={12} /> Create stub</button>
                    )}
                  </div>
                ))}
              </div>
            </Panel>
          ) : <Panel className="p-4 mb-4 flex items-center gap-2"><Check size={16} className="text-emerald-400" /><span className="text-sm text-emerald-400">All frontend calls match a backend route ✓</span></Panel>}

          <Overline className="mb-2">Detected backend routes ({data.backend_routes.length})</Overline>
          <Panel className="p-3 max-h-72 overflow-y-auto lf-scroll">
            {data.backend_routes.map((r, i) => (
              <div key={i} className="flex items-center gap-2 py-0.5 text-xs">
                <Badge color={r.method === "GET" ? "cyan" : r.method === "POST" ? "online" : "amber"}>{r.method}</Badge>
                <span className="lf-mono text-slate-300">{r.path}</span>
              </div>
            ))}
          </Panel>
        </>
      )}
    </div>
  );
}

function DocsTab({ project }) {
  const [docs, setDocs] = React.useState(null);
  const [active, setActive] = React.useState("README.md");
  const [busy, setBusy] = React.useState(false);
  const gen = async () => {
    setBusy(true);
    try { const r = await api.docs(project.id); setDocs(r); toast.success(`Generated · ${r.route_count} routes documented`); }
    catch (_) { toast.error("Generation failed"); }
    setBusy(false);
  };
  const save = async () => {
    try { const r = await api.saveDocs(project.id, docs); toast.success(`Saved ${r.written.length} docs (checkpoint created)`); }
    catch (_) { toast.error("Save failed"); }
  };
  const files = docs ? ["README.md", "ARCHITECTURE.md", "API.md"] : [];
  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <p className="text-sm text-slate-500">Generate real README, ARCHITECTURE and API docs from the actual project structure.</p>
        <div className="flex items-center gap-2">
          <button onClick={gen} disabled={busy} data-testid="generate-docs-btn" className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm text-slate-200 border hover:bg-white/5 disabled:opacity-60" style={{ borderColor: "var(--lf-border)" }}>{busy ? <Spinner size={14} /> : <FileText size={14} />} Generate</button>
          <a href={api.exportDocsUrl(project.id)} data-testid="export-docs-bundle-btn" className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm text-slate-200 border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}><Download size={14} /> Export bundle</a>
          {docs && <button onClick={save} data-testid="save-docs-btn" className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white" style={{ background: "var(--lf-accent)" }}><Save size={14} /> Save to project</button>}
        </div>
      </div>
      {!docs && <Empty icon={FileText} title="Generate documentation" sub="LocalForge writes README, ARCHITECTURE and API markdown that reflect your real code." />}
      {docs && (
        <>
          <div className="flex gap-1 mb-3">
            {files.map((f) => (
              <button key={f} onClick={() => setActive(f)} data-testid={`doc-tab-${f}`}
                      className={cx("px-3 py-1.5 rounded-md text-xs lf-mono", active === f ? "text-slate-100" : "text-slate-500 hover:text-slate-300")}
                      style={active === f ? { background: "var(--lf-active)" } : {}}>{f}</button>
            ))}
          </div>
          <Panel className="overflow-hidden" data-testid="docs-preview">
            <div className="h-[460px]">
              <Editor value={docs[active]} language="markdown" theme="vs-dark" options={{ readOnly: true, fontSize: 12, minimap: { enabled: false }, wordWrap: "on" }} />
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}

function RegressionTab({ project }) {
  const [command, setCommand] = React.useState("");
  const [result, setResult] = React.useState(null);
  const [busy, setBusy] = React.useState(false);
  React.useEffect(() => { api.testsDetect(project.id).then((r) => setCommand(r.command || "")).catch(() => {}); }, [project.id]);
  const run = async () => {
    setBusy(true); setResult(null);
    try { const r = await api.testsRun(project.id, command || null); setResult(r); }
    catch (_) { toast.error("Run failed"); }
    setBusy(false);
  };
  return (
    <div>
      <p className="text-sm text-slate-500 mb-3">Run the project's real test suite and see pass/fail before accepting agent changes.</p>
      <div className="flex flex-col sm:flex-row gap-2 mb-4">
        <input value={command} onChange={(e) => setCommand(e.target.value)} data-testid="regression-command-input"
               placeholder="No test command detected"
               className="flex-1 h-9 px-3 rounded-md bg-transparent border outline-none text-sm text-slate-100 lf-mono focus:border-indigo-500/50" style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }} />
        <button onClick={run} disabled={busy || !command} data-testid="run-regression-btn" className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-40 shrink-0" style={{ background: "var(--lf-accent)" }}>
          {busy ? <Spinner size={14} /> : <Play size={14} />} Run tests
        </button>
      </div>
      {!result && !busy && <Empty icon={FlaskConical} title="Run the regression suite" sub="Detects pytest / jest tests and runs them, parsing real pass/fail counts." />}
      {result && (
        <div data-testid="regression-result">
          {result.status === "no_tests" ? <Panel className="p-4"><span className="text-sm text-slate-400">{result.message}</span></Panel> : (
            <>
              <div className="flex items-center gap-3 mb-3">
                <Badge color={result.status === "passed" ? "online" : result.status === "timeout" ? "amber" : "rose"} className="!text-sm">
                  {result.status === "passed" ? <Check size={13} /> : <X size={13} />} {result.status}
                </Badge>
                <div className="flex gap-2">
                  <Badge color="online">{result.passed} passed</Badge>
                  {result.failed > 0 && <Badge color="rose">{result.failed} failed</Badge>}
                  {result.errors > 0 && <Badge color="amber">{result.errors} errors</Badge>}
                  {result.duration_s != null && <span className="text-xs text-slate-600 self-center">{result.duration_s}s</span>}
                </div>
              </div>
              <Panel className="overflow-hidden">
                <div className="px-3 py-2 border-b lf-mono text-xs text-slate-400" style={{ borderColor: "var(--lf-border)" }}>$ {result.command}</div>
                <pre className="p-3 text-[11px] text-slate-400 lf-mono whitespace-pre-wrap max-h-80 overflow-y-auto lf-scroll">{result.output}</pre>
              </Panel>
            </>
          )}
        </div>
      )}
    </div>
  );
}

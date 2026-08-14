import React from "react";
import { toast } from "sonner";
import { Send, Paperclip, ImagePlus, Sparkles, Square, FileCheck2, ArrowRight, RotateCcw } from "lucide-react";
import { api, wsUrl } from "../../lib/api";
import { Panel, Badge, Overline, Empty, cx } from "./primitives";
import ModelRouterFlow from "./ModelRouterFlow";
import AgentTimeline from "./AgentTimeline";

const EXAMPLES = [
  "Build a modern CRM dashboard with authentication, leads, analytics, search and filters",
  "Fix this login error - the token is not being validated",
  "Create a REST API for a blog with posts and comments",
  "Add dark mode toggle to the settings page",
  "Analyze my codebase and generate documentation",
];

export default function CommandView({ ollama, activeProject, mode, setAgentBusy, agentBusy }) {
  const [input, setInput] = React.useState("");
  const [route, setRoute] = React.useState(null);
  const [spec, setSpec] = React.useState(null);
  const [events, setEvents] = React.useState([]);
  const [report, setReport] = React.useState(null);
  const [hasImage, setHasImage] = React.useState(false);
  const wsRef = React.useRef(null);

  const preview = React.useCallback(async (text) => {
    if (!text.trim()) { setRoute(null); setSpec(null); return; }
    try {
      const [r, s] = await Promise.all([
        api.routePreview({ request: text, mode, has_image: hasImage }),
        api.compile(text),
      ]);
      setRoute(r); setSpec(s);
    } catch (_) {}
  }, [mode, hasImage]);

  React.useEffect(() => {
    const t = setTimeout(() => preview(input), 350);
    return () => clearTimeout(t);
  }, [input, preview]);

  const stop = () => {
    wsRef.current?.close();
    wsRef.current = null;
    setAgentBusy(false);
    toast("Agent stopped");
  };

  const run = async () => {
    if (!input.trim() || agentBusy) return;
    setEvents([]); setReport(null);
    setAgentBusy(true);
    try {
      const s = await api.compile(input);
      setSpec(s);
    } catch (_) {}

    let ws;
    try {
      ws = new WebSocket(wsUrl());
      wsRef.current = ws;
    } catch (e) {
      return fallbackRun();
    }
    let opened = false;
    const timeout = setTimeout(() => { if (!opened) { try { ws.close(); } catch (_) {} fallbackRun(); } }, 4000);

    ws.onopen = () => {
      opened = true; clearTimeout(timeout);
      ws.send(JSON.stringify({ request: input, mode, project_id: activeProject?.id || null, has_image: hasImage }));
    };
    ws.onmessage = (msg) => {
      const data = JSON.parse(msg.data);
      if (data.type === "event") {
        const ev = data.event;
        setEvents((prev) => [...prev, ev]);
        if (ev.type === "classify" && ev.status === "done") {
          // detail is classification; keep route preview
        }
        if (ev.type === "completed") setReport(ev.detail);
      } else if (data.type === "run.completed") {
        setAgentBusy(false); wsRef.current = null;
        toast.success("Agent run complete");
      } else if (data.type === "error") {
        toast.error(data.error); setAgentBusy(false);
      }
    };
    ws.onerror = () => { if (!opened) { clearTimeout(timeout); fallbackRun(); } };
    ws.onclose = () => { setAgentBusy(false); };
  };

  const fallbackRun = async () => {
    try {
      const res = await api.agentRun({ request: input, mode, project_id: activeProject?.id || null, has_image: hasImage });
      setEvents(res.events || []);
      setReport(res.report);
      toast.success("Agent run complete");
    } catch (e) {
      toast.error("Agent run failed");
    } finally {
      setAgentBusy(false);
    }
  };

  const started = events.length > 0 || agentBusy;

  return (
    <div className="flex-1 flex min-w-0 overflow-hidden">
      {/* Center */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto lf-scroll">
        <div className="max-w-3xl w-full mx-auto px-6 py-8">
          {!started && (
            <div className="text-center mb-6 lf-fade-up">
              <div className="inline-flex items-center gap-2 mb-4 px-3 py-1 rounded-full border"
                   style={{ borderColor: "var(--lf-border)", background: "var(--lf-card)" }}>
                <Sparkles size={13} className="text-indigo-400" />
                <span className="text-xs text-slate-400">Autonomous local AI engineering</span>
              </div>
              <h1 className="lf-heading text-3xl sm:text-4xl font-bold text-slate-100 tracking-tight">What do you want to build?</h1>
              <p className="text-sm text-slate-500 mt-2">Describe it in plain language — LocalForge compiles requirements, plans, and executes with your local models.</p>
            </div>
          )}

          {/* Input */}
          <Panel className="p-3 focus-within:border-indigo-500/50 transition-colors duration-150">
            <textarea
              data-testid="main-build-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) run(); }}
              placeholder="e.g. Build a real-time CRM with authentication, leads and analytics"
              rows={3}
              className="w-full bg-transparent resize-none outline-none text-slate-100 placeholder:text-slate-600 text-sm leading-relaxed lf-scroll"
            />
            <div className="flex items-center justify-between pt-2 mt-1 border-t" style={{ borderColor: "var(--lf-border)" }}>
              <div className="flex items-center gap-1">
                <button className="flex items-center gap-1.5 h-7 px-2 rounded-md text-xs text-slate-400 hover:bg-white/5" data-testid="attach-files-btn">
                  <Paperclip size={13} /> Attach
                </button>
                <button onClick={() => { setHasImage((v) => !v); toast(hasImage ? "Image removed" : "Image attached (vision check enabled)"); }}
                        className={cx("flex items-center gap-1.5 h-7 px-2 rounded-md text-xs hover:bg-white/5", hasImage ? "text-violet-300" : "text-slate-400")}
                        data-testid="upload-image-btn">
                  <ImagePlus size={13} /> {hasImage ? "Image ready" : "Image"}
                </button>
                <Badge color="indigo" className="ml-1">{mode}</Badge>
              </div>
              {agentBusy ? (
                <button onClick={stop} data-testid="stop-agent-btn"
                        className="inline-flex items-center gap-2 h-8 px-3.5 rounded-md text-sm font-medium text-white transition-colors duration-150"
                        style={{ background: "#EF4444" }}>
                  <Square size={13} /> Stop
                </button>
              ) : (
                <button onClick={run} disabled={!input.trim()} data-testid="run-agent-btn"
                        className="inline-flex items-center gap-2 h-8 px-3.5 rounded-md text-sm font-medium text-white disabled:opacity-40 transition-colors duration-150"
                        style={{ background: "var(--lf-accent)" }}>
                  Forge it <Send size={13} />
                </button>
              )}
            </div>
          </Panel>

          {hasImage && !ollama?.vision_available && (
            <div className="mt-2 text-xs text-amber-400/90 flex items-center gap-2">
              <ImagePlus size={13} /> No compatible local vision model installed — image understanding is disabled. Non-vision features still work.
            </div>
          )}

          {!started && (
            <div className="mt-5">
              <Overline className="mb-2">Try an example</Overline>
              <div className="flex flex-wrap gap-2">
                {EXAMPLES.map((ex) => (
                  <button key={ex} onClick={() => setInput(ex)} data-testid="example-chip"
                          className="text-left text-xs text-slate-400 px-3 py-1.5 rounded-md border hover:text-slate-200 hover:bg-white/5 transition-colors duration-150"
                          style={{ borderColor: "var(--lf-border)" }}>
                    {ex}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Agent timeline */}
          {started && (
            <div className="mt-5 lf-fade-up">
              <div className="flex items-center justify-between mb-2">
                <Overline>Agent activity</Overline>
                {!agentBusy && <button onClick={() => { setEvents([]); setReport(null); }}
                        className="text-xs text-slate-500 hover:text-slate-300 flex items-center gap-1" data-testid="reset-run-btn">
                  <RotateCcw size={12} /> Clear</button>}
              </div>
              <Panel className="p-3">
                <AgentTimeline events={events} busy={agentBusy} />
              </Panel>
            </div>
          )}

          {report && <FinalReport report={report} />}
        </div>
      </div>

      {/* Right inspector */}
      <div className="w-80 border-l shrink-0 overflow-y-auto lf-scroll hidden lg:block"
           style={{ background: "var(--lf-sidebar)", borderColor: "var(--lf-border)" }}>
        <div className="p-3 space-y-3">
          {route && <ModelRouterFlow route={route} />}
          {spec && <RequirementsPanel spec={spec} />}
          {!route && !spec && (
            <Empty icon={Sparkles} title="Live analysis" sub="Start typing a request to see the model router and compiled requirements appear here in real time." />
          )}
        </div>
      </div>
    </div>
  );
}

function RequirementsPanel({ spec }) {
  return (
    <Panel className="p-4" data-testid="requirements-panel">
      <div className="flex items-center gap-2 mb-3">
        <FileCheck2 size={15} className="text-emerald-400" />
        <span className="lf-heading text-sm font-semibold text-slate-200">Compiled requirements</span>
      </div>
      <Overline className="mb-1">Goal</Overline>
      <p className="text-sm text-slate-300 mb-3">{spec.goal}</p>
      <Overline className="mb-1.5">Assumptions <span className="text-slate-600 normal-case">(editable defaults)</span></Overline>
      <div className="space-y-1 mb-3">
        {Object.entries(spec.assumptions).map(([k, v]) => (
          <div key={k} className="flex justify-between text-xs">
            <span className="text-slate-500 capitalize">{k}</span>
            <span className="text-slate-300 lf-mono text-[11px] text-right max-w-[60%]">{v}</span>
          </div>
        ))}
      </div>
      <Overline className="mb-1.5">Features ({spec.features.length})</Overline>
      <div className="flex flex-wrap gap-1 mb-3">
        {spec.features.slice(0, 12).map((f) => (
          <span key={f} className="text-[11px] text-slate-400 px-1.5 py-0.5 rounded" style={{ background: "var(--lf-panel)" }}>{f}</span>
        ))}
      </div>
      <Overline className="mb-1.5">Task plan ({spec.task_plan.length})</Overline>
      <div className="space-y-1">
        {spec.task_plan.slice(0, 8).map((t) => (
          <div key={t.id} className="flex items-center gap-2 text-xs text-slate-400">
            <span className="lf-mono text-slate-600 w-4">{t.id}</span>
            <ArrowRight size={10} className="text-slate-700" />
            <span className="truncate">{t.title}</span>
          </div>
        ))}
        {spec.task_plan.length > 8 && <div className="text-[11px] text-slate-600 pl-6">+{spec.task_plan.length - 8} more…</div>}
      </div>
    </Panel>
  );
}

function FinalReport({ report }) {
  const rows = [
    ["Mode", report.mode], ["Model used", report.model_used || "— (Ollama offline)"],
    ["Build", report.build_status], ["Tests", report.test_status],
    ["Audit", report.audit_status], ["Documentation", report.documentation_status],
  ];
  return (
    <div className="mt-5 lf-fade-up">
      <Overline className="mb-2">Final report</Overline>
      <Panel className="p-4" data-testid="final-report">
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-4">
          {rows.map(([k, v]) => (
            <div key={k}>
              <div className="text-[10px] uppercase tracking-wider text-slate-600">{k}</div>
              <div className="text-sm text-slate-200 lf-mono capitalize mt-0.5">{v}</div>
            </div>
          ))}
        </div>
        {report.remaining_issues?.length > 0 && (
          <div className="mb-3">
            <Overline className="mb-1 text-amber-400/80">Remaining issues</Overline>
            {report.remaining_issues.map((r, i) => (
              <div key={i} className="text-xs text-amber-300/90 flex gap-2"><span>•</span>{r}</div>
            ))}
          </div>
        )}
        {report.next_step && (
          <div className="rounded-md px-3 py-2 border text-xs text-slate-300 flex items-start gap-2"
               style={{ background: "var(--lf-panel)", borderColor: "var(--lf-border)" }}>
            <ArrowRight size={13} className="text-indigo-400 mt-0.5 shrink-0" />
            <span><span className="text-slate-500">Recommended next step: </span>{report.next_step}</span>
          </div>
        )}
      </Panel>
    </div>
  );
}

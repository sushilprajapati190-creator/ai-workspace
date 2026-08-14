import React from "react";
import { toast } from "sonner";
import { Brain, Search, FileText, Boxes, Sparkles, Database } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner, cx } from "./primitives";

export default function KnowledgeView({ activeProject }) {
  const [brain, setBrain] = React.useState(null);
  const [map, setMap] = React.useState(null);
  const [memory, setMemory] = React.useState([]);
  const [q, setQ] = React.useState("");
  const [results, setResults] = React.useState(null);
  const [tab, setTab] = React.useState("brain");
  const [busy, setBusy] = React.useState(false);

  const load = React.useCallback(async () => {
    if (!activeProject) return;
    try {
      const [b, m, mem] = await Promise.all([api.brain(activeProject.id), api.codebaseMap(activeProject.id), api.memory(activeProject.id)]);
      setBrain(b); setMap(m); setMemory(mem.memory || []);
    } catch (_) {}
  }, [activeProject]);
  React.useEffect(() => { load(); }, [load]);

  const initBrain = async () => {
    setBusy(true);
    try { await api.index(activeProject.id); const b = await api.brain(activeProject.id); if (!b.exists) { toast("Run an agent task to build the brain, or use inspect"); } await load(); toast.success("Knowledge indexed"); }
    catch (_) { toast.error("Index failed"); }
    setBusy(false);
  };

  const search = async () => {
    if (!q.trim() || !activeProject) return;
    setBusy(true);
    try { const r = await api.search(activeProject.id, q); setResults(r.results || []); }
    catch (_) { toast.error("Search failed"); }
    setBusy(false);
  };

  if (!activeProject) return <Empty icon={Brain} title="No project selected" sub="Activate a project to view its Project Brain, codebase map, memory and run semantic search." />;

  const TABS = [["brain", "Project Brain", FileText], ["map", "Codebase Map", Boxes], ["rag", "Semantic Search", Search], ["memory", "Memory", Database]];

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="lf-heading text-xl font-semibold text-slate-100">Knowledge — {activeProject.name}</h2>
          <p className="text-sm text-slate-500">Long-term project memory, codebase map and local RAG.</p>
        </div>
        <button onClick={initBrain} disabled={busy} data-testid="index-knowledge-btn" className="inline-flex items-center gap-2 h-8 px-3 rounded-md text-sm text-white disabled:opacity-60" style={{ background: "var(--lf-accent)" }}>
          {busy ? <Spinner size={13} /> : <Sparkles size={14} />} Index
        </button>
      </div>

      <div className="flex gap-1 mb-4 border-b" style={{ borderColor: "var(--lf-border)" }}>
        {TABS.map(([id, label, Icon]) => (
          <button key={id} onClick={() => setTab(id)} data-testid={`knowledge-tab-${id}`}
                  className={cx("flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 -mb-px transition-colors duration-150",
                    tab === id ? "text-slate-100 border-indigo-500" : "text-slate-500 border-transparent hover:text-slate-300")}>
            <Icon size={14} /> {label}
          </button>
        ))}
      </div>

      {tab === "brain" && (
        brain?.exists ? (
          <div className="space-y-3">
            {Object.entries(brain.files).map(([f, content]) => (
              <Panel key={f} className="overflow-hidden">
                <div className="px-3 py-2 border-b flex items-center gap-2" style={{ borderColor: "var(--lf-border)" }}>
                  <FileText size={13} className="text-indigo-400" /><span className="lf-mono text-xs text-slate-300">.localforge/{f}</span>
                </div>
                <pre className="p-3 text-xs text-slate-400 lf-mono whitespace-pre-wrap max-h-64 overflow-y-auto lf-scroll">{content.slice(0, 3000)}</pre>
              </Panel>
            ))}
          </div>
        ) : <Empty icon={FileText} title="No Project Brain yet" sub="Run an agent task (Balanced+) on this project or click Index — LocalForge writes .localforge/ knowledge files to disk." />
      )}

      {tab === "map" && (
        map ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {Object.entries(map).filter(([, v]) => v.length).map(([bucket, files]) => (
              <Panel key={bucket} className="p-3">
                <div className="flex items-center justify-between mb-2"><Overline>{bucket}</Overline><Badge color="cyan">{files.length}</Badge></div>
                <div className="space-y-0.5 max-h-40 overflow-y-auto lf-scroll">
                  {files.slice(0, 20).map((f) => <div key={f} className="text-[11px] text-slate-500 lf-mono truncate">{f}</div>)}
                </div>
              </Panel>
            ))}
          </div>
        ) : <div className="text-slate-500 text-sm">Loading map…</div>
      )}

      {tab === "rag" && (
        <div>
          <div className="flex items-center gap-2 rounded-md px-3 h-9 border mb-3" style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
            <Search size={15} className="text-slate-500" />
            <input data-testid="rag-search-input" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && search()}
                   placeholder="Search indexed code & docs semantically…" className="flex-1 bg-transparent outline-none text-sm text-slate-100 placeholder:text-slate-600" />
            <button onClick={search} className="text-xs text-indigo-400">Search</button>
          </div>
          {results?.length === 0 && <div className="text-sm text-slate-500">No matches. Click Index first to build the vector store.</div>}
          <div className="space-y-2">
            {results?.map((r, i) => (
              <Panel key={i} className="p-3">
                <div className="flex items-center justify-between mb-1"><span className="lf-mono text-xs text-slate-300">{r.file_path}</span><Badge color="indigo">score {r.score}</Badge></div>
                <pre className="text-[11px] text-slate-500 lf-mono whitespace-pre-wrap max-h-28 overflow-hidden">{r.excerpt}</pre>
              </Panel>
            ))}
          </div>
        </div>
      )}

      {tab === "memory" && (
        memory.length ? (
          <div className="space-y-2">
            {memory.map((m) => (
              <Panel key={m.id} className="p-3">
                <div className="flex items-center gap-2 mb-1"><Badge color="violet">{m.kind}</Badge><span className="text-xs text-slate-500">{m.mkey}</span></div>
                <div className="text-sm text-slate-300">{m.content}</div>
              </Panel>
            ))}
          </div>
        ) : <Empty icon={Database} title="No memories yet" sub="Completed agent runs save long-term memory here so you never re-explain the project." />
      )}
    </div>
  );
}

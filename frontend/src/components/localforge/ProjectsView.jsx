import React from "react";
import { toast } from "sonner";
import { FolderPlus, Trash2, Download, FolderKanban, Boxes, ArrowRight, Search } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, cx } from "./primitives";

const TEMPLATES = ["MERN SaaS", "React Dashboard", "FastAPI API", "CRM", "E-commerce", "Landing Page", "AI Chatbot", "Admin Dashboard"];

export default function ProjectsView({ projects, refreshProjects, activeProject, onSelectProject }) {
  const [name, setName] = React.useState("");
  const [path, setPath] = React.useState(".");
  const [busy, setBusy] = React.useState(false);

  const create = async () => {
    if (!name.trim()) return;
    setBusy(true);
    try {
      const p = await api.createProject({ name, path: path || ".", description: "" });
      await refreshProjects();
      onSelectProject(p);
      setName(""); setPath(".");
      toast.success(`Project "${p.name}" imported & inspected`);
    } catch (e) { toast.error("Failed to create project"); }
    setBusy(false);
  };

  const del = async (id, e) => {
    e.stopPropagation();
    await api.deleteProject(id);
    await refreshProjects();
    toast("Project removed");
  };

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <h2 className="lf-heading text-xl font-semibold text-slate-100 mb-1">Projects</h2>
      <p className="text-sm text-slate-500 mb-4">Import an existing folder — LocalForge inspects its framework, language and git state, then builds a Project Brain.</p>

      <Panel className="p-4 mb-5">
        <Overline className="mb-2">Import / create project</Overline>
        <div className="flex flex-col sm:flex-row gap-2">
          <input data-testid="project-name-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Project name"
                 className="flex-1 h-9 px-3 rounded-md bg-transparent border outline-none text-sm text-slate-100 placeholder:text-slate-600 focus:border-indigo-500/50" style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }} />
          <input data-testid="project-path-input" value={path} onChange={(e) => setPath(e.target.value)} placeholder="Workspace path (e.g. . or backend)"
                 className="flex-1 h-9 px-3 rounded-md bg-transparent border outline-none text-sm text-slate-100 lf-mono placeholder:text-slate-600 focus:border-indigo-500/50" style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }} />
          <button onClick={create} disabled={busy || !name.trim()} data-testid="create-project-btn"
                  className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-40 shrink-0" style={{ background: "var(--lf-accent)" }}>
            <FolderPlus size={15} /> Import
          </button>
        </div>
        <div className="flex flex-wrap gap-1.5 mt-3">
          {TEMPLATES.map((t) => (
            <button key={t} onClick={() => setName(t)} className="text-[11px] text-slate-400 px-2 py-1 rounded border hover:bg-white/5" style={{ borderColor: "var(--lf-border)" }}>{t}</button>
          ))}
        </div>
      </Panel>

      {projects.length === 0 ? (
        <Empty icon={FolderKanban} title="No projects yet" sub="Import a folder above to give LocalForge a project to inspect, remember and build on." />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {projects.map((p) => (
            <Panel key={p.id} onClick={() => onSelectProject(p)} data-testid={`project-card-${p.id}`}
                   className={cx("p-4 cursor-pointer hover:border-white/20 transition-colors duration-150", activeProject?.id === p.id && "border-indigo-500/50")}>
              <div className="flex items-start justify-between">
                <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ background: "var(--lf-panel)" }}><Boxes size={17} className="text-indigo-400" /></div>
                <button onClick={(e) => del(p.id, e)} data-testid={`delete-project-${p.id}`} className="text-slate-600 hover:text-rose-400"><Trash2 size={14} /></button>
              </div>
              <div className="lf-heading text-slate-100 font-semibold mt-3">{p.name}</div>
              <div className="lf-mono text-[11px] text-slate-500 mt-0.5">{p.path}</div>
              <div className="flex flex-wrap gap-1 mt-3">
                {p.language && <Badge color="indigo">{p.language}</Badge>}
                {p.framework && p.framework.split(", ").filter(Boolean).slice(0, 2).map((f) => <Badge key={f} color="cyan">{f}</Badge>)}
              </div>
              <div className="flex items-center justify-between mt-3 pt-3 border-t" style={{ borderColor: "var(--lf-border)" }}>
                {activeProject?.id === p.id ? <Badge color="online">active</Badge> : <span className="text-xs text-slate-600">click to activate</span>}
                <a href={api.exportUrl(p.id)} onClick={(e) => e.stopPropagation()} data-testid={`export-project-${p.id}`} className="text-slate-500 hover:text-slate-200 flex items-center gap-1 text-xs"><Download size={13} /> Export</a>
              </div>
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}

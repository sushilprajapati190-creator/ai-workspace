import React from "react";
import "@/App.css";
import { Toaster } from "sonner";
import { Command as CommandIcon } from "lucide-react";
import { CommandDialog, CommandInput, CommandList, CommandEmpty, CommandGroup, CommandItem } from "@/components/ui/command";
import { api } from "@/lib/api";
import TopBar from "@/components/localforge/TopBar";
import NavRail, { VIEWS } from "@/components/localforge/NavRail";
import CommandView from "@/components/localforge/CommandView";
import ModelsView from "@/components/localforge/ModelsView";
import ExplorerView from "@/components/localforge/ExplorerView";
import TerminalView from "@/components/localforge/TerminalView";
import AuditsView from "@/components/localforge/AuditsView";
import MetricsView from "@/components/localforge/MetricsView";
import ProjectsView from "@/components/localforge/ProjectsView";
import KnowledgeView from "@/components/localforge/KnowledgeView";
import BenchmarkView from "@/components/localforge/BenchmarkView";
import GitView from "@/components/localforge/GitView";
import AgentRunsView from "@/components/localforge/AgentRunsView";
import VisionHub from "@/components/localforge/VisionHub";
import BuildHealView from "@/components/localforge/BuildHealView";
import DeploymentView from "@/components/localforge/DeploymentView";
import PreviewView from "@/components/localforge/PreviewView";
import QualityHub from "@/components/localforge/QualityHub";
import SettingsView from "@/components/localforge/SettingsView";

export default function App() {
  const [ollama, setOllama] = React.useState(null);
  const [projects, setProjects] = React.useState([]);
  const [activeProject, setActiveProject] = React.useState(null);
  const [mode, setMode] = React.useState("BALANCED");
  const [view, setView] = React.useState("command");
  const [agentBusy, setAgentBusy] = React.useState(false);
  const [palette, setPalette] = React.useState(false);
  const [gitBranch, setGitBranch] = React.useState(null);
  const [visualSeed, setVisualSeed] = React.useState(null);

  const refreshOllama = React.useCallback(async () => {
    try { const s = await api.ollamaStatus(); setOllama(s); return s; } catch (_) { setOllama({ available: false, endpoint: "http://localhost:11434" }); }
  }, []);
  const refreshProjects = React.useCallback(async () => {
    try { const r = await api.projects(); setProjects(r.projects || []); } catch (_) {}
  }, []);

  React.useEffect(() => { refreshOllama(); refreshProjects(); const id = setInterval(refreshOllama, 15000); return () => clearInterval(id); }, [refreshOllama, refreshProjects]);

  React.useEffect(() => {
    if (!activeProject) { setGitBranch(null); return; }
    api.gitStatus(activeProject.path).then((s) => setGitBranch(s.is_repo ? s.branch?.split("...")[0] : null)).catch(() => setGitBranch(null));
  }, [activeProject]);

  React.useEffect(() => {
    const onKey = (e) => { if ((e.metaKey || e.ctrlKey) && e.key === "k") { e.preventDefault(); setPalette((v) => !v); } };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const shared = { ollama, refreshOllama, activeProject, mode };

  return (
    <div className="h-screen flex flex-col overflow-hidden" style={{ background: "var(--lf-canvas)" }}>
      <Toaster theme="dark" position="bottom-right" toastOptions={{ style: { background: "#171A1F", border: "1px solid rgba(255,255,255,0.1)", color: "#F3F4F6" } }} />
      <TopBar ollama={ollama} projects={projects} activeProject={activeProject} onSelectProject={setActiveProject}
              mode={mode} setMode={setMode} agentBusy={agentBusy} onOpenPalette={() => setPalette(true)} gitBranch={gitBranch} onRefreshProjects={refreshProjects} />

      <div className="flex-1 flex min-h-0">
        <NavRail active={view} setActive={setView} />
        <div className="flex-1 flex min-w-0" style={{ background: "var(--lf-canvas)" }}>
          {view === "command" && <CommandView {...shared} setAgentBusy={setAgentBusy} agentBusy={agentBusy} />}
          {view === "projects" && <ProjectsView projects={projects} refreshProjects={refreshProjects} activeProject={activeProject} onSelectProject={setActiveProject} />}
          {view === "explorer" && <ExplorerView activeProject={activeProject} />}
          {view === "agent" && <AgentRunsView />}
          {view === "tasks" && <KnowledgeView activeProject={activeProject} />}
          {view === "vision" && <VisionHub ollama={ollama} refreshOllama={refreshOllama} seed={visualSeed} />}
          {view === "preview" && <PreviewView onCapture={(img) => { setVisualSeed({ generated: img }); setView("vision"); }} />}
          {view === "quality" && <QualityHub activeProject={activeProject} />}
          {view === "build" && <BuildHealView activeProject={activeProject} />}
          {view === "deploy" && <DeploymentView activeProject={activeProject} />}
          {view === "terminal" && <TerminalView activeProject={activeProject} />}
          {view === "git" && <GitView activeProject={activeProject} />}
          {view === "audits" && <AuditsView activeProject={activeProject} />}
          {view === "models" && <ModelsView ollama={ollama} refreshOllama={refreshOllama} />}
          {view === "benchmark" && <BenchmarkView ollama={ollama} refreshOllama={refreshOllama} />}
          {view === "metrics" && <MetricsView ollama={ollama} />}
          {view === "settings" && <SettingsView ollama={ollama} />}
        </div>
      </div>

      <CommandDialog open={palette} onOpenChange={setPalette}>
        <CommandInput placeholder="Jump to a view…" data-testid="command-palette-input" />
        <CommandList>
          <CommandEmpty>No results.</CommandEmpty>
          <CommandGroup heading="Navigate">
            {[...VIEWS, { id: "settings", label: "Settings", icon: CommandIcon }].map((v) => (
              <CommandItem key={v.id} onSelect={() => { setView(v.id); setPalette(false); }}>
                <v.icon className="mr-2 h-4 w-4" /> {v.label}
              </CommandItem>
            ))}
          </CommandGroup>
        </CommandList>
      </CommandDialog>
    </div>
  );
}

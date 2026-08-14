import React from "react";
import {
  Sparkles, FolderTree, Bot, ListTodo, Brain, Eye, FileText,
  GitBranch, TerminalSquare, ShieldCheck, Cpu, Gauge, Settings, FolderKanban,
  Image, Wrench, Rocket, Monitor, FlaskConical,
} from "lucide-react";
import { IconBtn } from "./primitives";

export const VIEWS = [
  { id: "command", label: "Forge", icon: Sparkles },
  { id: "projects", label: "Projects", icon: FolderKanban },
  { id: "explorer", label: "Explorer", icon: FolderTree },
  { id: "agent", label: "Agent Runs", icon: Bot },
  { id: "tasks", label: "Knowledge", icon: Brain },
  { id: "vision", label: "Vision & Visual QA", icon: Image },
  { id: "preview", label: "Live Preview", icon: Monitor },
  { id: "quality", label: "Quality (Contract · Docs · Tests)", icon: FlaskConical },
  { id: "build", label: "Self-Heal & Ops", icon: Wrench },
  { id: "deploy", label: "Deployment", icon: Rocket },
  { id: "terminal", label: "Terminal", icon: TerminalSquare },
  { id: "git", label: "Git", icon: GitBranch },
  { id: "audits", label: "Audits", icon: ShieldCheck },
  { id: "models", label: "Models", icon: Cpu },
  { id: "benchmark", label: "Benchmark", icon: Gauge },
  { id: "metrics", label: "Performance", icon: Eye },
];

export default function NavRail({ active, setActive }) {
  return (
    <div className="w-14 flex flex-col items-center py-3 gap-1 border-r shrink-0 z-20 overflow-y-auto lf-scroll"
         style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
      {VIEWS.map((v) => (
        <IconBtn key={v.id} icon={v.icon} title={v.label} testid={`nav-${v.id}-button`}
                 active={active === v.id} onClick={() => setActive(v.id)} />
      ))}
      <div className="flex-1 min-h-[8px]" />
      <IconBtn icon={Settings} title="Settings" testid="nav-settings-button"
               active={active === "settings"} onClick={() => setActive("settings")} />
    </div>
  );
}

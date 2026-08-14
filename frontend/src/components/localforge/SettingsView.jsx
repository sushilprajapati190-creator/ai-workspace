import React from "react";
import { Settings, Cpu, FolderLock, ShieldCheck, Info } from "lucide-react";
import { Panel, Badge, Overline, StatusDot } from "./primitives";

export default function SettingsView({ ollama }) {
  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6 max-w-3xl">
      <h2 className="lf-heading text-xl font-semibold text-slate-100 mb-1">Settings</h2>
      <p className="text-sm text-slate-500 mb-5">LocalForge runs local-first. No paid API keys are required for core operation.</p>

      <div className="space-y-3">
        <Panel className="p-4">
          <div className="flex items-center gap-2 mb-3"><Cpu size={15} className="text-indigo-400" /><Overline>AI Runtime</Overline></div>
          <Row k="Provider" v="Ollama (local)" />
          <Row k="Endpoint" v={ollama?.endpoint || "http://localhost:11434"} mono />
          <Row k="Status" v={<Badge color={ollama?.available ? "online" : "offline"}><StatusDot color={ollama?.available ? "online" : "offline"} />{ollama?.available ? "Online" : "Offline"}</Badge>} />
          <Row k="Version" v={ollama?.version || "—"} mono />
          <Row k="Models installed" v={ollama?.model_count ?? 0} mono />
          <Row k="Vision capable" v={ollama?.vision_available ? "Yes" : "None installed"} />
        </Panel>

        <Panel className="p-4">
          <div className="flex items-center gap-2 mb-3"><FolderLock size={15} className="text-amber-400" /><Overline>Workspace & Security</Overline></div>
          <Row k="Path traversal" v="Blocked outside workspace root" />
          <Row k="Dangerous commands" v="Detected & blocked (rm -rf /, mkfs, fork bombs…)" />
          <Row k="Secret redaction" v="Enabled on terminal & file output" />
          <Row k="Protected files" v=".env · credentials · private keys" mono />
        </Panel>

        <Panel className="p-4">
          <div className="flex items-center gap-2 mb-3"><Info size={15} className="text-cyan-400" /><Overline>About</Overline></div>
          <p className="text-sm text-slate-400 leading-relaxed">
            LocalForge AI is an autonomous, local-first software engineering workspace. It compiles
            requirements, plans task graphs, routes to the smallest capable local model, and executes
            real file, terminal, git and audit tools. Metadata is stored in a local SQLite database.
          </p>
        </Panel>
      </div>
    </div>
  );
}

const Row = ({ k, v, mono }) => (
  <div className="flex items-center justify-between py-1.5 border-b last:border-0 text-sm" style={{ borderColor: "var(--lf-border)" }}>
    <span className="text-slate-500">{k}</span>
    <span className={mono ? "lf-mono text-xs text-slate-300" : "text-slate-200"}>{v}</span>
  </div>
);

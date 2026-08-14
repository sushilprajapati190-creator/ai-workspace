import React from "react";
import { toast } from "sonner";
import { TerminalSquare, CornerDownLeft, Trash2, Copy } from "lucide-react";
import { api } from "../../lib/api";
import { Badge, cx } from "./primitives";

export default function TerminalView({ activeProject }) {
  const cwd = activeProject?.path || ".";
  const [cmd, setCmd] = React.useState("");
  const [history, setHistory] = React.useState([]);
  const [busy, setBusy] = React.useState(false);
  const endRef = React.useRef(null);

  React.useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [history]);

  const run = async () => {
    if (!cmd.trim() || busy) return;
    const c = cmd; setCmd(""); setBusy(true);
    setHistory((h) => [...h, { kind: "input", text: c }]);
    try {
      const r = await api.terminalRun(c, cwd);
      setHistory((h) => [...h, { kind: "output", ...r }]);
      if (r.blocked) toast.error("Command blocked by safety policy");
    } catch (e) {
      setHistory((h) => [...h, { kind: "output", error: "Request failed", exit_code: null }]);
    }
    setBusy(false);
  };

  return (
    <div className="flex-1 flex flex-col min-w-0" style={{ background: "var(--lf-canvas)" }}>
      <div className="h-9 flex items-center justify-between px-3 border-b shrink-0" style={{ background: "var(--lf-sidebar)", borderColor: "var(--lf-border)" }}>
        <div className="flex items-center gap-2">
          <TerminalSquare size={14} className="text-emerald-400" />
          <span className="text-xs text-slate-300 lf-mono">workspace: {cwd}</span>
        </div>
        <button onClick={() => setHistory([])} data-testid="terminal-clear" className="text-slate-500 hover:text-slate-200 flex items-center gap-1.5 text-xs"><Trash2 size={13} /> Clear</button>
      </div>

      <div className="flex-1 overflow-y-auto lf-scroll p-3 lf-mono text-[13px] leading-6" data-testid="terminal-output-container">
        {history.length === 0 && <div className="text-slate-600">Run real shell commands inside the workspace. Dangerous commands are blocked; secrets are redacted.</div>}
        {history.map((h, i) => h.kind === "input" ? (
          <div key={i} className="flex items-center gap-2 text-slate-200 mt-2">
            <span className="text-emerald-400">$</span><span>{h.text}</span>
            <Badge color="slate" className="ml-1 !text-[10px]">USER</Badge>
          </div>
        ) : (
          <div key={i} className="mb-1">
            {h.stdout && <pre className="whitespace-pre-wrap text-slate-300">{h.stdout}</pre>}
            {h.stderr && <pre className="whitespace-pre-wrap text-rose-400/90">{h.stderr}</pre>}
            {h.error && <pre className="whitespace-pre-wrap text-rose-400">{h.error}</pre>}
            {h.exit_code !== undefined && (
              <div className="flex items-center gap-2 mt-0.5 text-[11px]">
                <Badge color={h.exit_code === 0 ? "online" : "offline"}>exit {h.exit_code ?? "—"}</Badge>
                {h.duration_s != null && <span className="text-slate-600">{h.duration_s}s</span>}
              </div>
            )}
          </div>
        ))}
        <div ref={endRef} />
      </div>

      <div className="border-t p-2 shrink-0" style={{ borderColor: "var(--lf-border)", background: "var(--lf-sidebar)" }}>
        <div className="flex items-center gap-2 rounded-md px-3 h-9 border" style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>
          <span className="text-emerald-400 lf-mono">$</span>
          <input data-testid="terminal-input" value={cmd} onChange={(e) => setCmd(e.target.value)}
                 onKeyDown={(e) => e.key === "Enter" && run()} placeholder="e.g. ls -la, python --version, git status"
                 className="flex-1 bg-transparent outline-none text-slate-100 lf-mono text-[13px] placeholder:text-slate-600" />
          <button onClick={run} disabled={busy} className="text-slate-500 hover:text-slate-200"><CornerDownLeft size={15} /></button>
        </div>
      </div>
    </div>
  );
}

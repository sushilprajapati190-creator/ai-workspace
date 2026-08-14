import React from "react";
import Editor from "@monaco-editor/react";
import { toast } from "sonner";
import { Image as ImageIcon, Upload, Sparkles, Eye, X } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner, cx } from "./primitives";
import OllamaOfflinePanel from "./OllamaOfflinePanel";

export default function ScreenshotView({ ollama, refreshOllama }) {
  const [preview, setPreview] = React.useState(null);
  const [b64, setB64] = React.useState(null);
  const [prompt, setPrompt] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [result, setResult] = React.useState(null);
  const [retrying, setRetrying] = React.useState(false);
  const inputRef = React.useRef(null);

  const onFile = (file) => {
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) return toast.error("PNG, JPG or WEBP only");
    if (file.size > 8_000_000) return toast.error("Image exceeds 8MB");
    const reader = new FileReader();
    reader.onload = () => { setPreview(reader.result); setB64(reader.result); setResult(null); };
    reader.readAsDataURL(file);
  };

  const convert = async () => {
    if (!b64) return;
    setBusy(true); setResult(null);
    try {
      const r = await api.screenshotToCode(b64, prompt || null);
      setResult(r);
      if (r.ok) toast.success("Generated component");
      else toast.error(r.message || r.error || "Vision unavailable");
    } catch (e) { toast.error("Request failed"); }
    setBusy(false);
  };

  const retry = async () => { setRetrying(true); await refreshOllama(); setRetrying(false); };

  return (
    <div className="flex-1 overflow-y-auto lf-scroll p-6">
      <div className="mb-4">
        <h2 className="lf-heading text-xl font-semibold text-slate-100">Screenshot → Code</h2>
        <p className="text-sm text-slate-500">Upload a UI screenshot and convert it to React + Tailwind — using a local vision model. Vision is detected, never faked.</p>
      </div>

      <div className="flex items-center gap-2 mb-4">
        <Badge color={ollama?.vision_available ? "online" : "amber"} data-testid="vision-status-badge">
          <Eye size={12} /> {ollama?.vision_available ? "Vision model detected" : "No local vision model"}
        </Badge>
        {ollama?.available === false && <Badge color="offline">Ollama offline</Badge>}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="space-y-3">
          <input ref={inputRef} type="file" accept="image/png,image/jpeg,image/webp" className="hidden"
                 data-testid="screenshot-file-input" onChange={(e) => onFile(e.target.files?.[0])} />
          <div onClick={() => inputRef.current?.click()}
               onDragOver={(e) => e.preventDefault()}
               onDrop={(e) => { e.preventDefault(); onFile(e.dataTransfer.files?.[0]); }}
               data-testid="screenshot-dropzone"
               className="rounded-lg border-2 border-dashed cursor-pointer flex flex-col items-center justify-center py-12 transition-colors duration-150 hover:border-indigo-500/50"
               style={{ borderColor: "var(--lf-border-active)", background: "var(--lf-card)" }}>
            {preview ? (
              <div className="relative">
                <img src={preview} alt="reference" className="max-h-56 rounded-md" />
                <button onClick={(e) => { e.stopPropagation(); setPreview(null); setB64(null); setResult(null); }}
                        className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-rose-500 flex items-center justify-center"><X size={13} className="text-white" /></button>
              </div>
            ) : (
              <>
                <Upload size={26} className="text-slate-500 mb-3" />
                <div className="text-sm text-slate-300">Drop a screenshot or click to upload</div>
                <div className="text-xs text-slate-600 mt-1">PNG · JPG · WEBP · max 8MB</div>
              </>
            )}
          </div>
          <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={2}
                    placeholder="Optional: extra instructions (e.g. 'use a dark theme, make it responsive')"
                    data-testid="screenshot-prompt"
                    className="w-full rounded-md bg-transparent border p-2.5 text-sm text-slate-100 outline-none placeholder:text-slate-600 focus:border-indigo-500/50"
                    style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }} />
          <button onClick={convert} disabled={!b64 || busy} data-testid="convert-screenshot-btn"
                  className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-40" style={{ background: "var(--lf-accent)" }}>
            {busy ? <Spinner size={14} /> : <Sparkles size={14} />} Convert to code
          </button>
        </div>

        <div>
          {!result && <Empty icon={ImageIcon} title="Generated code appears here" sub="The reference screenshot is analyzed by a local vision model and turned into a React component." />}
          {result && !result.ok && (
            <Panel className="p-5" data-testid="vision-unavailable">
              <div className="flex items-center gap-2 mb-2"><Eye size={16} className="text-amber-400" /><span className="lf-heading text-sm font-semibold text-slate-200">Vision unavailable</span></div>
              <p className="text-sm text-slate-400 mb-3">{result.message || result.error}</p>
              {result.instructions && (
                <div className="space-y-1.5">
                  {result.instructions.map((c) => (
                    <code key={c} className="block lf-mono text-[13px] text-emerald-400 rounded px-3 py-1.5 border" style={{ background: "var(--lf-canvas)", borderColor: "var(--lf-border)" }}>$ {c}</code>
                  ))}
                </div>
              )}
              {result.ollama_available === false && (
                <div className="mt-4"><OllamaOfflinePanel endpoint={ollama?.endpoint || "http://localhost:11434"} onRetry={retry} retrying={retrying} /></div>
              )}
            </Panel>
          )}
          {result?.ok && (
            <Panel className="overflow-hidden" data-testid="vision-result">
              <div className="flex items-center justify-between px-3 py-2 border-b" style={{ borderColor: "var(--lf-border)" }}>
                <span className="lf-mono text-xs text-slate-300">GeneratedComponent.jsx</span>
                <Badge color="online">{result.model} · {result.output_tokens} tok · {result.total_time_s}s</Badge>
              </div>
              <div className="h-[420px]">
                <Editor value={result.code} language="javascript" theme="vs-dark"
                        options={{ readOnly: true, fontSize: 12, minimap: { enabled: false }, fontFamily: "JetBrains Mono, monospace" }} />
              </div>
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}

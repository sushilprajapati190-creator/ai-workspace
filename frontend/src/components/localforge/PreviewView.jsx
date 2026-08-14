import React from "react";
import { toast } from "sonner";
import { Monitor, Tablet, Smartphone, RefreshCw, ExternalLink, Radar, Globe, Camera } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Spinner, cx } from "./primitives";

const DEVICES = [
  { id: "desktop", label: "Desktop", icon: Monitor, width: "100%" },
  { id: "tablet", label: "Tablet", icon: Tablet, width: "768px" },
  { id: "mobile", label: "Mobile", icon: Smartphone, width: "390px" },
];

export default function PreviewView({ onCapture }) {
  const [url, setUrl] = React.useState("http://localhost:3000");
  const [src, setSrc] = React.useState("");
  const [device, setDevice] = React.useState("desktop");
  const [servers, setServers] = React.useState([]);
  const [key, setKey] = React.useState(0);
  const [capturing, setCapturing] = React.useState(false);
  const iframeRef = React.useRef(null);

  const detect = React.useCallback(async () => {
    try { const r = await api.previewDetect(); setServers(r.servers || []); if (r.servers?.[0] && !src) setUrl(r.servers[0].url); }
    catch (_) {}
  }, [src]);
  React.useEffect(() => { detect(); }, [detect]);

  const load = () => { setSrc(url); setKey((k) => k + 1); };
  const refresh = () => setKey((k) => k + 1);
  const dev = DEVICES.find((d) => d.id === device);

  const capture = async () => {
    setCapturing(true);
    try {
      const r = await api.previewScreenshot(url);
      if (!r.ok) { toast.error(r.error || "Screenshot failed"); setCapturing(false); return; }
      toast.success("Captured — opening in Visual QA");
      onCapture?.(r.image);
    } catch (_) { toast.error("Screenshot failed"); }
    setCapturing(false);
  };

  return (
    <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
      <div className="border-b px-4 py-2.5 shrink-0 flex flex-wrap items-center gap-2" style={{ background: "var(--lf-sidebar)", borderColor: "var(--lf-border)" }}>
        <div className="flex items-center gap-2 flex-1 min-w-[240px]">
          <Globe size={15} className="text-slate-500" />
          <input value={url} onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => e.key === "Enter" && load()}
                 data-testid="preview-url-input" placeholder="http://localhost:3000"
                 className="flex-1 h-8 px-3 rounded-md bg-transparent border outline-none text-sm text-slate-100 lf-mono focus:border-indigo-500/50" style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }} />
          <button onClick={load} data-testid="preview-load-btn" className="h-8 px-3 rounded-md text-sm font-medium text-white shrink-0" style={{ background: "var(--lf-accent)" }}>Load</button>
        </div>
        <div className="flex items-center gap-1 rounded-md border p-0.5" style={{ borderColor: "var(--lf-border)" }}>
          {DEVICES.map((d) => (
            <button key={d.id} onClick={() => setDevice(d.id)} data-testid={`device-${d.id}`}
                    className={cx("flex items-center gap-1.5 h-7 px-2.5 rounded text-xs transition-colors duration-150",
                      device === d.id ? "text-white" : "text-slate-400 hover:text-slate-200")}
                    style={device === d.id ? { background: "var(--lf-active)" } : {}}>
              <d.icon size={13} /> {d.label}
            </button>
          ))}
        </div>
        <button onClick={refresh} className="h-8 w-8 flex items-center justify-center rounded-md text-slate-400 hover:bg-white/5" data-testid="preview-refresh"><RefreshCw size={14} /></button>
        <button onClick={capture} disabled={capturing} data-testid="preview-capture-btn" className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md text-xs text-white disabled:opacity-60" style={{ background: "var(--lf-accent)" }}>
          {capturing ? <Spinner size={12} /> : <Camera size={13} />} Capture → Visual QA
        </button>
        {src && <a href={src} target="_blank" rel="noreferrer" className="h-8 w-8 flex items-center justify-center rounded-md text-slate-400 hover:bg-white/5"><ExternalLink size={14} /></a>}
      </div>

      {servers.length > 0 && (
        <div className="px-4 py-2 border-b flex items-center gap-2 flex-wrap" style={{ borderColor: "var(--lf-border)", background: "var(--lf-canvas)" }}>
          <Radar size={13} className="text-emerald-400" />
          <span className="text-xs text-slate-500">Detected dev servers:</span>
          {servers.map((s) => (
            <button key={s.port} onClick={() => { setUrl(s.url); setSrc(s.url); setKey((k) => k + 1); }} data-testid={`detected-server-${s.port}`}>
              <Badge color="online" className="cursor-pointer hover:opacity-80">localhost:{s.port}</Badge>
            </button>
          ))}
        </div>
      )}

      <div className="flex-1 min-h-0 flex items-start justify-center overflow-auto lf-scroll p-4" style={{ background: "var(--lf-canvas)" }}>
        {src ? (
          <div className="h-full transition-all duration-300 rounded-lg overflow-hidden border shadow-2xl"
               style={{ width: dev.width, maxWidth: "100%", borderColor: "var(--lf-border-active)" }}>
            <iframe key={key} ref={iframeRef} src={src} title="preview" sandbox="allow-scripts allow-same-origin allow-forms allow-popups" className="w-full h-full bg-white" data-testid="preview-iframe" />
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <div className="w-12 h-12 rounded-xl flex items-center justify-center mb-4" style={{ background: "var(--lf-card)", border: "1px solid var(--lf-border)" }}><Monitor size={22} className="text-slate-500" /></div>
            <div className="lf-heading text-slate-200 font-semibold">Live Preview</div>
            <div className="text-sm text-slate-500 mt-1.5 max-w-md">Enter a local dev-server URL (or pick a detected one) to preview it at desktop, tablet and mobile widths.</div>
          </div>
        )}
      </div>
    </div>
  );
}

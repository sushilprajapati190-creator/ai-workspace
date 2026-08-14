import React from "react";
import { toast } from "sonner";
import { GitCompare, Upload, X, Layers, Sparkles } from "lucide-react";
import { api } from "../../lib/api";
import { Panel, Badge, Overline, Empty, Spinner, ScoreRing, cx } from "./primitives";

function Dropzone({ label, image, onFile, onClear, testid }) {
  const ref = React.useRef(null);
  const pick = (file) => {
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) return toast.error("PNG, JPG or WEBP only");
    const r = new FileReader();
    r.onload = () => onFile(r.result);
    r.readAsDataURL(file);
  };
  return (
    <div>
      <Overline className="mb-1.5">{label}</Overline>
      <input ref={ref} type="file" accept="image/png,image/jpeg,image/webp" className="hidden"
             data-testid={testid} onChange={(e) => pick(e.target.files?.[0])} />
      <div onClick={() => ref.current?.click()}
           onDragOver={(e) => e.preventDefault()}
           onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files?.[0]); }}
           className="rounded-lg border-2 border-dashed cursor-pointer flex items-center justify-center h-44 transition-colors duration-150 hover:border-indigo-500/50 overflow-hidden"
           style={{ borderColor: "var(--lf-border-active)", background: "var(--lf-card)" }}>
        {image ? (
          <div className="relative">
            <img src={image} alt={label} className="max-h-40 rounded" />
            <button onClick={(e) => { e.stopPropagation(); onClear(); }} className="absolute -top-2 -right-2 w-6 h-6 rounded-full bg-rose-500 flex items-center justify-center"><X size={13} className="text-white" /></button>
          </div>
        ) : (
          <div className="text-center"><Upload size={22} className="text-slate-500 mx-auto mb-2" /><div className="text-xs text-slate-500">Upload {label.toLowerCase()}</div></div>
        )}
      </div>
    </div>
  );
}

export default function VisualQAView({ seed }) {
  const [ref, setRef] = React.useState(null);
  const [gen, setGen] = React.useState(null);
  const [busy, setBusy] = React.useState(false);
  const [result, setResult] = React.useState(null);

  React.useEffect(() => {
    if (seed?.generated) { setGen(seed.generated); setResult(null); toast("Preview screenshot loaded as 'Generated' — add a reference to compare"); }
    if (seed?.reference) setRef(seed.reference);
  }, [seed]);

  const compare = async () => {
    if (!ref || !gen) return toast.error("Upload both images");
    setBusy(true); setResult(null);
    try {
      const r = await api.visualCompare(ref, gen);
      setResult(r);
      if (!r.ok) toast.error(r.error);
    } catch (e) { toast.error("Compare failed"); }
    setBusy(false);
  };

  return (
    <div className="p-6">
      <div className="mb-4">
        <h2 className="lf-heading text-xl font-semibold text-slate-100">Visual QA — Reference vs Generated</h2>
        <p className="text-sm text-slate-500">Real pixel, color and layout difference scoring with a diff heatmap. No invented similarity percentages.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
        <Dropzone label="Reference" image={ref} onFile={(d) => { setRef(d); setResult(null); }} onClear={() => setRef(null)} testid="vqa-reference-input" />
        <Dropzone label="Generated" image={gen} onFile={(d) => { setGen(d); setResult(null); }} onClear={() => setGen(null)} testid="vqa-generated-input" />
      </div>

      <button onClick={compare} disabled={!ref || !gen || busy} data-testid="vqa-compare-btn"
              className="inline-flex items-center gap-2 h-9 px-4 rounded-md text-sm font-medium text-white disabled:opacity-40 mb-5" style={{ background: "var(--lf-accent)" }}>
        {busy ? <Spinner size={14} /> : <GitCompare size={14} />} Compare
      </button>

      {result?.ok && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4" data-testid="vqa-result">
          <Panel className="p-4 flex flex-col items-center justify-center">
            <div className="relative flex items-center justify-center mb-2">
              <ScoreRing score={result.overall_similarity} size={90} />
              <span className="absolute lf-mono text-2xl font-bold text-slate-100">{result.overall_similarity}</span>
            </div>
            <Badge color={result.overall_similarity >= 85 ? "online" : result.overall_similarity >= 70 ? "cyan" : result.overall_similarity >= 50 ? "amber" : "rose"}>{result.verdict}</Badge>
            <div className="w-full mt-4 space-y-2">
              {Object.entries(result.metrics).filter(([k]) => k !== "mse").map(([k, v]) => (
                <div key={k}>
                  <div className="flex justify-between text-xs mb-1"><span className="text-slate-500 capitalize">{k.replace("_", " ")}</span><span className="lf-mono text-slate-300">{v}%</span></div>
                  <div className="h-1.5 rounded-full overflow-hidden" style={{ background: "var(--lf-hover)" }}>
                    <div className="h-full rounded-full" style={{ width: `${v}%`, background: v >= 80 ? "#10B981" : v >= 55 ? "#F59E0B" : "#EF4444" }} />
                  </div>
                </div>
              ))}
            </div>
          </Panel>

          <Panel className="p-4">
            <div className="flex items-center gap-2 mb-3"><Layers size={15} className="text-cyan-400" /><Overline>Difference heatmap</Overline></div>
            <img src={result.heatmap} alt="diff heatmap" className="w-full rounded-md" style={{ imageRendering: "pixelated" }} />
            <div className="flex items-center gap-3 mt-2 text-[11px] text-slate-500">
              <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-blue-500" /> match</span>
              <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-red-500" /> difference</span>
            </div>
          </Panel>

          <Panel className="p-4">
            <div className="flex items-center gap-2 mb-3"><Sparkles size={15} className="text-violet-400" /><Overline>Divergent regions ({result.divergent_regions.length})</Overline></div>
            {result.divergent_regions.length === 0 ? <div className="text-sm text-emerald-400">No significant regional differences ✓</div> : (
              <div className="space-y-1.5">
                {result.divergent_regions.map((r, i) => (
                  <div key={i} className="flex items-center justify-between text-xs">
                    <span className="text-slate-400 lf-mono">grid [{r.row},{r.col}]</span>
                    <Badge color={r.delta > 60 ? "rose" : "amber"}>Δ {r.delta}</Badge>
                  </div>
                ))}
                <p className="text-[11px] text-slate-600 mt-2">Regions on a {result.region_grid}×{result.region_grid} grid with the largest brightness divergence.</p>
              </div>
            )}
          </Panel>
        </div>
      )}
      {!result && <Empty icon={GitCompare} title="Upload a reference and a generated screenshot" sub="LocalForge computes real per-pixel, color-histogram and block-structural differences and highlights the divergent regions." />}
    </div>
  );
}

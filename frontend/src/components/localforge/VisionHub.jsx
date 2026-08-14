import React from "react";
import { Image as ImageIcon, GitCompare } from "lucide-react";
import { cx } from "./primitives";
import ScreenshotView from "./ScreenshotView";
import VisualQAView from "./VisualQAView";

export default function VisionHub({ ollama, refreshOllama, seed }) {
  const [tab, setTab] = React.useState(seed?.generated ? "visualqa" : "screenshot");
  React.useEffect(() => { if (seed?.generated) setTab("visualqa"); }, [seed]);
  return (
    <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
      <div className="flex gap-1 px-6 pt-4 border-b shrink-0" style={{ borderColor: "var(--lf-border)" }}>
        <button onClick={() => setTab("screenshot")} data-testid="vision-tab-screenshot"
                className={cx("flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 -mb-px transition-colors duration-150",
                  tab === "screenshot" ? "text-slate-100 border-indigo-500" : "text-slate-500 border-transparent hover:text-slate-300")}>
          <ImageIcon size={14} /> Screenshot → Code
        </button>
        <button onClick={() => setTab("visualqa")} data-testid="vision-tab-visualqa"
                className={cx("flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 -mb-px transition-colors duration-150",
                  tab === "visualqa" ? "text-slate-100 border-indigo-500" : "text-slate-500 border-transparent hover:text-slate-300")}>
          <GitCompare size={14} /> Visual QA
        </button>
      </div>
      <div className="flex-1 overflow-y-auto lf-scroll">
        {tab === "screenshot" ? <ScreenshotView ollama={ollama} refreshOllama={refreshOllama} /> : <VisualQAView seed={seed} />}
      </div>
    </div>
  );
}

import React from "react";
import Editor, { DiffEditor } from "@monaco-editor/react";
import { toast } from "sonner";
import { File, Folder, FolderOpen, RefreshCw, Save, GitCompare, Circle, ShieldAlert } from "lucide-react";
import { api } from "../../lib/api";
import { Empty, Overline, Badge, cx } from "./primitives";
import {
  AlertDialog, AlertDialogContent, AlertDialogHeader, AlertDialogTitle,
  AlertDialogDescription, AlertDialogFooter, AlertDialogCancel, AlertDialogAction,
} from "../ui/alert-dialog";

function buildTree(items, root) {
  const nodes = {};
  const rootChildren = [];
  const rel = (p) => (root && root !== "." ? p.replace(root + "/", "") : p);
  for (const it of items) {
    const parts = rel(it.path).split("/");
    let level = rootChildren;
    let acc = root && root !== "." ? root : "";
    parts.forEach((seg, i) => {
      acc = acc ? `${acc}/${seg}` : seg;
      let node = nodes[acc];
      if (!node) {
        node = { name: seg, path: acc, type: i === parts.length - 1 ? it.type : "dir", children: [] };
        nodes[acc] = node;
        level.push(node);
      }
      level = node.children;
    });
  }
  return rootChildren;
}

function sortNodes(nodes) {
  return [...nodes].sort((a, b) => {
    if (a.type !== b.type) return a.type === "dir" ? -1 : 1;
    return a.name.localeCompare(b.name);
  });
}

// Flatten the tree into visible rows (iterative — no recursive JSX component).
function flatten(nodes, expanded, depth, out) {
  for (const node of sortNodes(nodes)) {
    out.push({ node, depth });
    if (node.type === "dir" && expanded.has(node.path)) {
      flatten(node.children, expanded, depth + 1, out);
    }
  }
  return out;
}

export default function ExplorerView({ activeProject }) {
  const root = activeProject?.path || ".";
  const [tree, setTree] = React.useState([]);
  const [expanded, setExpanded] = React.useState(new Set());
  const [loading, setLoading] = React.useState(false);
  const [file, setFile] = React.useState(null);
  const [original, setOriginal] = React.useState("");
  const [value, setValue] = React.useState("");
  const [diff, setDiff] = React.useState(false);
  const [guard, setGuard] = React.useState(null); // {reason}
  const dirty = file && value !== original;

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const r = await api.filesList(root, 3);
      const t = buildTree(r.items || [], r.root === "." ? "" : r.root);
      setTree(t);
      setExpanded(new Set(t.filter((n) => n.type === "dir").slice(0, 1).map((n) => n.path)));
    } catch (e) { toast.error("Failed to list files"); }
    setLoading(false);
  }, [root]);

  React.useEffect(() => { load(); }, [load]);

  const toggle = (path) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path); else next.add(path);
      return next;
    });
  };

  const open = async (path) => {
    try {
      const r = await api.filesRead(path);
      if (r.error) return toast.error(r.error);
      if (r.binary) return toast.error("Binary file — cannot edit");
      setFile(r); setOriginal(r.content); setValue(r.content); setDiff(false);
    } catch (e) { toast.error("Failed to read file"); }
  };

  const doWrite = async (approve) => {
    const r = await api.writeFile(file.path, value, approve);
    if (r.protected && !approve) { setGuard({ reason: r.reason }); return; }
    if (r.error) return toast.error(r.error);
    setOriginal(value);
    toast.success(approve ? `Saved with approval (${r.action})` : `Saved (${r.action})`);
  };

  const save = async () => {
    try { await doWrite(false); } catch (e) { toast.error("Save failed"); }
  };

  const approveSave = async () => {
    setGuard(null);
    try { await doWrite(true); } catch (e) { toast.error("Save failed"); }
  };

  const rows = flatten(tree, expanded, 0, []);

  const onRowClick = (node) => {
    if (node.type === "dir") toggle(node.path);
    else open(node.path);
  };

  const rowIcon = (node) => {
    if (node.type === "dir") {
      return expanded.has(node.path)
        ? <FolderOpen size={14} className="text-indigo-400 shrink-0" />
        : <Folder size={14} className="text-slate-500 shrink-0" />;
    }
    return <File size={14} className="text-slate-600 shrink-0" />;
  };

  return (
    <div className="flex-1 flex min-w-0 overflow-hidden">
      <div className="w-64 border-r shrink-0 flex flex-col" style={{ background: "var(--lf-sidebar)", borderColor: "var(--lf-border)" }}>
        <div className="h-9 flex items-center justify-between px-3 border-b" style={{ borderColor: "var(--lf-border)" }}>
          <Overline>Explorer · {root}</Overline>
          <button onClick={load} data-testid="explorer-refresh" className="text-slate-500 hover:text-slate-200">
            <RefreshCw size={13} className={loading ? "lf-spin" : ""} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto lf-scroll p-1.5">
          {rows.length === 0 && <div className="text-xs text-slate-600 p-2">No files</div>}
          {rows.map(({ node, depth }) => (
            <button
              key={node.path}
              data-testid={`file-node-${node.name}`}
              onClick={() => onRowClick(node)}
              className={cx("w-full flex items-center gap-1.5 py-1 rounded text-left text-sm hover:bg-white/5 transition-colors duration-150",
                file?.path === node.path ? "text-slate-100 bg-white/5" : "text-slate-400")}
              style={{ paddingLeft: 6 + depth * 12 }}>
              {rowIcon(node)}
              <span className="truncate">{node.name}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 flex flex-col min-w-0">
        {file ? (
          <>
            <div className="h-9 flex items-center justify-between px-3 border-b shrink-0" style={{ background: "var(--lf-panel)", borderColor: "var(--lf-border)" }}>
              <div className="flex items-center gap-1.5 text-xs text-slate-400 lf-mono truncate">
                <span className="text-slate-200">{file.path}</span>
                {dirty && <Circle size={7} className="text-amber-400 fill-amber-400" />}
              </div>
              <div className="flex items-center gap-1">
                <button onClick={() => setDiff((v) => !v)} data-testid="toggle-diff"
                        className={cx("flex items-center gap-1.5 h-7 px-2 rounded text-xs hover:bg-white/5", diff ? "text-indigo-300" : "text-slate-400")}>
                  <GitCompare size={13} /> Diff
                </button>
                {diff && dirty && (
                  <>
                    <button onClick={save} className="h-7 px-2 rounded text-xs text-emerald-400 hover:bg-white/5" data-testid="accept-diff">Accept</button>
                    <button onClick={() => setValue(original)} className="h-7 px-2 rounded text-xs text-rose-400 hover:bg-white/5" data-testid="reject-diff">Reject</button>
                  </>
                )}
                <button onClick={save} disabled={!dirty} data-testid="save-file"
                        className="flex items-center gap-1.5 h-7 px-2.5 rounded text-xs font-medium text-white disabled:opacity-40" style={{ background: "var(--lf-accent)" }}>
                  <Save size={12} /> Save
                </button>
              </div>
            </div>
            <div className="flex-1 min-h-0" data-testid="monaco-editor-container">
              {diff ? (
                <DiffEditor original={original} modified={value} language={file.language} theme="vs-dark"
                            options={{ renderSideBySide: true, readOnly: false, fontSize: 13, minimap: { enabled: false }, automaticLayout: true }}
                            onMount={(ed) => ed.getModifiedEditor().onDidChangeModelContent(() => setValue(ed.getModifiedEditor().getValue()))} />
              ) : (
                <Editor value={value} language={file.language} theme="vs-dark" onChange={(v) => setValue(v || "")}
                        options={{ fontSize: 13, minimap: { enabled: true }, fontFamily: "JetBrains Mono, monospace", scrollBeyondLastLine: false, automaticLayout: true }} />
              )}
            </div>
          </>
        ) : (
          <Empty icon={File} title="Select a file" sub="Browse the workspace tree and open any file in the Monaco editor. Edits are written to the real filesystem." />
        )}
      </div>

      <AlertDialog open={!!guard} onOpenChange={(o) => !o && setGuard(null)}>
        <AlertDialogContent data-testid="protected-file-dialog" style={{ background: "var(--lf-card)", borderColor: "var(--lf-border-active)" }}>
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2 text-slate-100">
              <ShieldAlert size={18} className="text-amber-400" /> Protected file
            </AlertDialogTitle>
            <AlertDialogDescription className="text-slate-400">
              <span className="lf-mono text-slate-300">{file?.path}</span> is protected
              {guard?.reason && <> — detected as a <Badge color="amber" className="mx-1">{guard.reason}</Badge> file</>}.
              LocalForge never modifies protected files (.env, auth, payments, migrations) without explicit approval.
              Do you want to save your changes anyway?
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel data-testid="protected-cancel" className="bg-transparent border text-slate-300" style={{ borderColor: "var(--lf-border)" }}>Cancel</AlertDialogCancel>
            <AlertDialogAction data-testid="protected-approve" onClick={approveSave} className="text-white" style={{ background: "#F59E0B" }}>Approve & save</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

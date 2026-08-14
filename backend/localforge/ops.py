"""Ops engines: safe checkpoints + rollback, self-healing build loop, one-click
improve, and screenshot->code vision. All operations are real."""
import base64
import binascii
import json
import os
import re
import time
from pathlib import Path

from . import db, tools, audits, ollama_client, router as mrouter

SKIP = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv", "venv", ".next", ".localforge"}
TEXT_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".css", ".html", ".json", ".md",
            ".txt", ".yml", ".yaml", ".sql", ".env.example"}
MAX_SNAP_BYTES = 300_000


# ---------------- Checkpoints + rollback ----------------

def _snapshot_files(base):
    snap = {}
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() not in TEXT_EXT:
                continue
            try:
                if p.stat().st_size > MAX_SNAP_BYTES:
                    continue
                snap[str(p.relative_to(tools.WORKSPACE))] = p.read_text(errors="ignore")
            except Exception:
                continue
            if len(snap) >= 800:
                return snap
    return snap


def create_checkpoint(project_id, path, label="checkpoint"):
    base = tools._safe(path)
    snap = _snapshot_files(base)
    cid = db.new_id()
    cp_dir = base / ".localforge" / "checkpoints"
    cp_dir.mkdir(parents=True, exist_ok=True)
    (cp_dir / f"{cid}.json").write_text(json.dumps(snap))
    db.execute("INSERT INTO checkpoints (id, project_id, label, files, ts) VALUES (?,?,?,?,?)",
               (cid, project_id, label, db.dumps({"count": len(snap), "path": str(base)}), db.now_iso()))
    return {"checkpoint_id": cid, "files_captured": len(snap), "label": label}


def list_checkpoints(project_id):
    rows = db.query("SELECT id, label, files, ts FROM checkpoints WHERE project_id=? ORDER BY ts DESC", (project_id,))
    for r in rows:
        r["files"] = db.loads(r.get("files"), {})
    return rows


def rollback(project_id, cid):
    row = db.query_one("SELECT files FROM checkpoints WHERE id=? AND project_id=?", (cid, project_id))
    if not row:
        return {"error": "Checkpoint not found"}
    meta = db.loads(row.get("files"), {})
    base = Path(meta.get("path", str(tools.WORKSPACE)))
    snap_file = base / ".localforge" / "checkpoints" / f"{cid}.json"
    if not snap_file.exists():
        return {"error": "Snapshot data missing"}
    snap = json.loads(snap_file.read_text())
    restored, skipped = 0, 0
    for rel, content in snap.items():
        if tools.is_protected(rel):
            skipped += 1
            continue
        try:
            p = tools._safe(rel)
            if not p.exists() or p.read_text(errors="ignore") != content:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
                restored += 1
        except Exception:
            skipped += 1
    return {"checkpoint_id": cid, "restored": restored, "skipped_protected": skipped,
            "total_in_snapshot": len(snap)}


# ---------------- Self-healing build loop ----------------

ERROR_CLASSES = [
    ("ModuleNotFound", re.compile(r"(ModuleNotFoundError|Cannot find module|Module not found|ImportError)")),
    ("SyntaxError", re.compile(r"(SyntaxError|Unexpected token|Parsing error|IndentationError)")),
    ("TypeError", re.compile(r"TypeError")),
    ("NameError", re.compile(r"(NameError|is not defined|ReferenceError)")),
    ("TestFailure", re.compile(r"(FAILED|AssertionError|✕|failing)")),
    ("DependencyError", re.compile(r"(npm ERR|yarn error|peer dep|version solving failed)")),
]


def detect_build_command(base):
    if (base / "package.json").exists():
        try:
            pkg = json.loads((base / "package.json").read_text())
            scripts = pkg.get("scripts", {})
            if "build" in scripts:
                return "yarn build"
            if "test" in scripts:
                return "yarn test"
        except Exception:
            pass
    if (base / "requirements.txt").exists() or list(base.glob("*.py")):
        return "python -m compileall -q ."
    return "echo 'no build command detected'"


def classify_error(output):
    for name, pat in ERROR_CLASSES:
        if pat.search(output or ""):
            return name
    return "UnknownError"


PATCH_RE = re.compile(r"<<<FILE:\s*(.+?)>>>\s*\n(.*?)\n<<<END>>>", re.DOTALL)


def _parse_patches(text):
    """Extract file patches emitted in the strict <<<FILE: path>>> ... <<<END>>> format."""
    patches = []
    for m in PATCH_RE.finditer(text or ""):
        path = m.group(1).strip().strip("`").strip()
        body = m.group(2)
        # Strip a leading ```lang fence and trailing ``` if the model added one.
        body = re.sub(r"^```[a-zA-Z0-9]*\n", "", body)
        body = re.sub(r"\n```\s*$", "", body)
        if path:
            patches.append({"path": path, "content": body})
    return patches


def _apply_patches(patches):
    applied, blocked = [], []
    for p in patches:
        res = tools.write_file(p["path"], p["content"])
        if res.get("error"):
            blocked.append({"path": p["path"], "reason": res.get("reason", res["error"])})
        else:
            applied.append(p["path"])
    return applied, blocked


def heal_build(project_id, path, command=None, max_attempts=5, auto_patch=True, cb=None):
    base = tools._safe(path)
    cmd = command or detect_build_command(base)
    ostatus = ollama_client.status()
    available_models = [m["name"] for m in ostatus["models"]]
    attempts = []
    seq = 0
    checkpoint_id = None

    def emit(status, detail):
        nonlocal seq
        seq += 1
        ev = {"seq": seq, "type": "heal", "status": status, "detail": detail, "ts": db.now_iso()}
        if cb:
            cb(ev)
        return ev

    for i in range(1, max_attempts + 1):
        emit("running", {"attempt": i, "command": cmd})
        res = tools.run_command(cmd, str(base.relative_to(tools.WORKSPACE)) or ".", timeout=90)
        combined = (res.get("stdout", "") + "\n" + res.get("stderr", "")) if not res.get("blocked") else res.get("error", "")
        if res.get("exit_code") == 0:
            attempts.append({"attempt": i, "command": cmd, "exit_code": 0, "status": "passed"})
            emit("done", {"attempt": i, "result": "build passed"})
            return {"status": "healed" if i > 1 else "passed", "command": cmd, "attempts": attempts,
                    "checkpoint_id": checkpoint_id, "final": "Build succeeded." if i == 1 else f"Build healed after {i - 1} fix attempt(s)."}

        ec = classify_error(combined)
        known = db.query_one(
            "SELECT content FROM memory WHERE project_id=? AND kind='debug' AND mkey=? ORDER BY ts DESC LIMIT 1",
            (project_id, ec))
        attempt = {"attempt": i, "command": cmd, "exit_code": res.get("exit_code"),
                   "error_class": ec, "output": tools.redact(combined[-1500:]),
                   "known_fix": known["content"] if known else None}

        if not ostatus["available"]:
            attempt["status"] = "blocked"
            attempts.append(attempt)
            emit("blocked", {"attempt": i, "error_class": ec,
                             "reason": "Ollama offline - cannot auto-generate a fix."})
            return {"status": "blocked", "command": cmd, "attempts": attempts, "checkpoint_id": checkpoint_id,
                    "final": f"Build failed ({ec}). Start Ollama to enable autonomous fixing.", "error_class": ec}

        # Ollama available: ask for concrete file patches, apply, then loop to re-run.
        rt = mrouter.route(f"fix build error {ec}", "SMART", False, 0, available_models)
        model = rt["selected_model"]
        try:
            gen = ollama_client.generate(
                model,
                f"The build command `{cmd}` failed with error class {ec}.\n\nOutput:\n{combined[-2500:]}\n\n"
                "Fix the root cause. For every file you change, output the COMPLETE new file content "
                "in EXACTLY this format (no other prose):\n"
                "<<<FILE: relative/path.ext>>>\n<full file content>\n<<<END>>>",
                system="You are a senior engineer fixing a failing build. Output only file patches in the required format.",
                timeout=180)
            attempt["model"] = model
            db.execute("INSERT INTO memory (id, project_id, kind, mkey, content, meta, ts) VALUES (?,?,?,?,?,?,?)",
                       (db.new_id(), project_id, "debug", ec, gen["text"][:1500], db.dumps({"command": cmd}), db.now_iso()))
        except Exception as e:
            attempt["status"] = "error"
            attempt["fix_suggested"] = str(e)
            attempts.append(attempt)
            emit("error", {"attempt": i, "error": str(e)})
            return {"status": "error", "command": cmd, "attempts": attempts, "checkpoint_id": checkpoint_id,
                    "final": f"Model call failed: {e}"}

        patches = _parse_patches(gen["text"]) if auto_patch else []
        if not patches:
            attempt["status"] = "suggested"
            attempt["fix_suggested"] = gen["text"][:2000]
            attempts.append(attempt)
            emit("suggested", {"attempt": i, "error_class": ec})
            return {"status": "needs_review", "command": cmd, "attempts": attempts, "checkpoint_id": checkpoint_id,
                    "final": f"Build failed ({ec}). A fix was suggested but no applyable patch was produced.", "error_class": ec}

        if checkpoint_id is None:
            checkpoint_id = create_checkpoint(project_id, path, "pre-auto-patch")["checkpoint_id"]
        applied, blocked = _apply_patches(patches)
        attempt["status"] = "patched"
        attempt["patched_files"] = applied
        attempt["blocked_files"] = blocked
        attempts.append(attempt)
        emit("patched", {"attempt": i, "applied": applied, "blocked": blocked})
        if blocked and not applied:
            return {"status": "needs_approval", "command": cmd, "attempts": attempts, "checkpoint_id": checkpoint_id,
                    "final": "Fix requires editing protected files - approve in the guard dialog.",
                    "blocked_files": blocked}
        # loop: re-run build on next iteration.

    return {"status": "unresolved", "command": cmd, "attempts": attempts, "checkpoint_id": checkpoint_id,
            "final": f"Reached {max_attempts} attempts without a passing build. Rolled-back point available."}


# ---------------- One-click improve ----------------

CONSOLE_RE = re.compile(r"^\s*console\.(log|debug|info)\([^;]*\);?\s*$")


def analyze_improvements(path):
    audit = audits.run_audit(path, "all")
    health = audits.project_health(path)
    buckets = {"CRITICAL": [], "HIGH": [], "MEDIUM": [], "LOW": []}
    safe_fixable = 0
    for cat, data in audit["categories"].items():
        for f in data["findings"]:
            item = {"category": cat, "title": f["title"], "file": f["file"],
                    "line": f["line"], "severity": f["severity"],
                    "safe_fix": f["title"].startswith("console.log")}
            if item["safe_fix"]:
                safe_fixable += 1
            buckets.get(f["severity"], buckets["LOW"]).append(item)
    return {"health": health, "overall_score": audit["overall_score"],
            "buckets": buckets, "safe_fixable_count": safe_fixable,
            "counts": {k: len(v) for k, v in buckets.items()}}


def apply_safe_fixes(project_id, path):
    """Deterministically remove stray console.log/debug/info lines. Reversible via
    the checkpoint created immediately before."""
    cp = create_checkpoint(project_id, path, "pre-improve-safe-fixes")
    base = tools._safe(path)
    removed, files_changed = 0, 0
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() not in {".js", ".jsx", ".ts", ".tsx"} or p.stat().st_size > 500_000:
                continue
            try:
                lines = p.read_text(errors="ignore").splitlines()
            except Exception:
                continue
            kept = [ln for ln in lines if not CONSOLE_RE.match(ln)]
            n = len(lines) - len(kept)
            if n > 0:
                p.write_text("\n".join(kept) + ("\n" if lines and lines[-1] == "" else ""), encoding="utf-8")
                removed += n
                files_changed += 1
    return {"checkpoint_id": cp["checkpoint_id"], "console_statements_removed": removed,
            "files_changed": files_changed,
            "note": "Safe fixes applied. Use the checkpoint to roll back if needed."}


# ---------------- Vision: screenshot -> code ----------------

MAGIC = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpeg", b"RIFF": "webp"}


def _validate_image(b64):
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        return None, "Invalid base64 image data."
    if len(raw) > 8_000_000:
        return None, "Image exceeds 8MB limit."
    fmt = None
    for magic, name in MAGIC.items():
        if raw.startswith(magic):
            fmt = name
            break
    if not fmt:
        return None, "Unsupported image format (PNG, JPG, WEBP only)."
    return b64, None


def screenshot_to_code(image_b64, prompt=None):
    clean, err = _validate_image(image_b64)
    if err:
        return {"ok": False, "error": err}
    st = ollama_client.status()
    if not st["available"]:
        return {"ok": False, "vision_available": False, "ollama_available": False,
                "message": "Ollama runtime is offline.",
                "instructions": ["ollama serve", "ollama pull llava:latest"]}
    vision_models = [m["name"] for m in st["models"] if m["capabilities"]["vision"]]
    if not vision_models:
        return {"ok": False, "vision_available": False, "ollama_available": True,
                "message": "No compatible local vision model is currently installed.",
                "requirement": "Install a vision-capable model to convert screenshots to code.",
                "instructions": ["ollama pull llava:latest", "ollama pull qwen2.5-vl:7b"]}
    model = vision_models[0]
    sys = ("You are an expert frontend engineer. Given a UI screenshot, produce a single "
           "self-contained React + Tailwind CSS component that faithfully reproduces the layout, "
           "spacing, typography and colors. Output only code.")
    p = prompt or "Convert this screenshot into a React + Tailwind component. Preserve layout, spacing, colors and typography."
    try:
        gen = ollama_client.generate(model, p, system=sys, images=[clean], timeout=240)
        return {"ok": True, "vision_available": True, "model": model,
                "code": gen["text"], "output_tokens": gen["output_tokens"],
                "total_time_s": gen["total_time_s"]}
    except Exception as e:
        return {"ok": False, "vision_available": True, "model": model, "error": str(e)}

"""Real tool system - file, terminal and git operations with security controls.

All paths are constrained to LOCALFORGE_WORKSPACE (path-traversal protected).
Terminal execution has timeouts, dangerous-command detection and secret
redaction. Nothing here is faked.
"""
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

WORKSPACE = Path(os.environ.get("LOCALFORGE_WORKSPACE", "/app")).resolve()

DANGEROUS_PATTERNS = [
    r"\brm\s+-rf\s+/(?!app)", r":\(\)\s*\{", r"\bmkfs\b", r"\bdd\s+if=",
    r">\s*/dev/sd", r"\bshutdown\b", r"\breboot\b", r"\bchmod\s+-R\s+777\s+/",
    r"curl[^|]*\|\s*(sudo\s+)?(ba)?sh", r"\bsudo\s+rm", r"\bgit\s+push\b",
]
SECRET_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|bearer)\s*[:=]\s*['\"]?([A-Za-z0-9._\-]{8,})"), r"\1=***REDACTED***"),
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "***REDACTED***"),
    (re.compile(r"(?i)mongodb(\+srv)?://[^\s]+"), "mongodb://***REDACTED***"),
]

PROTECTED_DEFAULT = [".env", ".env.local", "credentials", "id_rsa", "id_ed25519"]
# Path-substring patterns that mark auth / payment / secret / migration files.
PROTECTED_PATTERNS = [
    ("environment file", [".env"]),
    ("credentials", ["credential", "secret", "private_key", "id_rsa", "id_ed25519", ".pem", ".key"]),
    ("authentication", ["/auth", "auth.py", "auth.js", "login", "jwt", "passport", "session"]),
    ("payments", ["payment", "stripe", "billing", "checkout", "subscription", "razorpay"]),
    ("database migration", ["migration", "/migrations/", "alembic", "schema.sql"]),
]


def _safe(path):
    p = (WORKSPACE / path).resolve() if not os.path.isabs(path) else Path(path).resolve()
    if not str(p).startswith(str(WORKSPACE)):
        raise ValueError(f"Path escapes workspace: {path}")
    return p


def redact(text):
    if not text:
        return text
    for pat, repl in SECRET_PATTERNS:
        text = pat.sub(repl, text)
    return text


def is_dangerous(cmd):
    for pat in DANGEROUS_PATTERNS:
        if re.search(pat, cmd):
            return True
    return False


def is_protected(path, extra=None):
    name = os.path.basename(path)
    protected = set(PROTECTED_DEFAULT) | set(extra or [])
    if name in protected or path in protected:
        return True
    return classify_protected(path) is not None


def classify_protected(path):
    """Return a human reason if the path looks sensitive, else None."""
    low = path.lower().replace("\\", "/")
    name = os.path.basename(low)
    if name in (n.lower() for n in PROTECTED_DEFAULT):
        return "environment / credential file"
    for reason, needles in PROTECTED_PATTERNS:
        if any(nd in low for nd in needles):
            return reason
    return None


# ---------------- File tools ----------------

def list_directory(path=".", depth=1):
    base = _safe(path)
    if not base.exists():
        return {"error": f"Not found: {path}"}
    items = []
    skip = {"node_modules", ".git", "__pycache__", ".next", "dist", "build",
            ".venv", "venv", ".cache", "wallet"}
    base_depth = len(base.parts)
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith(".")][:200]
        cur = len(Path(root).parts) - base_depth
        if cur >= depth:
            dirs[:] = []
        for d in sorted(dirs):
            fp = Path(root) / d
            items.append({"name": d, "path": str(fp.relative_to(WORKSPACE)),
                          "type": "dir"})
        for f in sorted(files)[:500]:
            fp = Path(root) / f
            try:
                sz = fp.stat().st_size
            except OSError:
                sz = 0
            items.append({"name": f, "path": str(fp.relative_to(WORKSPACE)),
                          "type": "file", "size": sz})
    return {"root": str(base.relative_to(WORKSPACE)) or ".", "items": items[:2000]}


def read_file(path, max_bytes=400_000):
    p = _safe(path)
    if not p.exists() or p.is_dir():
        return {"error": f"Not a readable file: {path}"}
    data = p.read_bytes()[:max_bytes]
    try:
        text = data.decode("utf-8")
        binary = False
    except UnicodeDecodeError:
        text = ""
        binary = True
    return {"path": str(p.relative_to(WORKSPACE)), "content": text,
            "binary": binary, "size": p.stat().st_size,
            "language": _lang(p.suffix)}


def write_file(path, content, protected_extra=None, approve=False):
    reason = classify_protected(path)
    if reason and not approve:
        return {"error": f"Protected file ({reason}) - explicit approval required: {path}",
                "protected": True, "reason": reason, "path": path}
    p = _safe(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    existed = p.exists()
    p.write_text(content, encoding="utf-8")
    return {"path": str(p.relative_to(WORKSPACE)), "action": "modified" if existed else "created",
            "bytes": len(content.encode("utf-8")), "approved": bool(reason and approve)}


def delete_file(path, protected_extra=None):
    if is_protected(path, protected_extra):
        return {"error": f"Protected file - cannot delete: {path}"}
    p = _safe(path)
    if not p.exists():
        return {"error": f"Not found: {path}"}
    if p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()
    return {"path": path, "action": "deleted"}


def move_file(src, dst):
    s, d = _safe(src), _safe(dst)
    d.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(s), str(d))
    return {"from": src, "to": dst, "action": "moved"}


def search_files(query, path=".", max_results=100):
    base = _safe(path)
    results = []
    skip = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv"}
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            fp = Path(root) / f
            if fp.stat().st_size > 1_000_000:
                continue
            try:
                for i, line in enumerate(fp.read_text(errors="ignore").splitlines(), 1):
                    if query.lower() in line.lower():
                        results.append({"path": str(fp.relative_to(WORKSPACE)),
                                        "line": i, "text": redact(line.strip()[:200])})
                        if len(results) >= max_results:
                            return {"query": query, "matches": results}
            except Exception:
                continue
    return {"query": query, "matches": results}


def _lang(suffix):
    return {".py": "python", ".js": "javascript", ".jsx": "javascript",
            ".ts": "typescript", ".tsx": "typescript", ".json": "json",
            ".css": "css", ".html": "html", ".md": "markdown", ".sh": "shell",
            ".yml": "yaml", ".yaml": "yaml", ".sql": "sql", ".go": "go",
            ".rs": "rust", ".java": "java", ".php": "php"}.get(suffix.lower(), "plaintext")


# ---------------- Terminal ----------------

def run_command(cmd, cwd=".", timeout=60):
    if is_dangerous(cmd):
        return {"command": cmd, "blocked": True,
                "error": "Dangerous command blocked by safety policy.",
                "exit_code": None}
    workdir = _safe(cwd)
    start = time.time()
    try:
        proc = subprocess.run(cmd, shell=True, cwd=str(workdir), timeout=timeout,
                              capture_output=True, text=True)
        return {
            "command": cmd, "cwd": str(workdir.relative_to(WORKSPACE)) or ".",
            "stdout": redact(proc.stdout[-20000:]),
            "stderr": redact(proc.stderr[-20000:]),
            "exit_code": proc.returncode,
            "duration_s": round(time.time() - start, 3), "blocked": False,
        }
    except subprocess.TimeoutExpired:
        return {"command": cmd, "error": f"Timed out after {timeout}s",
                "exit_code": None, "duration_s": timeout, "blocked": False}


# ---------------- Git ----------------

def _git(args, cwd="."):
    return run_command(f"git {args}", cwd=cwd, timeout=30)


def git_status(cwd="."):
    r = _git("status --porcelain=v1 -b", cwd)
    if r.get("exit_code") != 0:
        return {"is_repo": False, "error": r.get("stderr") or "Not a git repository"}
    lines = (r.get("stdout") or "").splitlines()
    branch = lines[0].replace("## ", "") if lines else ""
    changes = [{"status": ln[:2].strip(), "file": ln[3:]} for ln in lines[1:] if ln]
    return {"is_repo": True, "branch": branch, "changes": changes,
            "dirty": len(changes) > 0}


def git_diff(cwd=".", file=None):
    r = _git(f"diff {file or ''}", cwd)
    return {"diff": r.get("stdout", ""), "exit_code": r.get("exit_code")}


def git_log(cwd=".", n=15):
    r = _git(f"log --oneline -n {n}", cwd)
    return {"log": (r.get("stdout") or "").splitlines(), "exit_code": r.get("exit_code")}

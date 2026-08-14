"""Quality engines: API contract checker, docs generator, regression test
runner, and dev-server preview detection. All real, no fabrication."""
import os
import re
import socket
from pathlib import Path

from . import tools, inspector

SKIP = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv", "venv", ".next", ".localforge"}

# ---------------- API Contract Checker ----------------

PY_ROUTE = re.compile(r"@\w+\.(get|post|put|delete|patch)\(\s*[\"']([^\"']+)[\"']", re.I)
PREFIX_RE = re.compile(r"APIRouter\([^)]*prefix\s*=\s*[\"']([^\"']+)[\"']")
JS_ROUTE = re.compile(r"\b(?:app|router)\.(get|post|put|delete|patch)\(\s*[\"'`]([^\"'`]+)", re.I)
AXIOS_CALL = re.compile(r"\.(get|post|put|delete|patch)\(\s*[\"'`]([^\"'`]+)", re.I)
FETCH_CALL = re.compile(r"fetch\(\s*[\"'`]([^\"'`]+)", re.I)


def _norm(path):
    path = path.split("?")[0]
    path = re.sub(r"\$\{[^}]+\}", "*", path)      # template vars
    path = re.sub(r":[A-Za-z_]\w*", "*", path)     # :id
    path = re.sub(r"\{[^}]+\}", "*", path)          # {id}
    path = re.sub(r"//+", "/", path)
    if not path.startswith("/"):
        path = "/" + path
    return path.rstrip("/") or "/"


def _strip_api(p):
    return p[4:] if p.startswith("/api/") else ("/" if p == "/api" else p)


def _iter(base, exts):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() in exts and p.stat().st_size < 600_000:
                yield p


def extract_backend_routes(base):
    routes = []
    for p in _iter(base, {".py"}):
        text = p.read_text(errors="ignore")
        prefixes = PREFIX_RE.findall(text)
        prefix = prefixes[0] if prefixes else ""
        for method, path in PY_ROUTE.findall(text):
            routes.append({"method": method.upper(), "path": _norm(prefix + path),
                           "file": str(p.relative_to(tools.WORKSPACE))})
    for p in _iter(base, {".js", ".ts"}):
        text = p.read_text(errors="ignore")
        for method, path in JS_ROUTE.findall(text):
            routes.append({"method": method.upper(), "path": _norm(path),
                           "file": str(p.relative_to(tools.WORKSPACE))})
    # de-dup
    seen, uniq = set(), []
    for r in routes:
        k = (r["method"], r["path"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    return uniq


def extract_frontend_calls(base):
    calls = []
    for p in _iter(base, {".js", ".jsx", ".ts", ".tsx"}):
        text = p.read_text(errors="ignore")
        for method, path in AXIOS_CALL.findall(text):
            if "/" in path or "$" in path:
                calls.append({"method": method.upper(), "path": _norm(path),
                              "file": str(p.relative_to(tools.WORKSPACE))})
        for path in FETCH_CALL.findall(text):
            if "/" in path or "$" in path:
                calls.append({"method": "GET", "path": _norm(path),
                              "file": str(p.relative_to(tools.WORKSPACE))})
    seen, uniq = set(), []
    for c in calls:
        k = (c["method"], c["path"], c["file"])
        if k not in seen:
            seen.add(k)
            uniq.append(c)
    return uniq


def _match(fe, be):
    a, b = _strip_api(fe["path"]), _strip_api(be["path"])
    if a == b:
        return True
    return a.endswith(b) or b.endswith(a)


def contract_check(path="."):
    base = tools._safe(path)
    backend = extract_backend_routes(base)
    frontend = extract_frontend_calls(base)
    matched, mismatches = [], []
    for c in frontend:
        same_path = [b for b in backend if _match(c, b)]
        exact = [b for b in same_path if b["method"] == c["method"]]
        if exact:
            matched.append({"method": c["method"], "path": c["path"], "file": c["file"]})
        elif same_path:
            mismatches.append({"type": "method_mismatch", "call": c,
                               "detail": f"Frontend {c['method']} {c['path']} but backend expects {', '.join(sorted(set(b['method'] for b in same_path)))}"})
        else:
            # ignore external/absolute non-api urls
            if c["path"].startswith("/") and ("api" in c["path"] or c["path"].count("/") <= 3):
                mismatches.append({"type": "missing_route", "call": c,
                                   "detail": f"No backend route matches {c['method']} {c['path']}"})
    unused = [b for b in backend if not any(_match(c, b) and c["method"] == b["method"] for c in frontend)]
    return {"backend_routes": backend, "frontend_calls": frontend,
            "matched": matched, "mismatches": mismatches,
            "unused_routes": unused[:60],
            "counts": {"backend": len(backend), "frontend": len(frontend),
                       "matched": len(matched), "mismatches": len(mismatches)},
            "note": "Heuristic static analysis (axios/fetch vs FastAPI/Express decorators)."}


# ---------------- Docs Generator ----------------

def generate_docs(path=".", project_name="Project"):
    base = tools._safe(path)
    insp = inspector.inspect(path)
    cmap = inspector.codebase_map(path)
    routes = extract_backend_routes(base)

    readme = f"""# {project_name}

{insp.get('primary_language', 'Multi-language')} project{(' — ' + ', '.join(insp.get('frameworks', []))) if insp.get('frameworks') else ''}.

## Tech Stack
- **Primary language:** {insp.get('primary_language')}
- **Frameworks:** {', '.join(insp.get('frameworks') or ['n/a'])}
- **Package manager:** {insp.get('package_manager')}
- **Files:** {insp.get('file_count')}

## Getting Started
```bash
{_setup_commands(insp)}
```

## Project Structure
{_structure_md(cmap)}

_Generated by LocalForge AI._
"""

    architecture = f"""# Architecture

## Overview
- **Language:** {insp.get('primary_language')}
- **Frameworks:** {', '.join(insp.get('frameworks') or ['n/a'])}
- **Entry points:** {', '.join(insp.get('entry_points') or ['n/a'])}

## Components
{_structure_md(cmap)}

## Dependencies
- **Frontend:** {', '.join(insp.get('frontend_deps', [])[:20]) or 'n/a'}
- **Backend:** {', '.join(insp.get('backend_deps', [])[:20]) or 'n/a'}

_Generated by LocalForge AI._
"""

    api_md = "# API Reference\n\n"
    if routes:
        api_md += f"Detected **{len(routes)}** endpoints.\n\n| Method | Path | Source |\n|---|---|---|\n"
        for r in sorted(routes, key=lambda x: x["path"]):
            api_md += f"| `{r['method']}` | `{r['path']}` | {r['file']} |\n"
    else:
        api_md += "_No backend routes detected._\n"
    api_md += "\n_Generated by LocalForge AI._\n"

    return {"README.md": readme, "ARCHITECTURE.md": architecture, "API.md": api_md,
            "route_count": len(routes)}


def _setup_commands(insp):
    pm = insp.get("package_manager")
    if pm == "yarn":
        return "yarn install\nyarn start"
    if pm == "npm":
        return "npm install\nnpm start"
    if insp.get("backend_deps"):
        return "pip install -r requirements.txt\nuvicorn server:app --reload"
    return "# See project documentation"


def _structure_md(cmap):
    out = ""
    for bucket, files in cmap.items():
        if files:
            out += f"\n**{bucket}** ({len(files)})\n"
    return out or "\n_No structure detected._\n"


def save_docs(path, docs):
    written = []
    for name, content in docs.items():
        if not name.endswith(".md"):
            continue
        target = f"{path.rstrip('/')}/{name}" if path not in (".", "") else name
        res = tools.write_file(target, content)
        if not res.get("error"):
            written.append(target)
    return {"written": written}


# ---------------- Regression / test runner ----------------

def detect_tests(base):
    py_tests = [str(p.relative_to(tools.WORKSPACE)) for p in _iter(base, {".py"})
                if p.name.startswith("test_") or p.name.endswith("_test.py")]
    js_tests = [str(p.relative_to(tools.WORKSPACE)) for p in _iter(base, {".js", ".jsx", ".ts", ".tsx"})
                if ".test." in p.name or ".spec." in p.name]
    if py_tests:
        cmd = "python -m pytest -q --no-header"
    elif js_tests:
        cmd = "yarn test --watchAll=false"
    else:
        cmd = None
    return {"command": cmd, "python_tests": py_tests[:100], "js_tests": js_tests[:100],
            "total": len(py_tests) + len(js_tests)}


PASS_RE = re.compile(r"(\d+)\s+passed")
FAIL_RE = re.compile(r"(\d+)\s+failed")
ERR_RE = re.compile(r"(\d+)\s+error")


def run_tests(project_id, path, command=None):
    base = tools._safe(path)
    det = detect_tests(base)
    cmd = command or det["command"]
    if not cmd:
        return {"status": "no_tests", "message": "No test files detected in this project.",
                "command": None}
    res = tools.run_command(cmd, str(base.relative_to(tools.WORKSPACE)) or ".", timeout=120)
    out = (res.get("stdout", "") + "\n" + res.get("stderr", "")) if not res.get("blocked") else res.get("error", "")
    passed = int(PASS_RE.search(out).group(1)) if PASS_RE.search(out) else 0
    failed = int(FAIL_RE.search(out).group(1)) if FAIL_RE.search(out) else 0
    errors = int(ERR_RE.search(out).group(1)) if ERR_RE.search(out) else 0
    total = passed + failed + errors
    status = "passed" if (res.get("exit_code") == 0 and failed == 0 and errors == 0) else "failed"
    if res.get("exit_code") is None:
        status = "timeout"
    return {"status": status, "command": cmd, "exit_code": res.get("exit_code"),
            "passed": passed, "failed": failed, "errors": errors, "total": total,
            "duration_s": res.get("duration_s"),
            "output": tools.redact(out[-6000:])}


# ---------------- Preview detection ----------------

COMMON_PORTS = [3000, 3001, 5173, 8080, 8000, 8001, 5000, 4200, 4000, 9000]


def detect_preview():
    found = []

    def probe(port):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.3)
        try:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return {"port": port, "url": f"http://localhost:{port}"}
        except Exception:
            return None
        finally:
            s.close()
        return None

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=10) as ex:
        for r in ex.map(probe, COMMON_PORTS):
            if r:
                found.append(r)
    found.sort(key=lambda x: x["port"])
    return {"servers": found, "checked_ports": COMMON_PORTS}


# ---------------- Preview screenshot (headless Chrome) ----------------
import base64
import shutil
import subprocess
import tempfile


def _chrome_bin():
    for c in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(c)
        if p:
            return p
    for p in ("/root/bin/chromium", "/usr/bin/google-chrome"):
        if os.path.exists(p):
            return p
    return None


def screenshot_url(url, width=1440, height=900):
    chrome = _chrome_bin()
    if not chrome:
        return {"ok": False, "error": "No headless Chrome/Chromium available on this host."}
    if not (url.startswith("http://") or url.startswith("https://")):
        return {"ok": False, "error": "URL must start with http:// or https://"}
    tmpdir = tempfile.mkdtemp(prefix="lf_shot_")
    out = os.path.join(tmpdir, "shot.png")
    try:
        proc = subprocess.run(
            [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
             f"--user-data-dir={tmpdir}/profile", f"--window-size={width},{height}",
             "--virtual-time-budget=4000", f"--screenshot={out}", url],
            capture_output=True, text=True, timeout=30)
        if not os.path.exists(out):
            return {"ok": False, "error": f"Screenshot failed: {(proc.stderr or '')[-300:] or 'no output produced'}"}
        data = base64.b64encode(open(out, "rb").read()).decode()
        return {"ok": True, "url": url, "image": "data:image/png;base64," + data}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Screenshot timed out (server unreachable?)."}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ---------------- Contract auto-fix (route stub) ----------------

def generate_route_stub(path, method, route_path):
    base = tools._safe(path)
    target_dir = base / "backend" if (base / "backend").exists() else base
    stub_file = target_dir / "generated_stubs.py"
    func = "stub_" + re.sub(r"[^a-zA-Z0-9]+", "_", route_path).strip("_").lower() + "_" + method.lower()
    method_l = method.lower()
    header = ("from fastapi import APIRouter\n\n"
              "# Auto-generated by LocalForge Contract Auto-Fix.\n"
              "# Wire this router into your app: app.include_router(stub_router)\n"
              "stub_router = APIRouter()\n\n")
    stub = (f"\n@stub_router.{method_l}(\"{route_path}\")\n"
            f"async def {func}():\n"
            f"    # TODO: implement {method} {route_path}\n"
            f"    return {{\"todo\": \"{method} {route_path} not implemented\"}}\n")
    rel = str(stub_file.relative_to(tools.WORKSPACE))
    if stub_file.exists():
        existing = stub_file.read_text(errors="ignore")
        if f'"{route_path}"' in existing and f"@stub_router.{method_l}" in existing:
            return {"ok": False, "reason": "Stub already exists", "file": rel}
        content = existing + stub
    else:
        content = header + stub
    res = tools.write_file(rel, content)
    if res.get("error"):
        return {"ok": False, "reason": res["error"], "file": rel}
    return {"ok": True, "file": rel, "function": func, "stub": stub.strip()}

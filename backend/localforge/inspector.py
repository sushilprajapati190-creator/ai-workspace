"""Project inspection + codebase map builder (real filesystem analysis)."""
import json
import os
from collections import Counter
from pathlib import Path
from . import tools

SKIP = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv", "venv", ".next"}

FRAMEWORK_SIGNS = {
    "React": ["package.json:react"], "Next.js": ["next.config.js", "next.config.mjs"],
    "Vue": ["package.json:vue"], "FastAPI": ["requirements.txt:fastapi", "server.py"],
    "Flask": ["requirements.txt:flask"], "Django": ["manage.py"],
    "Express": ["package.json:express"], "Laravel": ["artisan"],
    "Vite": ["vite.config.js", "vite.config.ts"],
}
EXT_LANG = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
            ".ts": "TypeScript", ".tsx": "TypeScript", ".php": "PHP",
            ".go": "Go", ".rb": "Ruby", ".java": "Java", ".rs": "Rust"}


def inspect(path="."):
    base = tools._safe(path)
    if not base.exists():
        return {"error": f"Path not found: {path}"}
    langs = Counter()
    file_count = 0
    entry_points, config_files, scripts_files = [], [], []
    pkg_deps, py_deps = [], []

    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            ext = p.suffix.lower()
            if ext in EXT_LANG:
                langs[EXT_LANG[ext]] += 1
            file_count += 1
            if f in ("package.json", "requirements.txt", "tsconfig.json",
                     "vite.config.js", "next.config.js", "tailwind.config.js",
                     "docker-compose.yml", "Dockerfile", ".env.example"):
                config_files.append(str(p.relative_to(tools.WORKSPACE)))
            if f in ("server.py", "main.py", "app.py", "index.js", "App.js", "manage.py"):
                entry_points.append(str(p.relative_to(tools.WORKSPACE)))

    # Dependencies.
    pkg = base / "package.json"
    if pkg.exists():
        try:
            data = json.loads(pkg.read_text())
            pkg_deps = list((data.get("dependencies") or {}).keys())
        except Exception:
            pass
    for req in [base / "requirements.txt", base / "backend" / "requirements.txt"]:
        if req.exists():
            py_deps += [l.split("==")[0].split(">=")[0].strip()
                        for l in req.read_text().splitlines() if l.strip() and not l.startswith("#")]

    frameworks = _detect_frameworks(base, pkg_deps, py_deps)
    git = tools.git_status(str(base.relative_to(tools.WORKSPACE)) or ".")

    return {
        "path": str(base.relative_to(tools.WORKSPACE)) or ".",
        "file_count": file_count,
        "languages": dict(langs.most_common()),
        "primary_language": langs.most_common(1)[0][0] if langs else "Unknown",
        "frameworks": frameworks,
        "package_manager": "yarn" if (base / "yarn.lock").exists()
        else "npm" if (base / "package-lock.json").exists()
        else "pip" if py_deps else "unknown",
        "frontend_deps": pkg_deps[:40],
        "backend_deps": py_deps[:40],
        "entry_points": entry_points,
        "config_files": config_files,
        "git": git,
    }


def _detect_frameworks(base, pkg_deps, py_deps):
    found = []
    pkg_set = set(pkg_deps)
    py_set = set(py_deps)
    for fw, signs in FRAMEWORK_SIGNS.items():
        for s in signs:
            if ":" in s:
                fn, dep = s.split(":")
                if dep in pkg_set or dep in py_set:
                    found.append(fw)
                    break
            elif (base / s).exists() or any((base / d / s).exists() for d in ("", "backend", "frontend")):
                found.append(fw)
                break
    return sorted(set(found))


def codebase_map(path="."):
    """Categorise files into architectural buckets for impact analysis."""
    base = tools._safe(path)
    buckets = {"frontend": [], "backend": [], "database": [], "routes": [],
               "components": [], "hooks": [], "services": [], "tests": [],
               "config": [], "docs": []}
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            rel = str(p.relative_to(tools.WORKSPACE))
            low = rel.lower()
            ext = p.suffix.lower()
            if "test" in low or f.startswith("test_"):
                buckets["tests"].append(rel)
            elif ext in (".md",):
                buckets["docs"].append(rel)
            elif f in ("package.json", "requirements.txt", "tsconfig.json") or ext in (".yml", ".yaml", ".toml", ".ini"):
                buckets["config"].append(rel)
            elif "/hooks/" in low or f.startswith("use"):
                buckets["hooks"].append(rel)
            elif "/components/" in low or ext in (".jsx", ".tsx"):
                buckets["components"].append(rel)
            elif "service" in low:
                buckets["services"].append(rel)
            elif "route" in low or "router" in low or "api" in low:
                buckets["routes"].append(rel)
            elif ext in (".sql",) or "model" in low or "schema" in low:
                buckets["database"].append(rel)
            elif ext in (".py",):
                buckets["backend"].append(rel)
            elif ext in (".js", ".ts", ".css", ".html"):
                buckets["frontend"].append(rel)
    return {k: v[:200] for k, v in buckets.items()}


def impact_analysis(path, target_file):
    """Estimate blast radius of changing target_file."""
    cmap = codebase_map(path)
    name = Path(target_file).stem
    affected = []
    base = tools._safe(path)
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            if f.endswith((".js", ".jsx", ".ts", ".tsx", ".py")):
                p = Path(root) / f
                rel = str(p.relative_to(tools.WORKSPACE))
                if rel == target_file:
                    continue
                try:
                    if name in p.read_text(errors="ignore"):
                        affected.append(rel)
                except Exception:
                    pass
    n = len(affected)
    level = "CRITICAL" if n > 20 else "HIGH" if n > 8 else "MEDIUM" if n > 2 else "LOW"
    return {"target": target_file, "affected_files": affected[:60],
            "affected_count": n, "risk": level}

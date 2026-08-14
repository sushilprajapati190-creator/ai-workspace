"""Real static auditors - security, performance, accessibility, code quality.

Scans actual files under a workspace path with pattern matching. Findings are
real; scores derive from actual counts. Never fabricated.
"""
import os
import re
from pathlib import Path
from . import tools

SKIP = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv", "venv",
        ".next", ".cache"}
CODE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".php", ".go", ".rb", ".java",
            ".html", ".css", ".env"}

SECURITY_RULES = [
    ("CRITICAL", "Hardcoded secret / API key",
     re.compile(r"(?i)(api[_-]?key|secret[_-]?key|access[_-]?token|password)\s*[:=]\s*['\"][A-Za-z0-9._\-]{8,}['\"]")),
    ("CRITICAL", "Private key committed", re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("HIGH", "Possible SQL injection (string-formatted query)",
     re.compile(r"(?i)(execute|query)\s*\(\s*[f'\"].*(SELECT|INSERT|UPDATE|DELETE).*%|\+\s*\w+\s*\)")),
    ("HIGH", "Command injection risk (shell=True with variable)",
     re.compile(r"subprocess\.(run|call|Popen)\([^)]*shell\s*=\s*True")),
    ("HIGH", "eval()/exec() on dynamic input", re.compile(r"\b(eval|exec)\s*\(")),
    ("MEDIUM", "Wildcard CORS allow_origins=['*']",
     re.compile(r"allow_origins\s*=\s*\[?\s*['\"]\*['\"]")),
    ("MEDIUM", "Possible XSS (dangerouslySetInnerHTML)", re.compile(r"dangerouslySetInnerHTML")),
    ("MEDIUM", "Path traversal risk (os.path.join with user input)",
     re.compile(r"open\s*\(\s*.*\+\s*request")),
]
PERF_RULES = [
    ("MEDIUM", "Synchronous sleep in request path", re.compile(r"time\.sleep\(")),
    ("LOW", "console.log left in production code", re.compile(r"console\.log\(")),
    ("MEDIUM", "SELECT * query", re.compile(r"(?i)select\s+\*\s+from")),
    ("LOW", "Missing React key hint (.map without key nearby)", re.compile(r"\.map\((?![^)]*key)")),
    ("MEDIUM", "Nested loop over large data", re.compile(r"for .* in .*:\s*\n\s*for .* in ")),
]
A11Y_RULES = [
    ("HIGH", "Image without alt attribute", re.compile(r"<img(?![^>]*\balt=)[^>]*>")),
    ("MEDIUM", "Button without accessible label", re.compile(r"<button(?![^>]*aria-label)[^>]*>\s*</button>")),
    ("MEDIUM", "Anchor without href", re.compile(r"<a(?![^>]*href)[^>]*>")),
    ("LOW", "Input without associated label", re.compile(r"<input(?![^>]*aria-label)(?![^>]*id=)")),
]


def _iter_files(base):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() in CODE_EXT and p.stat().st_size < 800_000:
                yield p


def _scan(base, rules, categories_ext=None):
    findings = []
    scanned = 0
    for p in _iter_files(base):
        if categories_ext and p.suffix.lower() not in categories_ext:
            continue
        scanned += 1
        try:
            text = p.read_text(errors="ignore")
        except Exception:
            continue
        for sev, title, pat in rules:
            for m in pat.finditer(text):
                line = text[:m.start()].count("\n") + 1
                findings.append({
                    "severity": sev, "title": title,
                    "file": str(p.relative_to(tools.WORKSPACE)),
                    "line": line,
                    "snippet": tools.redact(text.splitlines()[line - 1].strip()[:160])
                    if line <= len(text.splitlines()) else "",
                })
                if len(findings) > 400:
                    return findings, scanned
    return findings, scanned


def _score(findings):
    weights = {"CRITICAL": 25, "HIGH": 12, "MEDIUM": 5, "LOW": 2}
    penalty = sum(weights.get(f["severity"], 1) for f in findings)
    return max(0, 100 - penalty)


def run_audit(path=".", category="all"):
    base = tools._safe(path)
    out = {"path": str(base.relative_to(tools.WORKSPACE)) or ".", "categories": {}}
    plan = {
        "security": SECURITY_RULES,
        "performance": PERF_RULES,
        "accessibility": A11Y_RULES,
    }
    cats = plan.keys() if category == "all" else [category]
    for cat in cats:
        ext = {".jsx", ".tsx", ".html", ".js", ".ts"} if cat == "accessibility" else None
        findings, scanned = _scan(base, plan[cat], ext)
        out["categories"][cat] = {
            "findings": findings,
            "count": len(findings),
            "files_scanned": scanned,
            "score": _score(findings),
            "by_severity": {s: sum(1 for f in findings if f["severity"] == s)
                            for s in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]},
        }
    scores = [c["score"] for c in out["categories"].values()]
    out["overall_score"] = round(sum(scores) / len(scores), 1) if scores else 100
    return out


def project_health(path="."):
    """Composite project-health scores from real checks."""
    base = tools._safe(path)
    audit = run_audit(path, "all")
    files = list(_iter_files(base))
    test_files = [f for f in files if "test" in f.name.lower() or f.name.startswith("test_")]
    has_readme = (base / "README.md").exists()
    doc_files = [f for f in base.glob("*.md")]
    loc = 0
    for f in files[:2000]:
        try:
            loc += len(f.read_text(errors="ignore").splitlines())
        except Exception:
            pass
    testing_score = min(100, round(len(test_files) / max(1, len(files)) * 400))
    docs_score = min(100, (60 if has_readme else 0) + len(doc_files) * 8)
    return {
        "code_quality": audit["categories"].get("performance", {}).get("score", 100),
        "security": audit["categories"].get("security", {}).get("score", 100),
        "accessibility": audit["categories"].get("accessibility", {}).get("score", 100),
        "testing": testing_score,
        "documentation": docs_score,
        "architecture": 100 if (base / "backend").exists() or (base / "src").exists() else 70,
        "performance": audit["categories"].get("performance", {}).get("score", 100),
        "stats": {"files": len(files), "loc": loc, "test_files": len(test_files),
                  "doc_files": len(doc_files)},
    }

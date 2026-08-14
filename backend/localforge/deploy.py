"""Deployment Assistant - real production-readiness checks + Dockerfile generation.

Inspects the actual project. Never deploys automatically; deployment requires
explicit user approval outside this module.
"""
import json
import os
from pathlib import Path

from . import tools, audits, inspector

TARGETS = [
    {"id": "vercel", "name": "Vercel", "best_for": "Frontend / Next.js / static", "needs_docker": False},
    {"id": "render", "name": "Render", "best_for": "Full-stack web services", "needs_docker": False},
    {"id": "railway", "name": "Railway", "best_for": "Apps + databases", "needs_docker": False},
    {"id": "docker", "name": "Docker / VPS", "best_for": "Full control, any stack", "needs_docker": True},
]


def _check(label, status, detail, fix=None):
    return {"label": label, "status": status, "detail": detail, "fix": fix}


def readiness_check(path="."):
    base = tools._safe(path)
    insp = inspector.inspect(path)
    checks = []

    has_env_example = (base / ".env.example").exists() or (base / ".env.sample").exists()
    has_env = (base / ".env").exists()
    checks.append(_check("Environment template", "pass" if has_env_example else "warn",
                         ".env.example present" if has_env_example else "No .env.example — document required env vars",
                         None if has_env_example else "Add a .env.example listing required variables"))

    # Secret scan (reuse real security audit).
    sec = audits.run_audit(path, "security")["categories"]["security"]
    secret_findings = [f for f in sec["findings"] if "secret" in f["title"].lower() or "key" in f["title"].lower() or "private key" in f["title"].lower()]
    checks.append(_check("No hardcoded secrets", "fail" if secret_findings else "pass",
                         f"{len(secret_findings)} potential hardcoded secret(s)" if secret_findings else "No hardcoded secrets detected",
                         "Move secrets to environment variables" if secret_findings else None))

    # CORS
    cors = [f for f in sec["findings"] if "cors" in f["title"].lower()]
    checks.append(_check("CORS configuration", "warn" if cors else "pass",
                         "Wildcard CORS detected" if cors else "No wildcard CORS found",
                         "Restrict allow_origins to your domains" if cors else None))

    # Build command
    has_pkg = (base / "package.json").exists()
    build_ok = has_pkg or (base / "requirements.txt").exists() or bool(list(base.glob("*.py")))
    checks.append(_check("Build configuration", "pass" if build_ok else "warn",
                         f"Detected {insp.get('package_manager')} / {insp.get('primary_language')}" if build_ok else "No build config detected"))

    # Docker
    has_docker = (base / "Dockerfile").exists()
    has_compose = (base / "docker-compose.yml").exists() or (base / "docker-compose.yaml").exists()
    checks.append(_check("Docker", "pass" if has_docker else "warn",
                         "Dockerfile present" if has_docker else "No Dockerfile — generate one below",
                         None if has_docker else "Generate a Dockerfile for containerised deploys"))

    # README / docs
    has_readme = (base / "README.md").exists()
    checks.append(_check("Documentation", "pass" if has_readme else "warn",
                         "README.md present" if has_readme else "No README.md"))

    # Tests
    test_files = [p for p in base.rglob("*") if p.is_file() and ("test" in p.name.lower() or p.name.startswith("test_")) and p.suffix in (".py", ".js", ".jsx", ".ts", ".tsx")]
    checks.append(_check("Automated tests", "pass" if test_files else "warn",
                         f"{len(test_files)} test file(s)" if test_files else "No tests found"))

    # Git state
    git = insp.get("git", {})
    if git.get("is_repo"):
        checks.append(_check("Version control", "pass" if not git.get("dirty") else "warn",
                             "Clean working tree" if not git.get("dirty") else f"{len(git.get('changes', []))} uncommitted change(s)"))
    else:
        checks.append(_check("Version control", "warn", "Not a git repository", "Run git init and commit"))

    weights = {"pass": 100, "warn": 60, "fail": 0}
    score = round(sum(weights[c["status"]] for c in checks) / len(checks), 1)
    blockers = [c for c in checks if c["status"] == "fail"]

    return {
        "path": str(base.relative_to(tools.WORKSPACE)) or ".",
        "readiness_score": score,
        "ready": len(blockers) == 0 and score >= 70,
        "checks": checks,
        "blockers": blockers,
        "targets": TARGETS,
        "stack": {"language": insp.get("primary_language"), "frameworks": insp.get("frameworks"),
                  "package_manager": insp.get("package_manager")},
        "has_dockerfile": has_docker,
    }


def generate_dockerfile(path="."):
    base = tools._safe(path)
    insp = inspector.inspect(path)
    langs = insp.get("languages", {})
    fw = insp.get("frameworks", [])
    is_node = (base / "package.json").exists()
    is_py = (base / "requirements.txt").exists() or "Python" in langs

    if is_node and not is_py:
        pm = insp.get("package_manager")
        install = "yarn install --frozen-lockfile" if pm == "yarn" else "npm ci"
        df = f"""# Auto-generated by LocalForge Deployment Assistant
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json yarn.lock* ./
RUN {install}
COPY . .
RUN {'yarn build' if pm == 'yarn' else 'npm run build'}

FROM node:20-alpine
WORKDIR /app
COPY --from=build /app ./
EXPOSE 3000
CMD ["{'yarn' if pm == 'yarn' else 'npm'}", "start"]
"""
    elif is_py:
        entry = "server:app"
        for ep in insp.get("entry_points", []):
            if ep.endswith("server.py"):
                entry = "server:app"
        df = f"""# Auto-generated by LocalForge Deployment Assistant
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "{entry}", "--host", "0.0.0.0", "--port", "8000"]
"""
    else:
        df = """# Auto-generated by LocalForge Deployment Assistant
FROM alpine:3.19
WORKDIR /app
COPY . .
CMD ["sh", "-c", "echo 'Add your start command here'"]
"""

    compose = """# Auto-generated by LocalForge
version: "3.9"
services:
  app:
    build: .
    ports:
      - "8000:8000"
    env_file:
      - .env
    restart: unless-stopped
"""
    return {"dockerfile": df, "docker_compose": compose,
            "detected": {"node": is_node, "python": is_py, "frameworks": fw}}

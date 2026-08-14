"""Project Brain - persistent long-term project knowledge in .localforge/."""
import json
import os
from pathlib import Path
from . import tools, inspector

BRAIN_FILES = ["project.json", "PROJECT_BRAIN.md", "requirements.md",
               "architecture.md", "decisions.md", "design-system.md",
               "tasks.json", "known-issues.md", "protected-files.md",
               "codebase-map.md"]
SUBDIRS = ["memory", "logs", "checkpoints", "skills", "visual-tests"]


def brain_dir(path):
    return tools._safe(path) / ".localforge"


def init_brain(path, project_name, spec=None):
    d = brain_dir(path)
    d.mkdir(parents=True, exist_ok=True)
    for sub in SUBDIRS:
        (d / sub).mkdir(exist_ok=True)

    insp = inspector.inspect(path)
    cmap = inspector.codebase_map(path)

    (d / "project.json").write_text(json.dumps({
        "name": project_name, "primary_language": insp.get("primary_language"),
        "frameworks": insp.get("frameworks"), "package_manager": insp.get("package_manager"),
    }, indent=2))

    (d / "PROJECT_BRAIN.md").write_text(
        f"# {project_name} - Project Brain\n\n"
        f"**Primary language:** {insp.get('primary_language')}\n\n"
        f"**Frameworks:** {', '.join(insp.get('frameworks') or ['n/a'])}\n\n"
        f"**Package manager:** {insp.get('package_manager')}\n\n"
        f"**Files:** {insp.get('file_count')}\n\n"
        "## Purpose\n\nLocalForge maintains long-term knowledge of this project "
        "here so you never need to re-explain it.\n")

    if spec:
        (d / "requirements.md").write_text(
            "# Requirements\n\n## Goal\n" + spec.get("goal", "") +
            "\n\n## Features\n" + "\n".join(f"- {f}" for f in spec.get("features", [])) +
            "\n\n## Assumptions\n" + "\n".join(
                f"- **{k}**: {v}" for k, v in spec.get("assumptions", {}).items()))
        (d / "architecture.md").write_text(
            "# Architecture\n\n" + "\n".join(
                f"- **{k}**: {v}" for k, v in spec.get("technical_requirements", {}).items()))
        (d / "tasks.json").write_text(json.dumps(spec.get("task_plan", []), indent=2))

    (d / "codebase-map.md").write_text(
        "# Codebase Map\n\n" + "\n".join(
            f"## {k}\n" + "\n".join(f"- {x}" for x in v[:30]) for k, v in cmap.items() if v))
    (d / "protected-files.md").write_text(
        "# Protected Files\n\n- .env\n- credentials\n- private keys\n")
    if not (d / "decisions.md").exists():
        (d / "decisions.md").write_text("# Decisions\n")
    if not (d / "known-issues.md").exists():
        (d / "known-issues.md").write_text("# Known Issues\n")
    if not (d / "design-system.md").exists():
        (d / "design-system.md").write_text("# Design System\n")
    return read_brain(path)


def read_brain(path):
    d = brain_dir(path)
    if not d.exists():
        return {"exists": False}
    out = {"exists": True, "files": {}}
    for f in BRAIN_FILES:
        fp = d / f
        if fp.exists():
            out["files"][f] = fp.read_text(errors="ignore")[:20000]
    return out

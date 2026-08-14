"""LocalForge API router - all endpoints under /api."""
import asyncio
import io
import os
import zipfile
from pathlib import Path

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from . import (db, ollama_client, router as mrouter, compiler, tools, audits,
               metrics, rag, inspector, brain, agent, ops, visual, deploy, quality)

api = APIRouter(prefix="/api")


# ---------- health ----------
@api.get("/")
def root():
    return {"service": "LocalForge AI", "status": "ok"}


# ---------- Ollama ----------
@api.get("/ollama/status")
def ollama_status():
    return ollama_client.status()


@api.post("/ollama/retry")
def ollama_retry():
    return ollama_client.status()


@api.get("/models")
def models():
    st = ollama_client.status()
    return {"available": st["available"], "models": st["models"],
            "vision_available": st["vision_available"], "version": st["version"]}


# ---------- Router preview ----------
class RouteReq(BaseModel):
    request: str
    mode: str = "BALANCED"
    has_image: bool = False


@api.post("/router/preview")
def route_preview(body: RouteReq):
    st = ollama_client.status()
    avail = [m["name"] for m in st["models"]]
    vision = [m["name"] for m in st["models"] if m["capabilities"]["vision"]]
    return mrouter.route(body.request, body.mode, body.has_image, 0, avail, vision)


@api.get("/router/history")
def route_history():
    rows = db.query("SELECT task_type, model, AVG(success) success_rate, COUNT(*) runs,"
                    " AVG(latency_ms) avg_latency FROM router_history GROUP BY task_type, model")
    return {"history": rows}


# ---------- Prompt compiler ----------
class CompileReq(BaseModel):
    request: str


@api.post("/prompt/compile")
def prompt_compile(body: CompileReq):
    return compiler.compile_prompt(body.request)


# ---------- Projects ----------
class ProjectReq(BaseModel):
    name: str
    path: str = "."
    description: str = ""


@api.post("/projects")
def create_project(body: ProjectReq):
    pid = db.new_id()
    insp = inspector.inspect(body.path)
    db.execute(
        "INSERT INTO projects (id, name, path, description, framework, language, meta, created_at, updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (pid, body.name, body.path, body.description,
         ", ".join(insp.get("frameworks", [])), insp.get("primary_language"),
         db.dumps(insp), db.now_iso(), db.now_iso()))
    return get_project(pid)


@api.get("/projects")
def list_projects():
    rows = db.query("SELECT id, name, path, description, framework, language, created_at FROM projects ORDER BY created_at DESC")
    return {"projects": rows}


@api.get("/projects/{pid}")
def get_project(pid: str):
    row = db.query_one("SELECT * FROM projects WHERE id=?", (pid,))
    if not row:
        return {"error": "not found"}
    row["meta"] = db.loads(row.get("meta"), {})
    return row


@api.delete("/projects/{pid}")
def delete_project(pid: str):
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    db.execute("DELETE FROM index_chunks WHERE project_id=?", (pid,))
    return {"deleted": pid}


@api.get("/projects/{pid}/inspect")
def project_inspect(pid: str):
    p = get_project(pid)
    return inspector.inspect(p.get("path", "."))


@api.get("/projects/{pid}/codebase-map")
def project_map(pid: str):
    p = get_project(pid)
    return inspector.codebase_map(p.get("path", "."))


@api.get("/projects/{pid}/brain")
def project_brain(pid: str):
    p = get_project(pid)
    return brain.read_brain(p.get("path", "."))


@api.post("/projects/{pid}/brain/init")
def project_brain_init(pid: str):
    p = get_project(pid)
    spec = None
    return brain.init_brain(p.get("path", "."), p.get("name", "project"), spec)


@api.get("/projects/{pid}/health")
def project_health(pid: str):
    p = get_project(pid)
    return audits.project_health(p.get("path", "."))


@api.post("/projects/{pid}/index")
def project_index(pid: str):
    p = get_project(pid)
    return rag.index_project(pid, p.get("path", "."))


class SearchReq(BaseModel):
    query: str


@api.post("/projects/{pid}/search")
def project_search(pid: str, body: SearchReq):
    return {"results": rag.search(pid, body.query)}


@api.get("/projects/{pid}/memory")
def project_memory(pid: str):
    rows = db.query("SELECT id, kind, mkey, content, meta, ts FROM memory WHERE project_id=? ORDER BY ts DESC LIMIT 100", (pid,))
    for r in rows:
        r["meta"] = db.loads(r.get("meta"), {})
    return {"memory": rows}


@api.get("/projects/{pid}/export")
def project_export(pid: str):
    p = get_project(pid)
    base = tools._safe(p.get("path", "."))
    buf = io.BytesIO()
    skip = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv", "venv"}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for rootd, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in skip]
            for f in files:
                fp = Path(rootd) / f
                if f in (".env",):
                    continue
                try:
                    z.write(fp, str(fp.relative_to(base)))
                except Exception:
                    pass
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="{p.get("name","project")}.zip"'})


# ---------- Files ----------
class PathReq(BaseModel):
    path: str = "."
    depth: int = 1


@api.post("/files/list")
def files_list(body: PathReq):
    try:
        return tools.list_directory(body.path, body.depth)
    except ValueError as e:
        return {"error": str(e)}


@api.post("/files/read")
def files_read(body: PathReq):
    try:
        return tools.read_file(body.path)
    except ValueError as e:
        return {"error": str(e)}


class WriteReq(BaseModel):
    path: str
    content: str
    approve: bool = False


@api.post("/files/write")
def files_write(body: WriteReq):
    try:
        return tools.write_file(body.path, body.content, approve=body.approve)
    except ValueError as e:
        return {"error": str(e)}


@api.get("/files/protected-check")
def files_protected_check(path: str = Query(...)):
    reason = tools.classify_protected(path)
    return {"protected": reason is not None, "reason": reason, "path": path}


class FSearchReq(BaseModel):
    query: str
    path: str = "."


@api.post("/files/search")
def files_search(body: FSearchReq):
    try:
        return tools.search_files(body.query, body.path)
    except ValueError as e:
        return {"error": str(e)}


# ---------- Terminal ----------
class CmdReq(BaseModel):
    command: str
    cwd: str = "."
    timeout: int = 60


@api.post("/terminal/run")
def terminal_run(body: CmdReq):
    try:
        return tools.run_command(body.command, body.cwd, min(body.timeout, 120))
    except ValueError as e:
        return {"error": str(e), "exit_code": None, "blocked": True}


# ---------- Git ----------
@api.get("/git/status")
def git_status(cwd: str = Query(".")):
    return tools.git_status(cwd)


@api.get("/git/diff")
def git_diff(cwd: str = Query("."), file: str = Query(None)):
    return tools.git_diff(cwd, file)


@api.get("/git/log")
def git_log(cwd: str = Query("."), n: int = Query(15)):
    return tools.git_log(cwd, n)


# ---------- Audits ----------
class AuditReq(BaseModel):
    path: str = "."
    category: str = "all"


@api.post("/audits/run")
def audits_run(body: AuditReq):
    try:
        return audits.run_audit(body.path, body.category)
    except ValueError as e:
        return {"error": str(e)}


# ---------- Metrics ----------
@api.get("/metrics/system")
def metrics_system():
    return metrics.system_metrics()


# ---------- Benchmark ----------
class BenchReq(BaseModel):
    models: list = []
    task: str = "Write a Python function that returns the nth Fibonacci number."


@api.post("/benchmark/run")
def benchmark_run(body: BenchReq):
    st = ollama_client.status()
    if not st["available"]:
        return {"available": False,
                "reason": f"Ollama offline at {st['endpoint']}. Start it to run real benchmarks.",
                "instructions": ["ollama serve", "ollama pull qwen2.5-coder:7b"]}
    targets = body.models or [m["name"] for m in st["models"]][:3]
    results = []
    for m in targets:
        try:
            gen = ollama_client.generate(m, body.task, timeout=120)
            db.execute(
                "INSERT INTO benchmark_results (id, model, task, latency_ms, tokens_per_sec, tokens, success, ts)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (db.new_id(), m, "bench", gen["total_time_s"] * 1000,
                 gen["tokens_per_sec"], gen["output_tokens"], 1, db.now_iso()))
            results.append({"model": m, "success": True,
                            "latency_s": gen["total_time_s"],
                            "tokens_per_sec": gen["tokens_per_sec"],
                            "output_tokens": gen["output_tokens"]})
        except Exception as e:
            results.append({"model": m, "success": False, "error": str(e)})
    return {"available": True, "results": results}


@api.get("/benchmark/history")
def benchmark_history():
    rows = db.query("SELECT model, task, latency_ms, tokens_per_sec, tokens, success, ts"
                    " FROM benchmark_results ORDER BY ts DESC LIMIT 50")
    return {"results": rows}


# ---------- Agent ----------
class AgentReq(BaseModel):
    request: str
    mode: str = "BALANCED"
    project_id: str | None = None
    has_image: bool = False


@api.post("/agent/run")
def agent_run(body: AgentReq):
    project = get_project(body.project_id) if body.project_id else None
    if project and "error" in project:
        project = None
    run_id = agent.create_run(body.project_id, body.request, body.mode)
    report = agent.run_pipeline(run_id, project, body.request, body.mode, body.has_image)
    events = db.query("SELECT seq, type, title, detail, status, ts FROM agent_events WHERE run_id=? ORDER BY seq", (run_id,))
    for e in events:
        e["detail"] = db.loads(e.get("detail"), {})
    return {"run_id": run_id, "report": report, "events": events}


@api.get("/agent/runs")
def agent_runs():
    rows = db.query("SELECT id, project_id, request, mode, model, status, created_at FROM agent_runs ORDER BY created_at DESC LIMIT 30")
    return {"runs": rows}


# ---------------- Ops: checkpoints, self-heal, improve, vision ----------------
class HealReq(BaseModel):
    command: str | None = None
    max_attempts: int = 5


@api.post("/projects/{pid}/checkpoint")
def create_checkpoint(pid: str, label: str = Query("checkpoint")):
    p = get_project(pid)
    try:
        return ops.create_checkpoint(pid, p.get("path", "."), label)
    except ValueError as e:
        return {"error": str(e)}


@api.get("/projects/{pid}/checkpoints")
def list_checkpoints(pid: str):
    return {"checkpoints": ops.list_checkpoints(pid)}


@api.post("/projects/{pid}/rollback/{cid}")
def rollback_checkpoint(pid: str, cid: str):
    return ops.rollback(pid, cid)


@api.post("/projects/{pid}/heal")
def heal(pid: str, body: HealReq):
    p = get_project(pid)
    try:
        return ops.heal_build(pid, p.get("path", "."), body.command, min(body.max_attempts, 5))
    except ValueError as e:
        return {"error": str(e)}


@api.get("/projects/{pid}/build-command")
def build_command(pid: str):
    p = get_project(pid)
    return {"command": ops.detect_build_command(tools._safe(p.get("path", ".")))}


@api.get("/projects/{pid}/improve")
def improve_analyze(pid: str):
    p = get_project(pid)
    try:
        return ops.analyze_improvements(p.get("path", "."))
    except ValueError as e:
        return {"error": str(e)}


@api.post("/projects/{pid}/improve/apply")
def improve_apply(pid: str):
    p = get_project(pid)
    try:
        return ops.apply_safe_fixes(pid, p.get("path", "."))
    except ValueError as e:
        return {"error": str(e)}


class VisionReq(BaseModel):
    image_base64: str
    prompt: str | None = None


@api.post("/vision/screenshot-to-code")
def vision_screenshot(body: VisionReq):
    return ops.screenshot_to_code(body.image_base64, body.prompt)


class VisualCompareReq(BaseModel):
    reference_base64: str
    generated_base64: str


@api.post("/visual/compare")
def visual_compare(body: VisualCompareReq):
    return visual.compare(body.reference_base64, body.generated_base64)


@api.get("/projects/{pid}/deployment-check")
def deployment_check(pid: str):
    p = get_project(pid)
    try:
        return deploy.readiness_check(p.get("path", "."))
    except ValueError as e:
        return {"error": str(e)}


@api.get("/projects/{pid}/dockerfile")
def dockerfile(pid: str):
    p = get_project(pid)
    try:
        return deploy.generate_dockerfile(p.get("path", "."))
    except ValueError as e:
        return {"error": str(e)}


class SaveDockerReq(BaseModel):
    content: str
    filename: str = "Dockerfile"


@api.post("/projects/{pid}/dockerfile/save")
def save_dockerfile(pid: str, body: SaveDockerReq):
    p = get_project(pid)
    base_path = p.get("path", ".")
    ops.create_checkpoint(pid, base_path, "pre-dockerfile")
    target = f"{base_path.rstrip('/')}/{body.filename}" if base_path not in (".", "") else body.filename
    return tools.write_file(target, body.content)


# ---------------- Quality: contract, docs, regression, preview ----------------
@api.get("/projects/{pid}/contract-check")
def contract_check(pid: str):
    p = get_project(pid)
    try:
        return quality.contract_check(p.get("path", "."))
    except ValueError as e:
        return {"error": str(e)}


@api.get("/projects/{pid}/docs")
def docs_generate(pid: str):
    p = get_project(pid)
    try:
        return quality.generate_docs(p.get("path", "."), p.get("name", "Project"))
    except ValueError as e:
        return {"error": str(e)}


class SaveDocsReq(BaseModel):
    docs: dict


@api.post("/projects/{pid}/docs/save")
def docs_save(pid: str, body: SaveDocsReq):
    p = get_project(pid)
    base_path = p.get("path", ".")
    ops.create_checkpoint(pid, base_path, "pre-docs")
    return quality.save_docs(base_path, body.docs)


@api.get("/projects/{pid}/tests/detect")
def tests_detect(pid: str):
    p = get_project(pid)
    return quality.detect_tests(tools._safe(p.get("path", ".")))


class RunTestsReq(BaseModel):
    command: str | None = None


@api.post("/projects/{pid}/tests/run")
def tests_run(pid: str, body: RunTestsReq):
    p = get_project(pid)
    try:
        return quality.run_tests(pid, p.get("path", "."), body.command)
    except ValueError as e:
        return {"error": str(e)}


@api.get("/preview/detect")
def preview_detect():
    return quality.detect_preview()


class ScreenshotUrlReq(BaseModel):
    url: str
    width: int = 1440
    height: int = 900


@api.post("/preview/screenshot")
def preview_screenshot(body: ScreenshotUrlReq):
    return quality.screenshot_url(body.url, body.width, body.height)


class ContractFixReq(BaseModel):
    method: str
    path: str


@api.post("/projects/{pid}/contract-fix")
def contract_fix(pid: str, body: ContractFixReq):
    p = get_project(pid)
    base_path = p.get("path", ".")
    try:
        ops.create_checkpoint(pid, base_path, "pre-contract-fix")
        return quality.generate_route_stub(base_path, body.method, body.path)
    except ValueError as e:
        return {"error": str(e)}


class GateReq(BaseModel):
    checkpoint_id: str | None = None
    command: str | None = None


@api.post("/projects/{pid}/changes/reject")
def reject_changes(pid: str, body: GateReq):
    if not body.checkpoint_id:
        return {"error": "checkpoint_id required"}
    return ops.rollback(pid, body.checkpoint_id)


@api.post("/projects/{pid}/changes/accept")
def accept_changes(pid: str, body: GateReq):
    return {"accepted": True, "checkpoint_id": body.checkpoint_id,
            "note": "Changes kept on disk. The pre-change checkpoint remains available for rollback."}


@api.post("/projects/{pid}/regression-gate")
def regression_gate(pid: str, body: GateReq):
    p = get_project(pid)
    try:
        result = quality.run_tests(pid, p.get("path", "."), body.command)
    except ValueError as e:
        return {"error": str(e)}
    green = result.get("status") == "passed" or result.get("status") == "no_tests"
    return {"green": green, "gate": "open" if green else "blocked", "result": result}


@api.get("/projects/{pid}/export-docs")
def export_docs(pid: str):
    p = get_project(pid)
    try:
        docs = quality.generate_docs(p.get("path", "."), p.get("name", "Project"))
        brain_data = brain.read_brain(p.get("path", "."))
    except (ValueError, OSError) as e:
        return {"error": str(e)}
    mem = db.query("SELECT kind, mkey, content, ts FROM memory WHERE project_id=? ORDER BY ts DESC", (pid,))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("README.md", "ARCHITECTURE.md", "API.md"):
            z.writestr(f"docs/{name}", docs[name])
        mem_md = "# Project Memory\n\n" + "\n".join(
            f"- **[{m['kind']}] {m['mkey']}** ({m['ts']}): {m['content']}" for m in mem) if mem else "# Project Memory\n\n_No memories yet._"
        z.writestr("PROJECT_MEMORY.md", mem_md)
        if brain_data.get("exists"):
            for fname, content in brain_data.get("files", {}).items():
                z.writestr(f"brain/{fname}", content)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="{p.get("name","project")}-docs-bundle.zip"'})


@api.get("/agent/runs/{run_id}")
def agent_run_detail(run_id: str):
    run = db.query_one("SELECT * FROM agent_runs WHERE id=?", (run_id,))
    if not run:
        return {"error": "not found"}
    run["report"] = db.loads(run.get("report"), {})
    events = db.query("SELECT seq, type, title, detail, status, ts FROM agent_events WHERE run_id=? ORDER BY seq", (run_id,))
    for e in events:
        e["detail"] = db.loads(e.get("detail"), {})
    return {"run": run, "events": events}


@api.websocket("/ws/agent")
async def ws_agent(ws: WebSocket):
    await ws.accept()
    try:
        req = await ws.receive_json()
        project_id = req.get("project_id")
        project = get_project(project_id) if project_id else None
        if project and "error" in project:
            project = None
        run_id = agent.create_run(project_id, req.get("request", ""), req.get("mode", "BALANCED"))
        await ws.send_json({"type": "run.started", "run_id": run_id})
        loop = asyncio.get_event_loop()
        queue: asyncio.Queue = asyncio.Queue()

        def cb(ev):
            loop.call_soon_threadsafe(queue.put_nowait, ev)

        task = loop.run_in_executor(
            None, agent.run_pipeline, run_id, project, req.get("request", ""),
            req.get("mode", "BALANCED"), req.get("has_image", False), cb)
        while not task.done() or not queue.empty():
            try:
                ev = await asyncio.wait_for(queue.get(), timeout=0.25)
                await ws.send_json({"type": "event", "event": ev})
            except asyncio.TimeoutError:
                pass
        await ws.send_json({"type": "run.completed", "run_id": run_id})
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await ws.send_json({"type": "error", "error": str(e)})
        except Exception:
            pass
    finally:
        try:
            await ws.close()
        except Exception:
            pass

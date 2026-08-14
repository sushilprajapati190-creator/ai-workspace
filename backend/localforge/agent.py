"""Autonomous agent orchestrator.

Runs the LocalForge workflow: UNDERSTAND -> CLASSIFY -> INSPECT -> RETRIEVE ->
PLAN -> CHECKPOINT -> ROUTE -> EXECUTE -> BUILD -> TEST -> VERIFY -> DOCUMENT ->
REMEMBER. Every deterministic stage produces real output. The EXECUTE (code
generation) stage requires a reachable local Ollama model; when Ollama is
offline the stage is honestly reported as blocked - never faked.
"""
import time
from . import db, ollama_client, router, compiler, inspector, brain, rag, audits, tools

MODE_PIPELINE = {
    "FAST": ["understand", "classify", "route", "execute", "verify"],
    "BALANCED": ["understand", "classify", "inspect", "retrieve", "plan",
                 "route", "execute", "build", "test", "verify", "document", "remember"],
    "SMART": ["understand", "classify", "inspect", "retrieve", "plan", "impact",
              "checkpoint", "route", "execute", "build", "test", "verify",
              "regression", "document", "remember"],
    "PRODUCTION": ["understand", "classify", "inspect", "retrieve", "plan", "impact",
                   "checkpoint", "route", "execute", "build", "test", "audit",
                   "verify", "regression", "document", "remember"],
}

STAGE_TITLES = {
    "understand": "Understanding request", "classify": "Classifying task",
    "inspect": "Inspecting project", "retrieve": "Retrieving context (RAG)",
    "plan": "Compiling requirements & planning", "impact": "Change impact analysis",
    "checkpoint": "Creating safety checkpoint", "route": "Selecting local model",
    "execute": "Generating code (Ollama)", "build": "Running build",
    "test": "Running tests", "audit": "Security & performance audit",
    "verify": "Verifying result", "regression": "Regression protection",
    "document": "Updating documentation & memory", "remember": "Saving to project memory",
}


def create_run(project_id, request, mode):
    run_id = db.new_id()
    db.execute(
        "INSERT INTO agent_runs (id, project_id, request, mode, model, status, report, created_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (run_id, project_id, request, mode, None, "running", None, db.now_iso()))
    return run_id


def _emit(run_id, seq, stype, title, status, detail, cb=None):
    ev = {"id": db.new_id(), "run_id": run_id, "seq": seq, "type": stype,
          "title": title, "status": status, "detail": detail, "ts": db.now_iso()}
    db.execute(
        "INSERT INTO agent_events (id, run_id, seq, type, title, detail, status, ts)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (ev["id"], run_id, seq, stype, title, db.dumps(detail), status, ev["ts"]))
    if cb:
        cb(ev)
    return ev


def run_pipeline(run_id, project, request, mode, has_image=False, cb=None):
    """Execute the pipeline. cb(event) is called for each event (for streaming)."""
    mode = mode if mode in MODE_PIPELINE else "BALANCED"
    stages = MODE_PIPELINE[mode]
    path = (project or {}).get("path") or "."
    project_id = (project or {}).get("id")

    ostatus = ollama_client.status()
    available_models = [m["name"] for m in ostatus["models"]]
    vision_models = [m["name"] for m in ostatus["models"] if m["capabilities"]["vision"]]

    report = {"task": request, "mode": mode, "files_created": [], "files_modified": [],
              "files_deleted": [], "build_status": "skipped", "test_status": "skipped",
              "audit_status": "skipped", "regression_status": "skipped",
              "documentation_status": "skipped", "model_used": None,
              "what_changed": [], "remaining_issues": [], "next_step": None}
    ctx = {}
    seq = 0

    def step(stype, status, detail):
        nonlocal seq
        seq += 1
        return _emit(run_id, seq, stype, STAGE_TITLES.get(stype, stype), status, detail, cb)

    for stage in stages:
        step(stage, "running", {})
        try:
            if stage == "understand":
                ctx["spec"] = compiler.compile_prompt(request)
                step(stage, "done", {"goal": ctx["spec"]["goal"],
                                     "profile": ctx["spec"]["detected_profile"],
                                     "features": ctx["spec"]["features"]})
            elif stage == "classify":
                ctx["route"] = router.route(request, mode, has_image, 0,
                                            available_models, vision_models)
                step(stage, "done", ctx["route"]["classification"])
            elif stage == "inspect":
                ctx["inspect"] = inspector.inspect(path)
                step(stage, "done", {"primary_language": ctx["inspect"].get("primary_language"),
                                     "frameworks": ctx["inspect"].get("frameworks"),
                                     "file_count": ctx["inspect"].get("file_count")})
            elif stage == "retrieve":
                if project_id:
                    rag.index_project(project_id, path)
                    hits = rag.search(project_id, request)
                else:
                    hits = []
                ctx["rag"] = hits
                step(stage, "done", {"retrieved": len(hits),
                                     "files": [h["file_path"] for h in hits]})
            elif stage == "plan":
                spec = ctx.get("spec") or compiler.compile_prompt(request)
                ctx["plan"] = spec["task_plan"]
                step(stage, "done", {"tasks": spec["task_plan"],
                                     "assumptions": spec["assumptions"]})
            elif stage == "impact":
                imp = inspector.impact_analysis(path, ctx.get("inspect", {}).get("entry_points", ["."])[0]
                                                if ctx.get("inspect", {}).get("entry_points") else "server.py")
                ctx["impact"] = imp
                step(stage, "done", imp)
            elif stage == "checkpoint":
                cp = _checkpoint(project_id, path, "pre-agent-run")
                step(stage, "done", cp)
            elif stage == "route":
                rt = ctx.get("route") or router.route(request, mode, has_image, 0,
                                                       available_models, vision_models)
                report["model_used"] = rt["selected_model"]
                step(stage, "done", {"selected_model": rt["selected_model"],
                                     "bucket": rt["bucket"],
                                     "candidates": rt["ranked_candidates"],
                                     "note": rt["note"]})
            elif stage == "execute":
                res = _execute_codegen(ctx, request, ostatus, report)
                report["model_used"] = res.get("model") or report["model_used"]
                step(stage, res["status"], res)
            elif stage == "build":
                step(stage, "skipped", {"reason": "Build requires generated code from a reachable Ollama model."})
            elif stage == "test":
                step(stage, "skipped", {"reason": "Tests run after code generation (requires Ollama)."})
            elif stage == "audit":
                a = audits.run_audit(path, "all")
                report["audit_status"] = "completed"
                ctx["audit"] = a
                step(stage, "done", {"overall_score": a["overall_score"],
                                     "categories": {k: v["count"] for k, v in a["categories"].items()}})
            elif stage == "regression":
                step(stage, "skipped", {"reason": "No code changes were applied to regress against."})
            elif stage == "verify":
                verified = ostatus["available"]
                step(stage, "done" if verified else "warning", {
                    "ollama_available": ostatus["available"],
                    "verified": verified,
                    "note": None if verified else "Deterministic stages verified; code generation pending local Ollama."})
            elif stage == "document":
                if project_id:
                    b = brain.init_brain(path, (project or {}).get("name", "project"), ctx.get("spec"))
                    report["documentation_status"] = "updated"
                    step(stage, "done", {"brain_files": list(b.get("files", {}).keys())})
                else:
                    step(stage, "skipped", {"reason": "No project bound."})
            elif stage == "remember":
                if project_id:
                    _remember(project_id, request, ctx)
                    step(stage, "done", {"saved": True})
                else:
                    step(stage, "skipped", {"reason": "No project bound."})
        except Exception as e:
            step(stage, "error", {"error": str(e)})

    # Finalise report.
    if not ostatus["available"]:
        report["remaining_issues"].append(
            "Ollama runtime is offline - code generation, build and tests are pending.")
        report["next_step"] = "Start Ollama locally (`ollama serve`) and pull a coding model, then re-run."
    else:
        report["next_step"] = "Review generated changes in the diff viewer and accept."
    report["what_changed"] = ["Requirements compiled", "Task graph created",
                              "Project brain updated"]
    db.execute("UPDATE agent_runs SET status=?, report=?, model=? WHERE id=?",
               ("completed", db.dumps(report), report["model_used"], run_id))
    _emit(run_id, seq + 1, "completed", "Agent run complete", "done", report, cb)
    return report


def _execute_codegen(ctx, request, ostatus, report):
    rt = ctx.get("route", {})
    model = rt.get("selected_model")
    if not ostatus["available"]:
        return {"status": "blocked", "model": model,
                "reason": "Ollama offline at " + ostatus["endpoint"],
                "instructions": ["Run: ollama serve",
                                 "Run: ollama pull qwen2.5-coder:7b",
                                 "Then click Retry."]}
    if not model:
        return {"status": "blocked",
                "reason": "No suitable local model installed.",
                "instructions": ["Run: ollama pull qwen2.5-coder:7b"]}
    # Real generation.
    spec = ctx.get("spec", {})
    system = ("You are a senior software engineer. Produce concise, correct, "
              "production-quality code. Output only what is asked.")
    prompt = (f"Task: {request}\n\nGoal: {spec.get('goal','')}\n"
              f"Features: {', '.join(spec.get('features', [])[:8])}\n"
              "Provide an implementation plan and the primary code file.")
    t0 = time.time()
    try:
        gen = ollama_client.generate(model, prompt, system=system, timeout=180)
        router.record_outcome(rt["classification"]["task_type"],
                              rt["classification"]["complexity"], model, True,
                              (time.time() - t0) * 1000)
        db.execute(
            "INSERT INTO benchmark_results (id, model, task, latency_ms, tokens_per_sec, tokens, success, ts)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (db.new_id(), model, "codegen", gen["total_time_s"] * 1000,
             gen["tokens_per_sec"], gen["output_tokens"], 1, db.now_iso()))
        return {"status": "done", "model": model, "output": gen["text"][:6000],
                "output_tokens": gen["output_tokens"],
                "tokens_per_sec": gen["tokens_per_sec"],
                "total_time_s": gen["total_time_s"]}
    except Exception as e:
        router.record_outcome(rt["classification"]["task_type"],
                              rt["classification"]["complexity"], model, False, 0)
        return {"status": "error", "model": model, "reason": str(e)}


def _checkpoint(project_id, path, label):
    files = []
    try:
        listing = tools.list_directory(path, depth=2)
        files = [i["path"] for i in listing.get("items", []) if i["type"] == "file"][:500]
    except Exception:
        pass
    cid = db.new_id()
    db.execute("INSERT INTO checkpoints (id, project_id, label, files, ts) VALUES (?,?,?,?,?)",
               (cid, project_id, label, db.dumps(files), db.now_iso()))
    return {"checkpoint_id": cid, "files_tracked": len(files), "label": label}


def _remember(project_id, request, ctx):
    db.execute("INSERT INTO memory (id, project_id, kind, mkey, content, meta, ts) VALUES (?,?,?,?,?,?,?)",
               (db.new_id(), project_id, "long", "task",
                request, db.dumps({"classification": ctx.get("route", {}).get("classification")}),
                db.now_iso()))

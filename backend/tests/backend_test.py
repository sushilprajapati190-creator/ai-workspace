"""LocalForge AI backend API tests - covers all /api endpoints.

Ollama is EXPECTED to be offline (cloud environment cannot reach localhost:11434).
Tests verify honest handling of that state (no fake AI output).
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://ai-workspace-211.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


# ---------- health ----------
def test_root(s):
    r = s.get(f"{API}/")
    assert r.status_code == 200
    assert r.json().get("status") == "ok"


# ---------- Ollama ----------
def test_ollama_status_offline(s):
    r = s.get(f"{API}/ollama/status")
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is False
    assert d["endpoint"] == "http://localhost:11434"
    assert d["models"] == []


def test_models_list_empty(s):
    r = s.get(f"{API}/models")
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is False
    assert d["models"] == []


# ---------- Router ----------
def test_router_preview_complex_coding(s):
    r = s.post(f"{API}/router/preview",
               json={"request": "Build a CRM with auth, leads, analytics", "mode": "SMART"})
    assert r.status_code == 200
    d = r.json()
    c = d.get("classification", {})
    assert c.get("complexity") == "COMPLEX"
    assert c.get("task_type") == "coding"
    assert c.get("risk") == "HIGH"
    assert d.get("selected_model") is None
    assert "note" in d or "reason" in d


def test_router_preview_debugging(s):
    r = s.post(f"{API}/router/preview",
               json={"request": "fix login error not working", "mode": "FAST"})
    assert r.status_code == 200
    d = r.json()
    assert d["classification"]["complexity"] == "DEBUGGING"


# ---------- Prompt compiler ----------
def test_prompt_compile_clinic(s):
    r = s.post(f"{API}/prompt/compile",
               json={"request": "Make me a clinic management system"})
    assert r.status_code == 200
    d = r.json()
    assert d.get("detected_profile") == "clinic"
    assert isinstance(d.get("features"), list) and len(d["features"]) > 0
    a = d.get("assumptions", {})
    for k in ("frontend", "backend", "database"):
        assert k in a
    tp = d.get("task_plan", [])
    assert isinstance(tp, list) and len(tp) > 0
    # dependencies key present in tasks
    assert any(("dependencies" in t) or ("deps" in t) or ("depends_on" in t) for t in tp)


# ---------- Agent ----------
def test_agent_run_offline_honest(s):
    r = s.post(f"{API}/agent/run",
               json={"request": "Build a CRM", "mode": "BALANCED"}, timeout=120)
    assert r.status_code == 200
    d = r.json()
    assert "run_id" in d
    events = d.get("events", [])
    assert isinstance(events, list) and len(events) >= 5
    types = {e.get("type"): e for e in events}
    for t in ("understand", "classify", "inspect", "retrieve", "plan", "route", "execute", "verify"):
        assert t in types, f"missing event type {t}"
    assert types["execute"]["status"] == "blocked"
    assert types["verify"]["status"] in ("warning", "warn")
    rep = d.get("report", {})
    ns = str(rep.get("next_step", "")).lower()
    assert "ollama" in ns or "ollama" in str(rep).lower()


# ---------- Files ----------
def test_files_list(s):
    r = s.post(f"{API}/files/list", json={"path": ".", "depth": 2})
    assert r.status_code == 200
    d = r.json()
    # Should contain either 'entries' or 'items' - inspect structure
    assert isinstance(d, dict)
    # Look for backend directory
    text = str(d)
    assert "backend" in text or "frontend" in text


def test_files_read_server(s):
    r = s.post(f"{API}/files/read", json={"path": "backend/server.py"})
    assert r.status_code == 200
    d = r.json()
    assert "content" in d
    assert d.get("language") == "python"
    assert "FastAPI" in d["content"]


def test_files_write_and_read_back(s):
    path = "TEST_localforge_tmp.txt"
    content = "hello localforge TEST_123"
    r = s.post(f"{API}/files/write", json={"path": path, "content": content})
    assert r.status_code == 200
    r2 = s.post(f"{API}/files/read", json={"path": path})
    assert r2.status_code == 200
    assert content in r2.json().get("content", "")
    # cleanup
    try:
        os.remove(f"/app/{path}")
    except Exception:
        pass


def test_files_path_traversal_blocked(s):
    r = s.post(f"{API}/files/read", json={"path": "../../etc/passwd"})
    # Either non-200 or an error field
    if r.status_code == 200:
        d = r.json()
        assert d.get("error") or d.get("blocked") or "content" not in d, f"traversal not blocked: {d}"
    else:
        assert r.status_code in (400, 403, 422, 500)


# ---------- Terminal ----------
def test_terminal_echo(s):
    r = s.post(f"{API}/terminal/run", json={"command": "echo hello", "cwd": "."})
    assert r.status_code == 200
    d = r.json()
    assert d.get("exit_code") == 0
    assert "hello" in d.get("stdout", "")


def test_terminal_dangerous_blocked(s):
    r = s.post(f"{API}/terminal/run", json={"command": "rm -rf /", "cwd": "."})
    assert r.status_code == 200
    d = r.json()
    assert d.get("blocked") is True


# ---------- Audits ----------
def test_audits_run(s):
    r = s.post(f"{API}/audits/run", json={"path": "backend", "category": "all"}, timeout=60)
    assert r.status_code == 200
    d = r.json()
    cats = d.get("categories", d)
    for cat in ("security", "performance", "accessibility"):
        assert cat in cats, f"missing category {cat}"
        c = cats[cat]
        assert "findings" in c
        assert "score" in c
        assert isinstance(c["score"], (int, float))
    assert "overall_score" in d
    assert isinstance(d["overall_score"], (int, float))


# ---------- Metrics ----------
def test_metrics_system(s):
    r = s.get(f"{API}/metrics/system")
    assert r.status_code == 200
    d = r.json()
    assert d.get("available") is True
    assert "cpu" in d and "ram" in d
    assert "gpu" in d
    assert d["gpu"].get("available") is False


# ---------- Project lifecycle ----------
def test_project_lifecycle(s):
    r = s.post(f"{API}/projects", json={"name": "TEST_Demo", "path": "backend"})
    assert r.status_code == 200
    p = r.json()
    pid = p.get("id")
    assert pid
    assert p.get("framework") or p.get("language")

    # list
    r2 = s.get(f"{API}/projects")
    assert r2.status_code == 200
    assert any(x["id"] == pid for x in r2.json().get("projects", []))

    # inspect
    r3 = s.get(f"{API}/projects/{pid}/inspect")
    assert r3.status_code == 200
    assert isinstance(r3.json(), dict)

    # codebase map
    r4 = s.get(f"{API}/projects/{pid}/codebase-map")
    assert r4.status_code == 200

    # health
    r5 = s.get(f"{API}/projects/{pid}/health")
    assert r5.status_code == 200

    # index
    r6 = s.post(f"{API}/projects/{pid}/index", timeout=120)
    assert r6.status_code == 200

    # search
    r7 = s.post(f"{API}/projects/{pid}/search", json={"query": "ollama"})
    assert r7.status_code == 200
    assert isinstance(r7.json().get("results", []), list)

    # delete
    r8 = s.delete(f"{API}/projects/{pid}")
    assert r8.status_code == 200


# ---------- Git ----------
def test_git_status(s):
    r = s.get(f"{API}/git/status", params={"cwd": "."})
    assert r.status_code == 200
    d = r.json()
    assert "is_repo" in d


# ---------- Benchmark ----------
def test_benchmark_offline(s):
    r = s.post(f"{API}/benchmark/run", json={})
    assert r.status_code == 200
    d = r.json()
    assert d.get("available") is False
    assert "instructions" in d

"""Tests for iteration 2: vision, checkpoints, self-heal, improve."""
import os
import base64
import pytest
import requests

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or "https://ai-workspace-211.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

# Minimal valid 1x1 PNG
TINY_PNG_B64 = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


@pytest.fixture(scope="module")
def project(s):
    r = s.post(f"{API}/projects", json={"name": "TEST_Ops", "path": "backend"})
    assert r.status_code == 200
    p = r.json()
    pid = p["id"]
    yield pid
    try:
        s.delete(f"{API}/projects/{pid}")
    except Exception:
        pass


# ---------- Vision ----------
def test_vision_offline_valid_png(s):
    r = s.post(f"{API}/vision/screenshot-to-code", json={"image_base64": TINY_PNG_B64})
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is False
    assert d.get("vision_available") is False
    assert d.get("ollama_available") is False
    assert "instructions" in d


def test_vision_invalid_base64(s):
    r = s.post(f"{API}/vision/screenshot-to-code", json={"image_base64": "!!!not_base64!!!"})
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is False
    assert d.get("error") == "Invalid base64 image data."


# ---------- Checkpoints ----------
def test_build_command_detected(s, project):
    r = s.get(f"{API}/projects/{project}/build-command")
    assert r.status_code == 200
    cmd = r.json().get("command", "")
    assert "python" in cmd or "yarn" in cmd


def test_checkpoint_create_list_rollback(s, project):
    r = s.post(f"{API}/projects/{project}/checkpoint", params={"label": "test"})
    assert r.status_code == 200
    d = r.json()
    assert "checkpoint_id" in d
    assert d["files_captured"] > 0
    cid = d["checkpoint_id"]

    r2 = s.get(f"{API}/projects/{project}/checkpoints")
    assert r2.status_code == 200
    lst = r2.json()["checkpoints"]
    assert any(x["id"] == cid for x in lst)

    r3 = s.post(f"{API}/projects/{project}/rollback/{cid}")
    assert r3.status_code == 200
    d3 = r3.json()
    assert "restored" in d3
    assert "skipped_protected" in d3


# ---------- Self-heal ----------
def test_heal_python_passes(s, project):
    r = s.post(f"{API}/projects/{project}/heal", json={}, timeout=180)
    assert r.status_code == 200
    d = r.json()
    # For backend python project: compileall should pass. If it fails, blocked (Ollama offline).
    assert d.get("status") in ("passed", "healed", "blocked", "needs_review")
    if d.get("status") == "blocked":
        assert "ollama" in d.get("final", "").lower()


# ---------- Improve ----------
def test_improve_analyze(s, project):
    r = s.get(f"{API}/projects/{project}/improve", timeout=90)
    assert r.status_code == 200
    d = r.json()
    assert "overall_score" in d
    assert "buckets" in d
    for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
        assert k in d["buckets"]
    assert "safe_fixable_count" in d
    assert "counts" in d


def test_improve_apply_creates_checkpoint(s, project):
    r = s.post(f"{API}/projects/{project}/improve/apply", timeout=120)
    assert r.status_code == 200
    d = r.json()
    assert "checkpoint_id" in d
    assert "console_statements_removed" in d
    assert "files_changed" in d

"""Iteration 4 backend tests: Live Preview, Contract Check, Docs Gen, Regression Suite."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/") or "http://localhost:8001"
# Use frontend .env if unset in env
if not os.environ.get("REACT_APP_BACKEND_URL"):
    try:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
    except Exception:
        pass

API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def project_root():
    """Project pointing at repo root '.'"""
    r = requests.post(f"{API}/projects", json={"name": "TEST_iter4_root", "path": "."})
    r.raise_for_status()
    pid = r.json()["id"]
    yield pid
    requests.delete(f"{API}/projects/{pid}")


@pytest.fixture(scope="module")
def project_backend():
    r = requests.post(f"{API}/projects", json={"name": "TEST_iter4_backend", "path": "backend"})
    r.raise_for_status()
    pid = r.json()["id"]
    yield pid
    requests.delete(f"{API}/projects/{pid}")


# ---------- Live Preview ----------
class TestPreview:
    def test_detect_shape(self):
        r = requests.get(f"{API}/preview/detect")
        assert r.status_code == 200
        d = r.json()
        assert "servers" in d and "checked_ports" in d
        assert isinstance(d["servers"], list)
        assert isinstance(d["checked_ports"], list)

    def test_detect_finds_frontend_backend(self):
        r = requests.get(f"{API}/preview/detect")
        ports = {s["port"] for s in r.json()["servers"]}
        # Frontend 3000 and Backend 8001 expected
        assert 3000 in ports, f"Port 3000 not detected. servers={r.json()['servers']}"
        assert 8001 in ports, f"Port 8001 not detected. servers={r.json()['servers']}"
        for s in r.json()["servers"]:
            assert s["url"].startswith("http://localhost:")


# ---------- Contract Check ----------
class TestContractCheck:
    def test_shape_and_counts_root(self, project_root):
        r = requests.get(f"{API}/projects/{project_root}/contract-check")
        assert r.status_code == 200
        d = r.json()
        for k in ("backend_routes", "frontend_calls", "matched", "mismatches",
                  "unused_routes", "counts"):
            assert k in d, f"missing key {k}"
        c = d["counts"]
        assert c["backend"] >= 40, f"expected many backend routes, got {c['backend']}"
        assert c["frontend"] >= 30, f"expected many frontend calls, got {c['frontend']}"
        assert c["matched"] >= 1
        # Expect zero mismatches for LocalForge's own repo per main agent verification
        assert c["mismatches"] == 0, f"expected 0 mismatches, got {c['mismatches']}: {d['mismatches'][:3]}"

    def test_backend_only_zero_frontend(self, project_backend):
        r = requests.get(f"{API}/projects/{project_backend}/contract-check")
        assert r.status_code == 200
        c = r.json()["counts"]
        assert c["frontend"] == 0
        assert c["backend"] >= 40


# ---------- Docs Generator ----------
class TestDocs:
    def test_docs_shape(self, project_root):
        r = requests.get(f"{API}/projects/{project_root}/docs")
        assert r.status_code == 200
        d = r.json()
        for k in ("README.md", "ARCHITECTURE.md", "API.md", "route_count"):
            assert k in d
        assert d["route_count"] >= 40
        assert "# " in d["README.md"]
        assert "Architecture" in d["ARCHITECTURE.md"]
        assert "API Reference" in d["API.md"]
        assert "| Method |" in d["API.md"]

    def test_docs_save(self, project_backend):
        # generate first
        gen = requests.get(f"{API}/projects/{project_backend}/docs").json()
        payload = {"docs": {k: v for k, v in gen.items() if k.endswith(".md")}}
        # Rename to TEST_ prefix so we don't overwrite real docs
        payload["docs"] = {f"TEST_iter4_{k}": v for k, v in payload["docs"].items()}
        r = requests.post(f"{API}/projects/{project_backend}/docs/save", json=payload)
        assert r.status_code == 200
        d = r.json()
        assert "written" in d
        assert len(d["written"]) >= 1
        # Cleanup written files
        for path in d["written"]:
            try:
                full = os.path.join("/app", path)
                if os.path.exists(full):
                    os.remove(full)
            except Exception:
                pass


# ---------- Regression Suite ----------
class TestRegression:
    def test_detect_tests(self, project_backend):
        r = requests.get(f"{API}/projects/{project_backend}/tests/detect")
        assert r.status_code == 200
        d = r.json()
        for k in ("command", "python_tests", "js_tests", "total"):
            assert k in d
        assert d["total"] >= 1
        assert d["command"] and "pytest" in d["command"]

    def test_run_echo_command_parses(self, project_backend):
        # main agent noted subprocess pytest quirk; use echo to test parser
        r = requests.post(f"{API}/projects/{project_backend}/tests/run",
                          json={"command": 'echo "3 passed"'})
        assert r.status_code == 200
        d = r.json()
        assert d["passed"] == 3
        assert d["failed"] == 0
        assert d["status"] == "passed"
        assert "output" in d
        assert "3 passed" in d["output"]

    def test_run_failed_parse(self, project_backend):
        r = requests.post(f"{API}/projects/{project_backend}/tests/run",
                          json={"command": 'bash -c \'echo "1 passed, 2 failed"; exit 1\''})
        assert r.status_code == 200
        d = r.json()
        assert d["passed"] == 1
        assert d["failed"] == 2
        assert d["status"] == "failed"

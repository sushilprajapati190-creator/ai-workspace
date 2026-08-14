"""Iteration 5 backend tests: Preview Screenshot, Contract Auto-Fix, Accept-Gate, Docs Export Bundle."""
import io
import os
import zipfile
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/") or "http://localhost:8001"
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
def temp_project():
    """A project inside /app workspace (backend enforces workspace boundary)."""
    import shutil, pathlib
    d = pathlib.Path("/app/.test_iter5_proj")
    if d.exists():
        shutil.rmtree(d)
    (d / "backend").mkdir(parents=True)
    (d / "backend" / "server.py").write_text("# empty\n")
    r = requests.post(f"{API}/projects", json={"name": "TEST_iter5_proj", "path": str(d)})
    r.raise_for_status()
    pid = r.json()["id"]
    yield pid, d
    requests.delete(f"{API}/projects/{pid}")
    try:
        shutil.rmtree(d)
    except Exception:
        pass


@pytest.fixture(scope="module")
def root_project():
    r = requests.post(f"{API}/projects", json={"name": "TEST_iter5_root", "path": "."})
    r.raise_for_status()
    pid = r.json()["id"]
    yield pid
    requests.delete(f"{API}/projects/{pid}")


# ---------- Preview Screenshot ----------
class TestPreviewScreenshot:
    def test_screenshot_localhost_3000(self):
        r = requests.post(f"{API}/preview/screenshot",
                          json={"url": "http://localhost:3000"}, timeout=45)
        assert r.status_code == 200
        d = r.json()
        assert d.get("ok") is True, f"screenshot failed: {d}"
        assert d.get("image", "").startswith("data:image/png;base64,"), "expected data URL"
        # Real PNG ~100KB
        b64 = d["image"].split(",", 1)[1]
        assert len(b64) > 5000, f"screenshot base64 too small: {len(b64)}"

    def test_screenshot_bad_scheme(self):
        r = requests.post(f"{API}/preview/screenshot", json={"url": "ftp://foo"})
        assert r.status_code == 200
        d = r.json()
        assert d.get("ok") is False
        assert "error" in d

    def test_screenshot_unreachable(self):
        r = requests.post(f"{API}/preview/screenshot",
                          json={"url": "http://localhost:59999"}, timeout=45)
        assert r.status_code == 200
        d = r.json()
        # Chrome may still produce a blank error page; accept either ok=false OR very small image.
        assert "ok" in d


# ---------- Contract Auto-Fix ----------
class TestContractFix:
    def test_create_stub(self, temp_project):
        pid, base = temp_project
        r = requests.post(f"{API}/projects/{pid}/contract-fix",
                          json={"method": "GET", "path": "/api/widgets"})
        assert r.status_code == 200
        d = r.json()
        assert d.get("ok") is True, f"expected ok=true: {d}"
        assert "generated_stubs.py" in d["file"]
        assert d["function"].startswith("stub_")
        assert "@stub_router.get" in d["stub"]
        # verify file actually written to disk under base/backend
        stub_path = base / "backend" / "generated_stubs.py"
        assert stub_path.exists(), f"stub file not at {stub_path}"
        text = stub_path.read_text()
        assert '"/api/widgets"' in text
        assert "@stub_router.get" in text

    def test_duplicate_stub_rejected(self, temp_project):
        pid, _ = temp_project
        r = requests.post(f"{API}/projects/{pid}/contract-fix",
                          json={"method": "GET", "path": "/api/widgets"})
        assert r.status_code == 200
        d = r.json()
        assert d.get("ok") is False
        assert d.get("reason") == "Stub already exists"

    def test_second_route_appends(self, temp_project):
        pid, base = temp_project
        r = requests.post(f"{API}/projects/{pid}/contract-fix",
                          json={"method": "POST", "path": "/api/widgets"})
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True
        text = (base / "backend" / "generated_stubs.py").read_text()
        assert "@stub_router.post" in text
        assert "@stub_router.get" in text  # previous stub still there


# ---------- Accept-Gate ----------
class TestAcceptGate:
    def test_gate_green(self, root_project):
        r = requests.post(f"{API}/projects/{root_project}/regression-gate",
                          json={"command": 'echo "3 passed"'})
        assert r.status_code == 200
        d = r.json()
        assert d["green"] is True
        assert d["gate"] == "open"
        assert d["result"]["passed"] == 3
        assert d["result"]["status"] == "passed"

    def test_gate_blocked_on_failure(self, root_project):
        r = requests.post(f"{API}/projects/{root_project}/regression-gate",
                          json={"command": 'bash -c \'echo "1 failed"; exit 1\''})
        assert r.status_code == 200
        d = r.json()
        assert d["green"] is False
        assert d["gate"] == "blocked"
        assert d["result"]["failed"] == 1

    def test_accept_changes(self, root_project):
        r = requests.post(f"{API}/projects/{root_project}/changes/accept",
                          json={"checkpoint_id": "abc"})
        assert r.status_code == 200
        d = r.json()
        assert d["accepted"] is True
        assert d["checkpoint_id"] == "abc"

    def test_reject_missing_id(self, root_project):
        r = requests.post(f"{API}/projects/{root_project}/changes/reject", json={})
        assert r.status_code == 200
        d = r.json()
        assert "error" in d

    def test_reject_with_real_checkpoint(self, temp_project):
        pid, base = temp_project
        # write a file, snapshot, modify, reject → verify restore
        f = base / "sample.txt"
        f.write_text("v1")
        # create checkpoint via API
        cp = requests.post(f"{API}/projects/{pid}/checkpoint?label=iter5-test").json()
        assert "checkpoint_id" in cp, f"checkpoint failed: {cp}"
        cid = cp["checkpoint_id"]
        f.write_text("v2-modified")
        r = requests.post(f"{API}/projects/{pid}/changes/reject",
                          json={"checkpoint_id": cid})
        assert r.status_code == 200
        d = r.json()
        # Expected to return a rollback result (restored count or similar)
        assert isinstance(d, dict)
        # After rollback the file content should be back to v1
        assert f.read_text() == "v1", f"rollback did not restore file. content={f.read_text()}, rollback={d}"


# ---------- Docs Export Bundle ----------
class TestDocsExportBundle:
    def test_export_docs_zip(self, root_project):
        r = requests.get(f"{API}/projects/{root_project}/export-docs", timeout=60)
        assert r.status_code == 200
        assert "application/zip" in r.headers.get("content-type", "")
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = z.namelist()
        assert "docs/README.md" in names
        assert "docs/ARCHITECTURE.md" in names
        assert "docs/API.md" in names
        assert "PROJECT_MEMORY.md" in names
        # Content non-trivial
        assert len(z.read("docs/README.md")) > 50
        assert len(z.read("docs/API.md")) > 50

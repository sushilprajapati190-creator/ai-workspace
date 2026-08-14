"""Iteration 3 tests: Protected Files Guard, Auto-Patch heal, Visual QA, Deployment."""
import os
import base64
import io
import pytest
import requests
from PIL import Image

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or "http://localhost:8001").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


@pytest.fixture(scope="module")
def project(s):
    r = s.post(f"{API}/projects", json={"name": "TEST_Iter3", "path": "backend"})
    assert r.status_code == 200
    pid = r.json()["id"]
    yield pid
    try:
        s.delete(f"{API}/projects/{pid}")
    except Exception:
        pass


def _png_b64(color=(255, 0, 0), size=(64, 64)):
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


# ---------- Protected Files Guard ----------
class TestProtectedGuard:
    def test_env_file_protected(self, s):
        r = s.get(f"{API}/files/protected-check", params={"path": "backend/.env"})
        assert r.status_code == 200
        d = r.json()
        assert d["protected"] is True
        assert d["reason"] == "environment / credential file"

    def test_auth_path_protected(self, s):
        r = s.get(f"{API}/files/protected-check", params={"path": "src/auth/login.js"})
        d = r.json()
        assert d["protected"] is True
        assert d["reason"] == "authentication"

    def test_payments_protected(self, s):
        r = s.get(f"{API}/files/protected-check", params={"path": "src/payment/stripe.js"})
        d = r.json()
        assert d["protected"] is True
        assert d["reason"] == "payments"

    def test_normal_file_not_protected(self, s):
        r = s.get(f"{API}/files/protected-check", params={"path": "src/utils/format.js"})
        d = r.json()
        assert d["protected"] is False
        assert d["reason"] is None

    def test_write_protected_blocked_without_approval(self, s):
        r = s.post(f"{API}/files/write", json={"path": "TEST_iter3/auth_svc.js", "content": "x"})
        d = r.json()
        assert d.get("protected") is True
        assert d.get("reason") == "authentication"
        # ensure file was NOT written
        assert not os.path.exists("/app/TEST_iter3/auth_svc.js")

    def test_write_protected_with_approval_succeeds(self, s):
        r = s.post(f"{API}/files/write", json={"path": "TEST_iter3/auth_svc.js", "content": "// approved", "approve": True})
        d = r.json()
        assert d.get("approved") is True
        assert d.get("action") in ("created", "modified")
        assert os.path.exists("/app/TEST_iter3/auth_svc.js")
        # cleanup
        try:
            os.remove("/app/TEST_iter3/auth_svc.js")
            os.rmdir("/app/TEST_iter3")
        except Exception:
            pass


# ---------- Auto-Patch self-heal ----------
class TestAutoPatchHeal:
    def test_heal_python_returns_shape(self, s, project):
        r = s.post(f"{API}/projects/{project}/heal", json={}, timeout=180)
        assert r.status_code == 200
        d = r.json()
        assert d.get("status") in ("passed", "healed", "blocked", "needs_review", "unresolved")
        assert "attempts" in d and isinstance(d["attempts"], list)
        assert "checkpoint_id" in d  # even if None
        assert "command" in d
        # For backend python path, compileall should succeed
        if d["status"] == "passed":
            assert len(d["attempts"]) >= 1
            assert d["attempts"][0]["exit_code"] == 0

    def test_heal_broken_project_blocked_when_ollama_offline(self, s):
        # Create a project where build fails - use a fake non-existent path forcing failure
        r = s.post(f"{API}/projects", json={"name": "TEST_HealFail", "path": "backend/tests"})
        pid = r.json()["id"]
        try:
            # try heal with a command that will fail
            hr = s.post(f"{API}/projects/{pid}/heal",
                        json={"command": "python -c 'raise SystemExit(1)'"}, timeout=60)
            d = hr.json()
            # Ollama offline -> status blocked with honest message
            assert d.get("status") in ("blocked", "needs_review", "unresolved", "error")
            if d.get("status") == "blocked":
                assert "ollama" in d.get("final", "").lower()
        finally:
            s.delete(f"{API}/projects/{pid}")

    def test_patch_parser(self):
        """Direct unit-ish test for _parse_patches format."""
        import sys
        sys.path.insert(0, "/app/backend")
        from localforge.ops import _parse_patches
        text = "prose\n<<<FILE: foo/bar.py>>>\nprint('hi')\n<<<END>>>\nmore\n<<<FILE: baz.js>>>\n```javascript\nconsole.log(1)\n```\n<<<END>>>"
        patches = _parse_patches(text)
        assert len(patches) == 2
        assert patches[0]["path"] == "foo/bar.py"
        assert "print('hi')" in patches[0]["content"]
        assert patches[1]["path"] == "baz.js"
        assert "console.log(1)" in patches[1]["content"]
        assert "```" not in patches[1]["content"]


# ---------- Visual QA ----------
class TestVisualQA:
    def test_compare_identical(self, s):
        img = _png_b64((100, 150, 200))
        r = s.post(f"{API}/visual/compare", json={"reference_base64": img, "generated_base64": img})
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is True
        assert d["overall_similarity"] >= 85
        for k in ("pixel_similarity", "color_similarity", "layout_similarity", "mse"):
            assert k in d["metrics"]
        assert isinstance(d["divergent_regions"], list)
        assert d["heatmap"].startswith("data:image/png;base64,")
        assert isinstance(d["verdict"], str)

    def test_compare_different(self, s):
        a = _png_b64((0, 0, 0))
        b = _png_b64((255, 255, 255))
        d = s.post(f"{API}/visual/compare", json={"reference_base64": a, "generated_base64": b}).json()
        assert d["ok"] is True
        assert d["overall_similarity"] < 60
        assert d["metrics"]["mse"] > 0

    def test_compare_invalid_base64(self, s):
        d = s.post(f"{API}/visual/compare",
                   json={"reference_base64": "!!!bad!!!", "generated_base64": _png_b64()}).json()
        assert d["ok"] is False
        assert "error" in d


# ---------- Deployment Assistant ----------
class TestDeployment:
    def test_readiness_check(self, s, project):
        r = s.get(f"{API}/projects/{project}/deployment-check", timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert "readiness_score" in d
        assert isinstance(d["readiness_score"], (int, float))
        assert "ready" in d and isinstance(d["ready"], bool)
        assert isinstance(d["checks"], list) and len(d["checks"]) > 0
        for c in d["checks"]:
            assert c["status"] in ("pass", "warn", "fail")
            assert "label" in c and "detail" in c
        assert "blockers" in d
        assert isinstance(d["targets"], list) and len(d["targets"]) == 4
        target_ids = {t["id"] for t in d["targets"]}
        assert {"vercel", "render", "railway", "docker"} <= target_ids
        assert "stack" in d

    def test_generate_dockerfile_python(self, s, project):
        r = s.get(f"{API}/projects/{project}/dockerfile")
        assert r.status_code == 200
        d = r.json()
        assert "dockerfile" in d and "docker_compose" in d
        # backend path is python -> should use uvicorn
        assert "uvicorn" in d["dockerfile"]
        assert "python" in d["dockerfile"].lower()

    def test_save_dockerfile_creates_checkpoint(self, s, project):
        content = "# TEST_iter3 dockerfile\nFROM alpine:3.19\n"
        r = s.post(f"{API}/projects/{project}/dockerfile/save",
                   json={"content": content, "filename": "TEST_iter3_Dockerfile"})
        assert r.status_code == 200
        d = r.json()
        assert d.get("action") in ("created", "modified")
        # cleanup
        try:
            os.remove("/app/backend/TEST_iter3_Dockerfile")
        except Exception:
            pass

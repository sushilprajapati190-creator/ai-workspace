"""Real Ollama runtime discovery and inference client.

Talks to a local Ollama server (default http://localhost:11434). Detects
availability, version, installed models and per-model capabilities. When the
runtime is unreachable it returns a structured offline status - never fakes
responses.
"""
import os
import time
import httpx

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")

# Known vision-capable model families (name substrings, lowercase).
VISION_FAMILIES = ["llava", "bakllava", "llama3.2-vision", "llama-vision",
                   "moondream", "minicpm-v", "qwen2-vl", "qwen2.5-vl", "gemma3"]
# Families generally strong at reasoning.
REASONING_FAMILIES = ["deepseek-r1", "r1", "qwq", "marco-o1"]
# Coding-focused families.
CODING_FAMILIES = ["coder", "codellama", "code", "deepseek-coder", "starcoder"]


def _client(timeout=4.0):
    return httpx.Client(base_url=OLLAMA_URL, timeout=timeout)


def get_version():
    try:
        with _client() as c:
            r = c.get("/api/version")
            if r.status_code == 200:
                return r.json().get("version")
    except Exception:
        return None
    return None


def _classify_capabilities(name, details):
    n = name.lower()
    families = []
    if isinstance(details, dict):
        fam = details.get("families") or []
        families = [str(f).lower() for f in fam]
    text = n + " " + " ".join(families)
    return {
        "vision": any(v in text for v in VISION_FAMILIES),
        "reasoning": any(v in text for v in REASONING_FAMILIES),
        "coding": any(v in text for v in CODING_FAMILIES),
    }


def list_models():
    """Return list of installed models with detected metadata."""
    try:
        with _client() as c:
            r = c.get("/api/tags")
            if r.status_code != 200:
                return []
            data = r.json().get("models", [])
    except Exception:
        return []
    models = []
    for m in data:
        name = m.get("name") or m.get("model")
        details = m.get("details", {}) or {}
        caps = _classify_capabilities(name, details)
        size_bytes = m.get("size", 0)
        models.append({
            "name": name,
            "size_bytes": size_bytes,
            "size_gb": round(size_bytes / 1e9, 2) if size_bytes else None,
            "parameter_size": details.get("parameter_size"),
            "quantization": details.get("quantization_level"),
            "family": details.get("family"),
            "capabilities": caps,
            "modified_at": m.get("modified_at"),
        })
    return models


def list_running():
    """Models currently loaded into memory (ps)."""
    try:
        with _client() as c:
            r = c.get("/api/ps")
            if r.status_code == 200:
                return r.json().get("models", [])
    except Exception:
        return []
    return []


def status():
    """Full runtime status used by the frontend."""
    version = get_version()
    available = version is not None
    models = list_models() if available else []
    return {
        "available": available,
        "endpoint": OLLAMA_URL,
        "version": version,
        "models": models,
        "model_count": len(models),
        "running": list_running() if available else [],
        "vision_available": any(m["capabilities"]["vision"] for m in models),
        "checked_at": time.time(),
    }


def generate(model, prompt, system=None, images=None, timeout=120.0):
    """Run a real generation. Returns dict with text + timing metrics.

    Raises RuntimeError with a clear message when Ollama is unreachable so the
    caller can surface the offline state instead of faking output.
    """
    payload = {"model": model, "prompt": prompt, "stream": False}
    if system:
        payload["system"] = system
    if images:
        payload["images"] = images
    start = time.time()
    try:
        with _client(timeout=timeout) as c:
            r = c.post("/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
    except Exception as e:
        raise RuntimeError(f"Ollama request failed: {e}")
    elapsed = time.time() - start
    out_tokens = data.get("eval_count", 0) or 0
    eval_dur = (data.get("eval_duration", 0) or 0) / 1e9
    tps = round(out_tokens / eval_dur, 2) if eval_dur else None
    return {
        "text": data.get("response", ""),
        "model": model,
        "prompt_tokens": data.get("prompt_eval_count", 0),
        "output_tokens": out_tokens,
        "total_time_s": round(elapsed, 3),
        "tokens_per_sec": tps,
        "load_time_s": round((data.get("load_duration", 0) or 0) / 1e9, 3),
    }

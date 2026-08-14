"""Smart Model Router - deterministic task classification + model selection.

Classifies an incoming request into a task type + complexity, then chooses the
smallest capable model from the models actually installed in Ollama. Uses
router history to bias selection (learning).
"""
import re
from . import db

COMPLEXITY = ["TRIVIAL", "SMALL", "MEDIUM", "LARGE", "COMPLEX",
              "ARCHITECTURAL", "DEBUGGING", "REASONING", "VISUAL"]

# Preference ladders (from most-preferred to fallback) per bucket.
PREFERENCES = {
    "very_small": ["qwen2.5-coder:1.5b-base", "gemma3:1b", "qwen3:4b"],
    "fast": ["qwen3:4b", "gemma3:1b", "qwen2.5-coder:7b"],
    "coding": ["qwen2.5-coder:7b", "deepseek-coder:6.7b", "deepseek-coder:latest",
               "codellama:latest", "mistral:7b", "qwen3:4b"],
    "reasoning": ["deepseek-r1:7b", "qwen2.5-coder:14b", "mistral:7b", "qwen2.5-coder:7b"],
    "complex": ["qwen2.5-coder:14b", "deepseek-coder-v2:16b", "qwen2.5-coder:7b"],
    "very_complex": ["deepseek-coder-v2:16b", "qwen2.5-coder:14b", "qwen2.5-coder:7b"],
    "vision": [],  # filled from detected vision models
}

TRIVIAL_KW = ["rename", "typo", "spelling", "change text", "change the text",
              "button label", "wording", "comment"]
SIMPLE_KW = ["css", "color", "colour", "style", "padding", "margin", "font",
             "explain", "summarize", "summarise", "small change", "tweak"]
DEBUG_KW = ["fix", "error", "bug", "not working", "broken", "crash", "fails",
            "failing", "exception", "traceback", "stack trace", "debug"]
REASON_KW = ["why", "root cause", "architecture", "design decision", "compare",
             "trade-off", "tradeoff", "analyze", "analyse", "strategy", "plan the"]
ARCH_KW = ["architecture", "microservice", "scalable", "system design",
           "multi-tenant", "saas platform", "high availability"]
BUILD_KW = ["build", "create", "make", "implement", "develop", "add feature",
            "scaffold", "generate"]
BIG_APP_KW = ["crm", "e-commerce", "ecommerce", "saas", "platform", "dashboard",
              "management system", "marketplace", "social network", "erp"]


def _score(text, words):
    t = text.lower()
    return sum(1 for w in words if w in t)


def classify(request, has_image=False, files_affected=0, mode="BALANCED"):
    """Return a structured classification decision."""
    t = (request or "").lower()
    reasons = []

    needs_vision = bool(has_image)
    needs_reasoning = _score(t, REASON_KW) > 0
    is_debug = _score(t, DEBUG_KW) > 0
    is_arch = _score(t, ARCH_KW) > 0
    is_build = _score(t, BUILD_KW) > 0
    is_big = _score(t, BIG_APP_KW) > 0
    is_trivial = _score(t, TRIVIAL_KW) > 0
    is_simple = _score(t, SIMPLE_KW) > 0
    word_count = len(t.split())
    feature_count = len(re.split(r",| and |\n|\+", t))

    # Determine complexity.
    if needs_vision:
        complexity = "VISUAL"
        reasons.append("Image attached - requires vision-capable model")
    elif is_arch:
        complexity = "ARCHITECTURAL"
        reasons.append("Architectural / system-design keywords detected")
    elif is_debug:
        complexity = "DEBUGGING"
        reasons.append("Debugging keywords detected")
    elif needs_reasoning:
        complexity = "REASONING"
        reasons.append("Reasoning / analysis keywords detected")
    elif is_trivial:
        complexity = "TRIVIAL"
        reasons.append("Trivial edit detected")
    elif is_simple and word_count < 25:
        complexity = "SMALL"
        reasons.append("Small / simple change")
    elif is_big or (is_build and feature_count >= 4):
        complexity = "COMPLEX"
        reasons.append("Full application / many features")
    elif is_build:
        complexity = "MEDIUM"
        reasons.append("Standard build / coding task")
    else:
        complexity = "MEDIUM"
        reasons.append("Defaulted to standard coding task")

    task_type = ("visual" if needs_vision else "debugging" if is_debug else
                 "reasoning" if (needs_reasoning or is_arch) else
                 "coding" if (is_build or is_simple) else "coding")

    # Risk estimate.
    risk = "LOW"
    if is_arch or is_big:
        risk = "HIGH"
    elif is_debug or feature_count >= 3 or files_affected > 3:
        risk = "MEDIUM"

    return {
        "task_type": task_type,
        "complexity": complexity,
        "needs_reasoning": needs_reasoning or is_arch,
        "needs_coding": task_type in ("coding", "debugging"),
        "needs_vision": needs_vision,
        "estimated_features": feature_count,
        "estimated_context": "large" if is_big else "medium" if is_build else "small",
        "risk": risk,
        "reasons": reasons,
    }


def _bucket(cls, mode):
    c = cls["complexity"]
    if cls["needs_vision"]:
        return "vision"
    if mode == "FAST":
        # FAST always prefers the smallest capable model.
        return "very_small" if c == "TRIVIAL" else "fast"
    if c == "TRIVIAL":
        return "very_small"
    if c == "SMALL":
        return "fast"
    if c in ("REASONING", "DEBUGGING", "ARCHITECTURAL"):
        return "reasoning"
    if c == "COMPLEX":
        return "very_complex" if mode == "PRODUCTION" else "complex"
    if c == "ARCHITECTURAL":
        return "complex"
    return "coding"


def select_model(cls, mode, available_models, vision_models=None):
    """Pick the best available model. Returns (model|None, bucket, ranked, note)."""
    bucket = _bucket(cls, mode)
    ladder = list(PREFERENCES.get(bucket, PREFERENCES["coding"]))
    if bucket == "vision":
        ladder = list(vision_models or [])

    avail = set(available_models or [])
    # Apply learning bias: models with poor history for this task drop in rank.
    hist = _history_bias(cls["task_type"])

    ranked = [m for m in ladder if m in avail]
    # Re-rank ties by success bias while keeping ladder priority as primary key.
    ranked.sort(key=lambda m: (ladder.index(m), -hist.get(m, 0)))

    if ranked:
        return ranked[0], bucket, ranked, None
    # Nothing preferred is installed - fall back to any available coding model.
    for m in available_models or []:
        if any(k in m.lower() for k in ("coder", "code", "qwen", "mistral", "llama")):
            return m, bucket, [m], "Preferred models not installed; using best available."
    if available_models:
        return available_models[0], bucket, [available_models[0]], "Using only installed model."
    return None, bucket, [], "No local models installed. Run 'ollama pull qwen2.5-coder:7b'."


def _history_bias(task_type):
    rows = db.query(
        "SELECT model, AVG(success) s, COUNT(*) c FROM router_history "
        "WHERE task_type=? GROUP BY model", (task_type,))
    return {r["model"]: r["s"] for r in rows if r["c"] >= 2}


def record_outcome(task_type, complexity, model, success, latency_ms):
    db.execute(
        "INSERT INTO router_history (id, task_type, complexity, model, success, latency_ms, ts)"
        " VALUES (?,?,?,?,?,?,?)",
        (db.new_id(), task_type, complexity, model, 1 if success else 0, latency_ms, db.now_iso()))


def route(request, mode="BALANCED", has_image=False, files_affected=0,
          available_models=None, vision_models=None):
    cls = classify(request, has_image, files_affected, mode)
    model, bucket, ranked, note = select_model(cls, mode, available_models or [], vision_models)
    return {
        "classification": cls,
        "mode": mode,
        "bucket": bucket,
        "selected_model": model,
        "ranked_candidates": ranked,
        "note": note,
        "available": model is not None,
    }

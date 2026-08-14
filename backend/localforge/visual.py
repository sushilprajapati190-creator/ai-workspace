"""Real image comparison for Visual QA - no invented similarity scores.

Uses Pillow + numpy to compute pixel, color-histogram and block-structural
differences between a reference and a generated screenshot, and produces a
real diff heatmap.
"""
import base64
import binascii
import io

import numpy as np
from PIL import Image

MAGIC = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpeg", b"RIFF": "webp"}
SIZE = (320, 320)


def _decode(b64):
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        return None, "Invalid base64 image data."
    if len(raw) > 10_000_000:
        return None, "Image exceeds 10MB limit."
    if not any(raw.startswith(m) for m in MAGIC):
        return None, "Unsupported image format (PNG, JPG, WEBP only)."
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB").resize(SIZE)
        return np.asarray(img, dtype=np.float32), None
    except Exception as e:
        return None, f"Could not read image: {e}"


def _color_similarity(a, b):
    """Histogram-correlation across RGB channels (0..100)."""
    sims = []
    for ch in range(3):
        ha, _ = np.histogram(a[:, :, ch], bins=32, range=(0, 255))
        hb, _ = np.histogram(b[:, :, ch], bins=32, range=(0, 255))
        ha = ha / (ha.sum() or 1)
        hb = hb / (hb.sum() or 1)
        denom = (np.linalg.norm(ha) * np.linalg.norm(hb)) or 1
        sims.append(float(np.dot(ha, hb) / denom))
    return round(float(np.mean(sims)) * 100, 1)


def _block_structure(a, b, grid=16):
    """Compare grayscale block means (layout/structure) and return score + hot regions."""
    ga = a.mean(axis=2)
    gb = b.mean(axis=2)
    h, w = ga.shape
    bh, bw = h // grid, w // grid
    diffs = np.zeros((grid, grid), dtype=np.float32)
    for i in range(grid):
        for j in range(grid):
            ba = ga[i * bh:(i + 1) * bh, j * bw:(j + 1) * bw].mean()
            bb = gb[i * bh:(i + 1) * bh, j * bw:(j + 1) * bw].mean()
            diffs[i, j] = abs(ba - bb)
    score = round(100 * (1 - float(diffs.mean()) / 255), 1)
    # Top divergent regions.
    flat = [(float(diffs[i, j]), i, j) for i in range(grid) for j in range(grid)]
    flat.sort(reverse=True)
    regions = [{"row": i, "col": j, "delta": round(d, 1)} for d, i, j in flat[:6] if d > 12]
    return max(0.0, score), regions


def _heatmap(a, b):
    diff = np.abs(a - b).mean(axis=2)
    norm = np.clip(diff * 2.2, 0, 255).astype(np.uint8)
    rgb = np.zeros((*norm.shape, 3), dtype=np.uint8)
    rgb[:, :, 0] = norm            # red = difference
    rgb[:, :, 2] = 255 - norm      # blue = match
    img = Image.fromarray(rgb)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def compare(reference_b64, generated_b64):
    a, err = _decode(reference_b64)
    if err:
        return {"ok": False, "error": f"Reference image: {err}"}
    b, err = _decode(generated_b64)
    if err:
        return {"ok": False, "error": f"Generated image: {err}"}

    mse = float(np.mean((a - b) ** 2))
    pixel_similarity = round(max(0.0, 100 * (1 - mse / (255 ** 2)) ** 0.5 * 100 / 100), 1)
    # A more intuitive pixel score:
    pixel_similarity = round(max(0.0, 100 - (mse ** 0.5) / 255 * 100), 1)
    color = _color_similarity(a, b)
    structure, regions = _block_structure(a, b)
    overall = round(pixel_similarity * 0.4 + color * 0.25 + structure * 0.35, 1)

    return {
        "ok": True,
        "overall_similarity": overall,
        "metrics": {
            "pixel_similarity": pixel_similarity,
            "color_similarity": color,
            "layout_similarity": structure,
            "mse": round(mse, 1),
        },
        "divergent_regions": regions,
        "region_grid": 16,
        "heatmap": _heatmap(a, b),
        "verdict": ("Strong match" if overall >= 85 else
                    "Close, minor differences" if overall >= 70 else
                    "Noticeable differences" if overall >= 50 else "Significant differences"),
    }

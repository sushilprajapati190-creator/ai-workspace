"""Local RAG / knowledge engine - incremental indexing + semantic-ish retrieval.

Core functionality stays fully local: files are chunked and stored in SQLite
with content hashes for incremental re-indexing. Retrieval uses term-frequency
overlap scoring (no external service required). Qdrant may be layered on later.
"""
import hashlib
import os
import re
from collections import Counter
from pathlib import Path
from . import db, tools

SKIP = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv", "venv"}
INDEX_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".md", ".json", ".css",
             ".html", ".sql", ".yml", ".yaml", ".txt"}
TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


def _hash(text):
    return hashlib.sha256(text.encode("utf-8", "ignore")).hexdigest()[:16]


def _chunk(text, size=1400):
    lines, chunks, cur, cur_len = text.splitlines(), [], [], 0
    for ln in lines:
        cur.append(ln)
        cur_len += len(ln) + 1
        if cur_len >= size:
            chunks.append("\n".join(cur))
            cur, cur_len = [], 0
    if cur:
        chunks.append("\n".join(cur))
    return chunks or [""]


def index_project(project_id, path):
    """Incrementally index changed files. Returns stats."""
    base = tools._safe(path)
    existing = {r["file_path"]: r["hash"] for r in db.query(
        "SELECT DISTINCT file_path, hash FROM index_chunks WHERE project_id=?", (project_id,))}
    seen, indexed, skipped = set(), 0, 0
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() not in INDEX_EXT or p.stat().st_size > 400_000:
                continue
            rel = str(p.relative_to(tools.WORKSPACE))
            seen.add(rel)
            try:
                text = p.read_text(errors="ignore")
            except Exception:
                continue
            h = _hash(text)
            if existing.get(rel) == h:
                skipped += 1
                continue
            db.execute("DELETE FROM index_chunks WHERE project_id=? AND file_path=?", (project_id, rel))
            for ch in _chunk(text):
                db.execute(
                    "INSERT INTO index_chunks (id, project_id, file_path, chunk, hash, ts)"
                    " VALUES (?,?,?,?,?,?)",
                    (db.new_id(), project_id, rel, tools.redact(ch), h, db.now_iso()))
            indexed += 1
    # Remove deleted files.
    removed = 0
    for rel in existing:
        if rel not in seen:
            db.execute("DELETE FROM index_chunks WHERE project_id=? AND file_path=?", (project_id, rel))
            removed += 1
    total = db.query_one("SELECT COUNT(*) c FROM index_chunks WHERE project_id=?", (project_id,))["c"]
    return {"indexed_files": indexed, "unchanged": skipped, "removed": removed,
            "total_chunks": total}


def search(project_id, query, k=6):
    q_tokens = Counter(t.lower() for t in TOKEN_RE.findall(query))
    if not q_tokens:
        return []
    rows = db.query("SELECT file_path, chunk FROM index_chunks WHERE project_id=?", (project_id,))
    scored = []
    for r in rows:
        tokens = Counter(t.lower() for t in TOKEN_RE.findall(r["chunk"]))
        score = sum(q_tokens[t] * min(tokens.get(t, 0), 3) for t in q_tokens)
        if score:
            scored.append((score, r))
    scored.sort(key=lambda x: -x[0])
    return [{"file_path": r["file_path"], "score": s,
             "excerpt": r["chunk"][:400]} for s, r in scored[:k]]

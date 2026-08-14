# LocalForge AI v4 — PRD & Build Log

## Original Problem Statement
Build LocalForge AI: an autonomous, local-first AI software engineering workspace (like a local Cursor) powered by Ollama. It should understand plain-language build requests, compile requirements, inspect projects, plan task graphs, route to the smallest capable local model, execute real tools (files/terminal/git/audits), and never fake AI output. Premium IDE-style UI. Optimized for a local Windows machine with Ollama + RTX 3060.

## Key User Choices (v1)
- **AI engine:** Ollama-native. Since this cloud server cannot reach the user's local Ollama (localhost:11434), the app detects it and shows an honest "Ollama Offline + setup + Retry" state. Runs full AI locally when the user runs it on their machine.
- **Metadata DB:** SQLite (`/app/backend/localforge.db`).
- **Tools:** Real file/terminal/git/audit operations on the backend host (workspace root = `/app`, env `LOCALFORGE_WORKSPACE`).
- **Frontend:** Existing React + Tailwind + shadcn/ui + Monaco editor + Lucide.
- **No authentication** (local developer tool). No paid APIs required for core operation.

## Architecture
- **Backend (FastAPI, SQLite):** `localforge/` package —
  `ollama_client.py` (real runtime discovery: version, models, vision/reasoning/coding capability detection),
  `router.py` (Smart Model Router: deterministic task classification → complexity → smallest capable model + learning from history),
  `compiler.py` (Prompt Compiler + Requirement Engine + task decomposition),
  `inspector.py` (project inspection + codebase map + impact analysis),
  `brain.py` (Project Brain `.localforge/` files),
  `rag.py` (local incremental indexing + term-overlap semantic search),
  `tools.py` (file/terminal/git with path-traversal protection, dangerous-command blocking, secret redaction),
  `audits.py` (real security/performance/accessibility static scans + project health),
  `metrics.py` (psutil CPU/RAM + nvidia-smi GPU/VRAM),
  `agent.py` (orchestrator: UNDERSTAND→CLASSIFY→INSPECT→RETRIEVE→PLAN→ROUTE→EXECUTE→BUILD→TEST→AUDIT→VERIFY→DOCUMENT→REMEMBER, honest offline handling),
  `routes.py` (all `/api` endpoints + WebSocket `/api/ws/agent` streaming).
- **Frontend:** `components/localforge/` — TopBar, NavRail, CommandView (Forge hero + live router + requirements + agent stream + final report), ModelsView, ExplorerView (Monaco + diff), TerminalView, AuditsView, MetricsView, ProjectsView, KnowledgeView (brain/map/RAG/memory), BenchmarkView, GitView, AgentRunsView, SettingsView. Dark IDE design system (Outfit/IBM Plex Sans/JetBrains Mono).

## Implemented (verified — 2026)
- Ollama discovery + model registry + capability/vision detection; honest offline state. ✓
- Smart Model Router (classification COMPLEX/DEBUGGING/etc., model selection with fallback + learning). ✓
- Prompt Compiler / Requirement Engine (profiles: CRM, e-commerce, clinic, blog, chat, dashboard, api) + task decomposition. ✓
- Build modes FAST/BALANCED/SMART/PRODUCTION drive pipeline depth. ✓
- Agent orchestrator with real event stream (WebSocket + REST fallback); execute stage honestly BLOCKED when Ollama offline. ✓
- Real tools: file list/read/write/search (traversal-protected), terminal (dangerous-command blocked, secrets redacted), git status/diff/log. ✓
- Audits (security/performance/accessibility) with real findings + scores; project health. ✓
- Live performance dashboard (CPU/RAM real; GPU gracefully absent in cloud). ✓
- Projects lifecycle: create→inspect→codebase-map→health→index→RAG search→export ZIP→delete. ✓
- Project Brain `.localforge/` generation; two-level memory. ✓
- Monaco editor + file tree + diff (accept/reject). ✓
- Model benchmark (real when Ollama online; offline notice otherwise). ✓
- Command palette (⌘K). ✓
- Backend tests: 18/18 pass (`/app/backend/tests/backend_test.py`). Frontend flows confirmed by testing agent.

## Backlog / Next (P2)
- P2: Qdrant-backed RAG (currently local term-overlap search).
- P2: Multi-prefix APIRouter resolution in contract checker.
- P2: jest/vitest-aware regression parsing (currently pytest-focused).

## Iteration 5 — Added Features (verified 12/12 backend tests, 100% frontend, zero bugs)
- **Accept-Gate Tests:** `POST /projects/{id}/regression-gate` runs the suite and returns green/blocked; `ReviewGate` UI (after Improve safe-fixes and heal auto-patch) blocks **Accept** until tests are green, with **Reject** = rollback to the pre-change checkpoint. `changes/accept` + `changes/reject` endpoints.
- **Contract Auto-Fix:** `POST /projects/{id}/contract-fix {method,path}` — checkpoints then writes a real FastAPI stub to `generated_stubs.py`; Contract tab shows a "Create stub" button on each missing-route mismatch.
- **Preview Screenshot → Visual QA:** `POST /preview/screenshot {url}` uses real headless Chrome; Preview toolbar "Capture → Visual QA" screenshots the running dev server and auto-loads it as the Generated image in Visual QA.
- **Docs Export Bundle:** `GET /projects/{id}/export-docs` streams a zip of generated docs (README/ARCHITECTURE/API) + PROJECT_MEMORY.md + brain files; "Export bundle" button in Docs tab.

## Iteration 4 — Added Features (verified 9/9 backend tests, all frontend flows, zero issues)
- **Live Preview Pane:** `GET /api/preview/detect` concurrently probes common dev-server ports; PreviewView shows an iframe with desktop/tablet/mobile width toggles, refresh, detected-server badges, sandboxed iframe.
- **API Contract Check:** `GET /projects/{id}/contract-check` — heuristic static match of frontend axios/fetch calls vs FastAPI/Express routes; flags missing routes + method mismatches. On the repo itself: 60 routes / 50 calls / 0 mismatches.
- **Docs Generator:** `GET /projects/{id}/docs` builds real README/ARCHITECTURE/API markdown from actual structure + detected routes; `POST /docs/save` writes them with a checkpoint.
- **Regression Suite:** `GET /tests/detect` + `POST /tests/run` — detects pytest/jest, runs the real command, parses pass/fail/error counts. RegressionTab shows status + counts + real output.

## Backlog / Next (P2) [superseded above]

## Iteration 3 — Added Features (verified 15/15 backend tests, all frontend flows, zero issues)
- **Auto-Patch Self-Heal:** heal_build parses model output in strict `<<<FILE: path>>>…<<<END>>>` format, checkpoints, applies patches (protected-aware), re-runs the build in a loop (max 5). Offline → honest `blocked`.
- **Visual QA Compare:** `POST /api/visual/compare` — real Pillow+numpy pixel/color/layout diff + divergent regions + generated heatmap. Frontend Visual QA tab in Vision hub.
- **Protected Files Guard:** classify_protected flags .env/creds/auth/payments/migrations; write blocked without approval; Explorer shows approval AlertDialog.
- **Deployment Assistant:** real readiness checks + score + targets, stack-tailored Dockerfile/compose generation + save (with checkpoint). Never auto-deploys.

## Iteration 2 — Added Features (verified 25/25 backend, all frontend flows)
- **Screenshot → Code (vision):** `POST /api/vision/screenshot-to-code` — validates image (MIME/magic/size), detects a local vision-capable model; honestly returns "no vision model / Ollama offline + setup" when unavailable (never fakes code). Frontend `ScreenshotView` with dropzone + Monaco result.
- **Self-Healing Builds:** `POST /api/projects/{id}/heal` — auto-detects build command, runs the REAL build, classifies errors, checks debug memory, and (with Ollama) generates fixes up to 5 attempts; honestly BLOCKS with "Start Ollama" when offline. `GET /build-command` for detection.
- **Checkpoint Rollback:** `POST /api/projects/{id}/checkpoint`, `GET /checkpoints`, `POST /rollback/{cid}` — real file snapshots to `.localforge/checkpoints/`, restore respects protected files. Verified full apply→rollback cycle restores content.
- **One-Click Improve:** `GET /api/projects/{id}/improve` (severity-categorized audit + health), `POST /improve/apply` — creates a checkpoint then deterministically strips stray console.log/debug/info (reversible). Frontend `BuildHealView` hosts all three ops.
- Bug fixed by testing agent: Pydantic v2 `str = None` → `str | None = None` on VisionReq/HealReq/AgentReq (null payloads were 422ing).

## Notes
- Ollama offline in cloud is EXPECTED and correct; blocked code-generation is honest, not a bug.
- CORS is `*` for local-first convenience (flagged for production hardening).

# AGENTS.md — MoKa AI Assistant

## Project Context
**MoKa** is a **personal AI assistant** combining a digital assistant (chat, memory, calendar, to-do list, weather, code execution, document RAG, MCP tools) with a physical **Anki Cozmo** robot companion (voice, OLED face, autonomous navigation, visual SLAM/REMIND, and auto-docking). It also includes a **bachelor thesis benchmark suite** evaluating scalable multi-layer tool routing (20 / 30 / 50 / 100 tools).

Because this is a personal assistant handling private data (OAuth tokens, personal calendar/tasks, user profile memory, local workspace files), **treat security, workspace sandboxing, and privacy as first-class constraints**.

---

## Architecture Map
- **`main.py`** — Root launcher (terminal mode, web API mode, Cozmo physical mode).
- **`backend/core/`**
  - `paths.py` — Shared `get_backend_dir()`, `get_project_root()`, `get_mcp_catalog_path()`, and `parse_hitl_decision()`.
  - `hardware/` — PyCozmo connection manager (`connection.py`) and safety guards (`safety.py`).
  - `modes/` — FastAPI web API (`web_api.py`), Cozmo vision/control API (`cozmo_api.py`), `cozmo_mode.py`, `terminal_mode.py`, `voice_bridge.py`.
  - `routing/` — Layer 1 FastEmbed semantic reflexes (`layer1/`), Layer 2 LangGraph + LAYA/LLM routing & MCP tool orchestration (`layer2/`), baseline comparison router (`baseline/`), and `llm_factory.py`.
  - `services/` — External Semantic ETL microservice launcher.
- **`backend/actions/`**
  - `digital/` — LangChain/LangGraph agents (`calendar_agent.py`, `todolist_agent.py`, `weather_agent.py`, `code_executor.py`), `semantic_etl_client.py`, `setups.py`, `n8n_agents.py`, `system_tools.py`.
  - `physical/` — `speak.py`, `listen.py`, `face.py`, `movement.py`, `timer.py`, and `charger.py` (thin compatibility wrapper over `autonomous_cozmo.motion.visual_servoing`).
- **`backend/autonomous_cozmo/`**
  - `behavior/` — Behavior tree engine, battery monitor, idle engine, and BT nodes.
  - `motion/` — `pose_tracker.py`, `primitives.py`, `bidirectional_astar.py`, `potential_fields.py`, `visual_servoing.py`.
  - `vision/` — `dino_extractor.py`, `dino_heatmap.py` (384-D vectors), `anchor_store.py`, `landmark_slam.py`, `remind_engine.py`.
- **`backend/schemas/`** — Pydantic request/state models (`request_models.py`), Mem0 long-term memory (`memory_db.py`), and chat history DB (`chat_history_db.py`, PostgreSQL with SQLite fallback).
- **`backend/test/`** — `digital/` unit & regression tests, `physical/` interactive hardware scripts (not unit tests), `routers/` benchmark harness/datasets (`tools_{20,30,50}.py` are filtered views of `tools_100.py`; `experiments/runner.py` drives `20/30/50/100_tools.py`).
- **`frontend/`** — React 19 + TypeScript (strict) + Vite + Tailwind + Three.js SPA. Routes are lazy-loaded in `src/App.tsx` (`/`, `/chat`, `/cozmo`, `/bachelor-thesis`). See [frontend/AGENTS.md](frontend/AGENTS.md) for frontend-specific guidance.

---

## LLM & Runtime Setup
- **Local mode (`OLLAMA`):** Configured via `OLLAMA_BASE_URL`, `ROUTER_LLM_MODEL` (`qwen2.5:3b`), `CHAT_LLM_MODEL` (`qwen2.5:3b`), `CALENDAR_LLM_MODEL` (`qwen3.5:4b`).
- **Cloud mode (`AZURE`):** Configured via `AZURE_SERVICES_ENDPOINT` and `AZURE_MODEL_NAME` (currently `gpt-4.1-nano` when no per-agent `AZURE_*_DEPLOYMENT` override is set).
- **Never** print, commit, or log API keys, OAuth tokens, `.env` values, or raw database URIs containing credentials.

---

## Verification Commands
```powershell
# Frontend typecheck & production build (also runs tsc -b in strict mode)
npm --prefix frontend run build

# Backend syntax check
python -m compileall -q backend

# Fast offline regression test suite
python -m unittest backend/test/digital/test_dynamic_relocation.py backend/test/digital/test_session3_regressions.py backend/test/digital/test_session5_security.py backend/test/digital/test_calendar_date_and_tool_extraction.py
```
- Prefer fast offline tests; do **not** hit live Ollama, Azure, Google Calendar, Todoist, LangSmith, or physical Cozmo hardware in unit tests.

---

## Key Conventions & Gotchas
- **Canonical 3D assets:** `frontend/public/models/` is the single source of truth (do not re-create a root `3DModel/` copy or `.bak` files).
- **Shared frontend architecture:** Put cross-feature utilities/hooks/components in `frontend/src/shared/` — never import from `features/` inside `shared/`. Use `<ThemeBackdrop />` for page theme backgrounds, `disposeObject3D` / `clearAndDisposeGroup` for Three.js cleanup, and `<ErrorBoundary>` at the root.
- **Security defaults:**
  - Keep `ALLOW_LOCAL_DOCKER_BYPASS=false` in `docker-compose.prod.yml` and `TRUST_PROXY_HEADERS=false` unless running behind a trusted reverse proxy.
  - Validate nested tool arguments with `validate_arguments_paths()` so file/path operations stay inside the workspace root.
  - Pass only minimal allowlisted env vars + declared `config["env_vars"]` to MCP stdio subprocesses (never `os.environ.copy()`).
  - Never disable Python warnings or `logging` globally at module import time.
- **Calendar Agent:** Always inject explicit weekday + 7-day date context (`_build_date_context()`) rather than raw ISO timestamps alone, keep `CLOUD_SYSTEM_PROMPT` strict about raw JSON tool calls without filler phrases, and never trigger heuristic tool-call fallbacks after a `ToolMessage`.
- **Vision vectors:** Anchor embeddings and fallback features are strictly **384-D**; guard shapes before `np.dot()`.
- **Cleanup backlog:** Tracked in [CLEANUP_PLAN.md](CLEANUP_PLAN.md).

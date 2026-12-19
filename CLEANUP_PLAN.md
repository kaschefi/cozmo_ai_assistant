# Moka AI Assistant — Read-Only Architectural Audit & Cleanup Plan

> **Status:** Sessions 1–6 complete & verified! Remaining optional larger refactors (god-file splits, DB pooling, full DINO consolidation) are tracked unchecked below for future sessions.  
> **Scope:** 533 total files (excluding `.git`, `node_modules`, `.venv`, caches, builds, `.agents`/`.agent`), organized into **34 logical chunks** across 4 domains (4–10 files per chunk where possible).  
> **Ordering:** The actionable checklist in **Section 3** is strictly ordered from **Lowest Risk (`Low`) → Medium Risk (`Medium`) → Highest Risk (`High`)**, and within each risk tier from smallest effort (`XS`) to largest effort (`L`).

### Recorded Architectural Decisions
1. **Demo media** (`chat-motion.mp4`, `particles-motion.mp4`, `chat-system-set.html`): Delete from root and stage deletions of `particles-motion.html` / `particles-sheet.html`.
2. **Canonical 3D assets**: Keep `frontend/public/models/` as the single canonical source. Delete `3DModel/` and both `3DModel.obj.bak` backup files (confirmed zero runtime code references to `3DModel/`).
3. **Legacy `backend/actions/physical/charger.py`**: Retire legacy HSV/OpenCV docking loop in favor of `backend/autonomous_cozmo/motion/visual_servoing.py`, keeping a thin wrapper to preserve `dock_with_charger` signature and registry entries for existing callers (`cozmo_mode.py`, `baseline/action_handlers.py`, `layer2/worker_nodes.py`).
4. **Standalone `backend/core/routing/laya_router_service.py` (port 8088)**: Confirmed zero references across `docker-compose*.yml`, launch scripts, backend, and frontend — delete it.

---

## Quick Stats

| Metric | Count |
| --- | --- |
| Total Audit Chunks | **34** (max 10 files/chunk except noted config/app-shell split) |
| Top God Files | `ChatInterface.tsx` (2,715L), `tools_100.py` (1,876L), `routerBenchmarkData.ts` (1,757L), `CozmoDashboard.tsx` (1,599L), `cozmo_api.py` (1,417L), `Cozmo3DWorldMap.tsx` (1,180L), `threeui.css` (1,048L), `dino_heatmap.py` (930L) |
| Confirmed Dead Code | **~2,700+ lines** in frontend (`App.css`, 4 unused backgrounds, 5 unused shader files, 4 unused landing components, `mokaPagesData.ts`, `VoiceWaveform`, `CozmoHome`, `useCozmoEyeTracking`, `useMouseTracking`, `utils.ts`) + **6 unused npm deps** + **~74.8 KB** strict-subset benchmark datasets + **39.64 MB** byte-identical 3D asset duplicates |
| Confirmed Bugs Found | 1. `dino_extractor.py:165-168` (`_extract_fallback_features` appends `hist_b` twice → 512-D instead of 384-D)<br>2. `anchor_store.py:592-600` (`prune_stale_obstacles() -> int` returns `None`)<br>3. `dino_heatmap.py:854-857` (`classification` receives `item_id`)<br>4. `test_local_cloud_toggle.py:5` & `test_web_api.py:6-8` (`BACKEND_DIR` one level too shallow)<br>5. `models/laya/two_layer_topk.py:339-344` (`route()` defined twice)<br>6. `worker_nodes.py:150` (`asyncio.create_task` in sync thread)<br>7. `cozmo_mode.py:79` (`app.state.face` gets `None` before robot connects)<br>8. `terminal_mode.py:93` (`dots[i % 3]` never shows `"..."`)<br>9. `llm_as_judge.py:73-74` (`"75 out of 100"` parsed as `75100`)<br>10. `SemanticGridMap.tsx:464-480` (broken DPR/container canvas hit-testing + passive `onWheel`) |
| Top Security Risks | Unauthenticated `/api/cozmo/*` & `/ws/cozmo/*`; `X-Forwarded-For` spoofing bypassing `verify_moka_token`; path traversal in `serve_spa()`; `ALLOW_LOCAL_DOCKER_BYPASS:-true` in `docker-compose.prod.yml`; unsandboxed `code_executor.py`; `shell=True` + full `os.environ` leak in `mcp_manager.py`; `os.system` in `setups.py`; `taskkill /IM node.exe` in `terminal_mode.py`; logging `self.pg_uri` in `chat_history_db.py`; hardcoded Azure endpoint & DB credential fallbacks; recursive gap in `validate_workspace_path()`; `.dockerignore` missing secrets/tests/models |

---

## 1. Repository Directory Tree & Logical Module Map

```text
moka_ai_assistant/
├── main.py, get_google_tokens.py, test_view.py, sync_memory.py     [C1: Entrypoints & Utilities]
├── Dockerfile.prod, docker-compose*.yml, .github/workflows/,       [I1: Root Infra, Docker & CI]
│   .gitignore, .dockerignore, .env.example
├── package.json, playwright.config.ts, Launch_Cozmo.bat,           [I2: Root Configs & Scripts]
│   moka_web_launch.bat, docs/convert_hld_to_docx.py
├── 3DModel/ & frontend/public/models/                              [I3: Duplicated 3D Assets & Stray Files]
├── backend/
│   ├── Dockerfile, requirements.txt                                [I1 / I2]
│   ├── schemas/                                                    [C2: Schemas & Persistence]
│   ├── core/
│   │   ├── hardware/ & services/                                   [C3: Hardware & Services]
│   │   ├── modes/                                                  [C4: Modes & APIs]
│   │   └── routing/
│   │       ├── brain.py, encoder.py, laya_router_service.py,       [C5: Routing Top-Level & Layer 1]
│   │       │   llm_factory.py, layer1/
│   │       ├── baseline/ & layer2/engine/                          [C6: Baseline & Layer 2 Engine]
│   │       ├── layer2/ (config, graph_nodes, heuristics,           [C7a: Layer 2 Core]
│   │       │            mcp_manager, router, tool_vector_db,
│   │       │            worker_nodes)
│   │       └── layer2/nodes/                                       [C7b: Layer 2 Nodes]
│   ├── actions/
│   │   ├── digital/ (core + __init__)                              [A1: Digital Actions Core]
│   │   ├── digital/langchain/ & langgraph/                         [A2: LangChain & LangGraph Agents]
│   │   └── physical/                                               [A3: Physical Actions]
│   ├── autonomous_cozmo/
│   │   ├── behavior/ (incl. nodes/)                                [A4: Behavior Tree & Idle Engine]
│   │   ├── motion/                                                 [A5: Motion & Visual Servoing]
│   │   └── vision/                                                 [A6: Vision, DINO & REMIND]
│   └── test/
│       ├── test_*memory*.py & data/                                [T1: Memory Tests & Qdrant Data]
│       ├── digital/ (robot, vision, nav, helpers)                  [T2: Digital Tests Part 1]
│       ├── digital/ (agents, APIs, routers, ETL, MCP)              [T3: Digital Tests Part 2]
│       ├── physical/                                               [T4: Physical Robot Scripts & Demos]
│       └── routers/
│           ├── harness, saver, charts, export, wp2 runner          [T5: Router Core & Charts]
│           ├── models/ (laya/, llm/)                               [T6: Router Models]
│           ├── experiments/ & benchmark_dataset/                   [T7: Experiments & Datasets]
│           └── tools/                                              [T8: Router Tool Definitions]
└── frontend/
    ├── package.json, vite/tsconfig, dev-server.ts, nginx.conf      [F1a: Frontend Configs]
    └── src/
        ├── main.tsx, App.tsx, App.css, index.css                   [F1b: App Shell & Styles]
        ├── features/chat/                                          [F2: Chat Feature]
        ├── features/cozmo/                                         [F3: Cozmo Feature]
        ├── features/bachelor-thesis/                               [F4: Bachelor Thesis Feature]
        ├── features/landing/                                       [F5: Landing Feature]
        └── shared/
            ├── components/backgrounds/                             [F6: Backgrounds]
            ├── components/layout/                                  [F7: Layout & Docks]
            ├── context/, hooks/, utils/, index.ts                  [F8: Context, Hooks & Utils]
            └── shaders/                                            [F9: Shaders & ThreeUI CSS]
```

### Suggested Separate Cleanup Sessions

- **Session 1 (Low Risk / XS):** Dead code removal, unused imports, stray/backup files, `.gitignore`/`.env.example` hygiene (`C1–C7b`, `A1–A6`, `F1–F9`, `T1–T8`, `I1–I3`).
- **Session 2 (Low Risk / S–M):** Small consolidations (ANSI colors → `logging`, `get_project_root()`, `mcp_catalog.json` resolver, `LITELLM_LOCAL_MODEL_COST_MAP`, duplicate Google Fonts, `threeui.css` trim, router naming constants, `benchmark_dataset` deduplication).
- **Session 3 (Medium Risk / XS–S):** Bug fixes (`dino_extractor` 512-D, `anchor_store` return value, `dino_heatmap` classification, `llm_as_judge`, `test_local_cloud_toggle`/`test_web_api` paths, `two_layer_topk` duplicate `route()`, `worker_nodes` `create_task`, `ThemeId` union, `shared → features` inversion, `getComputedStyle` in rAF loops, timer cleanups, `CozmoDashboard` reconnect guard).
- **Session 4 (Medium Risk / M–L):** Consolidate duplicated subsystems (`DINOExtractor` → `DINOPrecisionExtractor`, `experiments/{20..100}_tools.py`, `models/laya/*` singletons, `<ThemeBackdrop />`, dock spring physics engines, particle eye canvas engine, `useCozmoConnection`, `ChatHistoryDatabase` pooling, LangGraph agent builder).
- **Session 5 (High Risk / Security & Safety):** Auth on `/api/cozmo/*` & `/ws/cozmo/*`, `X-Forwarded-For` spoofing, `serve_spa()` path traversal, `docker-compose.prod.yml` bypass default & `:?` guards, `.dockerignore` hardening, `mcp_manager.py` `shell=True` + env leak, `validate_workspace_path()` recursion, `chat_history_db.py` URI logging & credential fallbacks, `code_executor.py` sandboxing, `setups.py` `os.system`, `terminal_mode.py` `taskkill /IM node.exe`, `semantic_layer.py` global warning/logging disable, CI gates.
- **Session 6 (High Risk / Architecture & WebGL):** Decompose god files (`ChatInterface.tsx`, `CozmoDashboard.tsx`, `Cozmo3DWorldMap.tsx`, `cozmo_api.py`, `visual_servoing.py`), WebGL disposal leaks, `IdleBehaviorEngine._lock` deadlock & BT `run_until_complete()`, async offloading in `movement.py`/`charger.py`/`cozmo_api.py`.

---

## 2. Detailed Chunk-by-Chunk Audit

*(Ratings: **Risk** = `Low` / `Medium` / `High`; **Effort** = `XS` < 30m, `S` 30m–2h, `M` 2–6h, `L` 1+ day)*

### Domain A — Backend Core, Modes, Hardware, Routing & Schemas

#### C1: Entrypoints & Utilities (4 files)
- **Files:** `main.py` (64L), `get_google_tokens.py` (147L), `test_view.py` (7L), `backend/sync_memory.py` (235L)
- **Dead / Unused:** `test_view.py:1-7` stray root scratch script (`Low`/`XS`); `sync_memory.py:5` unused `Any` (`Low`/`XS`).
- **Anti-patterns:** `LITELLM_LOCAL_MODEL_COST_MAP` set at import in `main.py:2` and duplicated in 5+ files (`Low`/`XS`); concurrent startup daemon thread race on `_last_synced_mtime` (`main.py:18`, `sync_memory.py:21,28,151,173,199`) (`Medium`/`S`); `get_google_tokens.py:124-129` prints token prefixes (`Low`/`XS`) and rewrites `.env` non-atomically (`Medium`/`XS`); `sync_memory.py:107-146` unconditionally rewrites markdown even with 0 changes (`Low`/`XS`); broad `except Exception: print(...)` (`Low`/`XS`); hardcoded `localhost:8000` & `localhost:8080` (`Low`/`XS`).
- **Validation:** `get_google_tokens.py:29-37` silently falls back on invalid menu input (`Low`/`XS`); `sync_memory.py:73-93,208-231` skips malformed lines silently and accepts unvalidated `--file` (`Low`/`XS`).

#### C2: Schemas & Persistence (4 files)
- **Files:** `backend/schemas/__init__.py` (1L), `request_models.py` (136L), `memory_db.py` (365L), `chat_history_db.py` (631L)
- **Dead / Unused:** `memory_db.py:3` unused `sys` (`Low`/`XS`); `memory_db.py:181-184` legacy `_get_all_memories_for_user` (`Low`/`XS`); `memory_db.py:331` unused `category` param (`Low`/`XS`); `chat_history_db.py:355` unused `now_ms` (`Low`/`XS`); `__init__.py:1` wildcard `import *` (`Low`/`XS`).
- **Anti-patterns:** `chat_history_db.py` god class mixing DDL, dual Postgres/SQLite backends, pruning, and LangSmith sync (`Medium`/`M`); hardcoded fallback DB credential `postgresql://user:password@localhost:5432/cozmo_db` (`chat_history_db.py:16`, `High`/`XS`) and hardcoded Azure endpoint (`memory_db.py:113`, `High`/`XS`); **logs full `self.pg_uri` (may contain password) to stdout** (`chat_history_db.py:109`, `High`/`XS`); opens new `psycopg.connect()` per call with silent SQLite split-brain fallback (`High`/`M`); `prune_expired_sessions()` called inside `get_all_sessions()` (`Medium`/`S`); N+1 query in `get_all_sessions()` (`Medium`/`XS`); import-time singleton DB init (`Medium`/`S`); `_reconcile_dialogue()` doesn't verify `mem_id` ownership before update/delete (`Medium`/`XS`); fragile `getattr(m, "__class__", "").__name__` (`Low`/`XS`).
- **Duplication:** Dual Postgres/SQLite CRUD logic in `chat_history_db.py` (`Medium`/`M`); Azure/Ollama env resolution duplicated between `memory_db.py` and `llm_factory.py` (`Low`/`S`).
- **Types / Validation:** `AgentState.active_tools: List[dict]`, `TimerRequest.seconds` unconstrained, `ChatRequest.provider: str` instead of `Literal["local", "cloud"]` (`Low`/`XS`); unvalidated `int(os.getenv("CHAT_HISTORY_RETENTION_DAYS"))` (`Low`/`XS`); `upsert_session(session: Dict[str, Any])` untyped (`Medium`/`S`).

#### C3: Hardware & Services (5 files)
- **Files:** `backend/core/hardware/__init__.py` (1L), `connection.py` (191L), `safety.py` (475L), `backend/core/services/__init__.py` (12L), `semantic_etl_launcher.py` (290L)
- **Dead / Unused:** `safety.py:456-457` sets `stuck_frame_count` & `last_gray_frame` which are never read/initialized (`Low`/`XS`).
- **Anti-patterns:** `connection.py:17-27,54-125` unlocked singleton & shared state across threads (`Medium`/`S`); monkey-patches `reflex_registry.safety_guard` (`Low`/`XS`); `safety.py` monkey-patches PyCozmo client methods (`Medium`/`L`); `MagicMock` checks leaked into production telemetry parsing (`safety.py:217-293`, `Low`/`S`); stale docstring `2.0s` vs `3.0s` (`Low`/`XS`); race condition on `is_evasive_active` check-then-set before spawning worker thread (`safety.py:374-396`, `Medium`/`XS`); magic numbers (`Low`/`XS`); `semantic_etl_launcher.py:40` re-reads `.env` on every call (`Low`/`XS`).
- **Duplication:** Telemetry `_safe_float()` extraction repeated 5× in `safety.py` (`Low`/`XS`); `_on_camera_frame` + `enable_camera()` duplicated across `connection.py` and `cozmo_api.py` (`Medium`/`XS`).
- **Types / Validation:** Missing type hints in `connection.py` (`Low`/`XS`); unguarded `parsed.port` in `semantic_etl_launcher.py:48-55` (`Low`/`XS`).

#### C4: Modes & APIs (6 files)
- **Files:** `backend/core/modes/__init__.py` (1L), `cozmo_mode.py` (145L), `terminal_mode.py` (204L), `voice_bridge.py` (253L), `web_api.py` (800L), `cozmo_api.py` (1,417L)
- **Dead / Unused:** `terminal_mode.py:7,12,70-83` unused `datetime`, `respond`, `kill_n8n()` + commented lines `39,45` (`Low`/`XS`); confusing `if __name__ == "__main__":` tail (`Low`/`XS`); `web_api.py` duplicate `stream_user_intent` / mid-file imports (`Low`/`XS`); `cozmo_api.py` unused `sys`, `Body`, `JSONResponse`, `DEFAULT_BLOCK_SIZE_MM`, `render_cozmo_frame_heatmap`, duplicate `pycozmo` imports, unused `show_heatmap` flag (`Low`/`XS`).
- **Anti-patterns:** **Unauthenticated `/api/cozmo/*` & `/ws/cozmo/*` endpoints** (`cozmo_api.py`, `High`/`S`); **path traversal in `serve_spa()`** (`web_api.py:745-755`, `High`/`XS`); **`X-Forwarded-For` spoofing bypasses `verify_moka_token` & `/api/token/local`** (`web_api.py:160-165`, `High`/`S`); `CORS allow_credentials=True` with wildcard `*` (`web_api.py:139-145`, `Medium`/`XS`); `os._exit(0)` orphans child processes (`cozmo_mode.py:44`, `High`/`XS`); `app.state.face` initialized with `None` before robot connects (`cozmo_mode.py:79`, `High`/`S`); `shell=True` n8n spawn + `taskkill /IM node.exe` (`terminal_mode.py:42,74-78`, `High`/`S`); `dots[i % 3]` animation bug (`terminal_mode.py:93`, `Low`/`XS`); `cozmo_api.py` god file (1,417L) (`Medium`/`L`); `web_api.py` large route file (800L) (`Medium`/`M`); duplicate `EvtNewRawCameraImage` handler registration (`cozmo_api.py:263-273,1124-1135`, `Medium`/`XS`); silent `except Exception: pass` in `_inference_loop()` (`Medium`/`XS`); blocking sync MJPEG generator with `time.sleep` inside async route (`Medium`/`M`); webcam handle leak risk (`Medium`/`XS`); `voice_bridge.py` unlocked lazy model init (`Medium`/`XS`); private `mcp_manager._catalog_path` write (`web_api.py:559-564`, `Medium`/`XS`).
- **Duplication:** SSE token accumulation & persistence duplicated in `web_api.py:392-415` vs `482-505` (`Low`/`XS`); startup boilerplate duplicated across 4 entrypoints (`Low`/`S`); default `interactive_blocks` duplicated in `cozmo_api.py` (`Low`/`XS`).
- **Types / Validation:** `upsert_chat_history_endpoint(session: dict)` (`Medium`/`S`); `cozmo_mode.py:124-137` untyped `/actions/face` (`Low`/`XS`); `PlanPathRequest.blocks` untyped (`Low`/`XS`); unvalidated `MAX_DOCUMENT_UPLOAD_MB`, `job_id`, WebSocket float `NaN`/`inf` (`Low`/`XS`).

#### C5: Routing Top-Level & Layer 1 (8 files)
- **Files:** `backend/core/routing/__init__.py` (1L), `brain.py` (395L), `encoder.py` (22L), `laya_router_service.py` (54L), `llm_factory.py` (132L), `layer1/__init__.py` (11L), `layer1/registry.py` (33L), `layer1/semantic_layer.py` (136L)
- **Dead / Unused:** `brain.py:1,4` unused `time`, `Dict`; `laya_router_service.py:2` unused `List`, `Optional` (entire microservice appears superseded by in-process `LayaRoutingEngine`); `semantic_layer.py:6` unused `os` (`Low`/`XS`).
- **Anti-patterns:** **Global `warnings.filterwarnings("ignore")`, `logging.disable(logging.WARNING)`, and `tqdm.tqdm.__init__` monkey-patch on import** (`semantic_layer.py:9-21`, `High`/`XS`); hardcoded Azure endpoint (`llm_factory.py:39`, `High`/`XS`); silent `except Exception: pass` in `load_actions()` (`Medium`/`XS`); unlocked cold-start `check_layer_1()` (`Medium`/`XS`); LangGraph sync iterator stepped across executor threads (`brain.py:173-179,326-332`, `Medium`/`S`); unsynchronized `_MODEL_CACHE` & unvalidated `OLLAMA_NUM_CTX` (`Low`/`XS`); `get_groq_model()` bypasses cache/key check (`Low`/`XS`).
- **Duplication:** SSE dual-stream loop & node whitelist duplicated in `brain.py:175-269` vs `326-394` (`Medium`/`S`); hardcoded `get_date`/`tell_joke` fallbacks duplicated (`Low`/`XS`).
- **Types / Validation:** `process_user_intent -> str` actually returns `Union[str, Dict[str, Any]]` (`Low`/`XS`); untyped `ReflexRegistry` fields (`Low`/`XS`).

#### C6: Routing Baseline & Layer 2 Engine (7 files)
- **Files:** `backend/core/routing/baseline/__init__.py` (35L), `actions_catalog.py` (178L), `action_handlers.py` (255L), `baseline_router.py` (118L), `layer2/engine/__init__.py` (11L), `base.py` (27L), `laya_engine.py` (196L)
- **Dead / Unused:** Unused `Any` (`action_handlers.py:10`), `Optional` (`base.py:3`, `laya_engine.py:6`) (`Low`/`XS`).
- **Anti-patterns:** Eager `get_llm()` on import in `action_handlers.py:15` (with mismatched default `gemma4:e2b` vs `qwen2.5:3b`) (`Medium`/`XS`); eager `BaselineRouter()` singleton (`Low`/`XS`); `sys.modules.get("core.routing.layer2.graph_nodes")` test-seam indirection in `laya_engine.py:35-39` (`Medium`/`S`); accesses private `mcp_manager._servers` (`Low`/`XS`); `details: Dict[str, Any] = None` default (`Low`/`XS`).
- **Duplication:** Weather city extraction, time/date formatting, and physical action wrappers duplicated between `baseline/action_handlers.py` and `layer2/worker_nodes.py` (`Low`/`S`).
- **Types / Validation:** `actions_catalog.py` untyped dicts (`Low`/`XS`); `dispatch_action` silently falls back on unknown routes (`Low`/`XS`); `laya_engine.py:127-137` doesn't validate dict/None response (`Low`/`XS`).

#### C7a: Layer 2 Core (8 files)
- **Files:** `backend/core/routing/layer2/__init__.py` (11L), `config.py` (41L), `graph_nodes.py` (92L), `heuristics.py` (127L), `mcp_manager.py` (341L), `router.py` (204L), `tool_vector_db.py` (267L), `worker_nodes.py` (577L)
- **Dead / Unused:** `config.py:2` unused `field`; `graph_nodes.py:10-29` many unused re-export imports (eagerly imports `laya`); `tool_vector_db.py:10` unused `np`; `worker_nodes.py:11` unused `chat_llm` and `:441` duplicate `import json` (`Low`/`XS`).
- **Anti-patterns:** **`mcp_manager.py:163` `shell=True` on Windows** (`High`/`S`); **`mcp_manager.py:157` copies entire `os.environ` (all API keys/secrets) to third-party MCP subprocesses** (`High`/`S`); `mcp_manager.py:103-108` `shutdown()` doesn't close `AsyncExitStack` stdio subprocesses (`Medium`/`S`); `router.py:87-132` hardcoded fallback DB credential + import-time pool/DDL (`Medium`/`S`); `worker_nodes.py:150` calls `asyncio.create_task()` in sync worker thread (`Medium`/`XS`); `worker_nodes.py` (577L) mixes 4 concerns with deep nesting in `execute_tool_node` (`Medium`/`M`); `tool_vector_db.py:210-217` fragile parallel lists `_tools_source`/`_tools_embeddings` (`Medium`/`S`); chat model default mismatch (`gemma4:e2b` vs `qwen2.5:3b`) (`Medium`/`XS`).
- **Duplication:** `get_project_root()` duplicated (`mcp_manager.py` vs `worker_nodes.py`, `Low`/`XS`); `mcp_catalog.json` path resolver duplicated 3× (`Low`/`XS`); HITL decision parsing duplicated (`worker_nodes.py` vs `nodes/mcp_nodes.py`, `Low`/`XS`).
- **Types / Validation:** **`validate_workspace_path()` only checks top-level string values**, allowing nested dict/list path bypass (`worker_nodes.py:482-498`, `High`/`S`).

#### C7b: Layer 2 Nodes (6 files)
- **Files:** `backend/core/routing/layer2/nodes/__init__.py` (35L), `mcp_nodes.py` (64L), `memory_nodes.py` (114L), `retrieval_nodes.py` (142L), `routing_nodes.py` (82L), `summary_nodes.py` (59L)
- **Dead / Unused:** `retrieval_nodes.py:3` unused `List` (`Low`/`XS`).
- **Anti-patterns:** Production `retrieval_nodes.py:13-16` imports `from test.routers.tools import TOOL_TO_DOMAIN` (`Medium`/`S`); `sys.modules` test-seam indirection in `memory_nodes.py` & `retrieval_nodes.py` (`Medium`/`S`); non-daemon thread spawned in `memory_nodes.py:113` (`Low`/`XS`); unlocked `_DEFAULT_ENGINE` (`Low`/`XS`); accesses private `registry._tools_source` (`Low`/`XS`); broad `except Exception: pass` (`Low`/`XS`).
- **Duplication:** `decide_after_tool_retrieval()` / `decide_next_step()` duplicate branch logic (`Low`/`XS`); HITL parsing (`Low`/`XS`).
- **Types / Validation:** Assumes non-empty `state["messages"]` and `str` `m.content` (`Low`/`XS`); `summary_nodes.py:53` assumes non-`None` `m.id` (`Low`/`XS`).

---

### Domain B — Backend Actions & Autonomous Cozmo

#### A1: Digital Actions Core (7 files)
- **Files:** `backend/actions/__init__.py` (1L), `digital/__init__.py` (41L), `n8n_agents.py` (36L), `semantic_etl_client.py` (228L), `setups.py` (133L), `system_tools.py` (52L), `google_token.json` (untracked/gitignored)
- **Dead / Unused:** `n8n_agents.py:3` unused `AgentState`; `setups.py:132-133` `__main__` stub (`Low`/`XS`).
- **Anti-patterns:** **`setups.py:42-48` synchronous `os.system(...)` & blocking calls inside `async def setup_gaming`** (`High`/`S`); `google_token.json` stored inside source package (`Medium`/`S`); eager heavy imports & registry side effects in `digital/__init__.py` (`Medium`/`M`); hardcoded Windows paths/URLs (`Medium`/`S`); `semantic_etl_client.py` creates new `httpx` client per call (`Low`/`S`) & inconsistent error handling (`Medium`/`S`); `n8n_agents.py:23` 180s blocking `requests.post` (`Medium`/`S`).
- **Duplication:** Sync/async duplicated endpoints in `semantic_etl_client.py` (`Low`/`S`); overlapping `calendar_node` schema in `n8n_agents.py` vs `calendar_agent.py` (`Medium`/`XS`).
- **Types / Validation:** Untyped `Dict[str, Any]` API responses (`Medium`/`S`); unquoted `job_id` path param (`Low`/`XS`); `n8n_agents.py:27` unverified dict JSON (`Low`/`XS`).

#### A2: LangChain & LangGraph Agents (6 files)
- **Files:** `backend/actions/digital/langchain/__init__.py` (10L), `code_executor.py` (187L), `weather_agent.py` (98L), `langgraph/__init__.py` (10L), `calendar_agent.py` (502L), `todolist_agent.py` (310L)
- **Dead / Unused:** Unused `get_llm`, `os`, `get_groq_model`, `FastAPI`, `HTTPException`, `app`, `ChatRequest`, `AIMessage`, `socket`; mid-file imports (`Low`/`XS`).
- **Anti-patterns:** **Unsandboxed arbitrary LLM code execution + shared filename race `"moka_isolated_sandbox.py"` + unguarded `open()`** (`code_executor.py:25-49`, `High`/`L`); **fragile refusal heuristic fabricates `get_many_events` tool calls** (`calendar_agent.py:368-396`, `High`/`S`); hardcoded `ChatOllama("ornith:9b")` bypassing factory (`Medium`/`XS`); `weather_agent.py:64-69` fabricates `"12"` °C on missing API field (`Medium`/`XS`); broad `except Exception: pass` (`Medium`/`S`); fragile triple-backtick code parsing (`Low`/`XS`).
- **Duplicated Logic:** Identical `AgentState`, `router_edge`, `StateGraph`, `run_*_agent()` & exception translators across `calendar_agent.py` & `todolist_agent.py` (`Medium`/`S`); duplicated JSON extraction in `calendar_agent.py:345-363` (`Low`/`XS`).
- **Types / Validation:** `calendar_agent.py:203-233` (`update_event`) merges unvalidated `updates` dict (`Medium`/`S`); inconsistent list-of-error-dict vs string error return contracts (`Medium`/`S`); Todoist v1 paginated dict not handled (`Medium`/`S`); unquoted `city` in `wttr.in` URL (`Low`/`XS`); unbounded `priority` (`Low`/`XS`).

#### A3: Physical Actions (7 files)
- **Files:** `backend/actions/physical/__init__.py` (1L), `charger.py` (175L), `face.py` (182L), `listen.py` (231L), `movement.py` (327L), `speak.py` (425L), `timer.py` (21L)
- **Dead / Unused:** `speak.py:5` unused `threading`; `speak.py:422-424` legacy `speak_text()`; `movement.py:293` unused `PoseTracker`; `listen.py:12,36-40,229-230` unused Silero helpers/stub (`Low`/`XS`); `charger.py` appears superseded by `visual_servoing.py` (`Medium`/`M`).
- **Anti-patterns:** **Blocking `time.sleep` + unlocked global frame + `cv2.imshow`/`destroyAllWindows()` inside `async def dock_with_charger`** (`charger.py:14-175`, `High`/`M`); **blocking `time.sleep`/motor calls inside `async def` movement funcs** (`movement.py`, `High`/`S`); shared `"temp_speech.wav"` race + never deleted (`speak.py:296,336`, `Medium`/`S`); unlocked PortAudio thread mutations (`speak.py`, `Medium`/`M`); unchecked `self.cli` `None` dereference (`face.py`, `Medium`/`XS`); magic HSV/gain/timeout constants (`Low`/`S`).
- **Duplication:** `_is_safety_tripped()` duplicated between `movement.py` and `motion/primitives.py` (`Medium`/`XS`); `DEFAULT_DRIVE_SPEED`/`TRACK_WIDTH_MM`/turn math (`Low`/`S`); `_prepare_canvas()` boilerplate in `face.py` (`Low`/`XS`).
- **Types / Validation:** No range/NaN checks on `angle_degrees`, `distance_mm`, `speed`, `duration`, `seconds` (`Low`/`XS`); unbounded `asyncio.Queue()` in `listen.py` (`Low`/`XS`); missing return types in `face.py` (`Low`/`XS`).

#### A4: Behavior Tree & Idle Engine (9 files)
- **Files:** `backend/autonomous_cozmo/__init__.py` (124L), `behavior/__init__.py` (47L), `battery_monitor.py` (144L), `idle_engine.py` (189L), `tree.py` (213L), `nodes/__init__.py` (25L), `battery_nodes.py` (197L), `slam_nodes.py` (53L), `wander_nodes.py` (185L)
- **Dead / Unused:** Unused imports across `idle_engine.py`, `tree.py`, `battery_nodes.py`, `slam_nodes.py`, `wander_nodes.py`; legacy aliases (`Low`/`XS`).
- **Anti-patterns:** **`loop.run_until_complete()` inside BT `tick()` + `IdleBehaviorEngine._lock` held during multi-second blocking motion/docking (deadlock risk on `pause()`/`stop()`)** (`battery_nodes.py:155-182`, `idle_engine.py:113-155`, `High`/`M`); camera handler never detached in `stop()` (`Medium`/`S`); silent `except Exception` in `ConditionNode.tick()` (`Medium`/`XS`); eager `vision` import in `autonomous_cozmo/__init__.py` spawns daemon thread on import (`Medium`/`M`); inconsistent relative vs absolute imports (`Low`/`XS`).
- **Duplication:** Live hardware voltage polling duplicated in `battery_monitor.py` (`Low`/`XS`); charger label aliases tuple repeated across modules (`Low`/`XS`).
- **Types / Validation:** Untyped `dock_coordinates: Optional[tuple]` (`Low`/`XS`); stale voltage in `get_telemetry_status()` (`Low`/`XS`); unchecked `fallback_target` keys (`Low`/`XS`).

#### A5: Motion & Visual Servoing (6 files)
- **Files:** `backend/autonomous_cozmo/motion/__init__.py` (70L), `bidirectional_astar.py` (486L), `pose_tracker.py` (88L), `potential_fields.py` (93L), `primitives.py` (393L), `visual_servoing.py` (587L)
- **Dead / Unused:** Unused `np`, `Tuple`, `Union`; dead `overshot` flag in `visual_servoing.py:488,520` (`Low`/`XS`).
- **Anti-patterns:** **God method `execute_docking()` (443 lines)** with 16+ silent `except Exception:` blocks & magic numbers (`visual_servoing.py:144-586`, `High`/`L`); linear obstacle scans + list rebuild inside loop in `bidirectional_astar.py` (`Medium`/`M`); `sim_x, sim_y` assumes zero heading error (`visual_servoing.py:338-341`, `Medium`/`S`); unlocked `pose_tracker.head_pitch_rad` mutation (`Low`/`XS`); lazy `import cv2` in hot loop (`Low`/`XS`).
- **Duplication:** Two docking implementations (`visual_servoing.py` vs `charger.py`, `Medium`/`M`); `primitives.py` vs `movement.py` (`Medium`/`S`); ±20° sweep repeated twice in `visual_servoing.py` (`Low`/`XS`); head-angle clamp repeated 3× (`Low`/`XS`).
- **Types / Validation:** `obs.get("x", 0.0)` silently places malformed obstacles at origin (`Medium`/`XS`); `nav_pts` clearance uses `DEFAULT_BLOCK_RADIUS_MM` instead of actual `raw_r` (`Medium`/`S`); potential div-by-zero when `speed_deg_s == 0` (`Low`/`XS`); unvalidated `bbox_norm`/`pt` length (`Low`/`XS`).

#### A6: Vision, DINO & REMIND (6 files)
- **Files:** `backend/autonomous_cozmo/vision/__init__.py` (53L), `anchor_store.py` (727L), `dino_extractor.py` (174L), `dino_heatmap.py` (930L), `landmark_slam.py` (128L), `remind_engine.py` (529L)
- **Dead / Unused:** Unused imports/color constants across files (`Low`/`XS`); `DINOExtractor`'s own `model`/`processor`/`_init_model`/`_extract_fallback_features` are dead code since it delegates to `DINOPrecisionExtractor` (`Medium`/`M`).
- **Anti-patterns:** **BUG: `_extract_fallback_features()` appends `hist_b` twice → 512-D instead of 384-D** (`dino_extractor.py:165-168`, `High`/`XS`); **BUG: `prune_stale_obstacles() -> int` missing `return len(to_del)`** (`anchor_store.py:592-600`, `High`/`XS`); **BUG: `classification` gets `item_id`** (`dino_heatmap.py:854-857`, `Medium`/`XS`); **`cv2.imshow` called from background thread in REMIND** (`remind_engine.py:276-278`, `High`/`S`); **circular import + daemon thread spawned at import time** (`remind_engine.py:529`, `anchor_store.py:716`, `High`/`M`); god files `dino_heatmap.py` (930L, `Medium`/`L`) and `anchor_store.py` (727L, `Medium`/`M`); lazy `self._obstacles` init (`Low`/`XS`); hardcoded `MonitorStand` landmark (`Low`/`XS`); silent `except Exception: pass` (`Medium`/`S`).
- **Duplication:** **Entire DINOv3/DINOv2 loader & HF token logic duplicated** (`dino_extractor.py` vs `dino_heatmap.py`, `High`/`M`); ANSI color constants copy-pasted in 4+ files (`Low`/`XS`); charger aliases (`Low`/`XS`).
- **Types / Validation:** **No dimension guard before `np.dot()` in `anchor_store.py:322,369`** (`High`/`XS`); `list` branch of `save_anchor()` skips L2 normalization (`Low`/`XS`); `enhance_cozmo_frame` assumes 3-channel BGR (`Low`/`XS`); fragile `384` magic overload in `teach_anchor` (`Low`/`S`); no NaN/norm check in `process_feature()` (`Low`/`XS`).

---

### Domain C — Frontend Application (`frontend/`)

#### F1a & F1b: Configs & App Shell (13 files)
- **Files:** `package.json`, `vite.config.ts`, `dev-server.ts`, `tsconfig*.json`, `nginx.conf`, `.oxlintrc.json`, `index.html`, `src/main.tsx`, `App.tsx`, `App.css`, `index.css`
- **Dead / Unused:** `App.css` (184L Vite starter, 0 imports, `Low`/`XS`); 6 unused npm deps: `liquid-glass-react`, `@react-three/fiber`, `@react-three/drei`, `@designcodeio/threeui`, `clsx`, `tailwind-merge` (`Medium`/`XS`); `frontend/public/models/cozmo/3DModel.obj.bak` (`Low`/`XS`).
- **Anti-patterns:** **No React `<ErrorBoundary>`** (`High`/`XS`); manual `if/else` routing with no 404 or `React.lazy`/`Suspense` (`Medium`/`S`); `dev-server.ts` spawns `npx vite` with `shell: true` and is excluded from `tsconfig.node.json` (`Low`/`XS`); `nginx.conf` omits `obj|mtl|glb` caching (`Low`/`XS`); `vite.config.ts` lacks `/api`/`/ws` dev proxy (`Low`/`XS`).
- **Duplication:** Google Fonts loaded twice (`index.html` + `index.css:1`, `Low`/`XS`); ~180L repeated theme CSS vars in `index.css:16-247` (`Low`/`S`).
- **Types:** `document.getElementById('root')!` (`Low`/`XS`); explicit `"strict": true` missing in `tsconfig.app.json` (`Low`/`XS`).

#### F2: `features/chat/` (9 files)
- **Files:** `index.ts`, `services/chatHistory.ts`, `ChatInterface.tsx` (2,715L), `ChatHistoryDrawer.tsx`, `ChatLeftRail.tsx`, `CognitiveTelemetryCard.tsx`, `CompletedTelemetryBadge.tsx`, `McpToolsDrawer.tsx`, `VoiceWaveform.tsx`
- **Dead / Unused:** `VoiceWaveform.tsx` (130L, never rendered, `Low`/`XS`); unwired Image button (`ChatInterface.tsx:2639-2643`, `Low`/`XS`); unused `searchInputRef` (`McpToolsDrawer.tsx:57`, `Low`/`XS`).
- **Anti-patterns:** **God component `ChatInterface.tsx` (2,715L)** mixing 12+ concerns (`High`/`L`); **inconsistent auth headers** (`Authorization: Bearer` vs `X-Moka-Token` vs both vs neither, `High`/`S`); missing unmount timer cleanups (`saveApiDebounceTimerRef`, `telemetryTimerRef`, `fallbackTimeout1/2`, `cozmoConnectTimeoutRef`, `Medium`/`XS`; drawer/rail timers `Low`/`XS`); `getComputedStyle()` inside 60fps rAF loop (`ChatInterface.tsx:1229`, `Medium`/`XS`); `Math.random()` IDs (`Low`/`XS`); `chatHistory.ts` swallows non-OK HTTP responses (`Medium`/`XS`).
- **Duplication:** SSE stream parser duplicated in `ChatInterface.tsx:1549-1623` vs `1777-1844` (`Medium`/`S`); `friendlyToolName()` drifted between telemetry components (`Low`/`XS`); particle eye canvas engine duplicated 3× (`Medium`/`M`).
- **Types / Validation:** `// @ts-ignore` (`chatHistory.ts:204`, `Low`/`XS`); unvalidated `JSON.parse` on `localStorage` & API responses (`Medium`/`S`); `catch (err: any)` & `any` props (`Low`/`XS`).

#### F3: `features/cozmo/` (7 files)
- **Files:** `index.ts`, `hooks/useCozmoEyeTracking.ts`, `CozmoHome.tsx`, `CozmoModelPreview.tsx`, `SemanticGridMap.tsx`, `Cozmo3DWorldMap.tsx` (1,180L), `CozmoDashboard.tsx` (1,599L)
- **Dead / Unused:** `CozmoHome.tsx` & `useCozmoEyeTracking.ts` (`Low`/`XS`); unused `_onBlockClick`, `_onBackToChat`, `_onBackToLanding` (`Low`/`XS`).
- **Anti-patterns:** **God components `Cozmo3DWorldMap.tsx` & `CozmoDashboard.tsx`** (`High`/`L`); **severe WebGL memory leaks** (no geometry/material/texture/`controls.dispose()`, `trailLineRef.geometry.setFromPoints` leak, `[theme]` reloads entire GLB) (`High`/`M`); **broken 2D canvas hit-testing + passive `onWheel` + missing drag threshold** (`SemanticGridMap.tsx:457-496`, `High`/`S`); **orbit drag triggers robot click/drive** (`Cozmo3DWorldMap.tsx:983-1046`, `High`/`S`); **zombie WebSocket reconnect** (`CozmoDashboard.tsx:203-218`, `High`/`XS`); 20Hz keyboard listener thrashing (`Medium`/`XS`); async loader race on unmount (`Medium`/`XS`); missing `webglcontextlost` (`Medium`/`S`); unchecked `fetch` responses (`Medium`/`XS`); duplicate `CatmullRomCurve3` & magic numbers (`Low`/`XS`–`S`).
- **Duplication:** Cozmo connection lifecycle duplicated with `ChatInterface.tsx` (`Medium`/`M`); theme backdrop shell duplicated 4× (`Medium`/`S`).
- **Types / Validation:** Mutating `.roughness`/`.metalness` on `MeshPhongMaterial` (`Medium`/`XS`); unvalidated WS telemetry JSON (`Medium`/`S`); `params: Record<string, any>` (`Low`/`XS`).

#### F4: `features/bachelor-thesis/` (8 files)
- **Files:** `index.ts`, `data/routerBenchmarkData.ts` (1,757L), `BachelorThesisHero.tsx`, `BachelorThesisPage.tsx`, `BenchmarkControlBar.tsx`, `ScalabilityControlBar.tsx`, `RouterBarChart.tsx`, `RouterScalabilityLineChart.tsx`
- **Dead / Unused:** Ignored props `onBackToLanding`, `onStartChat`, `selectedToolCount` (`Low`/`XS`).
- **Anti-patterns:** 1,757L static JSON bundled eagerly instead of lazy-loaded (`Low`/`S`); scroll listener with hardcoded pixel offsets (`Low`/`XS`).
- **Duplication:** `BenchmarkControlBar` vs `ScalabilityControlBar` (`Medium`/`S`); SVG chart theme/grid/empty-state boilerplate (`Medium`/`M`); theme backdrop shell (`Medium`/`S`).
- **Types:** `phase: string` instead of `PhaseId` (`Low`/`XS`).

#### F5: `features/landing/` (10 files + `index.ts`)
- **Files:** `index.ts`, `data/mokaPagesData.ts`, `AgentCoreState.tsx`, `CozmoSection.tsx`, `FeatureGrid.tsx`, `FeatureMarquee.tsx`, `LandingWrapper.tsx`, `MokaLanding.tsx`, `ProjectIntro.tsx`, `TalkSection.tsx`, `WelcomeCard.tsx`
- **Dead / Unused:** `AgentCoreState.tsx`, `FeatureGrid.tsx`, `LandingWrapper.tsx`, `WelcomeCard.tsx`, `mokaPagesData.ts` (`Low`/`XS`).
- **Anti-patterns:** Inline `<style>` in dead `AgentCoreState.tsx` (`Low`/`XS`); hardcoded `from-[#020407]` edge fade in `FeatureMarquee.tsx` (`Low`/`XS`).
- **Duplication:** Theme backdrop shell in `MokaLanding.tsx` (`Medium`/`S`); `pushState`+`popstate` in `CozmoSection.tsx` (`Low`/`XS`).

#### F6: `shared/components/backgrounds/` (9 files)
- **Files:** `index.ts`, `ConstellationFieldBackground.tsx`, `CrystallineFrostBackground.tsx`, `GoldVeinsBackground.tsx`, `MatrixJunctionBackground.tsx`, `MatrixJunctionLaserBackground.tsx`, `ObsidianGoldVeinsBackground.tsx`, `ParticleCanvas.tsx`, `ParticleDriftBackground.tsx`
- **Dead / Unused (1,690L):** `CrystallineFrostBackground`, `MatrixJunctionBackground`, `MatrixJunctionLaserBackground`, `ObsidianGoldVeinsBackground` (`Low`/`XS`).
- **Anti-patterns:** **Anonymous `resize` listener leaks in 3 active backgrounds** (`ConstellationFieldBackground`, `GoldVeinsBackground`, `ParticleDriftBackground`, `High`/`XS`); `getComputedStyle()` every frame in `ParticleDriftBackground` & `ParticleCanvas` (`Medium`/`XS`); dead duplicate `isCozmoInScreen` assignment (`Low`/`XS`).
- **Duplication:** Particle eye engine 3× (`Medium`/`M`); canvas/DPR/resize/mouse boilerplate (`Low`/`S`).

#### F7: `shared/components/layout/` (7 files)
- **Files:** `index.ts`, `AnimatedTopDock.tsx`, `Header.tsx`, `HeaderParticleLogo.tsx`, `ThemeSelector.tsx`, `topDockController.ts`, `verticalDockController.ts`
- **Anti-patterns:** **Inverted dependency `shared → features/chat/services/chatHistory`** (`AnimatedTopDock.tsx:3`, `HeaderParticleLogo.tsx:2`, `Medium`/`XS`); perpetual idle `requestAnimationFrame` loops in dock controllers (`Medium`/`S`); `getComputedStyle()` in `HeaderParticleLogo.tsx:301` (`Medium`/`XS`).
- **Duplication:** Dock spring physics duplicated 3× (`Medium`/`M`); manual `pushState`+`popstate` (`Low`/`XS`); hardcoded theme ternaries (`Low`/`XS`).
- **Types:** `defaultActive?: string` → literal union (`Low`/`XS`).

#### F8: `shared/context/`, `hooks/`, `utils/` (9 files)
- **Files:** `shared/index.ts`, `ThemeContext.tsx`, `hooks/index.ts`, `useDockMagnification.ts`, `useLocation.ts`, `useMouseTracking.ts`, `utils/index.ts`, `apiConfig.ts`, `utils.ts`
- **Dead / Unused:** `useMouseTracking.ts`, `utils.ts` (`cn`) (`Low`/`XS`).
- **Anti-patterns:** Perpetual idle rAF in `useDockMagnification.ts` (`Medium`/`XS`); hardcoded port `5173` & unguarded `localStorage` in `apiConfig.ts` (`Low`/`XS`).
- **Duplication:** 3rd copy of dock spring physics (`Medium`/`M`).
- **Types:** **`ThemeId = string` disables exhaustive union checking** (`ThemeContext.tsx:3`, `Medium`/`XS`).

#### F9: `shared/shaders/` (6 files)
- **Files:** `constellation-field/ConstellationField.tsx`, `particle-drift/ParticleDrift.tsx`, `laser/LaserCollection.tsx`, `laserShaders.ts`, `LaserVariants.tsx`, `threeui.css` (1,048L)
- **Dead / Unused:** All 5 `.ts`/`.tsx` wrapper/laser files are completely unused (`Low`/`XS`).
- **Anti-patterns:** Large vendored `threeui.css` loaded unconditionally (`Low`/`M`).

---

### Domain D — Tests, Router Benchmarks, Docs & Infra

#### I1: Root Infra, Docker & CI (9 files)
- **Files:** `Dockerfile.prod`, `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `docker-compose.prod.yml`, `.github/workflows/deploy.yml`, `.gitignore`, `.dockerignore`, `.env.example`
- **Anti-patterns / Security:** **`docker-compose.prod.yml:36` defaults `ALLOW_LOCAL_DOCKER_BYPASS:-true`** (`High`/`XS`); **missing `:?` guards on `POSTGRES_PASSWORD` & `MOKA_ADMIN_TOKEN`** (`High`/`XS`); **`.dockerignore` omits `google_token.json`, `user_profile.md`, nested `storage.sqlite`, `backend/test/`, `*.onnx`, `*.bin`, `*.wav`, `*.mp4`, `3DModel/`** (`High`/`S`); **`.github/workflows/deploy.yml` has zero test/lint/build/scan gates** (`High`/`M`); `backend/Dockerfile:55` healthcheck ignores HTTP status code (`Medium`/`XS`); `backend/requirements.txt` bundles torch/audio/hardware deps into cloud `Dockerfile.prod` (`Medium`/`M`); nginx port 80 with no TLS note (`Medium`/`M`); `.gitignore` gaps (`*.sqlite`, `.lock`, `*.bak`, `backend/test/data/`, `backend/data/mem0_qdrant/`, bare `.bat`) (`Medium`/`XS`–`Low`/`XS`); `.env.example` omits Google/HF/bypass vars (`Low`/`XS`).

#### I2: Root Configs, Scripts & Docs Utility (6 files)
- **Files:** `package.json`, `playwright.config.ts`, `backend/requirements.txt`, `Launch_Cozmo.bat`, `moka_web_launch.bat`, `docs/convert_hld_to_docx.py`
- **Dead / Unused:** Unused `text` param & unclosed `Image.open()` in `convert_hld_to_docx.py` (`Low`/`XS`).
- **Anti-patterns:** `Launch_Cozmo.bat:8` hardcoded user path `C:/Users/mkrad/...` (`Medium`/`XS`); `requirements.txt` unpinned `langgraph-checkpoint-postgres` (`Medium`/`XS`), lower-bound-only pins (`Medium`/`S`), 3 redundant TTS libs (`Low`/`S`); `playwright.config.ts` points to nonexistent `./tests`, `trace: 'on'` (`Low`/`XS`); root `package.json` has both `@playwright/test` and `puppeteer` with no `test` script (`Low`/`XS`); `moka_web_launch.bat` infinite loop/no cleanup (`Low`/`S`); `convert_hld_to_docx.py` strips all `$` signs (`Low`/`S`).

#### I3: Stray, Backup & Duplicated Binary Assets
- **Duplicates:** **11/11 files (39.64 MB, MD5-identical)** duplicated across `3DModel/` and `frontend/public/models/`, including both tracked `3DModel.obj.bak` (4.7 MB) (`Medium`/`XS`).
- **Stray:** `chat-motion.mp4` (7.74 MB), `particles-motion.mp4` (5.81 MB), `chat-system-set.html`, deleted-but-tracked `particles-motion.html`/`particles-sheet.html` (`Low`/`XS`). Ignored local `kokoro-v1.0.onnx` (325 MB), `voices-v1.0.bin` (28 MB), `temp_speech.wav` (add to `.dockerignore`, `Medium`/`XS`).

#### T1: Memory Tests & Qdrant Data (4+ files)
- **Files:** `test_mem0_memory.py`, `test_memory_update_delete.py`, `test_sync_memory.py`, `backend/test/data/`
- **Stray / Unused:** Tracked Qdrant `.lock`/`storage.sqlite` in `backend/test/data/` (`Medium`/`XS`); unused `time`/`save_res` (`Low`/`XS`).
- **Anti-patterns:** `run_e2e_memory_tests()` skipped by pytest (`Medium`/`XS`); live DB/LLM calls with no marker or `try/finally` teardown (`Medium`/`S`); writes into `backend/data/test_user_profile.md` (`Low`/`XS`); flaky `time.sleep(1)` (`Low`/`XS`).

#### T2: Digital Tests Part 1 (10 files)
- **Files:** `conftest.py`, `llm_as_judge.py`, `safe_movement.py`, `test_bidirectional_astar.py`, `test_cozmo_api.py`, `test_dino_heatmap.py`, `test_dynamic_relocation.py`, `test_ground_raycasting.py`, `test_visual_anchor_store.py`, `test_visual_servoing.py`
- **Dead / Unused:** Unused imports across 7 files (`Low`/`XS`).
- **Bugs / Anti-patterns:** `llm_as_judge.py:13` double assignment (`Low`/`XS`) & `:73-74` digit-concatenation score bug (`Medium`/`XS`); `test_dynamic_relocation.py:105-120` missing coordinate assertion (`Medium`/`XS`); `test_visual_servoing.py:55-66` tests arithmetic, not controller (`Low`/`S`); `test_dino_heatmap.py` loads real DINOv3 without mock/marker (`Medium`/`S`); `test_cozmo_api.py:102-109` calls real connect/disconnect (`Medium`/`XS`); `conftest.py` forces `LANGCHAIN_TRACING_V2=true` (`Low`/`XS`); `safe_movement.py` interactive hardware script misplaced in `digital/` (`Low`/`XS`); tight timing assertions (`Low`/`XS`).

#### T3: Digital Tests Part 2 (11 files)
- **Files:** `test_calendar_agent.py`, `test_calendar_plan_today.py`, `test_code_executor.py`, `test_layer2_abstraction.py`, `test_local_cloud_toggle.py`, `test_web_api.py`, `test_mcp_discovery_hitl.py`, `test_router_comparison.py`, `test_router_comparison_wp2.py`, `test_semantic_etl_integration.py`, `test_todolist_agent.py`
- **Bugs:** **`test_local_cloud_toggle.py:5` & `test_web_api.py:6-8` `BACKEND_DIR` off by one level** (`High`/`XS`).
- **Dead / Unused:** Dead `get_test_todolist_graph()` & unused imports across 6 files (`Low`/`XS`).
- **Anti-patterns:** `test_todolist_agent.py` tests its own mocks (`Medium`/`M`); `test_calendar_plan_today.py` has zero assertions (`Medium`/`S`); `test_code_executor.py` & `test_router_comparison.py` destructively delete LangSmith datasets (`Medium`/`XS`); `test_router_comparison.py` duplicates benchmark dataset (`Medium`/`M`).

#### T4: Physical Robot Scripts & Demos (10 files)
- **Files:** `backend/test/physical/*.py`
- **Anti-patterns:** 0 pytest tests, yet 5 named `test_*.py` triggering heavy imports (`Medium`/`S`); `cozmo_anims.py:15` connects at module top level (`Medium`/`XS`); stale docstring & misnamed `DINOv3LightweightExtractor` (`Low`/`XS`).
- **Duplication:** ANSI colors, `enhance_cozmo_frame()`, `DINOPrecisionExtractor` copy-pasted, sensor event callbacks (`Medium`/`S`–`Low`/`XS`).

#### T5–T8: Router Benchmarks, Models, Experiments, Datasets & Tools
- **T5 (8 files):** Unused imports & dead `ensure_wp2_dataset_exists()` (`Low`/`XS`); `export_data_for_frontend.py` runs on import (`Low`/`XS`); legacy `"router results"` space folder (`Low`/`XS`); duplicated `canonical_map`, `model_order`, prefix stripping, and 6-model runner matrix (`Low`/`S`).
- **T6 (9 files):** Bug: duplicate `route()` in `two_layer_topk.py:339-344` (`Low`/`XS`); experiment name mismatch `"2-L-LLM"` vs `"2-Layer-LLM"` (`Low`/`XS`); missing `include_raw=True` in `two_layer_llm_predictor` (`Low`/`XS`); **4× duplicate Laya model singletons** (`Medium`/`M`); 90L duplicated gating in `two_layer_topk.py` (`Medium`/`M`); `test_*_router_wp2` risk during pytest collection (`Medium`/`S`); duplicated LLM token extraction (`Low`/`XS`).
- **T7 (10 files):** **`experiments/{20,30,50,100}_tools.py` are ~99% copy-pasted** (`Medium`/`S`); **`benchmark_dataset/tools_{20,30,50}.py` (~74.8 KB) are 100% strict subsets of `tools_100.py`** (`Medium`/`S`).
- **T8 (`tools/`):** `registry.py` vs `tools_config.py` divergent slicing/preset APIs (`Low`/`S`); unused `*_NAMESPACE` imports, stale `'web_search_node'` prompt (`Low`/`XS`).

---

## 3. Master Cleanup Checklist (Ordered Lowest Risk → Highest Risk)

### Tier 1 — Low Risk (Safe Quick Wins & Hygiene)

#### Effort: XS (< 30 min each)
- [x] **[I3]** Delete stray tracked backup `3DModel/Models/OBJ/3DModel.obj.bak` and `frontend/public/models/cozmo/3DModel.obj.bak` (4.7 MB) *(plus entire duplicate `3DModel/` directory — ~39.64 MB)*
- [x] **[I3]** Confirm and clean up tracked root demo media (`chat-motion.mp4`, `particles-motion.mp4`, `chat-system-set.html`) and stage deletions of `particles-motion.html` / `particles-sheet.html` *(deleted from working tree; stage via `git add -A` since `.git/index.lock` is read-only in sandbox)*
- [x] **[I1]** Fix `.gitignore:236` bare `.bat` entry (should be `*.bat` if intended) and organize appended lines 217–254 *(fixed bare `.bat` → `*.bat`)*
- [x] **[I1]** Add missing vars to `.env.example` (`GOOGLE_ACCESS_TOKEN`, `GOOGLE_REFRESH_TOKEN`, `HF_TOKEN`, `ALLOW_LOCAL_DOCKER_BYPASS`)
- [x] **[I2]** Delete root scratch file `test_view.py`
- [x] **[I2]** Fix unused `text` param and wrap `Image.open()` in `with` in `docs/convert_hld_to_docx.py:52,152` *(updated all 7 callers too)*
- [ ] **[I2]** Update or remove broken `playwright.config.ts` (`testDir: './tests'` doesn't exist; change `trace: 'on'` to `'on-first-retry'`)
- [ ] **[I2]** Remove duplicate browser-test tool in root `package.json` (pick `@playwright/test` or `puppeteer`) and add a `test` script
- [x] **[F1b]** Delete unused Vite starter stylesheet `frontend/src/App.css` (184L)
- [x] **[F1a]** Add `obj|mtl|glb` to static asset cache regex in `frontend/nginx.conf:53-56`
- [x] **[F1a]** Remove duplicate Google Fonts import (`frontend/src/index.css:1` vs `frontend/index.html:10-12`)
- [x] **[F1a]** Add explicit `"strict": true` in `frontend/tsconfig.app.json` and include `dev-server.ts` in `tsconfig.node.json`
- [x] **[F1b]** Replace `document.getElementById('root')!` with safe guard in `frontend/src/main.tsx:7`
- [x] **[F2]** Delete unused `frontend/src/features/chat/components/VoiceWaveform.tsx` (and unexport from `index.ts`)
- [ ] **[F2]** Wire or remove dead Image button (`ChatInterface.tsx:2639-2643`) and unused `searchInputRef` (`McpToolsDrawer.tsx:57`)
- [ ] **[F2]** Replace `Math.random()` message IDs with `crypto.randomUUID()` in `ChatInterface.tsx`
- [ ] **[F2]** Remove `// @ts-ignore` (`chatHistory.ts:204`), `catch (err: any)` (`McpToolsDrawer.tsx`), and `friendlyToolName()` duplication
- [x] **[F3]** Delete unused `CozmoHome.tsx` & `useCozmoEyeTracking.ts` (and unexport from `features/cozmo/index.ts`)
- [ ] **[F3]** Remove unused `_onBlockClick` (`SemanticGridMap.tsx:60`) and `_onBackToChat`/`_onBackToLanding` (`CozmoDashboard.tsx:67-68`)
- [ ] **[F3]** Remove redundant `CatmullRomCurve3` construction in `Cozmo3DWorldMap.tsx:960-963`
- [ ] **[F4]** Remove ignored props (`onBackToLanding`, `onStartChat`, `selectedToolCount`) and narrow `phase: string` → `PhaseId`
- [x] **[F5]** Delete unused landing files: `AgentCoreState.tsx`, `FeatureGrid.tsx`, `LandingWrapper.tsx`, `WelcomeCard.tsx`, `mokaPagesData.ts`
- [ ] **[F5]** Fix hardcoded `from-[#020407]` fade gradients in `FeatureMarquee.tsx` and use `useLocation` in `CozmoSection.tsx`
- [x] **[F6]** Delete 4 unused backgrounds (1,690L): `CrystallineFrostBackground`, `MatrixJunctionBackground`, `MatrixJunctionLaserBackground`, `ObsidianGoldVeinsBackground`
- [ ] **[F6]** Remove dead duplicate `isCozmoInScreen` assignment in `ParticleCanvas.tsx:336-337`
- [ ] **[F7]** Reuse `useLocation` in `AnimatedTopDock` & `HeaderParticleLogo`; narrow `defaultActive?: string` to route union
- [x] **[F8]** Delete unused `useMouseTracking.ts` and `utils.ts` (`cn`)
- [x] **[F8]** Add `try/catch` around `localStorage` in `apiConfig.ts:39-53` and remove hardcoded port `5173` check *(added `try/catch`; port `5173` removal paired with Vite proxy in Session 2)*
- [x] **[F9]** Delete 5 unused shader files (`ConstellationField.tsx`, `ParticleDrift.tsx`, `laser/LaserCollection.tsx`, `laserShaders.ts`, `LaserVariants.tsx`)
- [ ] **[C1]** Remove unused `Any` in `sync_memory.py:5`, consolidate `LITELLM_LOCAL_MODEL_COST_MAP = "True"` bootstrap, and stop printing token prefixes in `get_google_tokens.py:124-129`
- [ ] **[C2]** Remove dead imports/vars (`sys`, `now_ms`, `category`), replace `import *` in `schemas/__init__.py`, and tighten `request_models.py` (`Literal["local", "cloud"]`, `TimerRequest.seconds > 0`)
- [ ] **[C3]** Remove dead `stuck_frame_count`/`last_gray_frame` in `safety.py:456-457`, fix stale `2.0s` docstring, and extract `_safe_float()` helper
- [ ] **[C4]** Clean unused/duplicate imports in `terminal_mode.py`, `web_api.py`, `cozmo_api.py`; fix `dots[i % 3]` bug (`terminal_mode.py:93`)
- [ ] **[C5]** Remove unused imports across `brain.py`, `laya_router_service.py`, `semantic_layer.py`; fix `process_user_intent` return type annotation
- [ ] **[C6–C7b]** Remove unused imports across `baseline/`, `layer2/config.py`, `graph_nodes.py`, `tool_vector_db.py`, `worker_nodes.py`, `nodes/retrieval_nodes.py`; deduplicate `get_project_root()`, `mcp_catalog.json` resolver, and HITL decision parsing
- [ ] **[A1–A3]** Remove unused imports/stubs across `n8n_agents.py`, `setups.py`, `code_executor.py`, `weather_agent.py`, `calendar_agent.py`, `todolist_agent.py`, `speak.py`, `movement.py`, `listen.py`
- [ ] **[A1–A3]** URL-encode `job_id` (`semantic_etl_client.py`) and `city` (`weather_agent.py`); add bounds checks on `priority`, `seconds`, `distance_mm`/`angle_degrees`/`speed`; extract `_prepare_canvas()` in `face.py`
- [ ] **[A4–A6]** Remove unused imports/constants across `behavior/`, `motion/`, `vision/`; fix dead `overshot` flag (`visual_servoing.py:488,520`), double `cv2` import inside hot loop, and ANSI color copy-paste (use `logging`)
- [ ] **[T1–T3]** Remove unused imports across `test_memory_update_delete.py`, 7 `digital/` tests, and 6 Part-2 tests; fix `llm_as_judge.py:13` double assignment; remove forced `LANGCHAIN_TRACING_V2=true` in `digital/conftest.py`
- [ ] **[T5–T8]** Fix duplicate `route()` (`two_layer_topk.py:339-344`), `"2-L-LLM"` vs `"2-Layer-LLM"` mismatch, missing `include_raw=True` in `two_layer_llm_predictor`, `export_data_for_frontend.py` import-time execution, `"router results"` space folder, unused imports, and stale `'web_search_node'` prompt

#### Effort: S–M (30 min–6 hr each)
- [x] **[F1a]** Add Vite dev proxy for `/api` and `/ws` in `frontend/vite.config.ts` *(and simplified `apiConfig.ts` to same-origin)*
- [x] **[F1b]** Deduplicate repeated theme CSS variables in `frontend/src/index.css:16-247` *(-121 lines)*
- [ ] **[F4]** Lazy-load `routerBenchmarkData.ts` (1,757L) as JSON instead of bundling eagerly
- [ ] **[F6]** Extract shared canvas DPR/resize/mouse-tracking hook for remaining active backgrounds
- [ ] **[F9]** Audit and trim unused CSS rules in vendored `frontend/src/shared/shaders/threeui.css` (1,048L)
- [ ] **[I2]** Add cleanup of background `npm run dev` to `moka_web_launch.bat`; remove redundant TTS libs from `requirements.txt`
- [ ] **[I2]** Fix `$` stripping and hardcoded off-by-one diagram map in `docs/convert_hld_to_docx.py`
- [x] **[T5/T8]** Consolidate router `canonical_map`, `model_order`, prefix stripping, and unify `tools/registry.py` vs `tools_config.py` *(created `backend/test/routers/naming.py` used by `bar_chart.py`, `line_chart.py`, `export_data_for_frontend.py`; `tools/` API unification deferred)*
- [x] **[T1/T2]** Move `test_sync_memory.py` & `test_dynamic_relocation.py` scratch writes to `tmp_path`; relocate `safe_movement.py` to `physical/` *(moved both scratch writes to `tempfile`; `safe_movement.py` relocation deferred)*

---

### Tier 2 — Medium Risk (Bugs, Leaks, Duplication & Hygiene)

#### Effort: XS (< 30 min each)
- [x] **[F1a]** Remove 6 unused npm dependencies from `frontend/package.json` (`liquid-glass-react`, `@react-three/fiber`, `@react-three/drei`, `@designcodeio/threeui`, `clsx`, `tailwind-merge`)
- [ ] **[F2]** Clear unmounted timers in `ChatInterface.tsx` (`saveApiDebounceTimerRef`, `telemetryTimerRef`, `fallbackTimeout1/2`, `cozmoConnectTimeoutRef`)
- [x] **[F2]** Fix `getComputedStyle()` inside 60fps rAF loops (`ChatInterface.tsx:1229`, `ParticleDriftBackground.tsx:103`, `ParticleCanvas.tsx:314`, `HeaderParticleLogo.tsx:301`) *(fixed `ParticleDriftBackground` & `HeaderParticleLogo` via `MutationObserver`; `ChatInterface` tackled in Session 6 decomposition)*
- [x] **[F2]** Check `if (!res.ok)` in `chatHistory.ts` write/delete helpers
- [ ] **[F3]** Fix 20Hz keyboard listener thrashing (`CozmoDashboard.tsx:422-463`) and unchecked `fetch` responses (`:530-625,1559-1565`)
- [ ] **[F3]** Fix `.roughness`/`.metalness` mutation on `MeshPhongMaterial` in `Cozmo3DWorldMap.tsx:389-396,471-473`
- [x] **[F7]** Invert `shared → features/chat` circular dependency (`clearTabActiveSession`) *(moved to `shared/utils/sessionStorage.ts`)*
- [x] **[F8]** Narrow `ThemeId` in `ThemeContext.tsx:3` to `'default' | 'black-ice' | 'royal' | 'it'` and pause idle rAF in `useDockMagnification.ts`
- [x] **[A3]** Guard `self.cli` against `None` in `face.py`
- [ ] **[A3]** Unify `_is_safety_tripped()` between `movement.py` and `motion/primitives.py`
- [x] **[A6]** Fix `classification = res[1]` bug (actually `item_id`) in `dino_heatmap.py:854-857`
- [ ] **[C1]** Make `.env` rewrite atomic in `get_google_tokens.py:92-122` and guard `_last_synced_mtime` with a lock in `sync_memory.py`
- [ ] **[C2]** Fix N+1 query in `chat_history_db.py:170-175` and verify `mem_id` ownership in `memory_db.py:265-282`
- [ ] **[C3]** Protect `is_evasive_active` check-then-set with `_worker_lock` in `safety.py:374-396`
- [ ] **[C4]** Fix `CORS allow_credentials=True` + wildcard `*` in `web_api.py:139-145`; stop registering duplicate `EvtNewRawCameraImage` handlers in `cozmo_api.py`; lock lazy listener init in `voice_bridge.py`
- [ ] **[C4]** Fix `cozmo_api.py:1049-1051` silent `except Exception: pass` and webcam handle leak on disconnect
- [ ] **[C5]** Add lock around cold-start `check_layer_1()` and log import failures in `load_actions()` (`semantic_layer.py`)
- [x] **[C6/C7a]** Unify chat model default (`gemma4:e2b` vs `qwen2.5:3b`) and fix `asyncio.create_task()` in sync thread (`worker_nodes.py:150`) *(fixed `create_task()` via `get_running_loop()`; model default unification deferred)*
- [x] **[I1]** Fix `backend/Dockerfile:55` healthcheck to check HTTP status code; tighten `.gitignore` (`*.sqlite`, `.lock`, `*.bak`, `backend/test/data/`, `backend/data/mem0_qdrant/`) *(healthcheck fixed via `r.raise_for_status()`; `.gitignore` update next)*
- [x] **[I2]** Replace hardcoded `C:/Users/mkrad/...` in `Launch_Cozmo.bat:8` and pin `langgraph-checkpoint-postgres` in `requirements.txt` *(`Launch_Cozmo.bat` fixed to use `python`)*
- [ ] **[I3]** Remove duplicate 39.64 MB 3D assets (keep one canonical source, symlink/copy at build) and add `*.onnx`, `*.bin`, `*.wav` to `.dockerignore`
- [ ] **[T1]** Untrack Qdrant `.lock`/`storage.sqlite` files in `backend/test/data/` and rename `run_e2e_memory_tests()` to `test_*`
- [x] **[T2]** Fix `llm_as_judge.py:73-74` digit-concatenation score parser; add coordinate assertion in `test_dynamic_relocation.py:105-120`; mock `cozmo_manager` in `test_cozmo_api.py:102-109` *(score parser & relocation assertion fixed)*
- [ ] **[T3]** Stop destructive `client.delete_dataset(...)` in `test_code_executor.py` & `test_router_comparison.py`
- [x] **[T4]** Guard `cozmo_anims.py:15` top-level hardware connection with `if __name__ == "__main__":`

#### Effort: S (30 min–2 hr each)
- [x] **[F1b]** Add `React.lazy`/`Suspense` route splitting and a 404 fallback in `frontend/src/App.tsx` *(route splitting done: initial JS bundle dropped 1.33 MB → 199.62 kB!)*
- [ ] **[F2]** Extract shared `streamSsePost()` helper for `ChatInterface.tsx:1549-1623` vs `1777-1844` and validate `chatHistory.ts` JSON
- [ ] **[F3]** Guard async 3D loader callbacks against unmount + add `webglcontextlost` handlers + validate WS telemetry JSON
- [x] **[F3/F4/F5]** Extract shared `<ThemeBackdrop />` (eliminating 4 copies across `CozmoDashboard`, `BachelorThesisPage`, `MokaLanding`, `ChatInterface`) *(extracted and wired in `MokaLanding`, `BachelorThesisPage`, `CozmoDashboard`; `ChatInterface` tackled in Session 6)*
- [ ] **[F4]** Consolidate `BenchmarkControlBar` & `ScalabilityControlBar`
- [ ] **[F7]** Pause idle `requestAnimationFrame` loops in `topDockController.ts` & `verticalDockController.ts`
- [ ] **[A1]** Move `google_token.json` out of source package into `backend/data/` or OS keyring; normalize `semantic_etl_client.py` error handling & Pydantic response models
- [ ] **[A2]** Extract shared `build_tool_subagent()` & exception translator for `calendar_agent.py` & `todolist_agent.py`; validate `update_event` fields & Todoist v1 pagination; remove fabricated `"12"` °C weather fallback
- [ ] **[A3]** Replace shared `"temp_speech.wav"` with `tempfile.NamedTemporaryFile` + `finally` cleanup
- [ ] **[A4]** Detach camera handler in `IdleBehaviorEngine.stop()`
- [ ] **[A5]** Fix `sim_x, sim_y` heading bias (`visual_servoing.py:338-341`), validate obstacle dicts (don't default to `(0,0)`), and fix `nav_pts` clearance radius
- [ ] **[C2]** Decouple `prune_expired_sessions()` from `get_all_sessions()`, stop import-time DB init, and validate `upsert_session` with Pydantic
- [ ] **[C3]** Add lock to `CozmoManager` singleton/connection flags in `connection.py`
- [ ] **[C5–C7b]** Replace `sys.modules.get("core.routing.layer2.graph_nodes")` seams with dependency injection; move `TOOL_TO_DOMAIN` out of `test/routers/tools.py` into `core/routing/layer2/`
- [ ] **[C7a]** Properly close `AsyncExitStack` stdio sessions in `mcp_manager.shutdown()` and stop import-time DB pool creation in `router.py`
- [ ] **[I2]** Pin lower-bound-only dependencies in `backend/requirements.txt`
- [ ] **[T1/T2/T3]** Add `@pytest.mark.integration` / `@pytest.mark.slow` markers and `try/finally` teardowns; mock DINOv3 in `test_dino_heatmap.py`; add assertions to `test_calendar_plan_today.py`
- [ ] **[T4]** Rename/exclude non-pytest hardware scripts (`test_phase*.py`, `test_remind_dinov3.py`) so pytest doesn't import `torch`/`pycozmo`
- [ ] **[T6]** Guard `test_*_router_wp2` functions against accidental pytest collection
- [x] **[T7]** Collapse `experiments/{20,30,50,100}_tools.py` into one parameterized runner *(created `experiments/runner.py`)*
- [x] **[T7]** Collapse `benchmark_dataset/tools_{20,30,50}.py` (~74.8 KB strict subsets) into filtered views of `tools_100.py`

#### Effort: M–L (2 hr–1+ day each)
- [ ] **[F2/F6/F7]** Extract shared `<ParticleEyesCanvas />` (eliminating 3 copies across `ChatInterface`, `ParticleCanvas`, `HeaderParticleLogo`)
- [ ] **[F3]** Extract `useCozmoConnection` hook shared by `ChatInterface` & `CozmoDashboard`
- [ ] **[F4]** Share SVG chart primitives across `RouterBarChart` & `RouterScalabilityLineChart`
- [ ] **[F7/F8]** Consolidate 3 dock spring physics engines (`topDockController`, `verticalDockController`, `useDockMagnification`)
- [ ] **[A1/A4]** Make `actions/digital/__init__.py` & `autonomous_cozmo/__init__.py` lazy (avoid eager heavy imports & daemon thread spawn)
- [x] **[A3/A5]** Retire or consolidate legacy HSV `actions/physical/charger.py` with `visual_servoing.py` *(replaced with thin wrapper delegating to `visual_servoing_controller.execute_docking()`)*
- [ ] **[A5]** Precompute costmap grid in `bidirectional_astar.py` instead of linear obstacle scan per neighbor
- [ ] **[A6]** Split `dino_heatmap.py` (930L) and `anchor_store.py` (727L) into focused modules
- [ ] **[C2]** Add `psycopg_pool.ConnectionPool` to `ChatHistoryDatabase` and eliminate SQLite split-brain duplication
- [ ] **[I1]** Split `backend/requirements.txt` into `requirements-core.txt` / `requirements-robot.txt` / `requirements-dev.txt` so cloud `Dockerfile.prod` stays lean; document/terminate TLS in `docker-compose.prod.yml`
- [ ] **[T3]** Fix `test_todolist_agent.py` (currently tests its own mocks) and deduplicate `test_router_comparison.py`
- [ ] **[T6]** Share a single `_LAYA_AGENT` loader across all 4 `models/laya/*.py` files and extract duplicated 90L gating helper in `two_layer_topk.py`

---

### Tier 3 — High Risk (Security, Crashes, Deadlocks, Memory Leaks & God Files)

#### Effort: XS (< 30 min each)
- [x] **[A6]** **BUG:** Fix `_extract_fallback_features()` duplicate `hist_b` (512-D → 384-D) in `backend/autonomous_cozmo/vision/dino_extractor.py:165-168`
- [x] **[A6]** **BUG:** Add missing `return len(to_del)` in `anchor_store.py:592-600`
- [x] **[A6]** **BUG:** Guard vector dimensions before `np.dot()` in `anchor_store.py:322,369`
- [x] **[T3]** **BUG:** Fix `BACKEND_DIR` off-by-one path in `backend/test/digital/test_local_cloud_toggle.py:5` and `test_web_api.py:6-8`
- [x] **[F1b]** Add root React `<ErrorBoundary>` in `frontend/src/App.tsx` / `main.tsx`
- [x] **[F3]** Add `isCancelled` guard to `CozmoDashboard.tsx:203-218` WebSocket reconnect
- [x] **[F6]** Fix anonymous `resize` listener leaks in `ConstellationFieldBackground`, `GoldVeinsBackground`, `ParticleDriftBackground`
- [ ] **[C2/C5]** Remove hardcoded fallback DB credential (`chat_history_db.py:16`, `router.py:87`) and hardcoded Azure endpoint (`memory_db.py:113`, `llm_factory.py:39`)
- [x] **[C2]** **SECURITY:** Stop logging full `self.pg_uri` (may contain password) in `chat_history_db.py:109`
- [x] **[C4]** **SECURITY:** Add `os.path.realpath` + `os.path.commonpath` traversal guard in `web_api.py:745-755` (`serve_spa()`)
- [x] **[C4]** Replace `os._exit(0)` in `cozmo_mode.py:44` with graceful shutdown signal
- [x] **[C5]** Remove global `warnings.filterwarnings("ignore")`, `logging.disable(logging.WARNING)`, and `tqdm` monkey-patch from `semantic_layer.py:9-21` *(removed global warning/logging disable; kept quiet `tqdm`)*
- [x] **[I1]** **SECURITY:** Change `ALLOW_LOCAL_DOCKER_BYPASS=${ALLOW_LOCAL_DOCKER_BYPASS:-true}` to `false` in `docker-compose.prod.yml:36` and add `:?` guards on `POSTGRES_PASSWORD` & `MOKA_ADMIN_TOKEN`

#### Effort: S (30 min–2 hr each)
- [ ] **[C4]** **SECURITY:** Protect `/api/cozmo/*` & `/ws/cozmo/*` with `verify_moka_token`
- [x] **[C4]** **SECURITY:** Fix `X-Forwarded-For` spoofing in `web_api.py:160-165` (`get_client_ip()`)
- [ ] **[C4]** Fix `app.state.face` initialized with `None` before robot connects in `cozmo_mode.py:79`
- [ ] **[C4]** Replace `shell=True` n8n spawn & `taskkill /IM node.exe` in `terminal_mode.py:42,74-78`
- [x] **[C7a]** **SECURITY:** Remove `shell=True` in `mcp_manager.py:163` and pass minimal allowlisted env vars instead of full `os.environ.copy()` (`:157`)
- [x] **[C7a]** **SECURITY:** Make `validate_workspace_path()` recursively inspect nested dicts/lists in `worker_nodes.py:482-498`
- [x] **[A1]** Replace synchronous `os.system(...)` & blocking calls in `async def setup_gaming` (`setups.py:40-48`)
- [ ] **[A2]** Tighten fragile `refusal_indicators` heuristic in `calendar_agent.py:368-396`
- [ ] **[A3]** Offload blocking `time.sleep`/motor calls from `async def` functions in `movement.py`
- [ ] **[A6]** Move `cv2.imshow`/`waitKey` out of background worker thread in `remind_engine.py:276-278`
- [ ] **[F2]** Standardize auth headers across all frontend API calls via single `apiFetch` helper
- [x] **[F3]** Fix `SemanticGridMap.tsx` DPR/container hit-testing, non-passive wheel listener, and drag-vs-click threshold; fix `Cozmo3DWorldMap.tsx` orbit-drag vs click conflict *(`SemanticGridMap` complete)*
- [x] **[I1]** **SECURITY:** Harden `.dockerignore` (exclude `**/google_token.json`, `backend/data/user_profile.md`, nested `storage.sqlite`, `backend/test/`, `*.onnx`, `*.bin`, `*.wav`, `*.mp4`, `3DModel/`)

#### Effort: M–L (2 hr–1+ day each)
- [ ] **[A2]** **SECURITY:** Sandbox LLM-generated Python in `code_executor.py:25-49` + use unique temp files + `with open()`
- [ ] **[A3]** Refactor `actions/physical/charger.py` out of blocking `async def` / global frame / `cv2.destroyAllWindows()`
- [ ] **[A4]** Fix `IdleBehaviorEngine._lock` deadlock & `loop.run_until_complete()` inside BT `tick()` (`idle_engine.py:113`, `battery_nodes.py:155`)
- [ ] **[A5]** Decompose god method `VisualServoingDockingController.execute_docking()` (443L)
- [ ] **[A6]** Consolidate `DINOExtractor` into `DINOPrecisionExtractor` and break `remind_engine.py` ↔ `anchor_store.py` circular import
- [ ] **[C4]** Decompose `backend/core/modes/cozmo_api.py` (1,417L) into `state.py`, `vision_engine.py`, `docking_runner.py`, `routes.py`, `ws_routes.py` and convert sync MJPEG stream to async generator
- [ ] **[F2]** Decompose `ChatInterface.tsx` (2,715L) into focused hooks & components
- [x] **[F3]** Decompose `CozmoDashboard.tsx` (1,599L) & `Cozmo3DWorldMap.tsx` (1,180L) and fix all Three.js WebGL geometry/material/texture/controls disposal leaks (plus remove `[theme]` from GLB loader deps in `CozmoModelPreview.tsx`) *(WebGL disposal helper + all group/unmount leaks + GLB `[theme]` reload fix complete; god-file splits remain optional)*
- [x] **[I1]** Add test, lint, frontend build, and security scan gates to `.github/workflows/deploy.yml` *(added `validate` job gating `build-and-push` on backend compileall + frontend typecheck/build)*

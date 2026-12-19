import os
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
import sys

# Ensure both workspace root and backend directory are in the Python search path
# so that imports resolve correctly when run directly
MODE_DIR = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = os.path.dirname(MODE_DIR)
BACKEND_DIR = os.path.dirname(CORE_DIR)
WORKSPACE_DIR = os.path.dirname(BACKEND_DIR)

if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Security, Depends, status, Request, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
import uvicorn

# Import request models and unified brain router
from pydantic import BaseModel
from schemas.request_models import ChatRequest, ResumeChatRequest, MCPRegisterRequest, MCPDisconnectRequest, MCPConnectRequest
from schemas.chat_history_db import chat_history_db
from core.routing.brain import (
    process_user_intent,
    stream_user_intent,
    resume_user_intent,
    stream_resume_user_intent
)
from core.routing.layer2.mcp_manager import mcp_manager
from core.routing.layer2.tool_vector_db import tool_rag_registry


async def _background_warmup():
    """
    Non-blocking background task that pre-warms AI/ML models (FastEmbed, Semantic Router,
    LAYA Typed Decision Router forward pass, Mem0 vector memory, and Chat LLM)
    while the web server is already live and responding to health probes.
    """
    try:
        print("[MoKa Warmup] Starting background model pre-warming...")
        loop = asyncio.get_running_loop()

        # 1. Warm up shared encoder
        from core.routing.encoder import get_shared_encoder
        await loop.run_in_executor(None, get_shared_encoder)

        # 2. Warm up semantic layer router & tool vector DB index
        from core.routing.layer1.semantic_layer import initialize_router
        await loop.run_in_executor(None, initialize_router)

        # 3. Warm up LAYA Typed Decision Router (loads weights AND runs forward pass)
        def _warmup_laya():
            try:
                from core.routing.layer2.graph_nodes import get_laya_agent
                agent = get_laya_agent()
                sample_questions = {
                    "tool_selection": {
                        "type": "choice",
                        "instructions": "Warmup pass",
                        "criteria": {"none": "Casual chat", "weather_node": "Weather"},
                    }
                }
                agent.predict("warmup", sample_questions)
            except Exception as err:
                print(f"[MoKa Warmup] LAYA forward-pass warmup notice: {err}")

        await loop.run_in_executor(None, _warmup_laya)

        # 4. Warm up Long-Term Memory (Mem0 & pgvector pool) and Sync with user_profile.md
        def _warmup_memory():
            try:
                from sync_memory import sync_memory_on_startup
                sync_memory_on_startup()
            except Exception as err:
                print(f"[MoKa Warmup] Memory sync notice: {err}")
            try:
                from schemas.memory_db import long_term_memory
                _ = long_term_memory.client
                _ = long_term_memory.retrieve_relevant_memories("warmup", user_id="cozmo_owner", limit=1)
            except Exception as err:
                print(f"[MoKa Warmup] Memory warmup notice: {err}")

        await loop.run_in_executor(None, _warmup_memory)

        # 5. Warm up Local Chat LLM (pre-loads model weights into memory on startup)
        def _warmup_chat_llm():
            try:
                from core.routing.llm_factory import get_chat_companion_llm
                llm = get_chat_companion_llm(mode="local")
                if hasattr(llm, "invoke"):
                    llm.invoke("warmup")
            except Exception as err:
                print(f"[MoKa Warmup] Chat LLM warmup notice: {err}")

        await loop.run_in_executor(None, _warmup_chat_llm)

        # 6. Warm up Kokoro ONNX speaker model
        from actions.physical.speak import speaker
        await loop.run_in_executor(None, speaker.warmup)

        print("[MoKa Warmup] All cognitive models (LAYA, Chat LLM, Mem0, TTS) pre-warmed & active in RAM!")
    except Exception as e:
        print(f"[MoKa Warmup] Notice during background pre-warming: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from core.services.semantic_etl_launcher import ensure_semantic_etl_started, stop_semantic_etl

    # Launch background pre-warming without blocking server boot
    asyncio.create_task(_background_warmup())
    asyncio.create_task(asyncio.to_thread(ensure_semantic_etl_started))
    
    # Auto-seed history from LangSmith if DB is currently empty
    try:
        existing_sessions = chat_history_db.get_all_sessions()
        if not existing_sessions:
            print("[MoKa Startup] Chat history DB is empty. Syncing past conversations from LangSmith...")
            asyncio.create_task(asyncio.to_thread(chat_history_db.sync_from_langsmith, 50))
    except Exception as e:
        print(f"[MoKa Startup] Notice during history check: {e}")

    try:
        yield
    finally:
        await asyncio.to_thread(stop_semantic_etl)


app = FastAPI(
    title="MoKa Web API",
    description="Dedicated connection bridge for MoKa's cognitive layer, enabling chat interface access offline.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware configuration: supports local dev + custom production domains
default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
env_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
allowed_origins = list(set(default_origins + env_origins))

_allow_all_origins = "*" in allowed_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_all_origins else allowed_origins,
    allow_credentials=not _allow_all_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_key_header = APIKeyHeader(name="X-Moka-Token", auto_error=False)


def get_client_ip(request: Request) -> str:
    """Extract real client IP. Only trusts X-Forwarded-For when TRUST_PROXY_HEADERS=true."""
    trust_proxy = os.getenv("TRUST_PROXY_HEADERS", "false").lower() in ("true", "1")
    if trust_proxy:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


def is_local_request(client_ip: str) -> bool:
    if client_ip in ("127.0.0.1", "::1", "localhost"):
        return True
    allow_docker_bypass = os.getenv("ALLOW_LOCAL_DOCKER_BYPASS", "false").lower() in ("true", "1")
    if allow_docker_bypass and (client_ip.startswith("172.") or client_ip.startswith("192.168.") or client_ip == "10.0.2.2"):
        return True
    return False


async def verify_moka_token(request: Request, token: str = Security(api_key_header)):
    # Localhost automatic bypass
    client_ip = get_client_ip(request)
    if is_local_request(client_ip):
        return token or os.getenv("MOKA_ADMIN_TOKEN") or "local-bypass"

    expected_token = os.getenv("MOKA_ADMIN_TOKEN")
    if not expected_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: MoKa Admin Token is unconfigured."
        )
    if not token or token != expected_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Invalid or missing X-Moka-Token header."
        )
    return token


@app.get("/api/token/local")
async def get_local_token(request: Request):
    """
    Returns the configured MoKa Admin Token if visited from localhost (127.0.0.1 or ::1) or local Docker.
    """
    client_ip = get_client_ip(request)
    if is_local_request(client_ip):
        expected_token = os.getenv("MOKA_ADMIN_TOKEN")
        if expected_token:
            return {"token": expected_token}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="MoKa Admin Token is unconfigured."
            )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Forbidden: Auto-retrieval of token is only allowed from localhost."
    )


@app.get("/health")
@app.get("/api/health")
async def health_endpoint():
    """
    Simple health check endpoint to verify connectivity to the cognitive layer.
    """
    return {"status": "success", "connected": True}

_CURRENT_MODEL_MODE = "local"


class ModelModeRequest(BaseModel):
    provider: str


@app.get("/api/model-mode", dependencies=[Depends(verify_moka_token)])
async def get_model_mode_endpoint():
    return {
        "status": "success",
        "provider": _CURRENT_MODEL_MODE,
        "cloud_model": os.getenv("AZURE_MODEL_NAME", "Phi-4-mini-instruct"),
        "local_chat_model": os.getenv("CHAT_LLM_MODEL", "qwen2.5:3b"),
        "local_agent_model": os.getenv("CALENDAR_LLM_MODEL", "qwen3.5:4b")
    }


@app.post("/api/model-mode", dependencies=[Depends(verify_moka_token)])
async def set_model_mode_endpoint(req: ModelModeRequest):
    global _CURRENT_MODEL_MODE
    clean_provider = req.provider.lower().strip()
    if clean_provider not in ["local", "cloud"]:
        raise HTTPException(status_code=400, detail="Provider must be 'local' or 'cloud'.")
    _CURRENT_MODEL_MODE = clean_provider
    return {
        "status": "success",
        "provider": _CURRENT_MODEL_MODE,
        "message": f"Active model provider updated to {_CURRENT_MODEL_MODE.upper()}"
    }


class RenameSessionRequest(BaseModel):
    title: str


@app.get("/api/history", dependencies=[Depends(verify_moka_token)])
async def get_chat_history_endpoint():
    """
    Returns all saved chat sessions and messages stored in the database.
    """
    sessions = chat_history_db.get_all_sessions()
    return {
        "status": "success",
        "sessions": sessions,
        "storage": "postgres" if chat_history_db.use_postgres else "sqlite"
    }


@app.get("/api/history/{session_id}", dependencies=[Depends(verify_moka_token)])
async def get_session_history_endpoint(session_id: str):
    session = chat_history_db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "success", "session": session}


@app.post("/api/history", dependencies=[Depends(verify_moka_token)])
async def upsert_chat_history_endpoint(session: dict):
    success = chat_history_db.upsert_session(session)
    return {"status": "success" if success else "failed"}


@app.patch("/api/history/{session_id}", dependencies=[Depends(verify_moka_token)])
async def rename_session_history_endpoint(session_id: str, req: RenameSessionRequest):
    success = chat_history_db.rename_session(session_id, req.title)
    return {"status": "success" if success else "failed"}


@app.delete("/api/history/{session_id}", dependencies=[Depends(verify_moka_token)])
async def delete_session_history_endpoint(session_id: str):
    success = chat_history_db.delete_session(session_id)
    return {"status": "success" if success else "failed"}


@app.delete("/api/history", dependencies=[Depends(verify_moka_token)])
async def clear_all_history_endpoint():
    success = chat_history_db.clear_all_sessions()
    return {"status": "success" if success else "failed"}


@app.post("/api/history/sync-langsmith", dependencies=[Depends(verify_moka_token)])
async def sync_langsmith_history_endpoint():
    """
    Fetches historical conversation runs logged to LangSmith and stores them in the database.
    """
    count = chat_history_db.sync_from_langsmith(limit=50)
    sessions = chat_history_db.get_all_sessions()
    return {
        "status": "success",
        "synced_count": count,
        "sessions": sessions
    }


@app.post("/api/chat", dependencies=[Depends(verify_moka_token)])
async def chat_endpoint(req: ChatRequest):
    """
    Direct endpoint mapping user chat prompts to the cognitive layer.
    Automatically persists conversations to PostgreSQL / SQLite.
    """
    try:
        active_provider = (req.provider or _CURRENT_MODEL_MODE).lower().strip()
        
        # 1. Immediately persist user message to database
        chat_history_db.add_message(
            session_id=req.session_id,
            sender="user",
            text=req.message,
            model_mode=active_provider
        )

        # 2. Process cognitive response
        response_text = await process_user_intent(
            req.message,
            session_id=req.session_id,
            mute=True,
            provider=active_provider,
            rag_only=req.rag_only,
            document_namespace=req.document_namespace,
        )

        # 3. Check if cognitive router paused on a Human-In-The-Loop interrupt
        if isinstance(response_text, dict) and response_text.get("__interrupt__"):
            return {
                "status": "interrupt",
                "interrupt": response_text.get("payload", {}),
                "session_id": req.session_id,
                "provider": active_provider
            }

        # 4. Persist AI response to database
        if response_text:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=str(response_text),
                model_mode=active_provider
            )

        if not req.mute and response_text:
            from actions.physical.speak import respond
            asyncio.create_task(respond(str(response_text), mute=False))

        return {
            "status": "success",
            "response": response_text,
            "provider": active_provider
        }
    except Exception as e:
        print(f"[Web API Error] Failed to process message: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred in the cognitive layer: {str(e)}"
        )

from fastapi.responses import StreamingResponse
import json

@app.post("/api/chat/stream", dependencies=[Depends(verify_moka_token)])
async def chat_stream_endpoint(req: ChatRequest):
    """
    Direct SSE streaming endpoint pushing tokens token-by-token in real time.
    Automatically saves full stream to the database.
    """
    from core.routing.brain import stream_user_intent
    active_provider = (req.provider or _CURRENT_MODEL_MODE).lower().strip()

    # 1. Persist user message to database
    chat_history_db.add_message(
        session_id=req.session_id,
        sender="user",
        text=req.message,
        model_mode=active_provider
    )

    async def stream_and_record():
        accumulated_chunks = []
        async for chunk in stream_user_intent(
            req.message,
            session_id=req.session_id,
            mute=req.mute,
            provider=active_provider,
            rag_only=req.rag_only,
            document_namespace=req.document_namespace,
        ):
            if chunk.startswith("data: ") and not chunk.startswith("data: [DONE]"):
                try:
                    payload = json.loads(chunk[6:].strip())
                    if "token" in payload:
                        accumulated_chunks.append(payload["token"])
                except Exception:
                    pass
            yield chunk

        # 2. Persist complete streamed AI response to database
        full_reply = "".join(accumulated_chunks).strip()
        if full_reply:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=full_reply,
                model_mode=active_provider
            )

    return StreamingResponse(
        stream_and_record(),
        media_type="text/event-stream"
    )


@app.post("/api/chat/resume", dependencies=[Depends(verify_moka_token)])
async def chat_resume_endpoint(req: ResumeChatRequest):
    """
    Resumes an interrupted LangGraph session with the user's approval response.
    """
    try:
        active_provider = (req.provider or _CURRENT_MODEL_MODE).lower().strip()
        resume_payload = {
            "approved": req.approved,
            "modified_args": req.modified_args
        }

        result = await resume_user_intent(
            resume_value=resume_payload,
            session_id=req.session_id,
            mute=req.mute
        )

        if isinstance(result, dict) and result.get("__interrupt__"):
            return {
                "status": "interrupt",
                "interrupt": result.get("payload", {}),
                "session_id": req.session_id,
                "provider": active_provider
            }

        # Persist resumed AI response to database
        if result:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=str(result),
                model_mode=active_provider
            )

        return {
            "status": "success",
            "response": result,
            "provider": active_provider
        }
    except Exception as e:
        print(f"[Web API Error] Failed to resume chat: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while resuming the cognitive layer: {str(e)}"
        )


@app.post("/api/chat/resume/stream", dependencies=[Depends(verify_moka_token)])
async def chat_resume_stream_endpoint(req: ResumeChatRequest):
    """
    Resumes an interrupted LangGraph session and streams completion tokens via SSE.
    """
    active_provider = (req.provider or _CURRENT_MODEL_MODE).lower().strip()
    resume_payload = {
        "approved": req.approved,
        "modified_args": req.modified_args
    }

    async def stream_and_record():
        accumulated_chunks = []
        async for chunk in stream_resume_user_intent(
            resume_value=resume_payload,
            session_id=req.session_id,
            mute=req.mute,
            provider=active_provider
        ):
            if chunk.startswith("data: ") and not chunk.startswith("data: [DONE]"):
                try:
                    payload = json.loads(chunk[6:].strip())
                    if "token" in payload:
                        accumulated_chunks.append(payload["token"])
                except Exception:
                    pass
            yield chunk

        full_reply = "".join(accumulated_chunks).strip()
        if full_reply:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=full_reply,
                model_mode=active_provider
            )

    return StreamingResponse(
        stream_and_record(),
        media_type="text/event-stream"
    )


@app.get("/api/mcp/status", dependencies=[Depends(verify_moka_token)])
async def get_mcp_status_endpoint():
    """
    Returns telemetry for active MCP servers, registered dormant stubs, and total tools.
    """
    return {
        "status": "success",
        "telemetry": mcp_manager.get_status()
    }


@app.post("/api/mcp/register", dependencies=[Depends(verify_moka_token)])
async def register_mcp_server_endpoint(req: MCPRegisterRequest):
    """
    Hot-registers a new external MCP server configuration into the live manifest and FAISS index.
    """
    try:
        catalog_path = mcp_manager._catalog_path
        catalog_data = {"catalog_version": "1.0.0", "servers": {}}
        if os.path.exists(catalog_path):
            with open(catalog_path, "r", encoding="utf-8") as f:
                catalog_data = json.load(f)

        servers = catalog_data.setdefault("servers", {})
        servers[req.pack_id] = {
            "pack_id": req.pack_id,
            "display_name": req.display_name,
            "description": req.description,
            "transport": "stdio",
            "command": req.command,
            "args": req.args,
            "env_vars": req.env_vars,
            "default_destructive_tools": req.default_destructive_tools,
            "destructive_regex": req.destructive_regex or "^(create_|delete_|update_|write_)"
        }

        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(catalog_data, f, indent=2)

        # Register dormant stub into active vector registry
        tool_rag_registry.register_tool_schema(
            name=req.pack_id,
            description=req.description,
            source_type="mcp_dormant",
            server_pack_id=req.pack_id,
            input_schema={},
            is_mutating=False
        )
        tool_rag_registry.build_index()

        return {
            "status": "success",
            "message": f"MCP server '{req.display_name}' registered successfully as dormant capability.",
            "pack_id": req.pack_id
        }
    except Exception as e:
        print(f"[Web API Error] Failed to register MCP server: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/mcp/disconnect", dependencies=[Depends(verify_moka_token)])
async def disconnect_mcp_server_endpoint(req: MCPDisconnectRequest):
    """
    Disconnects an active MCP server process, terminates its stdio session,
    removes its tools from the FAISS vector index, and re-instates the dormant stub.
    """
    try:
        success = mcp_manager.disconnect_server_sync(req.pack_id)
        if not success:
            return {
                "status": "not_found",
                "message": f"Server '{req.pack_id}' was not actively connected."
            }
        return {
            "status": "success",
            "message": f"MCP server '{req.pack_id}' disconnected successfully and its tools were retired.",
            "pack_id": req.pack_id
        }
    except Exception as e:
        print(f"[Web API Error] Failed to disconnect MCP server: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/mcp/connect", dependencies=[Depends(verify_moka_token)])
async def connect_mcp_server_endpoint(req: MCPConnectRequest):
    """
    Manually activates and connects an MCP server from the catalog.
    """
    try:
        res = mcp_manager.connect_server_sync(req.pack_id)
        return {
            "status": "success",
            "message": f"MCP server '{req.pack_id}' connected successfully.",
            "data": res
        }
    except Exception as e:
        print(f"[Web API Error] Failed to connect MCP server: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/mute", dependencies=[Depends(verify_moka_token)])
async def mute_endpoint():
    """
    Instantly halts any ongoing speech playback on the speaker.
    """
    try:
        from actions.physical.speak import speaker
        speaker.interrupt()
        return {"status": "success", "message": "Speech interrupted successfully."}
    except Exception as e:
        print(f"[Web API Error] Failed to interrupt speech: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while interrupting speech: {str(e)}"
        )


# ---------------------------------------------------------
# Semantic ETL & Grounded Document RAG Microservice Endpoints
# ---------------------------------------------------------

ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}
MAX_DOCUMENT_UPLOAD_MB = int(os.getenv("MAX_DOCUMENT_UPLOAD_MB", "50"))


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Reads an UploadFile in chunks while enforcing a hard size limit."""
    chunks = []
    total = 0
    chunk_size = 1024 * 1024  # 1 MiB
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {MAX_DOCUMENT_UPLOAD_MB} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@app.post("/api/documents/upload", dependencies=[Depends(verify_moka_token)])
async def upload_document_endpoint(
    file: UploadFile = File(...),
    namespace: str = Form("documents")
):
    """
    Directly submits an uploaded PDF/DOCX/TXT/MD file to the Semantic ETL Pipeline
    background ingestion worker. Returns HTTP 202 tracking info with job_id.
    """
    from actions.digital.semantic_etl_client import SemanticETLError, async_upload_document_bytes

    safe_filename = os.path.basename((file.filename or "").strip())
    if not safe_filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a valid filename.")

    ext = os.path.splitext(safe_filename)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))}.",
        )

    max_bytes = MAX_DOCUMENT_UPLOAD_MB * 1024 * 1024
    content = await _read_bounded_upload(file, max_bytes)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    clean_namespace = (namespace or "documents").strip() or "documents"
    try:
        res = await async_upload_document_bytes(
            content,
            safe_filename,
            namespace=clean_namespace,
            content_type=file.content_type,
        )
        if isinstance(res, dict) and res.get("status") == "error":
            raise HTTPException(status_code=502, detail=res.get("message") or "Document upload failed.")
        resp_status = status.HTTP_202_ACCEPTED if isinstance(res, dict) and res.get("job_id") else status.HTTP_200_OK
        return JSONResponse(status_code=resp_status, content=res)
    except HTTPException:
        raise
    except SemanticETLError as e:
        print(f"[Web API Error] Document upload relay failed ({e.status_code}): {e.detail}")
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    except Exception as e:
        print(f"[Web API Error] Document upload relay failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents/jobs/{job_id}", dependencies=[Depends(verify_moka_token)])
async def get_document_job_status_endpoint(job_id: str):
    """
    Queries real-time ingestion status and progress for a document job.
    """
    from actions.digital.semantic_etl_client import SemanticETLError, async_get_job_status
    try:
        res = await async_get_job_status(job_id)
        if isinstance(res, dict) and res.get("status") == "error":
            raise HTTPException(status_code=502, detail=res.get("message") or "Job status query failed.")
        return res
    except HTTPException:
        raise
    except SemanticETLError as e:
        print(f"[Web API Error] Job status query failed ({e.status_code}): {e.detail}")
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    except Exception as e:
        print(f"[Web API Error] Job status query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/documents/health", dependencies=[Depends(verify_moka_token)])
async def get_document_rag_health_endpoint():
    """
    Checks operational health and connection state of the Semantic ETL microservice.
    """
    from actions.digital.semantic_etl_client import async_get_health_status
    return await async_get_health_status()


# Mount Cozmo Autonomous Vision & Mission Control API
try:
    from core.modes.cozmo_api import cozmo_router, cozmo_ws_router
    app.include_router(cozmo_router)
    app.include_router(cozmo_ws_router)
    print("[Web API] Mounted Cozmo Autonomous Vision & Telemetry endpoints (/api/cozmo & /ws/cozmo).")
except Exception as e:
    print(f"[Web API Warning] Could not mount Cozmo endpoints: {e}")

# Mount Frontend Static SPA (Single Page Application for unified production container)
FRONTEND_DIST = os.getenv("FRONTEND_DIST_DIR", os.path.join(WORKSPACE_DIR, "frontend", "dist"))
if os.path.isdir(FRONTEND_DIST):
    from fastapi.staticfiles import StaticFiles
    from starlette.responses import FileResponse

    assets_dir = os.path.join(FRONTEND_DIST, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    models_dir = os.path.join(FRONTEND_DIST, "models")
    if os.path.isdir(models_dir):
        app.mount("/models", StaticFiles(directory=models_dir), name="models")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Do not intercept API or WebSocket routes
        if full_path.startswith("api/") or full_path.startswith("ws/"):
            raise HTTPException(status_code=404, detail="Endpoint not found")

        if full_path:
            dist_root = os.path.realpath(FRONTEND_DIST)
            target_file = os.path.realpath(os.path.join(dist_root, full_path))
            if os.path.commonpath([dist_root, target_file]) != dist_root:
                raise HTTPException(status_code=403, detail="Access denied")
            if os.path.isfile(target_file):
                return FileResponse(target_file)

        index_file = os.path.join(FRONTEND_DIST, "index.html")
        if os.path.isfile(index_file):
            return FileResponse(index_file)

        return {"status": "ok", "message": "MoKa AI Backend running."}

    print(f"[Web API] Mounted frontend Single Page Application (SPA) from: {FRONTEND_DIST}")

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    print(f"Launching MoKa Web API server on http://0.0.0.0:{port}...")
    uvicorn.run(app, host="0.0.0.0", port=port)



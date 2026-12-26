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

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from core.modes.lifespan import lifespan
from core.modes.routes.chat import router as chat_router
from core.modes.routes.documents import router as documents_router
from core.modes.routes.health import router as health_router
from core.modes.routes.history import router as history_router
from core.modes.routes.mcp import router as mcp_router

app = FastAPI(
    title="MoKa Web API",
    description="Dedicated connection bridge for MoKa's cognitive layer, enabling chat interface access offline.",
    version="1.0.0",
    lifespan=lifespan,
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

# Mount modular API routers
app.include_router(health_router)
app.include_router(history_router)
app.include_router(chat_router)
app.include_router(mcp_router)
app.include_router(documents_router)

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

"""Health check, local token retrieval, and model provider mode routes."""

import os

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from core.modes.security import get_client_ip, is_local_request, verify_moka_token
from core.modes.state import get_model_mode, set_model_mode

router = APIRouter()


class ModelModeRequest(BaseModel):
    provider: str


@router.get("/api/token/local")
async def get_local_token(request: Request):
    """
    Returns the configured MoKa Admin Token if visited from localhost (127.0.0.1 or ::1) or local Docker.
    """
    client_ip = get_client_ip(request)
    if is_local_request(client_ip):
        expected_token = os.getenv("MOKA_ADMIN_TOKEN")
        if expected_token:
            return {"token": expected_token}
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MoKa Admin Token is unconfigured.",
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Forbidden: Auto-retrieval of token is only allowed from localhost.",
    )


@router.get("/health")
@router.get("/api/health")
async def health_endpoint():
    """
    Simple health check endpoint to verify connectivity to the cognitive layer.
    """
    return {"status": "success", "connected": True}


@router.get("/api/model-mode", dependencies=[Depends(verify_moka_token)])
async def get_model_mode_endpoint():
    return {
        "status": "success",
        "provider": get_model_mode(),
        "cloud_model": os.getenv("AZURE_MODEL_NAME", "Phi-4-mini-instruct"),
        "local_chat_model": os.getenv("CHAT_LLM_MODEL", "qwen2.5:3b"),
        "local_agent_model": os.getenv("CALENDAR_LLM_MODEL", "qwen3.5:4b"),
    }


@router.post("/api/model-mode", dependencies=[Depends(verify_moka_token)])
async def set_model_mode_endpoint(req: ModelModeRequest):
    try:
        provider = set_model_mode(req.provider)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    return {
        "status": "success",
        "provider": provider,
        "message": f"Active model provider updated to {provider.upper()}",
    }

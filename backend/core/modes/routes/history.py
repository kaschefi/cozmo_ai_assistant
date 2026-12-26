"""Chat history persistence and LangSmith sync routes."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core.modes.security import verify_moka_token
from schemas.chat_history_db import chat_history_db

router = APIRouter(prefix="/api/history", dependencies=[Depends(verify_moka_token)])


class RenameSessionRequest(BaseModel):
    title: str


@router.get("")
async def get_chat_history_endpoint():
    """
    Returns all saved chat sessions and messages stored in the database.
    """
    sessions = chat_history_db.get_all_sessions()
    return {
        "status": "success",
        "sessions": sessions,
        "storage": "postgres" if chat_history_db.use_postgres else "sqlite",
    }


@router.get("/{session_id}")
async def get_session_history_endpoint(session_id: str):
    session = chat_history_db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "success", "session": session}


@router.post("")
async def upsert_chat_history_endpoint(session: dict):
    success = chat_history_db.upsert_session(session)
    return {"status": "success" if success else "failed"}


@router.patch("/{session_id}")
async def rename_session_history_endpoint(session_id: str, req: RenameSessionRequest):
    success = chat_history_db.rename_session(session_id, req.title)
    return {"status": "success" if success else "failed"}


@router.delete("/{session_id}")
async def delete_session_history_endpoint(session_id: str):
    success = chat_history_db.delete_session(session_id)
    return {"status": "success" if success else "failed"}


@router.delete("")
async def clear_all_history_endpoint():
    success = chat_history_db.clear_all_sessions()
    return {"status": "success" if success else "failed"}


@router.post("/sync-langsmith")
async def sync_langsmith_history_endpoint():
    """
    Fetches historical conversation runs logged to LangSmith and stores them in the database.
    """
    count = chat_history_db.sync_from_langsmith(limit=50)
    sessions = chat_history_db.get_all_sessions()
    return {
        "status": "success",
        "synced_count": count,
        "sessions": sessions,
    }

"""Chat, SSE streaming, HITL resume, and speech mute routes."""

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from core.modes.security import verify_moka_token
from core.modes.state import get_model_mode
from core.routing.brain import (
    process_user_intent,
    resume_user_intent,
    stream_resume_user_intent,
    stream_user_intent,
)
from schemas.chat_history_db import chat_history_db
from schemas.request_models import ChatRequest, ResumeChatRequest

router = APIRouter(dependencies=[Depends(verify_moka_token)])


def _extract_stream_token(chunk: str) -> str:
    """Extracts a token string from an SSE `data: {...}` chunk, if present."""
    if chunk.startswith("data: ") and not chunk.startswith("data: [DONE]"):
        try:
            payload = json.loads(chunk[6:].strip())
            if "token" in payload:
                return payload["token"]
        except Exception:
            pass
    return ""


@router.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    """
    Direct endpoint mapping user chat prompts to the cognitive layer.
    Automatically persists conversations to PostgreSQL / SQLite.
    """
    try:
        active_provider = (req.provider or get_model_mode()).lower().strip()

        # 1. Immediately persist user message to database
        chat_history_db.add_message(
            session_id=req.session_id,
            sender="user",
            text=req.message,
            model_mode=active_provider,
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
                "provider": active_provider,
            }

        # 4. Persist AI response to database
        if response_text:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=str(response_text),
                model_mode=active_provider,
            )

        if not req.mute and response_text:
            from actions.physical.speak import respond
            asyncio.create_task(respond(str(response_text), mute=False))

        return {
            "status": "success",
            "response": response_text,
            "provider": active_provider,
        }
    except Exception as e:
        print(f"[Web API Error] Failed to process message: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred in the cognitive layer: {str(e)}",
        )


@router.post("/api/chat/stream")
async def chat_stream_endpoint(req: ChatRequest):
    """
    Direct SSE streaming endpoint pushing tokens token-by-token in real time.
    Automatically saves full stream to the database.
    """
    active_provider = (req.provider or get_model_mode()).lower().strip()

    # 1. Persist user message to database
    chat_history_db.add_message(
        session_id=req.session_id,
        sender="user",
        text=req.message,
        model_mode=active_provider,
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
            token = _extract_stream_token(chunk)
            if token:
                accumulated_chunks.append(token)
            yield chunk

        # 2. Persist complete streamed AI response to database
        full_reply = "".join(accumulated_chunks).strip()
        if full_reply:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=full_reply,
                model_mode=active_provider,
            )

    return StreamingResponse(stream_and_record(), media_type="text/event-stream")


@router.post("/api/chat/resume")
async def chat_resume_endpoint(req: ResumeChatRequest):
    """
    Resumes an interrupted LangGraph session with the user's approval response.
    """
    try:
        active_provider = (req.provider or get_model_mode()).lower().strip()
        resume_payload = {
            "approved": req.approved,
            "modified_args": req.modified_args,
        }

        result = await resume_user_intent(
            resume_value=resume_payload,
            session_id=req.session_id,
            mute=req.mute,
        )

        if isinstance(result, dict) and result.get("__interrupt__"):
            return {
                "status": "interrupt",
                "interrupt": result.get("payload", {}),
                "session_id": req.session_id,
                "provider": active_provider,
            }

        # Persist resumed AI response to database
        if result:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=str(result),
                model_mode=active_provider,
            )

        return {
            "status": "success",
            "response": result,
            "provider": active_provider,
        }
    except Exception as e:
        print(f"[Web API Error] Failed to resume chat: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while resuming the cognitive layer: {str(e)}",
        )


@router.post("/api/chat/resume/stream")
async def chat_resume_stream_endpoint(req: ResumeChatRequest):
    """
    Resumes an interrupted LangGraph session and streams completion tokens via SSE.
    """
    active_provider = (req.provider or get_model_mode()).lower().strip()
    resume_payload = {
        "approved": req.approved,
        "modified_args": req.modified_args,
    }

    async def stream_and_record():
        accumulated_chunks = []
        async for chunk in stream_resume_user_intent(
            resume_value=resume_payload,
            session_id=req.session_id,
            mute=req.mute,
            provider=active_provider,
        ):
            token = _extract_stream_token(chunk)
            if token:
                accumulated_chunks.append(token)
            yield chunk

        full_reply = "".join(accumulated_chunks).strip()
        if full_reply:
            chat_history_db.add_message(
                session_id=req.session_id,
                sender="moka",
                text=full_reply,
                model_mode=active_provider,
            )

    return StreamingResponse(stream_and_record(), media_type="text/event-stream")


@router.post("/api/mute")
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
            detail=f"An error occurred while interrupting speech: {str(e)}",
        )

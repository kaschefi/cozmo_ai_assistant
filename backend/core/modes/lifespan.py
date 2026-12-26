"""FastAPI lifespan management and non-blocking model pre-warming."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from schemas.chat_history_db import chat_history_db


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

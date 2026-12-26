"""Dynamic MCP server discovery, registration, and lifecycle routes."""

import json
import os

from fastapi import APIRouter, Depends, HTTPException

from core.modes.security import verify_moka_token
from core.routing.layer2.mcp_manager import mcp_manager
from core.routing.layer2.tool_vector_db import tool_rag_registry
from schemas.request_models import (
    MCPConnectRequest,
    MCPDisconnectRequest,
    MCPRegisterRequest,
)

router = APIRouter(prefix="/api/mcp", dependencies=[Depends(verify_moka_token)])


@router.get("/status")
async def get_mcp_status_endpoint():
    """
    Returns telemetry for active MCP servers, registered dormant stubs, and total tools.
    """
    return {
        "status": "success",
        "telemetry": mcp_manager.get_status(),
    }


@router.post("/register")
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
            "destructive_regex": req.destructive_regex or "^(create_|delete_|update_|write_)",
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
            is_mutating=False,
        )
        tool_rag_registry.build_index()

        return {
            "status": "success",
            "message": f"MCP server '{req.display_name}' registered successfully as dormant capability.",
            "pack_id": req.pack_id,
        }
    except Exception as e:
        print(f"[Web API Error] Failed to register MCP server: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/disconnect")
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
                "message": f"Server '{req.pack_id}' was not actively connected.",
            }
        return {
            "status": "success",
            "message": f"MCP server '{req.pack_id}' disconnected successfully and its tools were retired.",
            "pack_id": req.pack_id,
        }
    except Exception as e:
        print(f"[Web API Error] Failed to disconnect MCP server: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/connect")
async def connect_mcp_server_endpoint(req: MCPConnectRequest):
    """
    Manually activates and connects an MCP server from the catalog.
    """
    try:
        res = mcp_manager.connect_server_sync(req.pack_id)
        return {
            "status": "success",
            "message": f"MCP server '{req.pack_id}' connected successfully.",
            "data": res,
        }
    except Exception as e:
        print(f"[Web API Error] Failed to connect MCP server: {e}")
        raise HTTPException(status_code=500, detail=str(e))

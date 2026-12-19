"""Shared workspace path resolvers and small routing utilities."""

from __future__ import annotations

import os
from typing import Any, Optional, Tuple


def get_backend_dir() -> str:
    """Returns the absolute path to the `backend/` directory."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_project_root() -> str:
    """Returns the absolute path to MoKa's root workspace directory."""
    cur = os.path.abspath(os.path.dirname(__file__))
    for _ in range(6):
        if os.path.exists(os.path.join(cur, "backend")) and (
            os.path.exists(os.path.join(cur, "frontend")) or os.path.exists(os.path.join(cur, ".git"))
        ):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.path.abspath(os.getcwd())


def get_mcp_catalog_path() -> str:
    """Returns the absolute path to `backend/data/mcp_catalog.json`."""
    return os.path.join(get_backend_dir(), "data", "mcp_catalog.json")


def parse_hitl_decision(decision: Any) -> Tuple[bool, Optional[dict]]:
    """Normalizes a LangGraph HITL resume payload to `(approved, modified_args)`."""
    if isinstance(decision, dict):
        return bool(decision.get("approved")), decision.get("modified_args")
    if isinstance(decision, bool):
        return decision, None
    if isinstance(decision, str):
        return decision.strip().lower() in ("yes", "y", "true", "approve", "1"), None
    return False, None

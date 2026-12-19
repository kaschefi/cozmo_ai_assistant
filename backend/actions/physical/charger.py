"""Thin compatibility wrapper for `dock_with_charger`.

Legacy HSV/OpenCV docking loop has been retired in favor of
`autonomous_cozmo.motion.visual_servoing.visual_servoing_controller`.
"""

from __future__ import annotations

from typing import Any, Dict

from core.hardware.connection import cozmo_manager
from core.routing.layer1.registry import reflex_registry
from core.routing.layer2.tool_vector_db import tool_rag_registry

tool_rag_registry.register_tool_schema(
    name="dock_with_charger",
    description="Commands the Cozmo robot to return home to its charging station, find the charger, recharge its battery, or dock itself.",
)


@reflex_registry.reflex(
    "dock_with_charger",
    [
        "robot go to sleep",
        "cozmo go to sleep",
        "go to your charger",
        "dock yourself",
        "your battery is low",
        "return to base",
        "find the charger",
        "return to your charging dock",
        "find the charger and dock yourself",
        "head back to base",
        "dock with charger",
    ],
    score_threshold=0.82,
)
async def dock_with_charger() -> Dict[str, Any]:
    """Delegate docking to the closed-loop visual servoing controller."""
    cli = cozmo_manager.get_robot()
    if not cli:
        return {"error": "Robot not connected"}

    from autonomous_cozmo.motion.pose_tracker import pose_tracker
    from autonomous_cozmo.motion.visual_servoing import visual_servoing_controller

    success = await visual_servoing_controller.execute_docking(
        cli=cli,
        get_detections=lambda: [],
        get_robot_pose=pose_tracker.get_effective_pose,
        set_robot_pose=lambda x, y, th: pose_tracker.update_pose(x, y, th),
        set_state_info=lambda state, msg: None,
        is_active=lambda: True,
        get_camera_frame=lambda: getattr(cozmo_manager, "latest_camera_image", None),
    )
    return {"status": "docked" if success else "failed", "success": bool(success)}

# backend/test/routers/benchmark_dataset/tools_30.py
"""Benchmark Test Dataset for 30 Tools Router Evaluation (filtered view of `tools_100`)."""

from typing import Dict, List

from .tools_100 import BENCHMARK_TEST_CASES as _ALL_CASES

ROUTES_30 = frozenset({
    "activate_light_scene", "arc_sweep", "calendar_node", "code_executor_node",
    "dock_with_charger", "get_date", "get_indoor_temperature", "lights_off",
    "lights_on", "lock_door", "move_backward", "move_forward", "none",
    "set_light_brightness", "set_light_color", "set_thermostat", "setup_coding",
    "setup_gaming", "setup_study", "spotify_play_playlist", "stop_movement",
    "tell_time", "todolist_node", "turn_around", "turn_left",
    "turn_off_smart_plug", "turn_on_smart_plug", "turn_right", "weather_node",
    "web_search_node", "youtube_play_video",
})

BENCHMARK_TEST_CASES: List[Dict[str, str]] = [
    case for case in _ALL_CASES if case["expected_route"] in ROUTES_30
]

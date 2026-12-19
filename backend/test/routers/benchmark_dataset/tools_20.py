# backend/test/routers/benchmark_dataset/tools_20.py
"""Benchmark Test Dataset for 20 Tools Router Evaluation (filtered view of `tools_100`)."""

from typing import Dict, List

from .tools_100 import BENCHMARK_TEST_CASES as _ALL_CASES

ROUTES_20 = frozenset({
    "arc_sweep", "calendar_node", "code_executor_node", "dock_with_charger",
    "get_date", "move_backward", "move_forward", "none", "setup_coding",
    "setup_gaming", "setup_study", "spotify_play_playlist", "stop_movement",
    "tell_time", "todolist_node", "turn_around", "turn_left", "turn_right",
    "weather_node", "web_search_node", "youtube_play_video",
})

BENCHMARK_TEST_CASES: List[Dict[str, str]] = [
    case for case in _ALL_CASES if case["expected_route"] in ROUTES_20
]

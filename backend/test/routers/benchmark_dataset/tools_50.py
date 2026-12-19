# backend/test/routers/benchmark_dataset/tools_50.py
"""Benchmark Test Dataset for 50 Tools Router Evaluation (filtered view of `tools_100`)."""

from typing import Dict, List

from .tools_100 import BENCHMARK_TEST_CASES as _ALL_CASES

ROUTES_50 = frozenset({
    "activate_light_scene", "adjust_screen_brightness", "arc_sweep",
    "calendar_node", "cancel_alarm", "code_executor_node", "contacts_node",
    "create_reminder", "dock_with_charger", "get_date", "get_indoor_temperature",
    "gmail_node", "lights_off", "lights_on", "lock_door", "lock_screen",
    "maps_directions_node", "move_backward", "move_forward", "mute_system_audio",
    "none", "open_application", "put_computer_to_sleep", "set_alarm",
    "set_light_brightness", "set_light_color", "set_system_volume",
    "set_thermostat", "set_timer", "setup_coding", "setup_gaming",
    "setup_meeting", "setup_study", "shutdown_computer", "spotify_play_playlist",
    "start_pomodoro", "stop_movement", "summarizer_node", "take_screenshot",
    "tell_time", "todolist_node", "toggle_dark_mode", "translation_node",
    "turn_around", "turn_left", "turn_off_smart_plug", "turn_on_smart_plug",
    "turn_right", "weather_node", "web_search_node", "youtube_play_video",
})

BENCHMARK_TEST_CASES: List[Dict[str, str]] = [
    case for case in _ALL_CASES if case["expected_route"] in ROUTES_50
]

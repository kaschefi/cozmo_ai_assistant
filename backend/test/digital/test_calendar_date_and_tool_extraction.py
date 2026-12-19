"""Focused regression tests for Calendar Agent date context & cloud tool-call extraction."""

import datetime
import os
import sys
import unittest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


class TestCalendarDateAndToolExtraction(unittest.TestCase):
    def _load_helpers(self):
        cal_path = os.path.join(BACKEND_DIR, "actions", "digital", "langgraph", "calendar_agent.py")
        with open(cal_path, "r", encoding="utf-8") as f:
            src = f.read()
        ns = {"datetime": datetime, "Optional": __import__("typing").Optional, "List": __import__("typing").List, "Dict": __import__("typing").Dict, "Any": __import__("typing").Any}
        start = src.index("_WEEKDAY_NAMES =")
        end = src.index("\n\ndef call_agent(", start)
        exec(src[start:end], ns)
        return ns["_build_date_context"], ns["_resolve_target_date_str"], ns["_extract_tool_calls_from_text"]

    def test_date_context_includes_exact_weekday_and_upcoming_monday(self):
        build_ctx, _, _ = self._load_helpers()
        saturday = datetime.datetime(2026, 12, 19, 20, 42)
        ctx = build_ctx(saturday)
        self.assertIn("Saturday, December 19, 2026", ctx)
        self.assertIn("- Tomorrow (Sunday): 2026-12-20", ctx)
        self.assertIn("- Monday: 2026-12-21", ctx)

    def test_resolve_upcoming_monday_from_saturday(self):
        _, resolve_date, _ = self._load_helpers()
        saturday = datetime.datetime(2026, 12, 19, 20, 42)
        self.assertEqual(resolve_date("what is my plan for the upcoming monday", saturday), "2026-12-21")
        self.assertEqual(resolve_date("what is on my schedule tomorrow?", saturday), "2026-12-20")
        self.assertEqual(resolve_date("what is my plan for next saturday?", saturday), "2026-12-26")

    def test_filler_reply_triggers_monday_tool_call_and_skips_after_tool_message(self):
        _, _, extract = self._load_helpers()
        saturday = datetime.datetime(2026, 12, 19, 20, 42)
        filler = "Please hold on a moment while I check your schedule for the upcoming Monday, which is December 20, 2026."

        calls = extract(
            filler,
            allow_heuristic_fallback=True,
            user_text="what is my plan for the upcoming monday",
            now=saturday,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["name"], "get_many_events")
        self.assertEqual(calls[0]["args"]["time_min"], "2026-12-21T00:00:00Z")
        self.assertEqual(calls[0]["args"]["time_max"], "2026-12-21T23:59:59Z")

        # After a ToolMessage, heuristic fallback must NOT fire again (prevents infinite loops)
        after_tool = extract(
            "I checked your schedule and you have no events on Monday.",
            allow_heuristic_fallback=False,
            user_text="what is my plan for the upcoming monday",
            now=saturday,
        )
        self.assertEqual(after_tool, [])


if __name__ == "__main__":
    unittest.main()

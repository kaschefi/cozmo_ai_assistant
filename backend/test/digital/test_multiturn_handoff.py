import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from langchain_core.messages import AIMessage, HumanMessage

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from actions.digital.langgraph import calendar_agent, todolist_agent
from core.routing.layer2.heuristics import (
    is_cancel_followup_query,
    should_escape_pending_agent,
)
from core.routing.layer2.nodes.retrieval_nodes import tool_retrieval_node
from core.routing.layer2.nodes.routing_nodes import decide_after_tool_retrieval
from core.routing.layer2.worker_nodes import (
    _get_subagent_history,
    calendar_node,
    todolist_node,
)


class _DummyRegistry:
    def __init__(self, matches):
        self.db = object()
        self._tools_source = [
            SimpleNamespace(metadata={"source_type": "mcp_dormant"})
        ]
        self._matches = matches

    def load_dormant_catalog(self):
        pass

    def build_index(self):
        pass

    def search_relevant_tools(self, query, k=8, distance_threshold=1.15):
        return list(self._matches)


class TestMultiTurnHandoff(unittest.TestCase):
    def test_is_cancel_followup_query(self):
        for q in (
            "cancel",
            "nevermind",
            "Never mind!",
            "nevermind, what's the weather in Paris?",
            "forget it",
            "don't worry about it.",
        ):
            self.assertTrue(is_cancel_followup_query(q), f"Expected cancel for: {q!r}")

        for q in (
            "next monday",
            "the one after christmas from 2 to 3pm with alex",
            "yes",
            "weather in paris",
        ):
            self.assertFalse(is_cancel_followup_query(q), f"Expected non-cancel for: {q!r}")

    def test_should_escape_pending_agent(self):
        # Short elliptical follow-up stays sticky
        self.assertFalse(
            should_escape_pending_agent(
                "next monday",
                "calendar_node",
                [{"name": "get_date", "score": 0.90}],
            )
        )
        # Long legitimate slot answer stays sticky
        self.assertFalse(
            should_escape_pending_agent(
                "the one after christmas from 2 to 3pm with alex in room B",
                "calendar_node",
                [{"name": "calendar_node", "score": 0.40}],
            )
        )
        # Tighter threshold (0.55) keeps borderline 0.58 cross-domain match sticky
        self.assertFalse(
            should_escape_pending_agent(
                "something borderline",
                "calendar_node",
                [{"name": "weather_node", "score": 0.58}],
            )
        )
        # Strong cross-domain match escapes
        self.assertTrue(
            should_escape_pending_agent(
                "weather in paris",
                "calendar_node",
                [{"name": "weather_node", "score": 0.42}],
            )
        )
        # Cancel phrase escapes even with no strong tool match
        self.assertTrue(
            should_escape_pending_agent(
                "nevermind, what's the weather?",
                "calendar_node",
                [],
            )
        )

    def test_decide_after_tool_retrieval_sticky_followup(self):
        self.assertEqual(
            decide_after_tool_retrieval(
                {
                    "rag_only": False,
                    "is_sticky_followup": True,
                    "pending_agent": "calendar_node",
                    "active_tools": [],
                }
            ),
            "execute_tool_node",
        )

    def test_tool_retrieval_node_stays_sticky_and_escapes(self):
        # Stays sticky on "next monday"
        reg_sticky = _DummyRegistry([{"name": "get_date", "score": 0.88}])
        with patch(
            "core.routing.layer2.nodes.retrieval_nodes._get_active_registry",
            return_value=reg_sticky,
        ):
            res = tool_retrieval_node(
                {
                    "messages": [HumanMessage(content="next monday")],
                    "pending_agent": "calendar_node",
                    "pending_turns_left": 1,
                }
            )
        self.assertTrue(res["is_sticky_followup"])
        self.assertEqual(res["next_route"], "calendar_node")
        self.assertEqual(res["pending_turns_left"], 0)
        self.assertEqual(res["active_tools"], [])

        # Escapes on strong cross-domain match and clears pending state
        reg_escape = _DummyRegistry([{"name": "weather_node", "score": 0.40}])
        with patch(
            "core.routing.layer2.nodes.retrieval_nodes._get_active_registry",
            return_value=reg_escape,
        ):
            res = tool_retrieval_node(
                {
                    "messages": [HumanMessage(content="weather in paris")],
                    "pending_agent": "calendar_node",
                    "pending_turns_left": 1,
                }
            )
        self.assertFalse(res["is_sticky_followup"])
        self.assertIsNone(res["pending_agent"])
        self.assertEqual(res["pending_turns_left"], 0)
        self.assertEqual(res["active_tools"][0]["name"], "weather_node")

        # Escapes on cancel phrase and clears pending state for normal routing
        reg_cancel = _DummyRegistry([])
        with patch(
            "core.routing.layer2.nodes.retrieval_nodes._get_active_registry",
            return_value=reg_cancel,
        ):
            res = tool_retrieval_node(
                {
                    "messages": [HumanMessage(content="nevermind")],
                    "pending_agent": "calendar_node",
                    "pending_turns_left": 1,
                }
            )
        self.assertFalse(res["is_sticky_followup"])
        self.assertIsNone(res["pending_agent"])
        self.assertEqual(res["pending_turns_left"], 0)
        self.assertEqual(res["active_tools"], [])

    def test_get_subagent_history_is_bounded(self):
        msgs = [HumanMessage(content=f"m{i}") for i in range(10)]
        hist = _get_subagent_history({"messages": msgs})
        self.assertEqual([m.content for m in hist], [f"m{i}" for i in range(3, 9)])

    def test_ask_user_extraction_and_router_edge(self):
        ask_msg = AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "ask_user",
                    "args": {"question": "Which Monday?", "missing_info": "date"},
                    "id": "call_1",
                    "type": "tool_call",
                }
            ],
        )
        polite_msg = AIMessage(content="It's 20°C in Paris. Any other question?")

        for mod in (calendar_agent, todolist_agent):
            reply, needs_followup = mod._extract_ask_user_reply(ask_msg)
            self.assertEqual(reply, "Which Monday?")
            self.assertTrue(needs_followup)
            self.assertEqual(mod.router_edge({"messages": [ask_msg]}), "__end__")

            reply2, needs_followup2 = mod._extract_ask_user_reply(polite_msg)
            self.assertEqual(reply2, "It's 20°C in Paris. Any other question?")
            self.assertFalse(needs_followup2)

        # Azure Cloud JSON text extraction must preserve ask_user calls
        extracted = calendar_agent._extract_tool_calls_from_text(
            '{"name": "ask_user", "arguments": {"question": "What time should I schedule it?", "missing_info": "start_time"}}',
            allow_heuristic_fallback=False,
        )
        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0]["name"], "ask_user")
        self.assertEqual(extracted[0]["args"]["question"], "What time should I schedule it?")

        # SubagentTurn JSON envelope is respected explicitly (no '?' heuristic)
        turn_need = AIMessage(
            content='{"status": "needs_input", "reply": "Which time works instead?", "missing_slot": "start_time"}'
        )
        reply_n, needs_n = calendar_agent._extract_ask_user_reply(turn_need)
        self.assertEqual(reply_n, "Which time works instead?")
        self.assertTrue(needs_n)

        turn_done = AIMessage(
            content='{"status": "completed", "reply": "It is 20C in Paris. Any other question?"}'
        )
        reply_d, needs_d = calendar_agent._extract_ask_user_reply(turn_done)
        self.assertEqual(reply_d, "It is 20C in Paris. Any other question?")
        self.assertFalse(needs_d)

        # Deterministic Conflict: ToolMessage sets needs_followup=True even without '?'
        from langchain_core.messages import ToolMessage
        conflict_reply = AIMessage(content="You already have Green IT ILV at 16:00. Pick another time.")
        _, needs_conflict = calendar_agent._extract_ask_user_reply(
            conflict_reply,
            [
                HumanMessage(content="monday at 16:00 call it coffee"),
                ToolMessage(content="Conflict: overlaps with Green IT ILV", name="create_event", tool_call_id="c1"),
                conflict_reply,
            ],
        )
        self.assertTrue(needs_conflict)

        # Plain prose ending in '?' without structured signal does NOT trigger sticky handoff
        prose_q = AIMessage(content="Would you like anything else?")
        _, needs_prose = calendar_agent._extract_ask_user_reply(prose_q)
        self.assertFalse(needs_prose)

    def test_create_event_python_overlap_check(self):
        fake_service = MagicMock()
        # Case 1: Overlap detected -> returns Conflict and never calls insert()
        fake_service.events.return_value.list.return_value.execute.return_value = {
            "items": [
                {
                    "summary": "Green IT ILV",
                    "status": "confirmed",
                    "start": {"dateTime": "2026-12-21T15:45:00Z"},
                    "end": {"dateTime": "2026-12-21T17:15:00Z"},
                }
            ]
        }
        with patch.object(calendar_agent, "get_calendar_service", return_value=fake_service):
            res = calendar_agent.create_event.func(
                title="Coffee",
                start_time="2026-12-21T16:00:00Z",
                end_time="2026-12-21T17:00:00Z",
            )
        self.assertTrue(res.startswith("Conflict:"))
        self.assertIn("Green IT ILV", res)
        fake_service.events.return_value.insert.assert_not_called()

        # Case 2: Slot free -> inserts immediately and returns Success
        fake_service.events.return_value.list.return_value.execute.return_value = {"items": []}
        fake_service.events.return_value.insert.return_value.execute.return_value = {"id": "evt_123"}
        with patch.object(calendar_agent, "get_calendar_service", return_value=fake_service):
            res_ok = calendar_agent.create_event.func(
                title="Doomsday",
                start_time="2026-12-21T17:45:00Z",
                end_time="2026-12-21T18:45:00Z",
            )
        self.assertTrue(res_ok.startswith("Success:"))
        fake_service.events.return_value.insert.assert_called_once()

    def test_calendar_and_todolist_nodes_pass_history_and_manage_pending(self):
        state = {
            "messages": [
                HumanMessage(content="what's my plan for monday?"),
                AIMessage(content="Which Monday?"),
                HumanMessage(content="next monday"),
            ],
            "provider": "local",
        }
        mock_cal = MagicMock(return_value={"reply": "Which Monday?", "needs_followup": True})
        with patch("actions.digital.langgraph.calendar_agent.run_calendar_agent", mock_cal):
            out = calendar_node(state)
        self.assertEqual(out["pending_agent"], "calendar_node")
        self.assertEqual(out["pending_turns_left"], 1)
        self.assertFalse(out["is_sticky_followup"])
        self.assertEqual(len(mock_cal.call_args.kwargs["history"]), 2)

        mock_todo = MagicMock(return_value={"reply": "Done! Any other question?", "needs_followup": False})
        with patch("actions.digital.langgraph.todolist_agent.run_todolist_agent", mock_todo):
            out2 = todolist_node(state)
        self.assertIsNone(out2["pending_agent"])
        self.assertEqual(out2["pending_turns_left"], 0)
        self.assertFalse(out2["is_sticky_followup"])
        self.assertEqual(len(mock_todo.call_args.kwargs["history"]), 2)


if __name__ == "__main__":
    unittest.main()

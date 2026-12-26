import json
import os
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure both workspace root and backend directory are in the Python search path
# so that imports resolve correctly when run directly
TEST_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(os.path.dirname(TEST_DIR))
WORKSPACE_DIR = os.path.dirname(BACKEND_DIR)

if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient

from core.modes import state as api_state
from core.modes.web_api import app


class TestWebAPISecurity(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.original_token = os.environ.get("MOKA_ADMIN_TOKEN")

    def tearDown(self):
        if self.original_token is not None:
            os.environ["MOKA_ADMIN_TOKEN"] = self.original_token
        elif "MOKA_ADMIN_TOKEN" in os.environ:
            del os.environ["MOKA_ADMIN_TOKEN"]
        api_state.set_model_mode("local")

    def test_health_endpoints_are_public(self):
        for path in ("/health", "/api/health"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "success", "connected": True})

    def test_token_local_forbidden_for_remote_client(self):
        os.environ["MOKA_ADMIN_TOKEN"] = "test-secret-token"
        response = self.client.get("/api/token/local")
        self.assertEqual(response.status_code, 403)

    @patch("core.modes.routes.health.get_client_ip", return_value="127.0.0.1")
    def test_token_local_returns_token_for_localhost(self, _mock_ip):
        os.environ["MOKA_ADMIN_TOKEN"] = "test-secret-token"
        response = self.client.get("/api/token/local")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"token": "test-secret-token"})

    @patch("core.modes.routes.health.get_client_ip", return_value="127.0.0.1")
    def test_token_local_404_when_unconfigured(self, _mock_ip):
        os.environ.pop("MOKA_ADMIN_TOKEN", None)
        response = self.client.get("/api/token/local")
        self.assertEqual(response.status_code, 404)

    def test_chat_endpoint_forbidden_with_invalid_token(self):
        os.environ["MOKA_ADMIN_TOKEN"] = "test-secret-token"
        response = self.client.post(
            "/api/chat",
            headers={"X-Moka-Token": "wrong-token"},
            json={"message": "hello", "session_id": "test_session"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn("Forbidden", response.json()["detail"])

    def test_chat_endpoint_forbidden_with_missing_token_header(self):
        os.environ["MOKA_ADMIN_TOKEN"] = "test-secret-token"
        response = self.client.post(
            "/api/chat",
            json={"message": "hello", "session_id": "test_session"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn("Forbidden", response.json()["detail"])

    def test_chat_endpoint_rejects_all_when_token_unconfigured(self):
        os.environ.pop("MOKA_ADMIN_TOKEN", None)
        response = self.client.post(
            "/api/chat",
            headers={"X-Moka-Token": "some-token"},
            json={"message": "hello", "session_id": "test_session"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn("unconfigured", response.json()["detail"])

    def test_security_helpers_local_and_docker_bypass(self):
        from core.modes.security import is_local_request

        with patch.dict(os.environ, {"ALLOW_LOCAL_DOCKER_BYPASS": "false"}):
            self.assertTrue(is_local_request("127.0.0.1"))
            self.assertTrue(is_local_request("::1"))
            self.assertFalse(is_local_request("172.18.0.5"))
            self.assertFalse(is_local_request("203.0.113.10"))

        with patch.dict(os.environ, {"ALLOW_LOCAL_DOCKER_BYPASS": "true"}):
            self.assertTrue(is_local_request("172.18.0.5"))
            self.assertTrue(is_local_request("192.168.1.4"))
            self.assertFalse(is_local_request("203.0.113.10"))


class TestWebAPIRoutes(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.original_token = os.environ.get("MOKA_ADMIN_TOKEN")
        os.environ["MOKA_ADMIN_TOKEN"] = "test-secret-token"
        self.headers = {"X-Moka-Token": "test-secret-token"}
        api_state.set_model_mode("local")

    def tearDown(self):
        if self.original_token is not None:
            os.environ["MOKA_ADMIN_TOKEN"] = self.original_token
        elif "MOKA_ADMIN_TOKEN" in os.environ:
            del os.environ["MOKA_ADMIN_TOKEN"]
        api_state.set_model_mode("local")

    # ---- Model Mode ----
    def test_model_mode_get_set_and_validation(self):
        r_get = self.client.get("/api/model-mode", headers=self.headers)
        self.assertEqual(r_get.status_code, 200)
        self.assertEqual(r_get.json()["provider"], "local")
        self.assertIn("cloud_model", r_get.json())

        r_set = self.client.post("/api/model-mode", headers=self.headers, json={"provider": "CLOUD"})
        self.assertEqual(r_set.status_code, 200)
        self.assertEqual(r_set.json()["provider"], "cloud")
        self.assertEqual(api_state.get_model_mode(), "cloud")

        r_bad = self.client.post("/api/model-mode", headers=self.headers, json={"provider": "invalid"})
        self.assertEqual(r_bad.status_code, 400)

    # ---- Chat / Stream / Resume / Mute ----
    @patch("core.modes.routes.chat.chat_history_db")
    @patch("core.modes.routes.chat.process_user_intent", new_callable=AsyncMock)
    def test_chat_endpoint_success_persists_and_uses_active_provider(self, mock_process, mock_db):
        api_state.set_model_mode("cloud")
        mock_process.return_value = "Hello user"

        response = self.client.post(
            "/api/chat",
            headers=self.headers,
            json={"message": "hello", "session_id": "test_session", "mute": True, "provider": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "success", "response": "Hello user", "provider": "cloud"},
        )
        mock_process.assert_called_once_with(
            "hello",
            session_id="test_session",
            mute=True,
            provider="cloud",
            rag_only=False,
            document_namespace=None,
        )
        self.assertEqual(mock_db.add_message.call_count, 2)

    @patch("core.modes.routes.chat.chat_history_db")
    @patch("core.modes.routes.chat.process_user_intent", new_callable=AsyncMock)
    def test_chat_endpoint_returns_interrupt_without_saving_ai_reply(self, mock_process, mock_db):
        mock_process.return_value = {
            "__interrupt__": True,
            "payload": {"interrupt_type": "mutating_tool", "message": "Confirm delete?"},
        }
        response = self.client.post(
            "/api/chat",
            headers=self.headers,
            json={"message": "delete event", "session_id": "s_hitl", "mute": True},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "interrupt")
        self.assertEqual(data["interrupt"]["interrupt_type"], "mutating_tool")
        self.assertEqual(data["session_id"], "s_hitl")
        # Only user message saved while interrupted
        self.assertEqual(mock_db.add_message.call_count, 1)

    @patch("core.modes.routes.chat.chat_history_db")
    @patch("core.modes.routes.chat.stream_user_intent")
    def test_chat_stream_records_concatenated_tokens(self, mock_stream, mock_db):
        async def fake_gen(*args, **kwargs):
            yield 'data: {"token": "Hi "}\n\n'
            yield 'data: {"token": "there"}\n\n'
            yield "data: [DONE]\n\n"

        mock_stream.side_effect = fake_gen

        response = self.client.post(
            "/api/chat/stream",
            headers=self.headers,
            json={"message": "hey", "session_id": "s_stream", "mute": True},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])
        self.assertIn('"Hi "', response.text)
        mock_db.add_message.assert_any_call(
            session_id="s_stream", sender="moka", text="Hi there", model_mode="local"
        )

    @patch("core.modes.routes.chat.chat_history_db")
    @patch("core.modes.routes.chat.resume_user_intent", new_callable=AsyncMock)
    def test_chat_resume_success_and_chained_interrupt(self, mock_resume, mock_db):
        mock_resume.return_value = "Deleted."
        ok = self.client.post(
            "/api/chat/resume",
            headers=self.headers,
            json={"session_id": "s_hitl", "approved": True},
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["status"], "success")
        self.assertEqual(ok.json()["response"], "Deleted.")
        mock_db.add_message.assert_called_once()

        mock_resume.return_value = {"__interrupt__": True, "payload": {"message": "Second approval?"}}
        inter = self.client.post(
            "/api/chat/resume",
            headers=self.headers,
            json={"session_id": "s_hitl", "approved": True},
        )
        self.assertEqual(inter.status_code, 200)
        self.assertEqual(inter.json()["status"], "interrupt")

    @patch("core.modes.routes.chat.chat_history_db")
    @patch("core.modes.routes.chat.stream_resume_user_intent")
    def test_chat_resume_stream_records_reply(self, mock_stream_resume, mock_db):
        async def fake_gen(*args, **kwargs):
            yield 'data: {"token": "Done"}\n\n'
            yield "data: [DONE]\n\n"

        mock_stream_resume.side_effect = fake_gen
        resp = self.client.post(
            "/api/chat/resume/stream",
            headers=self.headers,
            json={"session_id": "s_hitl", "approved": True},
        )
        self.assertEqual(resp.status_code, 200)
        mock_db.add_message.assert_called_once_with(
            session_id="s_hitl", sender="moka", text="Done", model_mode="local"
        )

    @patch("actions.physical.speak.speaker")
    def test_mute_endpoint_interrupts_speaker(self, mock_speaker):
        resp = self.client.post("/api/mute", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "success")
        mock_speaker.interrupt.assert_called_once()

    # ---- History CRUD ----
    @patch("core.modes.routes.history.chat_history_db")
    def test_history_crud_and_sync_routes(self, mock_db):
        mock_db.use_postgres = False
        mock_db.get_all_sessions.return_value = [{"id": "s1", "title": "Intro"}]
        mock_db.get_session.side_effect = lambda sid: {"id": sid} if sid == "s1" else None
        mock_db.upsert_session.return_value = True
        mock_db.rename_session.return_value = True
        mock_db.delete_session.return_value = True
        mock_db.clear_all_sessions.return_value = True
        mock_db.sync_from_langsmith.return_value = 3

        r_list = self.client.get("/api/history", headers=self.headers)
        self.assertEqual(r_list.status_code, 200)
        self.assertEqual(r_list.json()["storage"], "sqlite")

        self.assertEqual(self.client.get("/api/history/s1", headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get("/api/history/missing", headers=self.headers).status_code, 404)
        self.assertEqual(
            self.client.post("/api/history", headers=self.headers, json={"id": "s1"}).json()["status"],
            "success",
        )
        self.assertEqual(
            self.client.patch("/api/history/s1", headers=self.headers, json={"title": "New"}).json()["status"],
            "success",
        )
        self.assertEqual(self.client.delete("/api/history/s1", headers=self.headers).json()["status"], "success")
        self.assertEqual(self.client.delete("/api/history", headers=self.headers).json()["status"], "success")

        r_sync = self.client.post("/api/history/sync-langsmith", headers=self.headers)
        self.assertEqual(r_sync.status_code, 200)
        self.assertEqual(r_sync.json()["synced_count"], 3)

    # ---- MCP lifecycle ----
    @patch("core.modes.routes.mcp.tool_rag_registry")
    @patch("core.modes.routes.mcp.mcp_manager")
    def test_mcp_status_register_connect_disconnect(self, mock_mcp, mock_rag):
        mock_mcp.get_status.return_value = {"active_servers": [], "total_tools": 10}
        self.assertEqual(
            self.client.get("/api/mcp/status", headers=self.headers).json()["telemetry"]["total_tools"],
            10,
        )

        with tempfile.TemporaryDirectory() as tmp:
            catalog_file = os.path.join(tmp, "mcp_catalog.json")
            mock_mcp._catalog_path = catalog_file
            reg = self.client.post(
                "/api/mcp/register",
                headers=self.headers,
                json={
                    "pack_id": "mcp_pack_demo",
                    "display_name": "Demo",
                    "description": "Demo server",
                    "command": "npx",
                    "args": ["-y", "demo"],
                },
            )
            self.assertEqual(reg.status_code, 200)
            self.assertEqual(reg.json()["pack_id"], "mcp_pack_demo")
            with open(catalog_file, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.assertIn("mcp_pack_demo", saved["servers"])
            mock_rag.register_tool_schema.assert_called_once()
            mock_rag.build_index.assert_called_once()

        mock_mcp.connect_server_sync.return_value = {"connected": True}
        conn = self.client.post("/api/mcp/connect", headers=self.headers, json={"pack_id": "mcp_pack_demo"})
        self.assertEqual(conn.status_code, 200)
        self.assertEqual(conn.json()["status"], "success")

        mock_mcp.disconnect_server_sync.return_value = False
        disc_miss = self.client.post(
            "/api/mcp/disconnect", headers=self.headers, json={"pack_id": "mcp_pack_missing"}
        )
        self.assertEqual(disc_miss.status_code, 200)
        self.assertEqual(disc_miss.json()["status"], "not_found")

        mock_mcp.disconnect_server_sync.return_value = True
        disc_ok = self.client.post(
            "/api/mcp/disconnect", headers=self.headers, json={"pack_id": "mcp_pack_demo"}
        )
        self.assertEqual(disc_ok.status_code, 200)
        self.assertEqual(disc_ok.json()["status"], "success")

    # ---- Documents ----
    @patch("actions.digital.semantic_etl_client.async_get_health_status", new_callable=AsyncMock)
    def test_documents_health_endpoint(self, mock_health):
        mock_health.return_value = {"status": "healthy"}
        resp = self.client.get("/api/documents/health", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "healthy"})

    def test_documents_upload_rejects_oversized_file(self):
        with patch("core.modes.routes.documents.MAX_DOCUMENT_UPLOAD_MB", 0):
            resp = self.client.post(
                "/api/documents/upload",
                headers=self.headers,
                files={"file": ("big.txt", b"non-empty", "text/plain")},
            )
            self.assertEqual(resp.status_code, 413)

    # ---- Route integrity check ----
    def test_all_expected_routes_are_mounted(self):
        paths = {route.path for route in app.routes}
        expected = {
            "/health",
            "/api/health",
            "/api/token/local",
            "/api/model-mode",
            "/api/history",
            "/api/history/{session_id}",
            "/api/history/sync-langsmith",
            "/api/chat",
            "/api/chat/stream",
            "/api/chat/resume",
            "/api/chat/resume/stream",
            "/api/mute",
            "/api/mcp/status",
            "/api/mcp/register",
            "/api/mcp/disconnect",
            "/api/mcp/connect",
            "/api/documents/upload",
            "/api/documents/jobs/{job_id}",
            "/api/documents/health",
            "/api/cozmo/status",
        }
        missing = expected - paths
        self.assertEqual(missing, set(), f"Missing routes after refactor: {sorted(missing)}")


if __name__ == "__main__":
    unittest.main()

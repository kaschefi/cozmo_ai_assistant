"""Focused regression tests for Session 5 (Tier 3 — High Risk bugs & security guards)."""

import os
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


class TestSession5SecurityAndBugs(unittest.TestCase):
    def test_dino_fallback_features_are_384d(self):
        """Regression: _extract_fallback_features must return 384-D, not 512-D."""
        from autonomous_cozmo.vision.dino_extractor import DINOExtractor

        ext = object.__new__(DINOExtractor)
        img = Image.new("RGB", (64, 64), (120, 80, 40))
        vec = ext._extract_fallback_features(img)
        self.assertEqual(vec.shape, (384,))

    def test_prune_stale_obstacles_returns_int_count(self):
        """Regression: prune_stale_obstacles must return the integer count deleted."""
        from autonomous_cozmo.vision.anchor_store import VisualAnchorStore

        with tempfile.TemporaryDirectory() as tmp:
            store = VisualAnchorStore(store_path=os.path.join(tmp, "anchors.json"))
            store._obstacles = {
                "old_obs": types.SimpleNamespace(last_seen=time.time() - 600.0),
                "fresh_obs": types.SimpleNamespace(last_seen=time.time()),
            }
            pruned = store.prune_stale_obstacles(max_age_s=60.0)
            self.assertEqual(pruned, 1)
            self.assertIn("fresh_obs", store._obstacles)
            self.assertNotIn("old_obs", store._obstacles)

    def test_anchor_store_skips_mismatched_dimensions_safely(self):
        """Regression: identify() & detect_objects_in_patches() must not crash on bad vector dims."""
        from autonomous_cozmo.vision.anchor_store import VisualAnchorStore

        with tempfile.TemporaryDirectory() as tmp:
            store = VisualAnchorStore(store_path=os.path.join(tmp, "anchors.json"))
            store.save_anchor("bad_512", np.ones(512, dtype=np.float32), x=0.0, y=0.0)
            good_vec = np.ones(384, dtype=np.float32)
            store.save_anchor("good_384", good_vec, x=10.0, y=0.0)

            label, sim, _ = store.identify(good_vec)
            self.assertEqual(label, "good_384")
            self.assertGreater(sim, 0.99)

            grid = np.ones((4, 4, 384), dtype=np.float32)
            grid /= np.linalg.norm(grid, axis=-1, keepdims=True)
            dets = store.detect_objects_in_patches(grid, min_patch_similarity=0.5)
            labels = {d["label"] for d in dets}
            self.assertIn("good_384", labels)
            self.assertNotIn("bad_512", labels)

    def test_validate_arguments_paths_rejects_nested_traversal(self):
        """Security: nested dicts/lists must not bypass workspace path sandboxing."""
        import importlib.util

        # Load just the validation helpers without triggering full routing imports
        worker_path = os.path.join(BACKEND_DIR, "core", "routing", "layer2", "worker_nodes.py")
        with open(worker_path, "r", encoding="utf-8") as f:
            src = f.read()

        # Compile only lines defining validate_workspace_path and validate_arguments_paths
        ns = {"os": os}
        start = src.index("def validate_workspace_path(")
        end = src.index("\n\n\ndef ", src.index("def validate_arguments_paths("))
        exec(src[start:end], ns)
        validate_args = ns["validate_arguments_paths"]

        with tempfile.TemporaryDirectory() as root:
            nested_dict = {"edits": [{"path": "../../etc/passwd"}]}
            ok, _ = validate_args(nested_dict, root)
            self.assertFalse(ok)

            nested_list = {"paths": ["inside.txt", "../../outside.txt"]}
            ok2, _ = validate_args(nested_list, root)
            self.assertFalse(ok2)

            safe_args = {"edits": [{"path": "backend/main.py"}]}
            ok3, _ = validate_args(safe_args, root)
            self.assertTrue(ok3)
            self.assertEqual(safe_args["edits"][0]["path"], os.path.join("backend", "main.py"))

    def test_get_client_ip_ignores_spoofed_xff_by_default(self):
        """Security: X-Forwarded-For must be ignored unless TRUST_PROXY_HEADERS=true."""
        import importlib.util

        web_api_path = os.path.join(BACKEND_DIR, "core", "modes", "web_api.py")
        with open(web_api_path, "r", encoding="utf-8") as f:
            src = f.read()
        start = src.index("def get_client_ip(")
        end = src.index("\ndef is_local_request(", start)
        ns = {"os": os, "Request": object}
        exec(src[start:end], ns)
        get_client_ip = ns["get_client_ip"]

        req = types.SimpleNamespace(
            headers={"X-Forwarded-For": "127.0.0.1"},
            client=types.SimpleNamespace(host="203.0.113.55"),
        )
        with patch.dict(os.environ, {"TRUST_PROXY_HEADERS": "false"}, clear=False):
            self.assertEqual(get_client_ip(req), "203.0.113.55")
        with patch.dict(os.environ, {"TRUST_PROXY_HEADERS": "true"}, clear=False):
            self.assertEqual(get_client_ip(req), "127.0.0.1")


if __name__ == "__main__":
    unittest.main()

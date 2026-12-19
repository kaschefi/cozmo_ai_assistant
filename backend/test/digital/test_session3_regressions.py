"""Focused regression tests for Session 3 (Tier 2 — Medium Risk) bug fixes."""

import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


class TestSession3Regressions(unittest.TestCase):
    def test_face_library_handles_disconnected_robot(self):
        """FaceLibrary methods should no-op cleanly when cli is None."""
        from actions.physical.face import FaceLibrary

        with patch("actions.physical.face.cozmo_manager.get_robot", return_value=None):
            face = FaceLibrary(cli=None)
            face.act_timer("00:30")
            face.act_weather("20", "sunny")
            face.act_thinking()
            face.act_reset()

    def test_llm_as_judge_parses_prose_score_without_concatenation(self):
        """'75 out of 100' must parse to 0.75, not 751.0."""
        from test.digital import llm_as_judge

        fake_llm = MagicMock()
        fake_llm.invoke.return_value = types.SimpleNamespace(content="75 out of 100")
        run = types.SimpleNamespace(outputs={"output": "Meeting scheduled."})
        example = types.SimpleNamespace(outputs={"expected": "Scheduled 3pm meeting"})

        with patch.object(llm_as_judge, "get_llm", return_value=fake_llm):
            res = llm_as_judge.exact_match_evaluator(run, example)
        self.assertAlmostEqual(res["score"], 0.75)

    def test_dino_heatmap_does_not_leak_item_id_as_classification(self):
        """render_cozmo_frame_heatmap must derive classification from novelty score, not res[1] item_id."""
        import numpy as np
        from autonomous_cozmo.vision import dino_heatmap

        fake_extractor = MagicMock()
        fake_extractor.is_ready = True
        fake_extractor.extract.return_value = (np.zeros(384, dtype=np.float32), np.zeros((16, 16, 3), dtype=np.uint8))
        fake_extractor.calibration_target = 10

        fake_remind = MagicMock()
        fake_remind.process_feature.return_value = (0.12, "anchor_charger_abc123", 0.94)
        fake_remind.memory_bank = []

        captured = {}
        fake_viz = MagicMock()

        def fake_render(**kwargs):
            captured.update(kwargs)
            return np.zeros((10, 10, 3), dtype=np.uint8)

        fake_viz.render_composite.side_effect = fake_render

        dino_heatmap.render_cozmo_frame_heatmap(
            raw_frame=np.zeros((32, 32, 3), dtype=np.uint8),
            extractor=fake_extractor,
            visualizer=fake_viz,
            remind_engine=fake_remind,
            is_cozmo_cam=False,
            is_calibrating=False,
        )
        self.assertEqual(captured["classification"], "FAMILIAR")


if __name__ == "__main__":
    unittest.main()

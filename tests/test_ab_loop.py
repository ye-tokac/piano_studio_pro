"""Phase 5: Unit tests for A-B loop range, speed trainer, and profile manager."""

import unittest

from src.education.ab_loop_manager import (
    ABLoopManager,
    ABLoopState,
    build_notation_ab_highlight,
    clamp_ab_range,
    compute_loop_indices_and_end_sec,
    compute_speed_trainer_bump,
)


class TestABLoopManager(unittest.TestCase):
    def setUp(self) -> None:
        self.piece = {
            "title": "Nocturne Op9",
            "steps": [
                {"time": 0.0, "ql": 0.0, "durs": {60: 0.5}},
                {"time": 0.5, "ql": 1.0, "durs": {62: 0.5}},
                {"time": 1.0, "ql": 2.0, "durs": {64: 0.5}},
                {"time": 1.5, "ql": 3.0, "durs": {65: 0.4}},
            ],
        }

    def test_clamp_range_indices_and_speed_bump(self) -> None:
        self.assertEqual(clamp_ab_range(0, 99, 4), (1, 4))
        self.assertEqual(clamp_ab_range(3, 2, 4), (3, 4))

        idx_a, idx_b, end_sec = compute_loop_indices_and_end_sec(self.piece["steps"], 2, 3)
        self.assertEqual((idx_a, idx_b), (1, 2))
        self.assertAlmostEqual(end_sec, 1.5)

        self.assertEqual(compute_speed_trainer_bump(True, 75, 100), 80)
        self.assertEqual(compute_speed_trainer_bump(True, 98, 100), 100)
        self.assertIsNone(compute_speed_trainer_bump(True, 100, 100))
        self.assertIsNone(compute_speed_trainer_bump(False, 75, 100))

    def test_notation_highlight_payload(self) -> None:
        en, ql_a, ql_b, lbl_a, lbl_b = build_notation_ab_highlight(
            True, True, self.piece["steps"], 2, 4, "Hard Passage"
        )
        self.assertTrue(en)
        self.assertEqual((ql_a, ql_b), (1.0, 3.0))
        self.assertIn("Hard Passage", lbl_a)
        self.assertIn("Step 4", lbl_b)

        en_off, *_ = build_notation_ab_highlight(False, True, self.piece["steps"], 2, 4)
        self.assertFalse(en_off)

    def test_profile_crud_lifecycle(self) -> None:
        settings = {}
        st = ABLoopState(enabled=True, start_step=2, end_step=4, speed_up=True, target_tempo=110)
        ABLoopManager.sync_state_to_settings(settings, self.piece, st)
        self.assertEqual(settings["edu_loop_a"], 2)
        self.assertEqual(settings["waterfall_loop_b"], 4)

        ABLoopManager.save_profile(settings, self.piece, "Intro", st)
        names, active_p, loaded = ABLoopManager.load_piece_profiles(settings, self.piece)
        self.assertEqual(names, ["Intro"])
        self.assertEqual(active_p, "Intro")
        self.assertEqual(loaded, st)

        self.assertFalse(ABLoopManager.select_profile(settings, self.piece, "— Özel Aralık —"))
        self.assertTrue(ABLoopManager.select_profile(settings, self.piece, "Intro"))
        self.assertTrue(ABLoopManager.delete_profile(settings, self.piece, "Intro"))
        names_after, active_after, _ = ABLoopManager.load_piece_profiles(settings, self.piece)
        self.assertEqual(names_after, [])
        self.assertEqual(active_after, "")


if __name__ == "__main__":
    unittest.main()

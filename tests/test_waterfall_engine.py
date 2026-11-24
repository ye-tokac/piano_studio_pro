"""Faz 5: Şelale (WaterfallEngine) zamanlama, bekleme, akış, otomatik oynatım ve A-B döngü testleri."""

import unittest

from src.education.ab_loop_manager import ABLoopState
from src.education.waterfall_engine import WaterfallEngine
from src.education.waterfall_types import WaterfallConfig


def _make_sample_piece() -> dict:
    return {
        "title": "Test Etude",
        "events": [
            {"type": "note_on", "time": 0.10, "dur": 0.30, "note": 60, "vel": 82, "staff": 1, "finger": 1},
            {"type": "note_on", "time": 0.10, "dur": 0.30, "note": 48, "vel": 75, "staff": 2, "finger": 5},
            {"type": "cc", "time": 0.10, "cc": 64, "val": 127},
            {"type": "note_off", "time": 0.40, "note": 60},
            {"type": "note_off", "time": 0.40, "note": 48},
            {"type": "note_on", "time": 0.60, "dur": 0.40, "note": 64, "vel": 88, "staff": 1, "finger": 3},
            {"type": "note_off", "time": 1.00, "note": 64},
        ],
        "steps": [
            {
                "time": 0.10,
                "rh": {60},
                "lh": {48},
                "all": {48, 60},
                "durs": {60: 0.30, 48: 0.30},
                "vels": {60: 82, 48: 75},
                "fingers": {60: 1, 48: 5},
                "pedals": {"sustain": 0.30},
                "pedal_vals": {"sustain": 127},
            },
            {
                "time": 0.60,
                "rh": {64},
                "lh": set(),
                "all": {64},
                "durs": {64: 0.40},
                "vels": {64: 88},
                "fingers": {64: 3},
                "pedals": {},
                "pedal_vals": {},
            },
        ],
        "pedal_spans": [{"pedal": "sustain", "start": 0.10, "end": 0.40, "dur": 0.30}],
    }


class TestWaterfallEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = WaterfallEngine()
        self.piece = _make_sample_piece()
        bars, spans, total_sec, total_st = self.engine.load_piece_data(self.piece)
        self.assertEqual(len(bars), 3)
        self.assertEqual(len(spans), 1)
        self.assertAlmostEqual(total_sec, 1.50)
        self.assertEqual(total_st, 2)

    def test_waiting_mode_auto_hand_and_mandatory_pedal_gating(self) -> None:
        self.engine.prepare_resume_if_ended()
        cfg = WaterfallConfig(mode_idx=0, hand_idx=1, pedal_idx=1, tempo_pct=100)
        pedals = {"sustain": False, "sostenuto": False, "soft": False}

        # Step up to t=0.10 in two 0.06s ticks
        self.engine.tick(0.06, cfg, pedals)
        actions = self.engine.tick(0.06, cfg, pedals)

        self.assertTrue(self.engine.waiting_for_user)
        self.assertEqual(self.engine.waiting_target_notes, {60})
        self.assertEqual(self.engine.waiting_target_pedals, {"sustain"})
        self.assertEqual(len(actions.auto_hand_triggers), 1)
        self.assertEqual(actions.auto_hand_triggers[0][0], {48})
        self.assertTrue(actions.mark_step_ready)

        # Pressing wrong note records error
        wrong_act = self.engine.on_user_note_event(61, True, 80, cfg, pedals)
        self.assertFalse(wrong_act.hit_record["is_correct"])
        self.assertIn(61, self.engine.wrong_user_notes)
        self.engine.on_user_note_event(61, False, 0, cfg, pedals)
        self.assertNotIn(61, self.engine.wrong_user_notes)

        # Pressing right note without mandatory pedal holds step and asks for pedal
        right_act = self.engine.on_user_note_event(60, True, 82, cfg, pedals)
        self.assertTrue(right_act.hit_record["is_correct"])
        self.assertTrue(self.engine.waiting_for_user)
        self.assertIn("pedala da basın", right_act.status_text)

        # Pressing sustain pedal completes the step
        pedals["sustain"] = True
        ped_act = self.engine.on_user_pedal_event(True, cfg, pedals)
        self.assertFalse(self.engine.waiting_for_user)
        self.assertEqual(self.engine.step_idx, 1)
        self.assertIn("Tamamlandı", ped_act.status_text)

    def test_flowing_mode_and_hit_detection(self) -> None:
        self.engine.prepare_resume_if_ended()
        cfg = WaterfallConfig(mode_idx=1, hand_idx=0, pedal_idx=2, tempo_pct=100, tolerance_sec=0.20)
        pedals = {"sustain": False}

        # Advance past step 0 (t=0.10)
        self.engine.tick(0.06, cfg, pedals)
        act = self.engine.tick(0.06, cfg, pedals)
        self.assertEqual(self.engine.step_idx, 1)
        self.assertEqual(len(act.auto_pedal_triggers), 1)

        hit_ok = self.engine.on_user_note_event(60, True, 80, cfg, pedals)
        self.assertTrue(hit_ok.hit_record["is_correct"])
        self.assertEqual(hit_ok.piano_correct_add, 60)

        hit_bad = self.engine.on_user_note_event(75, True, 80, cfg, pedals)
        self.assertFalse(hit_bad.hit_record["is_correct"])
        self.assertEqual(hit_bad.piano_wrong_add, 75)

    def test_autoplay_mode_ab_loop_speed_bump_and_seek(self) -> None:
        self.engine.prepare_resume_if_ended()
        cfg = WaterfallConfig(
            mode_idx=2,
            tempo_pct=90,
            loop=ABLoopState(enabled=True, start_step=1, end_step=1, speed_up=True, target_tempo=100),
        )
        pedals = {}

        # Tick into t=0.12 (events at t=0.10 fire)
        self.engine.tick(0.07, cfg, pedals)
        act = self.engine.tick(0.07, cfg, pedals)
        self.assertGreaterEqual(len(act.sequencer_notes), 2)
        self.assertEqual(act.sequencer_ccs, [(64, 127)])

        # Advance past end of step 1 (0.10 + 0.30 = 0.40) to trigger AB loop wrap + speed bump
        wrapped = None
        for _ in range(10):
            res = self.engine.tick(0.06, cfg, pedals)
            if res.new_tempo_pct is not None:
                wrapped = res
                break
        self.assertIsNotNone(wrapped)
        self.assertEqual(wrapped.new_tempo_pct, 95)
        self.assertAlmostEqual(self.engine.current_sec, 0.10)
        self.assertTrue(wrapped.clean_hanging_voices)

        # Seek forward and verify step/event alignment
        seek_act = self.engine.seek_by_delta(0.60)
        self.assertTrue(seek_act.clean_hanging_voices)
        self.assertEqual(self.engine.step_idx, 2)


if __name__ == "__main__":
    unittest.main()

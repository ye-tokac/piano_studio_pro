"""Phase 5: Unit tests for auto-hand scheduler, scale/chord, ear training, and classical education engine."""

import random
import unittest
from typing import Callable, List, Tuple
from unittest.mock import patch

from src.education.auto_hand_scheduler import AutoHandScheduler
from src.education.classical_engine import (
    compute_flowing_frame,
    compute_playback_pedal_visual,
    compute_ql_timeline_position,
    compute_total_piece_duration,
    compute_waiting_step_advance_delay_ms,
    find_next_user_guide_notes,
    format_performance_report,
    is_early_next_step_note,
    is_note_valid_in_flowing_window,
    split_step_by_hand_index,
    split_step_user_and_auto,
)
from src.education.ear_training import (
    build_ear_prompt_schedule,
    format_ear_hint_text,
    generate_ear_question,
)
from src.education.scale_chord_trainer import (
    build_scale_chord_musicxml_steps,
    build_scale_progress_html,
    compute_scale_or_chord_notes,
    format_notes_with_fingers,
)


class _FakeSignal:
    def __init__(self) -> None:
        self._callbacks: List[Callable[[], None]] = []

    def connect(self, cb: Callable[[], None]) -> None:
        self._callbacks.append(cb)

    def emit(self) -> None:
        for cb in list(self._callbacks):
            cb()


class _FakeTimer:
    def __init__(self) -> None:
        self.timeout = _FakeSignal()
        self.single_shot = False
        self.started_ms = 0
        self.active = False

    def setSingleShot(self, val: bool) -> None:
        self.single_shot = val

    def start(self, ms: int) -> None:
        self.started_ms = ms
        self.active = True

    def stop(self) -> None:
        self.active = False

    def fire(self) -> None:
        if self.active:
            self.active = False
            self.timeout.emit()


class TestAutoHandScheduler(unittest.TestCase):
    def test_step_timers_and_auto_note_timers_are_isolated(self) -> None:
        events: List[Tuple[int, bool, int]] = []
        created_timers: List[_FakeTimer] = []
        user_held = set()

        def factory() -> _FakeTimer:
            t = _FakeTimer()
            created_timers.append(t)
            return t

        sched = AutoHandScheduler(
            note_trigger_cb=lambda n, p, v: events.append((n, p, v)),
            is_user_holding_cb=lambda n: n in user_held,
            timer_factory=factory,
        )

        step_called = []
        step_t = sched.schedule_step_callback(120, lambda: step_called.append(True))
        sched.trigger_auto_notes({60, 64}, {60: 0.5, 64: 0.25}, {60: 80, 64: 72}, speed_ratio=1.0)

        # clearing step timers MUST NOT stop or cancel auto-hand note release timers (AGENTS.md §3.7)
        sched.clear_step_timers()
        self.assertFalse(step_t.active)
        self.assertEqual(len(sched.step_timers), 0)
        self.assertEqual(set(sched.note_release_timers.keys()), {60, 64})
        self.assertTrue(sched.note_release_timers[60].active)

        # Firing note 60 release releases it; note 64 held by user is NOT released prematurely
        user_held.add(64)
        sched.note_release_timers[60].fire()
        sched.note_release_timers[64].fire()

        self.assertIn((60, False, 0), events)
        self.assertNotIn((64, False, 0), events)
        self.assertEqual(len(sched.active_auto_notes), 0)
        self.assertEqual(step_called, [])

    def test_rapid_retrigger_invalidates_old_token_and_release_all_clears_hanging(self) -> None:
        events: List[Tuple[int, bool, int]] = []
        sched = AutoHandScheduler(
            note_trigger_cb=lambda n, p, v: events.append((n, p, v)),
            is_user_holding_cb=lambda _n: False,
            timer_factory=_FakeTimer,
        )
        sched.trigger_auto_notes({60}, {60: 0.5}, {60: 85}, 1.0)
        old_timer = sched.note_release_timers[60]
        sched.trigger_auto_notes({60}, {60: 0.5}, {60: 90}, 1.0)
        self.assertFalse(old_timer.active)
        # Even if old callback fired manually, token mismatch prevents premature release
        old_timer.timeout.emit()
        self.assertIn(60, sched.active_auto_notes)

        sched.release_all()
        self.assertEqual(sched.active_auto_notes, set())
        self.assertEqual(sched.note_release_timers, {})
        self.assertEqual(events[-1], (60, False, 0))

    def test_safe_stop_timer_handles_runtime_error_without_attribute_error(self) -> None:
        class _DeletedTimer(_FakeTimer):
            def stop(self) -> None:
                raise RuntimeError("wrapped C/C++ object of type QTimer has been deleted")

        sched = AutoHandScheduler(
            note_trigger_cb=lambda _n, _p, _v: None,
            is_user_holding_cb=lambda _n: False,
            timer_factory=_DeletedTimer,
        )
        t = sched.schedule_step_callback(50, lambda: None)
        with patch("src.education.auto_hand_scheduler.logger.warn") as mock_warn:
            sched._safe_stop_timer(t, "unit_test")
            sched.clear_step_timers()
        self.assertEqual(sched.step_timers, [])
        self.assertEqual(mock_warn.call_count, 2)


class TestScaleChordAndEarTraining(unittest.TestCase):
    def test_scale_ascending_descending_and_chord_inversions(self) -> None:
        is_ch, seq, title = compute_scale_or_chord_notes(
            "Gam Çalışması", "C", "Majör (Ionian)", 4, "Yalnızca Çıkıcı"
        )
        self.assertFalse(is_ch)
        self.assertEqual(seq, [60, 62, 64, 65, 67, 69, 71, 72])
        self.assertIn("C Majör", title)

        is_ch2, seq2, _ = compute_scale_or_chord_notes(
            "Akor Çalışması", "C", "Majör Üçlü (Maj)", 4, "1. Çevrim (E-G-C)"
        )
        self.assertTrue(is_ch2)
        self.assertEqual(seq2, [64, 67, 72])

        steps = build_scale_chord_musicxml_steps(seq2, is_chord=True, include_arpeggio_preview=True)
        self.assertEqual(len(steps), 4)
        self.assertEqual(steps[-1]["all"], {64, 67, 72})

        html = build_scale_progress_html([60, 62, 64], 1)
        self.assertIn("✓C4", html)
        self.assertIn("[D4]", html)
        self.assertEqual(format_notes_with_fingers([60, 64], {60: 1, 64: 3}), "C4[P:1] + E4[P:3]")

    def test_ear_training_modes_and_schedule(self) -> None:
        rng = random.Random(42)
        q_int = generate_ear_question("Kulak Eğitimi: Aralık Bulma", 4, rng=rng)
        self.assertEqual(q_int.mode_kind, "interval")
        self.assertFalse(q_int.is_simultaneous)
        self.assertEqual(len(q_int.notes), 2)

        q_ch = generate_ear_question("Kulak Eğitimi: Akor Tanıma", 4, rng=rng)
        self.assertEqual(q_ch.mode_kind, "chord")
        self.assertTrue(q_ch.is_simultaneous)
        self.assertGreaterEqual(len(q_ch.notes), 3)

        q_mel = generate_ear_question("Kulak Eğitimi: Melodi", 4, rng=rng)
        self.assertEqual(q_mel.mode_kind, "melody")
        self.assertEqual(len(q_mel.notes), 4)

        sched_sim = build_ear_prompt_schedule(q_ch.notes, True)
        self.assertEqual(len(sched_sim), len(q_ch.notes) * 2)
        self.assertIn("Hint Revealed", format_ear_hint_text([60, 64, 67]))


class TestClassicalEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.steps = [
            {"time": 0.0, "rh": {64}, "lh": {48}, "all": {48, 64}, "durs": {64: 0.4, 48: 0.4}, "ql": 0.0},
            {"time": 0.5, "rh": {67}, "lh": {55}, "all": {55, 67}, "durs": {67: 0.4, 55: 0.4}, "ql": 1.0},
            {"time": 1.0, "rh": set(), "lh": {48}, "all": {48}, "durs": {48: 0.5}, "ql": 2.0},
        ]

    def test_hand_splits_and_next_guide(self) -> None:
        self.assertEqual(split_step_user_and_auto(self.steps[0], "Sadece Sağ El"), ({64}, {48}))
        self.assertEqual(split_step_user_and_auto(self.steps[0], "Sadece Sol El"), ({48}, {64}))
        self.assertEqual(split_step_by_hand_index(self.steps[0], 0), ({48, 64}, set()))
        self.assertEqual(find_next_user_guide_notes(self.steps, 0, "Sadece Sağ El"), {67})
        self.assertEqual(find_next_user_guide_notes(self.steps, 1, "Sadece Sağ El"), set())

    def test_flowing_frame_and_window_and_early_tolerance(self) -> None:
        self.assertAlmostEqual(compute_total_piece_duration(self.steps, [{"end": 2.2}]), 2.2)
        idx, active, nxt = compute_flowing_frame(self.steps, 0.2, "Sadece Sağ El")
        self.assertEqual(idx, 0)
        self.assertEqual(active, {64})
        self.assertEqual(nxt, {67})

        self.assertTrue(
            is_note_valid_in_flowing_window(67, active, self.steps, piece_now=0.45, tol_sec=0.1, hand_mode="Sadece Sağ El")
        )
        self.assertFalse(
            is_note_valid_in_flowing_window(70, active, self.steps, piece_now=0.45, tol_sec=0.1, hand_mode="Sadece Sağ El")
        )
        self.assertTrue(
            is_early_next_step_note(67, self.steps, 0, "Sadece Sağ El", tol_sec=0.6, current_step_satisfied=False)
        )
        self.assertFalse(
            is_early_next_step_note(67, self.steps, 0, "Sadece Sağ El", tol_sec=0.2, current_step_satisfied=False)
        )

    def test_waiting_delay_pedal_visual_ql_and_report(self) -> None:
        delay = compute_waiting_step_advance_delay_ms(self.steps, 0, speed_ratio=1.0, elapsed_ms=100.0)
        self.assertEqual(delay, 400)
        spans = [{"pedal": "sustain", "start": 1.0, "end": 2.0, "dur": 1.0}]
        guide_vis = compute_playback_pedal_visual(spans, "sustain", 0.5, 1.0)
        self.assertTrue(guide_vis["guide"])
        active_vis = compute_playback_pedal_visual(spans, "sustain", 1.5, 1.0)
        self.assertTrue(active_vis["target"])
        self.assertAlmostEqual(active_vis["progress"], 0.5)
        self.assertIsNone(compute_playback_pedal_visual(spans, "soft", 1.5, 1.0))

        tl = [(0.0, 0.0), (0.5, 1.0), (1.0, 2.0)]
        self.assertEqual(compute_ql_timeline_position(tl, [0.0, 0.5, 1.0], 0.55), (1, 1.0))

        rep_txt = format_performance_report(
            {
                "grade": "A",
                "overall": 94.5,
                "note_acc": 96.0,
                "correct_hits": 24,
                "wrong_hits": 1,
                "rhythm_score": 92.0,
                "avg_abs_ms": 22.3,
                "perfect_count": 20,
                "early_count": 2,
                "late_count": 2,
                "dyn_score": 95.0,
                "avg_vel_err": 4.2,
            },
            streak=12,
            completed=3,
        )
        self.assertIn("OVERALL PERFORMANCE GRADE: A", rep_txt)


if __name__ == "__main__":
    unittest.main()

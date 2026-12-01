"""Piece practice (waiting step and flowing accompaniment) runner."""

import time
from typing import Any

from src.education.ab_loop_manager import compute_loop_indices_and_end_sec
from src.education.classical_engine import (
    compute_flowing_frame,
    compute_total_piece_duration,
    find_next_user_guide_notes,
    split_step_user_and_auto,
)
from src.education.scale_chord_trainer import format_notes_with_fingers
from src.utils.edu_options import combo_canonical
from src.utils.i18n import t
from src.utils.music_theory import midi_to_spn


class PiecePracticeRunner:
    """Runs waiting step preparation and flowing accompaniment loops for piece practice."""

    def __init__(self, edu_ctrl: Any) -> None:
        self.edu = edu_ctrl

    def show_waiting_for_piece_ui(self) -> None:
        ev = self.edu.education_view
        ev.lbl_edu_title.setText("📂 Waiting for Piece...")
        ev.lbl_edu_notes_list.setText("Please select a piece using '📂 Load Piece' or '🎵 Selected Recording'.")
        ev.pbar_edu_hold.setValue(0)
        ev.pbar_edu_hold.setFormat("No Piece")
        ev.lbl_edu_prompt.setText("Expected: No Piece Loaded")
        self.edu.piano_widget.clear_education_highlights()
        self.edu.perf_ctrl.reset_all_pedal_edu_visuals()

    def start_flowing_accompaniment(self, reset_pos: bool = True) -> None:
        edu = self.edu
        ev = edu.education_view
        edu.edu_hold_timer.stop()
        edu.perf_ctrl.pedal_playback_timer.stop()
        edu.clear_step_timers()
        edu.sequencer.stop_playback(reset_pause=True)
        if not edu.piece_data or not edu.piece_data.get("steps"):
            edu.edu_flow_active = False
            self.show_waiting_for_piece_ui()
            return
        speed_ratio = edu.get_current_tempo_ratio()
        steps = edu.piece_data["steps"]
        if reset_pos or edu.piece_step_idx >= len(steps):
            edu.piece_step_idx = 0
            start_offset_sec = 0.0
        else:
            start_offset_sec = float(steps[edu.piece_step_idx].get("time", 0.0))
        edu.edu_flow_paused = False
        edu.edu_flow_offset_sec = start_offset_sec
        ev.btn_edu_pause.setText("⏸️ Pause")
        edu.edu_flow_start_time = time.perf_counter() - (start_offset_sec / speed_ratio)
        edu.edu_flow_last_step_idx = -1
        edu.edu_flow_active = True
        edu.edu_user_held_notes.clear()
        edu.piano_widget.clear_education_highlights()
        edu.perf_ctrl.reset_all_pedal_edu_visuals()
        if ev.notation_view:
            ev.notation_view.sync_to_ql(steps[edu.piece_step_idx].get("ql", 0.0), state="flowing", force=True)
        ev.lbl_edu_title.setText(f"🌊 Flowing Accompaniment: {edu.piece_data['title']}")
        ev.lbl_edu_prompt.setText("👉 Follow the notation cursor and yellow keys to play along!")
        ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
        edu.edu_hold_timer.start()

    def prepare_current_piece_step(self, trigger_auto: bool = True) -> None:
        edu = self.edu
        ev = edu.education_view
        edu.edu_flow_active = False
        edu.edu_hold_timer.stop()
        edu.perf_ctrl.pedal_playback_timer.stop()
        if trigger_auto:
            edu.clear_step_timers()
        if not edu.piece_data or not edu.piece_data.get("steps"):
            self.show_waiting_for_piece_ui()
            return
        steps = edu.piece_data["steps"]
        speed_ratio = edu.get_current_tempo_ratio()

        if ev.chk_edu_ab_loop.isChecked() and steps:
            idx_a = max(0, min(len(steps) - 1, ev.spn_edu_loop_a.value() - 1))
            idx_b = max(idx_a, min(len(steps) - 1, ev.spn_edu_loop_b.value() - 1))
            if edu.piece_step_idx < idx_a:
                edu.piece_step_idx = idx_a
            elif edu.piece_step_idx > idx_b:
                edu.edu_stats["completed"] += 1
                edu.update_edu_score_label()
                bumped = edu.apply_auto_speed_trainer_bump()
                spd_msg = f" (🚀 New Speed: {bumped}%)" if bumped else ""
                ev.lbl_edu_prompt.setText(f"🔁 A-B Loop Completed! Rewinding to start (Step {idx_a + 1})...{spd_msg}")
                edu.piece_step_idx = idx_a
                edu.schedule_step_timer(260, lambda: self.prepare_current_piece_step(trigger_auto=True))
                return

        if edu.piece_step_idx >= len(steps):
            edu.edu_stats["completed"] += 1
            edu.update_edu_score_label()
            bumped = edu.apply_auto_speed_trainer_bump()
            rep = edu.metrics_tracker.build_summary_dict()
            ev.pbar_edu_hold.setValue(100)
            ev.pbar_edu_hold.setFormat(f"🎉 Grade: {rep['grade']} ({rep['note_acc']:.0f}%)")
            spd_msg = f" | 🚀 Speed: {bumped}%" if bumped else ""
            ev.lbl_edu_prompt.setText(f"🎉 Piece Completed! Grade: {rep['grade']}{spd_msg}")
            ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
            edu.piece_step_idx = 0
            edu.perf_ctrl.reset_all_pedal_edu_visuals()
            edu.schedule_step_timer(900, lambda: self.prepare_current_piece_step(trigger_auto=True))
            return

        curr_step = steps[edu.piece_step_idx]
        if ev.notation_view:
            ev.notation_view.sync_to_ql(curr_step.get("ql", 0.0), state="target", force=edu.piece_step_idx == 0)

        hand_mode = combo_canonical(ev.cmb_edu_hand)
        user_notes, auto_notes = split_step_user_and_auto(curr_step, hand_mode)
        step_pedals_raw = curr_step.get("pedals", {})
        if "Otomatik Pedal" in combo_canonical(ev.cmb_edu_pedal) and trigger_auto:
            edu.trigger_auto_step_pedals(step_pedals_raw, curr_step.get("pedal_vals", {}))

        if not user_notes:
            if auto_notes:
                edu.trigger_auto_hand_notes(auto_notes, curr_step.get("durs", {}), curr_step.get("vels", {}), speed_ratio)
                auto_spn = " + ".join(midi_to_spn(n) for n in sorted(auto_notes))
                ev.lbl_edu_title.setText(f"🎼 {edu.piece_data['title']}  (Step {edu.piece_step_idx + 1}/{len(steps)})")
                ev.lbl_edu_notes_list.setText(f"🤖 Other Hand Auto-Playing: {auto_spn}")
                ev.lbl_edu_prompt.setText(f"🤖 Auto Hand: {auto_spn}")
                edu.piano_widget.set_education_highlights(guide=auto_notes, target=set(), correct=set(), wrong=set(), hold_progress={})
            raw_gap = max(0.10, steps[edu.piece_step_idx + 1]["time"] - curr_step["time"]) if (edu.piece_step_idx + 1 < len(steps)) else 0.35
            edu.piece_step_idx += 1
            edu.schedule_step_timer(max(85, int((raw_gap / speed_ratio) * 1000)), lambda: self.prepare_current_piece_step(trigger_auto=True))
            return

        if trigger_auto and auto_notes:
            edu.trigger_auto_hand_notes(auto_notes, curr_step.get("durs", {}), curr_step.get("vels", {}), speed_ratio)

        next_guide = find_next_user_guide_notes(steps, edu.piece_step_idx, hand_mode)
        edu.edu_step_target_pedals = {pk: max(0.08, pd / speed_ratio) for pk, pd in step_pedals_raw.items()}
        for p_key, w in edu.top_bar.lbl_pedals.items():
            if p_key in edu.edu_step_target_pedals:
                w.set_edu_visual(
                    target=True,
                    guide=False,
                    correct=edu.input_ctrl.pedal_states.get(p_key, False),
                    wrong=False,
                    progress=0.0,
                    extra_text=t("library.press_pedal"),
                )
            else:
                w.reset_edu()

        edu.edu_target_chord_set = set(user_notes)
        edu.edu_grace_held_notes = set(edu.edu_user_held_notes) - set(user_notes)
        edu.edu_note_hold_done.clear()
        edu.edu_chord_completed_waiting_release = False
        if trigger_auto:
            edu.edu_wait_step_ready_time = time.perf_counter()

        step_pct = int((edu.piece_step_idx / max(1, len(steps))) * 100)
        ev.pbar_edu_hold.setValue(step_pct)
        ev.pbar_edu_hold.setFormat(f"Step {edu.piece_step_idx + 1} / {len(steps)} ({step_pct}%)")
        step_fingers = curr_step.get("fingers", {})
        edu.metrics_tracker.mark_step_ready()
        ev.lbl_edu_title.setText(f"🎼 {edu.piece_data['title']}  (Step {edu.piece_step_idx + 1} / {len(steps)})")
        target_spn = format_notes_with_fingers(sorted(user_notes), step_fingers)
        next_spn = " + ".join(midi_to_spn(n) for n in sorted(next_guide)) if next_guide else "Last Step"
        ev.lbl_edu_notes_list.setText(f"🟡 Play Now: {target_spn}   |   🟢 Next Up (Pale Green): {next_spn}")
        ev.lbl_edu_prompt.setText(f"👉 Play Now: {target_spn}")
        ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")
        edu.piano_widget.set_education_highlights(
            guide=set(),
            target=user_notes,
            correct=next_guide - user_notes,
            wrong=set(),
            hold_progress={},
            fingers={n: step_fingers[n] for n in user_notes if n in step_fingers},
        )

    def tick_flowing_accompaniment(self) -> None:
        edu = self.edu
        if not edu.piece_data or not edu.piece_data.get("steps"):
            return
        ev = edu.education_view
        steps = edu.piece_data["steps"]
        speed_ratio = edu.get_current_tempo_ratio()
        piece_now = (time.perf_counter() - edu.edu_flow_start_time) * speed_ratio
        total_dur = compute_total_piece_duration(steps, edu.piece_data.get("pedal_spans", []))

        if ev.chk_edu_ab_loop.isChecked() and steps:
            idx_a, _idx_b, end_loop_sec = compute_loop_indices_and_end_sec(
                steps, ev.spn_edu_loop_a.value(), ev.spn_edu_loop_b.value()
            )
            if piece_now >= end_loop_sec:
                edu.edu_stats["completed"] += 1
                edu.update_edu_score_label()
                edu.apply_auto_speed_trainer_bump()
                edu.piece_step_idx = idx_a
                self.start_flowing_accompaniment(reset_pos=False)
                return

        if piece_now > total_dur + 0.35:
            edu.edu_stats["completed"] += 1
            edu.update_edu_score_label()
            edu.apply_auto_speed_trainer_bump()
            ev.pbar_edu_hold.setValue(100)
            ev.pbar_edu_hold.setFormat("🎉 Completed! (100%)")
            self.start_flowing_accompaniment(reset_pos=True)
            return

        hand_mode = combo_canonical(ev.cmb_edu_hand)
        curr_idx, active_targets, next_guide = compute_flowing_frame(steps, piece_now, hand_mode)
        edu.piece_step_idx = curr_idx
        edu.edu_target_chord_set = set(active_targets)

        overall_pct = int(min(100.0, (piece_now / max(0.1, total_dur)) * 100))
        ev.pbar_edu_hold.setValue(overall_pct)
        ev.pbar_edu_hold.setFormat(f"🌊 Flow: {overall_pct}% ({curr_idx + 1}/{len(steps)})")

        if curr_idx != edu.edu_flow_last_step_idx:
            prev_idx = edu.edu_flow_last_step_idx
            edu.edu_flow_last_step_idx = curr_idx
            pedal_mode_txt = combo_canonical(ev.cmb_edu_pedal)
            start_scan = max(0, prev_idx + 1) if (0 <= prev_idx < curr_idx) else curr_idx
            for s_i in range(start_scan, curr_idx + 1):
                st_auto = steps[s_i]
                if "Otomatik Pedal" in pedal_mode_txt:
                    edu.trigger_auto_step_pedals(st_auto.get("pedals", {}), st_auto.get("pedal_vals", {}))
                else:
                    for pk, pw in edu.top_bar.lbl_pedals.items():
                        if pk in st_auto.get("pedals", {}):
                            pw.set_edu_visual(
                                target=True,
                                guide=False,
                                correct=edu.input_ctrl.pedal_states.get(pk, False),
                                wrong=False,
                                progress=0.0,
                                extra_text=t("library.press_pedal"),
                            )
                        else:
                            pw.reset_edu()
                _, auto_n = split_step_user_and_auto(st_auto, hand_mode)
                if auto_n:
                    edu.trigger_auto_hand_notes(auto_n, st_auto.get("durs", {}), st_auto.get("vels", {}), speed_ratio)
            now_str = " + ".join(midi_to_spn(n) for n in sorted(active_targets)) if active_targets else "Rest"
            nxt_str = " + ".join(midi_to_spn(n) for n in sorted(next_guide)) if next_guide else "End"
            ev.lbl_edu_notes_list.setText(f"🟡 Now: {now_str}   |   🟢 Next: {nxt_str}")
            if ev.notation_view:
                ev.notation_view.sync_to_ql(steps[curr_idx].get("ql", 0.0), state="flowing")

        edu.piano_widget.set_education_highlights(
            guide=set(),
            target=active_targets,
            correct=next_guide - active_targets,
            wrong=edu.edu_user_held_notes.intersection(edu.piano_widget.edu_wrong_notes),
            hold_progress={},
        )

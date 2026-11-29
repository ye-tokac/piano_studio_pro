"""Klasik eğitim kullanıcı nota/pedal basımlarını ve adım tamamlamayı değerlendiren yardımcı."""

import time
from typing import Any

from src.education.classical_engine import (
    compute_waiting_step_advance_delay_ms,
    is_early_next_step_note,
    is_note_valid_in_flowing_window,
)
from src.utils.edu_options import combo_canonical
from src.utils.music_theory import midi_to_spn


class EducationInputEvaluator:
    """Kullanıcı nota/pedal girdilerini beklemeli, akıcı, gam/akor ve kulak modlarında değerlendirir."""

    def __init__(self, edu_ctrl: Any) -> None:
        self.edu = edu_ctrl

    def complete_current_onset_step(self) -> None:
        edu = self.edu
        ev = edu.education_view
        if not edu.edu_active or edu.edu_chord_completed_waiting_release or not edu.edu_target_chord_set:
            return
        mode_txt = combo_canonical(ev.cmb_edu_mode)
        is_piece_wait = "Parça Çalışması: Beklemeli" in mode_txt
        pedal_strict = is_piece_wait and ("Pedal Zorunlu" in combo_canonical(ev.cmb_edu_pedal)) and bool(edu.edu_step_target_pedals)

        if pedal_strict and not all(edu.input_ctrl.pedal_states.get(pk, False) for pk in edu.edu_step_target_pedals):
            missing_p = " + ".join(pk.upper() for pk in edu.edu_step_target_pedals if not edu.input_ctrl.pedal_states.get(pk, False))
            ev.lbl_edu_prompt.setText(f"🦶 Please Press Pedal as Well: {missing_p}")
            return
        if not edu.edu_target_chord_set.issubset(edu.edu_note_hold_done):
            rem = edu.edu_target_chord_set - edu.edu_note_hold_done
            ev.lbl_edu_prompt.setText(f"⏳ Press Remaining Chord Notes: {' + '.join(midi_to_spn(x) for x in sorted(rem))}")
            return

        edu.edu_chord_completed_waiting_release = True
        edu.edu_stats["streak"] += 1
        if ev.notation_view:
            ev.notation_view.set_cursor_state("correct")

        is_ear_mode = "Kulak Eğitimi" in mode_txt
        is_chord_mode = "Akor" in mode_txt
        is_random = ("Rastgele" in mode_txt) or is_ear_mode

        if is_ear_mode and not edu.ear_is_simultaneous:
            edu.edu_seq_idx += 1
            if edu.edu_seq_idx >= len(edu.edu_expected_seq):
                edu.edu_stats["completed"] += 1
                edu.update_edu_score_label()
                ans_str = " → ".join(midi_to_spn(n) for n in edu.edu_expected_seq)
                ev.pbar_edu_hold.setValue(100)
                ev.pbar_edu_hold.setFormat("🎉 Correct Ear!")
                edu.piano_widget.set_education_highlights(guide=set(), target=set(), correct=set(edu.edu_expected_seq), wrong=set(), hold_progress={})
                ev.lbl_edu_prompt.setText(f"🎉 Well Done! Played Correctly: {ans_str}")
                ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
                edu.schedule_step_timer(750, lambda: edu.setup_edu_exercise(force_new_random=True))
            else:
                edu.edu_target_chord_set = {edu.edu_expected_seq[edu.edu_seq_idx]}
                edu.edu_note_hold_done.clear()
                edu.edu_chord_completed_waiting_release = False
                edu.metrics_tracker.mark_step_ready()
                ev.lbl_edu_prompt.setText(f"👉 Find the next note ({edu.edu_seq_idx + 1}/{len(edu.edu_expected_seq)}) by ear!")
                edu.update_edu_score_label()
            return

        if is_piece_wait:
            steps = edu.piece_data.get("steps", []) if edu.piece_data else []
            elapsed_ms = max(0.0, (time.perf_counter() - edu.edu_wait_step_ready_time) * 1000.0)
            delay_ms = compute_waiting_step_advance_delay_ms(steps, edu.piece_step_idx, edu.get_current_tempo_ratio(), elapsed_ms)
            edu.piece_step_idx += 1
            edu.update_edu_score_label()
            edu.schedule_step_timer(delay_ms, lambda: edu.prepare_current_piece_step(trigger_auto=True))
        elif is_chord_mode:
            edu.edu_stats["completed"] += 1
            edu.update_edu_score_label()
            edu.apply_auto_speed_trainer_bump()
            ev.pbar_edu_hold.setValue(100)
            ev.pbar_edu_hold.setFormat("✅ Chord Completed!")
            ev.lbl_edu_prompt.setText("🎉 Great! Chord Played Correctly!")
            ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
            edu.schedule_step_timer(450, lambda: edu.setup_edu_exercise(force_new_random=is_random))
        else:
            edu.edu_seq_idx += 1
            if edu.edu_seq_idx >= len(edu.edu_expected_seq):
                edu.edu_stats["completed"] += 1
                edu.update_edu_score_label()
                edu.apply_auto_speed_trainer_bump()
                ev.pbar_edu_hold.setValue(100)
                ev.pbar_edu_hold.setFormat("🎉 Scale Completed! (100%)")
                edu.piano_widget.set_education_highlights(guide=set(), target=set(), correct=set(edu.edu_expected_seq), wrong=set(), hold_progress={})
                ev.lbl_edu_prompt.setText("🎉 Congratulations! Scale Completed!")
                ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
                edu.schedule_step_timer(420, lambda: edu.setup_edu_exercise(force_new_random=is_random))
            else:
                edu.update_edu_score_label()
                edu.prepare_current_scale_note()

    def process_education_pedal_input(self, p_type: str, is_down: bool, _val: int) -> None:
        edu = self.edu
        if not edu.edu_active:
            return
        w = edu.top_bar.lbl_pedals.get(p_type) if edu.top_bar else None
        if w is not None:
            w.edu_correct = bool(is_down and p_type in edu.edu_step_target_pedals)
            w.update()
        if is_down and edu.edu_target_chord_set and edu.edu_target_chord_set.issubset(edu.edu_note_hold_done):
            self.complete_current_onset_step()

    def process_education_input(self, midi_note: int, pressed: bool, user_vel: int = 85) -> None:
        edu = self.edu
        if not edu.edu_active:
            return
        ev = edu.education_view
        mode_txt = combo_canonical(ev.cmb_edu_mode)
        is_ear = "Kulak Eğitimi" in mode_txt
        hand_mode = combo_canonical(ev.cmb_edu_hand)

        if "Parça Çalışması: Akıcı Eşlik" in mode_txt and edu.edu_flow_active:
            self._handle_flowing_note(midi_note, pressed, user_vel, hand_mode)
            return

        if not pressed:
            edu.edu_user_held_notes.discard(midi_note)
            edu.edu_grace_held_notes.discard(midi_note)
            edu.piano_widget.edu_wrong_notes.discard(midi_note)
            if ev.notation_view and not edu.piano_widget.edu_wrong_notes:
                ev.notation_view.set_cursor_state("target")
            edu.piano_widget.request_redraw()
            return

        edu.edu_user_held_notes.add(midi_note)
        edu.edu_grace_held_notes.discard(midi_note)
        if edu.edu_chord_completed_waiting_release or not edu.edu_target_chord_set:
            return
        steps = edu.piece_data.get("steps", []) if (edu.piece_data and "Parça Çalışması" in mode_txt) else []
        curr_st = steps[edu.piece_step_idx] if (0 <= edu.piece_step_idx < len(steps)) else {}
        tgt_vel = curr_st.get("vels", {}).get(midi_note, 85)

        if midi_note in edu.edu_target_chord_set:
            ev.lbl_edu_metrics.setText(edu.metrics_tracker.record_hit(True, user_vel, tgt_vel))
            edu.piano_widget.edu_wrong_notes.discard(midi_note)
            edu.edu_note_hold_done.add(midi_note)
            if is_ear and not edu.ear_hint_revealed:
                edu.piano_widget.set_education_highlights(
                    guide={edu.ear_prompt_notes[0]} if edu.ear_prompt_notes else set(),
                    target=set(),
                    correct=set(edu.edu_note_hold_done),
                    wrong=set(),
                    hold_progress={},
                )
            else:
                all_green = (
                    set(edu.edu_expected_seq)
                    if "Parça Çalışması" not in mode_txt
                    else (edu.piano_widget.edu_correct_notes | edu.edu_note_hold_done)
                )
                edu.piano_widget.set_education_highlights(
                    guide=set(),
                    target=(edu.edu_target_chord_set - edu.edu_note_hold_done) if "Akor" not in mode_txt else set(),
                    correct=all_green,
                    wrong=set(),
                    hold_progress={},
                    fingers=edu.piano_widget.edu_finger_hints,
                )
            if "Akor" in mode_txt:
                hit_cnt = len(edu.edu_note_hold_done)
                tot_cnt = max(1, len(edu.edu_target_chord_set))
                ev.pbar_edu_hold.setValue(int((hit_cnt / tot_cnt) * 100))
                ev.pbar_edu_hold.setFormat(f"Chord: {hit_cnt} / {tot_cnt} Notes")
            self.complete_current_onset_step()
        else:
            tol_sec = edu.get_note_tolerance_sec() * edu.get_current_tempo_ratio()
            if ("Parça Çalışması" in mode_txt) and is_early_next_step_note(
                midi_note, steps, edu.piece_step_idx, hand_mode, tol_sec, edu.edu_target_chord_set.issubset(edu.edu_note_hold_done)
            ):
                edu.piano_widget.edu_wrong_notes.discard(midi_note)
                edu.piano_widget.edu_correct_notes.add(midi_note)
                edu.piano_widget.request_redraw()
                ev.lbl_edu_metrics.setText("⚡ Early Note (Within Tolerance)")
            else:
                edu.metrics_tracker.record_hit(False, user_vel, tgt_vel)
                edu.edu_stats["errors"] += 1
                edu.edu_stats["streak"] = 0
                edu.update_edu_score_label()
                edu.piano_widget.edu_wrong_notes.add(midi_note)
                if ev.notation_view:
                    ev.notation_view.set_cursor_state("wrong")
                edu.piano_widget.request_redraw()
                if is_ear and not edu.ear_hint_revealed:
                    ev.lbl_edu_prompt.setText(f"❌ Not {midi_to_spn(midi_note)}! You can use '🔁 Replay Audio' or '💡 Show Hint'.")
                else:
                    exp_str = " + ".join(midi_to_spn(x) for x in sorted(edu.edu_target_chord_set))
                    ev.lbl_edu_prompt.setText(f"❌ Wrong Note ({midi_to_spn(midi_note)})! Expected: {exp_str}")
                ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ef476f; padding: 2px;")

    def _handle_flowing_note(self, midi_note: int, pressed: bool, user_vel: int, hand_mode: str) -> None:
        edu = self.edu
        ev = edu.education_view
        if not pressed:
            edu.edu_user_held_notes.discard(midi_note)
            edu.piano_widget.edu_wrong_notes.discard(midi_note)
            edu.piano_widget.request_redraw()
            return
        edu.edu_user_held_notes.add(midi_note)
        speed_ratio = edu.get_current_tempo_ratio()
        piece_now = (time.perf_counter() - edu.edu_flow_start_time) * speed_ratio
        steps = edu.piece_data.get("steps", []) if edu.piece_data else []
        curr_st = steps[edu.piece_step_idx] if (0 <= edu.piece_step_idx < len(steps)) else {}
        tgt_vel = curr_st.get("vels", {}).get(midi_note, 85)
        dt_ms = (piece_now - float(curr_st.get("time", piece_now))) * 1000.0
        tol = edu.get_note_tolerance_sec() * speed_ratio
        if is_note_valid_in_flowing_window(midi_note, edu.edu_target_chord_set, steps, piece_now, tol, hand_mode):
            ev.lbl_edu_metrics.setText(edu.metrics_tracker.record_hit(True, user_vel, tgt_vel, timing_delta_ms=dt_ms))
            edu.piano_widget.edu_wrong_notes.discard(midi_note)
            edu.piano_widget.edu_correct_notes.add(midi_note)
            if ev.notation_view:
                ev.notation_view.set_cursor_state("correct")
            edu.edu_stats["streak"] += 1
            edu.update_edu_score_label()
        else:
            edu.metrics_tracker.record_hit(False, user_vel, tgt_vel)
            edu.edu_stats["errors"] += 1
            edu.edu_stats["streak"] = 0
            edu.update_edu_score_label()
            edu.piano_widget.edu_wrong_notes.add(midi_note)
            if ev.notation_view:
                ev.notation_view.set_cursor_state("wrong")
        edu.piano_widget.request_redraw()

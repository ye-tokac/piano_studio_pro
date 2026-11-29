"""Gam, akor ve kulak eğitimi egzersiz kurulumu ve önizleme çalıştırıcısı."""

import random
from typing import Any, List, Tuple

from src.education.ear_training import (
    build_ear_prompt_schedule,
    format_ear_hint_text,
    generate_ear_question,
)
from src.education.fingering import compute_scale_or_chord_Traversal_fingers
from src.education.scale_chord_trainer import (
    build_scale_chord_musicxml_steps,
    build_scale_progress_html,
    compute_scale_or_chord_notes,
    format_notes_with_fingers,
)
from src.midi.piece_parser import PieceStepParser
from src.utils.edu_options import combo_canonical, set_combo_canonical
from src.utils.music_theory import CHORDS_DICT, NOTE_NAMES, SCALES_DICT, midi_to_spn


class ExerciseSetupRunner:
    """Gam, akor ve kulak eğitimi soru/alıştırma kurulumu ve önizlemesini yürütür."""

    def __init__(self, edu_ctrl: Any) -> None:
        self.edu = edu_ctrl

    def compute_scale_or_chord(self) -> Tuple[bool, List[int], str]:
        ev = self.edu.education_view
        return compute_scale_or_chord_notes(
            combo_canonical(ev.cmb_edu_mode),
            ev.cmb_edu_root.currentText(),
            combo_canonical(ev.cmb_edu_type),
            ev.spn_edu_octave.value(),
            combo_canonical(ev.cmb_edu_dir),
        )

    def refresh_scale_chord_notation_preview(self) -> None:
        edu = self.edu
        ev = edu.education_view
        if "Parça Çalışması" in combo_canonical(ev.cmb_edu_mode) or not ev.notation_view:
            return
        is_chord, seq, title = self.compute_scale_or_chord()
        ex_steps = build_scale_chord_musicxml_steps(seq, is_chord, include_arpeggio_preview=True)
        f_list = compute_scale_or_chord_Traversal_fingers(
            seq, is_chord, ev.cmb_edu_root.currentText(), combo_canonical(ev.cmb_edu_dir)
        )
        f_dict = {n: f_list[i] for i, n in enumerate(seq) if i < len(f_list)}
        edu.piano_widget.set_education_highlights(
            guide=set(), target=set(), correct=set(seq), wrong=set(), hold_progress={}, fingers=f_dict
        )
        ev.notation_view.load_musicxml(PieceStepParser.steps_to_musicxml(title, ex_steps), title)

    def replay_ear_training_prompt(self) -> None:
        edu = self.edu
        if not edu.ear_prompt_notes:
            return
        edu.clear_step_timers()
        for delay_ms, m_n, pressed, vel in build_ear_prompt_schedule(edu.ear_prompt_notes, edu.ear_is_simultaneous):
            if delay_ms <= 0:
                edu.input_ctrl.trigger_note(m_n, pressed, custom_vel=vel, from_sequencer=True)
            else:
                edu.schedule_step_timer(
                    delay_ms,
                    lambda note=m_n, pr=pressed, v=vel: edu.input_ctrl.trigger_note(
                        note, pr, custom_vel=v, from_sequencer=True
                    ),
                )
        edu.clear_focus()

    def reveal_ear_training_hint(self) -> None:
        edu = self.edu
        if not edu.ear_prompt_notes:
            return
        edu.ear_hint_revealed = True
        edu.education_view.lbl_edu_prompt.setText(format_ear_hint_text(edu.ear_prompt_notes))
        edu.piano_widget.set_education_highlights(
            guide={edu.ear_prompt_notes[0]},
            target=set(edu.ear_prompt_notes),
            correct=set(),
            wrong=set(),
            hold_progress={},
        )
        edu.clear_focus()

    def setup_ear_training_question(self, mode_txt: str) -> None:
        edu = self.edu
        ev = edu.education_view
        q = generate_ear_question(mode_txt, ev.spn_edu_octave.value())
        edu.ear_hint_revealed = False
        edu.edu_note_hold_done.clear()
        edu.edu_chord_completed_waiting_release = False
        edu.ear_prompt_notes = q.notes
        edu.ear_is_simultaneous = q.is_simultaneous
        edu.edu_expected_seq = q.notes
        edu.edu_seq_idx = 0
        edu.edu_target_chord_set = set(q.notes) if q.is_simultaneous else {q.notes[0]}
        edu.edu_current_title = q.title
        ev.lbl_edu_title.setText(q.title)
        ev.lbl_edu_notes_list.setText(q.notes_list_text)
        ev.lbl_edu_prompt.setText(q.prompt_text)
        ev.pbar_edu_hold.setValue(0)
        ev.pbar_edu_hold.setFormat("👂 Ear Quiz Active")
        edu.metrics_tracker.mark_step_ready()
        edu.piano_widget.set_education_highlights(
            guide={q.root_midi}, target=set(), correct=set(), wrong=set(), hold_progress={}, fingers={}
        )
        edu.schedule_step_timer(150, self.replay_ear_training_prompt)

    def setup_scale_or_chord_exercise(self, mode_txt: str, force_new_random: bool) -> None:
        edu = self.edu
        ev = edu.education_view
        is_chord = "Akor" in mode_txt
        if "Rastgele" in mode_txt and force_new_random:
            ev.cmb_edu_root.blockSignals(True)
            ev.cmb_edu_root.setCurrentText(random.choice(NOTE_NAMES))
            ev.cmb_edu_root.blockSignals(False)
            set_combo_canonical(
                ev.cmb_edu_type, random.choice(list(CHORDS_DICT.keys() if is_chord else SCALES_DICT.keys()))
            )

        is_chord, seq, title = self.compute_scale_or_chord()
        edu.edu_expected_seq = seq
        edu.edu_grace_held_notes = set(edu.edu_user_held_notes)
        edu.edu_note_hold_done.clear()
        edu.edu_chord_completed_waiting_release = False
        edu.edu_seq_fingers = compute_scale_or_chord_Traversal_fingers(
            seq, is_chord, ev.cmb_edu_root.currentText(), combo_canonical(ev.cmb_edu_dir)
        )
        edu.metrics_tracker.mark_step_ready()

        if is_chord:
            edu.edu_target_chord_set = set(seq)
            edu.edu_current_title = f"🎹 Chord: {title}"
            f_map = {n: edu.edu_seq_fingers[i] for i, n in enumerate(seq) if i < len(edu.edu_seq_fingers)}
            spn_str = format_notes_with_fingers(seq, f_map)
            ev.lbl_edu_title.setText(edu.edu_current_title)
            ev.lbl_edu_notes_list.setText(f"Chord Notes & Fingering:  {spn_str}")
            ev.pbar_edu_hold.setValue(0)
            ev.pbar_edu_hold.setFormat(f"Chord: 0 / {len(seq)} Notes")
            ev.lbl_edu_prompt.setText(f"👉 Press Chord Notes: {spn_str}")
            ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")
            if ev.notation_view:
                ex_steps = build_scale_chord_musicxml_steps(seq, is_chord=True)
                ev.notation_view.load_musicxml(
                    PieceStepParser.steps_to_musicxml(edu.edu_current_title, ex_steps), edu.edu_current_title
                )
            edu.piano_widget.set_education_highlights(
                guide=set(), target=set(), correct=edu.edu_target_chord_set, wrong=set(), hold_progress={}, fingers=f_map
            )
        else:
            edu.edu_seq_idx = 0
            edu.edu_current_title = f"🎼 Scale: {title}"
            ev.lbl_edu_title.setText(edu.edu_current_title)
            if ev.notation_view:
                ex_steps = build_scale_chord_musicxml_steps(seq, is_chord=False)
                ev.notation_view.load_musicxml(
                    PieceStepParser.steps_to_musicxml(edu.edu_current_title, ex_steps), edu.edu_current_title
                )
            self.prepare_current_scale_note()

    def prepare_current_scale_note(self) -> None:
        edu = self.edu
        ev = edu.education_view
        edu.edu_hold_timer.stop()
        if not edu.edu_expected_seq or edu.edu_seq_idx >= len(edu.edu_expected_seq):
            return
        curr_target = edu.edu_expected_seq[edu.edu_seq_idx]
        if ev.notation_view:
            ev.notation_view.sync_to_ql(float(edu.edu_seq_idx), state="target", force=edu.edu_seq_idx == 0)
        edu.edu_target_chord_set = {curr_target}
        edu.edu_grace_held_notes = set(edu.edu_user_held_notes) - {curr_target}
        edu.edu_note_hold_done.clear()
        edu.edu_chord_completed_waiting_release = False
        ev.lbl_edu_notes_list.setText(build_scale_progress_html(edu.edu_expected_seq, edu.edu_seq_idx))
        edu.metrics_tracker.mark_step_ready()
        curr_f = edu.edu_seq_fingers[edu.edu_seq_idx] if edu.edu_seq_idx < len(edu.edu_seq_fingers) else 1
        pct = int((edu.edu_seq_idx / max(1, len(edu.edu_expected_seq))) * 100)
        ev.pbar_edu_hold.setValue(pct)
        ev.pbar_edu_hold.setFormat(f"Scale: {edu.edu_seq_idx + 1} / {len(edu.edu_expected_seq)} ({pct}%)")
        ev.lbl_edu_prompt.setText(
            f"👉 Next Note: {midi_to_spn(curr_target)} [Finger: {curr_f}]  ({edu.edu_seq_idx + 1}/{len(edu.edu_expected_seq)})"
        )
        ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")
        edu.piano_widget.set_education_highlights(
            guide=set(),
            target={curr_target},
            correct=set(edu.edu_expected_seq),
            wrong=set(),
            hold_progress={},
            fingers={curr_target: curr_f},
        )

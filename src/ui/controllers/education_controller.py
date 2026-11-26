"""Klasik eğitim oturum durumu, mod/el/pedal geçişi ve alt çalıştırıcı koordinatörü."""

from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget

from src.education.ab_loop_manager import compute_speed_trainer_bump
from src.education.auto_hand_scheduler import AutoHandScheduler
from src.education.metrics import PerformanceMetricsTracker
from src.ui.controllers.education_input_evaluator import EducationInputEvaluator
from src.ui.controllers.exercise_setup_runner import ExerciseSetupRunner
from src.ui.controllers.piece_practice_runner import PiecePracticeRunner
from src.utils.music_theory import CHORDS_DICT, SCALES_DICT


class EducationController:
    """Klasik eğitim oturum durumu, mod/el/pedal geçişi ve egzersiz akışı koordinatörü."""

    def __init__(
        self, parent: QWidget, global_settings: Dict[str, Any], custom_driver: Any,
        sequencer: Any, auto_hand_scheduler: AutoHandScheduler,
        save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None],
        get_note_tolerance_sec_cb: Callable[[], float], update_notation_ab_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.custom_driver = custom_driver
        self.sequencer = sequencer
        self.auto_hand_scheduler = auto_hand_scheduler

        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self._get_note_tolerance_sec_cb = get_note_tolerance_sec_cb
        self._update_notation_ab_cb = update_notation_ab_cb

        self.edu_active: bool = False
        self.edu_expected_seq: List[int] = []
        self.edu_seq_idx: int = 0
        self.edu_seq_fingers: List[int] = []
        self.edu_target_chord_set: Set[int] = set()
        self.edu_user_held_notes: Set[int] = set()
        self.edu_grace_held_notes: Set[int] = set()
        self.edu_chord_completed_waiting_release: bool = False
        self.edu_stats: Dict[str, int] = {"completed": 0, "errors": 0, "streak": 0}
        self.metrics_tracker = PerformanceMetricsTracker()
        self.ear_prompt_notes: List[int] = []
        self.ear_is_simultaneous: bool = False
        self.ear_hint_revealed: bool = False
        self.edu_current_title: str = ""
        self.piece_data: Optional[dict] = None
        self.piece_step_idx: int = 0
        self.edu_note_hold_done: Set[int] = set()
        self.edu_step_target_pedals: Dict[str, float] = {}
        self.edu_wait_step_ready_time: float = 0.0
        self.edu_flow_active: bool = False
        self.edu_flow_paused: bool = False
        self.edu_flow_offset_sec: float = 0.0
        self.edu_flow_start_time: float = 0.0
        self.edu_flow_last_step_idx: int = -1
        self.edu_preview_playing: bool = False
        self.edu_preview_paused: bool = False
        self.edu_preview_offset_sec: float = 0.0

        self.education_view: Any = None
        self.performance_view: Any = None
        self.waterfall_view: Any = None
        self.top_bar: Any = None
        self.piano_widget: Any = None
        self.input_ctrl: Any = None
        self.perf_ctrl: Any = None

        self.exercise_runner = ExerciseSetupRunner(self)
        self.piece_runner = PiecePracticeRunner(self)
        self.input_evaluator = EducationInputEvaluator(self)

        self.edu_hold_timer = QTimer(parent)
        self.edu_hold_timer.setInterval(20)
        self.edu_hold_timer.timeout.connect(self._tick_education_hold_timer)

    def attach_views(
        self, *, education_view: Any, performance_view: Any, waterfall_view: Any,
        top_bar: Any, piano_widget: Any, input_ctrl: Any, perf_ctrl: Any,
    ) -> None:
        self.education_view = education_view
        self.performance_view = performance_view
        self.waterfall_view = waterfall_view
        self.top_bar = top_bar
        self.piano_widget = piano_widget
        self.input_ctrl = input_ctrl
        self.perf_ctrl = perf_ctrl

    def clear_focus(self) -> None:
        self._clear_focus_cb()

    def get_note_tolerance_sec(self) -> float:
        return self._get_note_tolerance_sec_cb()

    def clear_step_timers(self) -> None:
        self.auto_hand_scheduler.clear_step_timers()

    def release_all_auto_hand_notes(self) -> None:
        self.auto_hand_scheduler.release_all_auto_notes()

    def clean_all_hanging_voices(self) -> None:
        if self.input_ctrl is not None:
            self.input_ctrl.clean_all_hanging_voices()

    def _stop_preview_cleanly(self) -> None:
        if not self.edu_preview_playing:
            return
        if self.perf_ctrl is not None:
            self.perf_ctrl.stop_playback()
            return
        self.sequencer.stop_playback(reset_pause=True)
        self.edu_preview_playing = False
        self.edu_preview_paused = False
        if self.education_view is not None:
            self.education_view.btn_edu_preview.setText("🔊 Örnek Dinle")
            self.education_view.btn_edu_pause.setText("⏸️ Duraklat")

    def schedule_step_timer(self, delay_ms: int, callback: Callable[[], None]) -> None:
        self.auto_hand_scheduler.schedule_step_callback(delay_ms, callback)

    def trigger_auto_hand_notes(self, auto_notes: set, durs: dict, vels: dict, speed_ratio: float) -> None:
        self.auto_hand_scheduler.trigger_auto_notes(auto_notes, durs, vels, speed_ratio)

    def trigger_auto_step_pedals(self, pedals_dict: dict, pedal_vals: dict) -> None:
        for p_key in ("sustain", "sostenuto", "soft"):
            cfg = self.global_settings["pedals"][p_key]
            cc = cfg["cc"]
            if p_key in pedals_dict:
                val = pedal_vals.get(p_key, cfg["val_on"])
                self.input_ctrl.pedal_states[p_key] = True
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cc, val)
                self.input_ctrl.send_raw_midi([0xB0, cc, val])
                self.input_ctrl.update_pedal_indicator_ui(p_key, True, val / 127.0)
            elif p_key not in self.input_ctrl.physical_pedal_keys_down:
                val = cfg["val_off"]
                self.input_ctrl.pedal_states[p_key] = False
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cc, val)
                self.input_ctrl.send_raw_midi([0xB0, cc, val])
                self.input_ctrl.update_pedal_indicator_ui(p_key, False, 0.0)

    def get_current_tempo_ratio(self) -> float:
        return max(0.25, self.education_view.spn_edu_tempo_pct.value() / 100.0)

    def sync_tempo_from_perf(self, val: int) -> None:
        spn = self.education_view.spn_edu_tempo_pct
        if spn.value() != val:
            spn.blockSignals(True)
            spn.setValue(val)
            spn.blockSignals(False)
            self._recalculate_active_step_tempo()

    def on_edu_tempo_changed(self, val: int) -> None:
        spn_p = self.performance_view.spn_perf_tempo_pct
        if spn_p.value() != val:
            spn_p.blockSignals(True)
            spn_p.setValue(val)
            spn_p.blockSignals(False)
        self._recalculate_active_step_tempo()

    def sync_tempo_from_waterfall(self, val: int) -> None:
        if self.education_view.spn_edu_tempo_pct.value() != val:
            self.education_view.spn_edu_tempo_pct.setValue(val)

    def on_edu_hand_changed(self, _txt: str) -> None:
        self.clear_step_timers()
        self.clean_all_hanging_voices()
        self.piece_step_idx = 0
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=False)
        self._clear_focus_cb()

    def on_edu_pedal_changed(self, txt: str) -> None:
        self.global_settings["edu_pedal_txt"] = txt
        if self.waterfall_view is not None:
            idx = self.education_view.cmb_edu_pedal.currentIndex()
            if self.waterfall_view.cmb_pedal.currentIndex() != idx:
                self.waterfall_view.cmb_pedal.blockSignals(True)
                self.waterfall_view.cmb_pedal.setCurrentIndex(idx)
                self.waterfall_view.cmb_pedal.blockSignals(False)
        self._save_settings_cb()
        self.clean_all_hanging_voices()
        self.setup_edu_exercise(force_new_random=False)

    def _recalculate_active_step_tempo(self) -> None:
        if not self.edu_active:
            return
        mode_txt = self.education_view.cmb_edu_mode.currentText()
        if "Parça Çalışması: Akıcı Eşlik" in mode_txt:
            self.start_flowing_accompaniment(reset_pos=False)
        elif "Parça Çalışması: Beklemeli" in mode_txt:
            self.prepare_current_piece_step(trigger_auto=False)
        else:
            self.setup_edu_exercise(force_new_random=False)

    def apply_auto_speed_trainer_bump(self) -> Optional[int]:
        ev = self.education_view
        new_v = compute_speed_trainer_bump(
            ev.chk_edu_speed_trainer.isChecked(),
            ev.spn_edu_tempo_pct.value(),
            ev.spn_edu_target_tempo.value(),
        )
        if new_v is not None:
            ev.spn_edu_tempo_pct.setValue(new_v)
        return new_v

    def update_edu_score_label(self) -> None:
        c, e, s = self.edu_stats["completed"], self.edu_stats["errors"], self.edu_stats["streak"]
        self.education_view.lbl_edu_score.setText(f"✅ {c}  |  ❌ {e}  |  🔥 {s}")

    def reset_edu_stats(self) -> None:
        self.edu_stats = {"completed": 0, "errors": 0, "streak": 0}
        self.metrics_tracker.reset()
        self.education_view.lbl_edu_metrics.setText("⏱️ Ritim: --- | 💥 Dinamik: ---")
        self.update_edu_score_label()
        self._clear_focus_cb()

    def on_scale_chord_param_changed(self) -> None:
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=False)
        else:
            self.refresh_scale_chord_notation_preview()
        self._clear_focus_cb()

    def on_edu_mode_changed(self, mode_txt: str) -> None:
        self._stop_preview_cleanly()
        ev = self.education_view
        is_piece = "Parça Çalışması" in mode_txt
        is_ear = "Kulak Eğitimi" in mode_txt
        is_chord = "Akor" in mode_txt
        is_random = ("Rastgele" in mode_txt) or is_ear

        for widget, vis in (
            (ev.w_edu_source, is_piece),
            (ev.cmb_edu_hand, is_piece),
            (ev.cmb_edu_pedal, is_piece),
            (ev.spn_edu_tempo_pct, not is_ear),
            (ev.cmb_edu_root, not is_piece and not is_random),
            (ev.spn_edu_octave, not is_piece),
            (ev.cmb_edu_type, not is_piece and not is_random),
            (ev.cmb_edu_dir, not is_piece and not is_ear),
        ):
            ev.set_form_row_visible(widget, vis)

        ev.grp_ab.setVisible(is_piece)
        ev.btn_edu_preview.setVisible(not is_ear)
        ev.btn_edu_pause.setVisible(is_piece)
        ev.btn_ear_replay.setVisible(is_ear)
        ev.btn_ear_hint.setVisible(is_ear)
        ev.btn_ear_replay.setEnabled(is_ear)
        ev.btn_ear_hint.setEnabled(is_ear)

        if not is_piece:
            ev.lbl_midi_warning.setVisible(False)
            if ev.notation_view:
                ev.notation_view.set_ab_loop_highlight(False, 0.0, 0.0)
            for cmb, items in (
                (ev.cmb_edu_type, list(CHORDS_DICT.keys()) if is_chord else list(SCALES_DICT.keys())),
                (
                    ev.cmb_edu_dir,
                    ["Kök Durumu (Root Position)", "1. Çevrim (1st Inversion)", "2. Çevrim (2nd Inversion)"]
                    if is_chord
                    else ["Çıkıcı ve İnici (Tam)", "Yalnızca Çıkıcı (Ascending)", "Yalnızca İnici (Descending)"],
                ),
            ):
                prev = cmb.currentText()
                cmb.blockSignals(True)
                cmb.clear()
                cmb.addItems(items)
                if prev in items:
                    cmb.setCurrentText(prev)
                cmb.blockSignals(False)
            if not self.edu_active and not is_ear:
                self.refresh_scale_chord_notation_preview()
        else:
            self.piano_widget.clear_education_highlights()
            ev.lbl_midi_warning.setVisible(False)
            if ev.notation_view and self.piece_data and self.piece_data.get("musicxml_str"):
                ev.notation_view.load_musicxml(self.piece_data["musicxml_str"], self.piece_data["title"])
                self._update_notation_ab_cb()

        self.global_settings["edu_mode_txt"] = mode_txt
        self._save_settings_cb()
        self.clear_step_timers()
        self.clean_all_hanging_voices()
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=is_random)
        self._clear_focus_cb()

    def toggle_education_mode(self, checked: bool) -> None:
        ev = self.education_view
        self.edu_active = checked
        if checked:
            self._stop_preview_cleanly()
            ev.btn_edu_toggle.setText("⏹️ Eğitimi Durdur")
            ev.btn_edu_toggle.setStyleSheet("background-color: #06d6a0; color: #000; font-weight: bold;")
            self.setup_edu_exercise(force_new_random="Rastgele" in ev.cmb_edu_mode.currentText())
        else:
            self.edu_flow_active = False
            self.edu_flow_paused = False
            self.edu_hold_timer.stop()
            self.perf_ctrl.pedal_playback_timer.stop()
            self.clear_step_timers()
            if not self.edu_preview_playing:
                self.sequencer.stop_playback(reset_pause=True)
            self.clean_all_hanging_voices()
            self.perf_ctrl.reset_all_pedal_edu_visuals()
            ev.btn_edu_toggle.setText("🎓 Eğitimi Başlat")
            ev.btn_edu_toggle.setStyleSheet("font-weight: bold;")
            ev.btn_edu_pause.setText("⏸️ Duraklat")
            ev.lbl_edu_title.setText("Eğitim Modu Kapalı")
            ev.pbar_edu_hold.setValue(0)
            ev.pbar_edu_hold.setFormat("Kapalı")
            ev.lbl_edu_prompt.setText("Beklenen: ---")
            if "Parça Çalışması" not in ev.cmb_edu_mode.currentText():
                _, seq, _ = self.compute_scale_or_chord()
                self.piano_widget.set_education_highlights(guide=set(), target=set(), correct=set(seq), wrong=set(), hold_progress={})
            else:
                self.piano_widget.clear_education_highlights()
        self._clear_focus_cb()

    def on_edu_reset_to_start_clicked(self) -> None:
        self.clear_step_timers()
        self.clean_all_hanging_voices()
        self.edu_preview_offset_sec = 0.0
        self.edu_flow_offset_sec = 0.0
        self.piece_step_idx = 0
        self._stop_preview_cleanly()
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=True)
        else:
            self.refresh_scale_chord_notation_preview()

    def setup_edu_exercise(self, force_new_random: bool = False) -> None:
        if not self.edu_active:
            return
        self.edu_flow_active = False
        self.edu_hold_timer.stop()
        self.perf_ctrl.pedal_playback_timer.stop()
        self.clear_step_timers()
        self.perf_ctrl.reset_all_pedal_edu_visuals()
        self.edu_step_target_pedals.clear()
        mode_txt = self.education_view.cmb_edu_mode.currentText()

        if "Kulak Eğitimi" in mode_txt:
            self.sequencer.stop_playback(reset_pause=True)
            self.exercise_runner.setup_ear_training_question(mode_txt)
        elif "Parça Çalışması" in mode_txt:
            if force_new_random:
                self.piece_step_idx = 0
            if "Akıcı Eşlik" in mode_txt:
                self.start_flowing_accompaniment(reset_pos=force_new_random)
            else:
                self.sequencer.stop_playback(reset_pause=True)
                self.prepare_current_piece_step(trigger_auto=True)
        else:
            self.exercise_runner.setup_scale_or_chord_exercise(mode_txt, force_new_random)

    # --- Alt Çalıştırıcılara İnce Yönlendirmeler ---
    def compute_scale_or_chord(self) -> Tuple[bool, List[int], str]:
        return self.exercise_runner.compute_scale_or_chord()

    def refresh_scale_chord_notation_preview(self) -> None:
        self.exercise_runner.refresh_scale_chord_notation_preview()

    def replay_ear_training_prompt(self) -> None:
        self.exercise_runner.replay_ear_training_prompt()

    def reveal_ear_training_hint(self) -> None:
        self.exercise_runner.reveal_ear_training_hint()

    def prepare_current_scale_note(self) -> None:
        self.exercise_runner.prepare_current_scale_note()

    def start_flowing_accompaniment(self, reset_pos: bool = True) -> None:
        self.piece_runner.start_flowing_accompaniment(reset_pos=reset_pos)

    def prepare_current_piece_step(self, trigger_auto: bool = True) -> None:
        self.piece_runner.prepare_current_piece_step(trigger_auto=trigger_auto)

    def tick_flowing_accompaniment(self) -> None:
        self.piece_runner.tick_flowing_accompaniment()

    def _tick_education_hold_timer(self) -> None:
        if self.edu_active and "Akıcı Eşlik" in self.education_view.cmb_edu_mode.currentText() and self.edu_flow_active:
            self.piece_runner.tick_flowing_accompaniment()

    def process_education_pedal_input(self, p_type: str, is_down: bool, val: int) -> None:
        self.input_evaluator.process_education_pedal_input(p_type, is_down, val)

    def process_education_input(self, midi_note: int, pressed: bool, user_vel: int = 85) -> None:
        self.input_evaluator.process_education_input(midi_note, pressed, user_vel)

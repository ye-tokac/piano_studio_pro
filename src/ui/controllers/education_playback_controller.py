"""Education preview playback, pause/resume, and notation click-to-seek controller."""

import time
from typing import Any, Callable, Dict, List, Tuple

from PyQt6.QtWidgets import QMessageBox, QWidget

from src.education.scale_chord_trainer import build_scale_chord_musicxml_steps
from src.midi.piece_parser import PieceStepParser
from src.utils.edu_options import combo_canonical
from src.utils.i18n import t


class EducationPlaybackController:
    """Controller for preview playback, pause/resume, and seeking from notation."""

    def __init__(
        self,
        parent: QWidget,
        custom_driver: Any,
        sequencer: Any,
        input_ctrl: Any,
        perf_ctrl: Any,
        edu_ctrl: Any,
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.custom_driver = custom_driver
        self.sequencer = sequencer
        self.input_ctrl = input_ctrl
        self.perf_ctrl = perf_ctrl
        self.edu_ctrl = edu_ctrl
        self._clear_focus_cb = clear_focus_cb

        self.education_view: Any = None
        self.performance_view: Any = None
        self.waterfall_view: Any = None
        self.top_bar: Any = None
        self.piano_widget: Any = None

    def attach_views(
        self,
        *,
        education_view: Any,
        performance_view: Any,
        waterfall_view: Any,
        top_bar: Any,
        piano_widget: Any,
    ) -> None:
        self.education_view = education_view
        self.performance_view = performance_view
        self.waterfall_view = waterfall_view
        self.top_bar = top_bar
        self.piano_widget = piano_widget

    def on_sequencer_finger_event(self, midi_note: int, finger: int) -> None:
        if self.piano_widget is None:
            return
        if finger > 0:
            self.piano_widget.edu_finger_hints[midi_note] = finger
        else:
            self.piano_widget.edu_finger_hints.pop(midi_note, None)
        self.piano_widget.request_redraw()

    def on_notation_render_will_start(self, reason: str) -> None:
        edu = self.edu_ctrl
        if self.sequencer.is_playing() or (edu.edu_flow_active and not edu.edu_flow_paused):
            self.toggle_pause_playback(auto_reason=reason)

    def toggle_pause_playback(self, _checked: bool = False, auto_reason: str = "") -> None:
        edu = self.edu_ctrl
        ev = self.education_view
        pv = self.performance_view
        speed_ratio = edu.get_current_tempo_ratio()
        reason_suffix = f" [{auto_reason}]" if auto_reason else ""

        if edu.edu_preview_playing:
            if self.sequencer.is_playing():
                paused_s = self.sequencer.pause_playback()
                self.perf_ctrl.pedal_playback_timer.stop()
                self.input_ctrl.clean_all_hanging_voices()
                edu.edu_preview_paused = True
                edu.edu_preview_offset_sec = paused_s
                ev.btn_edu_pause.setText(t("ctrl.edu_resume"))
                ev.lbl_edu_prompt.setText(f"⏸️ Preview Paused ({paused_s:.1f}s){reason_suffix}")
                ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")
            elif edu.edu_preview_paused:
                edu.edu_preview_paused = False
                ev.btn_edu_pause.setText(t("edu.pause"))
                offset_s = edu.edu_preview_offset_sec
                if "Parça Çalışması" in combo_canonical(ev.cmb_edu_mode) and edu.piece_data:
                    piece_tl = [(float(st["time"]), float(st.get("ql", 0.0))) for st in edu.piece_data.get("steps", [])]
                    self.perf_ctrl.start_pedal_bars_for_playback(
                        edu.piece_data["events"], speed_ratio, ql_timeline=piece_tl, start_offset=offset_s
                    )
                    self.sequencer.start_playback(edu.piece_data["events"], speed_ratio=speed_ratio, start_offset=offset_s)
                else:
                    self.perf_ctrl.start_pedal_bars_for_playback(
                        self.sequencer._cached_events,
                        speed_ratio,
                        ql_timeline=self.perf_ctrl.playback_ql_timeline,
                        start_offset=offset_s,
                    )
                    self.sequencer.resume_playback(speed_ratio=speed_ratio)
                ev.lbl_edu_prompt.setText(f"🔊 Resuming Preview ({offset_s:.1f}s)...")
            self._clear_focus_cb()
            return

        if edu.edu_active and "Akıcı Eşlik" in combo_canonical(ev.cmb_edu_mode) and edu.edu_flow_active:
            if not edu.edu_flow_paused:
                paused_s = max(0.0, (time.perf_counter() - edu.edu_flow_start_time) * speed_ratio)
                edu.edu_flow_paused = True
                edu.edu_flow_offset_sec = paused_s
                edu.edu_hold_timer.stop()
                self.input_ctrl.clean_all_hanging_voices()
                ev.btn_edu_pause.setText(t("ctrl.edu_resume"))
                ev.lbl_edu_prompt.setText(f"⏸️ Flowing Accompaniment Paused ({paused_s:.1f}s){reason_suffix}")
            else:
                edu.edu_flow_paused = False
                edu.edu_flow_start_time = time.perf_counter() - (edu.edu_flow_offset_sec / speed_ratio)
                ev.btn_edu_pause.setText(t("edu.pause"))
                edu.edu_hold_timer.start()
                ev.lbl_edu_prompt.setText(f"🌊 Flowing Accompaniment Resumed ({edu.edu_flow_offset_sec:.1f}s)...")
            self._clear_focus_cb()
            return

        if self.sequencer.is_playing():
            paused_s = self.sequencer.pause_playback()
            self.perf_ctrl.pedal_playback_timer.stop()
            self.input_ctrl.clean_all_hanging_voices()
            self.perf_ctrl.perf_playback_paused = True
            self.perf_ctrl.perf_playback_offset_sec = paused_s
            pv.btn_pause_perf.setText(t("ctrl.edu_resume"))
            pv.lbl_rec_status.setText(f"⏸ Paused ({paused_s:.1f}s){reason_suffix}")
        elif self.perf_ctrl.perf_playback_paused and self.perf_ctrl.recorded_events:
            self.perf_ctrl.perf_playback_paused = False
            pv.btn_pause_perf.setText(t("perf.pause"))
            offset_s = self.perf_ctrl.perf_playback_offset_sec
            self.perf_ctrl.start_pedal_bars_for_playback(
                self.perf_ctrl.recorded_events, speed_ratio, start_offset=offset_s
            )
            self.sequencer.start_playback(
                self.perf_ctrl.recorded_events, speed_ratio=speed_ratio, start_offset=offset_s
            )
            pv.lbl_rec_status.setText(f"▶ Resuming ({offset_s:.1f}s)...")
        self._clear_focus_cb()

    def on_notation_seek_requested(self, target_ql: float) -> None:
        edu = self.edu_ctrl
        ev = self.education_view
        mode_txt = combo_canonical(ev.cmb_edu_mode)
        speed_ratio = edu.get_current_tempo_ratio()

        if "Parça Çalışması" in mode_txt and edu.piece_data and edu.piece_data.get("steps"):
            steps = edu.piece_data["steps"]
            best_idx = min(range(len(steps)), key=lambda i: abs(float(steps[i].get("ql", 0.0)) - target_ql))
            target_sec = float(steps[best_idx]["time"])
            actual_ql = float(steps[best_idx].get("ql", target_ql))

            self.perf_ctrl.pedal_playback_timer.stop()
            edu.piece_step_idx = best_idx
            edu.edu_preview_offset_sec = target_sec
            edu.edu_flow_offset_sec = target_sec
            if ev.notation_view:
                ev.notation_view.sync_to_ql(
                    actual_ql, state="flowing" if edu.edu_preview_playing else "target", force=True
                )

            if edu.edu_preview_playing and self.sequencer.is_playing():
                self.sequencer.stop_playback(reset_pause=False)
                self.input_ctrl.clean_all_hanging_voices()
                piece_tl = [(float(st["time"]), float(st.get("ql", 0.0))) for st in steps]
                self.perf_ctrl.start_pedal_bars_for_playback(
                    edu.piece_data["events"], speed_ratio, ql_timeline=piece_tl, start_offset=target_sec
                )
                self.sequencer.start_playback(edu.piece_data["events"], speed_ratio=speed_ratio, start_offset=target_sec)
                ev.lbl_edu_prompt.setText(f"⏩ Jumped to: Step {best_idx + 1}/{len(steps)} ({target_sec:.1f}s)")
                return

            if edu.edu_preview_playing and edu.edu_preview_paused:
                pct = int(((best_idx + 1) / max(1, len(steps))) * 100)
                ev.pbar_edu_hold.setValue(pct)
                ev.pbar_edu_hold.setFormat(f"⏸️ Step {best_idx + 1}/{len(steps)} ({pct}%)")
                ev.lbl_edu_prompt.setText(f"🎯 Step {best_idx + 1}/{len(steps)} selected — click '▶️ Resume' to start from here.")
                return

            if edu.edu_active:
                edu.clear_step_timers()
                self.input_ctrl.clean_all_hanging_voices()
                if "Akıcı Eşlik" in mode_txt:
                    edu.edu_flow_start_time = time.perf_counter() - (target_sec / speed_ratio)
                    edu.edu_flow_last_step_idx = -1
                    if edu.edu_flow_paused:
                        edu.tick_flowing_accompaniment()
                else:
                    edu.prepare_current_piece_step(trigger_auto=True)
                return

            ev.lbl_edu_prompt.setText(f"🎯 Start Selected: Step {best_idx + 1}/{len(steps)} ({target_sec:.1f}s)")
            return

        if edu.edu_expected_seq:
            edu.edu_seq_idx = max(0, min(len(edu.edu_expected_seq) - 1, int(round(target_ql))))
            if edu.edu_active and "Gam" in mode_txt:
                edu.prepare_current_scale_note()

    def preview_current_exercise(self) -> None:
        edu = self.edu_ctrl
        ev = self.education_view
        if edu.edu_active:
            ev.btn_edu_toggle.blockSignals(True)
            ev.btn_edu_toggle.setChecked(False)
            ev.btn_edu_toggle.blockSignals(False)
            edu.toggle_education_mode(False)

        if edu.edu_preview_playing:
            self.sequencer.stop_playback(reset_pause=True)
            self.perf_ctrl.pedal_playback_timer.stop()
            self.input_ctrl.clean_all_hanging_voices()
            self.perf_ctrl.reset_all_pedal_edu_visuals()
            if self.piano_widget is not None:
                self.piano_widget.edu_finger_hints.clear()
                self.piano_widget.request_redraw()
            edu.edu_preview_playing = False
            edu.edu_preview_paused = False
            ev.btn_edu_preview.setText(t("edu.preview"))
            ev.btn_edu_pause.setText(t("edu.pause"))
            ev.lbl_edu_prompt.setText("■ Preview stopped.")
            self._clear_focus_cb()
            return

        mode_txt = combo_canonical(ev.cmb_edu_mode)
        speed_ratio = edu.get_current_tempo_ratio()

        if "Parça Çalışması" in mode_txt:
            if not edu.piece_data or not edu.piece_data.get("events"):
                QMessageBox.information(self.parent, "Info", "Please load a MusicXML or MIDI piece first.")
                self._clear_focus_cb()
                return
            if self.custom_driver.active:
                self.custom_driver.prewarm_notes(
                    e["note"] for e in edu.piece_data["events"] if e.get("type") == "note_on"
                )
            steps = edu.piece_data.get("steps", [])
            if 0 <= edu.piece_step_idx < len(steps):
                start_offset = float(steps[edu.piece_step_idx]["time"])
                start_ql = float(steps[edu.piece_step_idx].get("ql", 0.0))
            else:
                start_offset, start_ql = 0.0, 0.0
            edu.edu_preview_playing = True
            edu.edu_preview_paused = False
            edu.edu_preview_offset_sec = start_offset
            ev.btn_edu_preview.setText("⏹️ Stop Preview")
            ev.btn_edu_pause.setText("⏸️ Pause")
            ev.lbl_edu_prompt.setText(f"🔊 Previewing Piece: {edu.piece_data['title']} (Step {edu.piece_step_idx + 1})")
            ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #8ecae6; padding: 2px;")
            piece_tl = [(float(st["time"]), float(st.get("ql", 0.0))) for st in steps]
            if ev.notation_view:
                ev.notation_view.sync_to_ql(start_ql, state="flowing", force=True)
            self.perf_ctrl.start_pedal_bars_for_playback(
                edu.piece_data["events"], speed_ratio, ql_timeline=piece_tl, start_offset=start_offset
            )
            self.sequencer.start_playback(edu.piece_data["events"], speed_ratio=speed_ratio, start_offset=start_offset)
            self._clear_focus_cb()
            return

        is_chord, seq, title = edu.compute_scale_or_chord()
        self.piano_widget.set_education_highlights(guide=set(), target=set(), correct=set(seq), wrong=set(), hold_progress={})
        events, preview_tl = self._build_scale_chord_preview_events(is_chord, seq, title)
        if events:
            if self.custom_driver.active:
                self.custom_driver.prewarm_notes(e["note"] for e in events if e.get("type") == "note_on")
            edu.edu_preview_playing = True
            edu.edu_preview_paused = False
            edu.edu_preview_offset_sec = 0.0
            ev.btn_edu_preview.setText("⏹️ Stop Preview")
            ev.btn_edu_pause.setText("⏸️ Pause")
            ev.lbl_edu_prompt.setText(f"🔊 Previewing Exercise: {title}")
            ev.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #8ecae6; padding: 2px;")
            self.perf_ctrl.start_pedal_bars_for_playback(events, speed_ratio, ql_timeline=preview_tl, start_offset=0.0)
            self.sequencer.start_playback(events, speed_ratio=speed_ratio, start_offset=0.0)
        self._clear_focus_cb()

    def _build_scale_chord_preview_events(
        self, is_chord: bool, seq: List[int], title: str
    ) -> Tuple[List[Dict[str, Any]], List[Tuple[float, float]]]:
        ev = self.education_view
        ex_steps = build_scale_chord_musicxml_steps(seq, is_chord, include_arpeggio_preview=True)
        if ev.notation_view:
            ev.notation_view.load_musicxml(PieceStepParser.steps_to_musicxml(title, ex_steps), title)
        events: List[Dict[str, Any]] = []
        preview_tl: List[Tuple[float, float]] = []
        if is_chord:
            t = 0.05
            events.append({"time": t, "type": "cc", "cc": 64, "val": 127})
            for idx_n, n in enumerate(seq):
                events.append({"time": t, "type": "note_on", "note": n, "vel": min(120, 78 + idx_n * 6), "ql": float(idx_n)})
                events.append({"time": t + 0.28, "type": "note_off", "note": n, "vel": 0, "ql": float(idx_n)})
                preview_tl.append((t, float(idx_n)))
                t += 0.22
            t += 0.15
            chord_ql = float(len(seq))
            preview_tl.append((t, chord_ql))
            for idx_n, n in enumerate(seq):
                events.append({"time": t, "type": "note_on", "note": n, "vel": 96 if idx_n > 0 else 104, "ql": chord_ql})
                events.append({"time": t + 1.1, "type": "note_off", "note": n, "vel": 0, "ql": chord_ql})
            events.append({"time": t + 1.12, "type": "cc", "cc": 64, "val": 0})
        else:
            t = 0.05
            for idx_n, n in enumerate(seq):
                events.append({"time": t, "type": "note_on", "note": n, "vel": 95 if idx_n == 0 else 82, "ql": float(idx_n)})
                events.append({"time": t + 0.24, "type": "note_off", "note": n, "vel": 0, "ql": float(idx_n)})
                preview_tl.append((t, float(idx_n)))
                t += 0.26
        return events, preview_tl

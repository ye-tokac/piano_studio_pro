"""Metronome, SMF recording library, play/pause, and playback pedal bar controller."""

import datetime
import os
import shutil
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFileDialog, QListWidgetItem, QMessageBox, QWidget

from src.education.classical_engine import (
    compute_playback_pedal_visual,
    compute_ql_timeline_position,
)
from src.midi.piece_parser import PieceLoaderThread, PieceStepParser
from src.midi.recorder import (
    delete_recording_file,
    list_library_files,
    rename_recording_file,
    write_smf_to_disk,
)
from src.utils.constants import PIECES_DIR, RECORDINGS_DIR
from src.utils.i18n import t
from src.utils.logger import logger


class PerformanceController:
    """Manages metronome, recording library CRUD, SMF recording, and playback lifecycle."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        metronome: Any,
        sequencer: Any,
        custom_driver: Any,
        get_pedal_states_cb: Callable[[], Dict[str, bool]],
        get_tempo_ratio_cb: Callable[[], float],
        clean_hanging_voices_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.metronome = metronome
        self.sequencer = sequencer
        self.custom_driver = custom_driver

        self._get_pedal_states_cb = get_pedal_states_cb
        self._get_tempo_ratio_cb = get_tempo_ratio_cb
        self._clean_hanging_voices_cb = clean_hanging_voices_cb
        self._clear_focus_cb = clear_focus_cb

        self.is_recording: bool = False
        self.record_start_time: float = 0.0
        self.recorded_events: List[Dict[str, Any]] = []
        self.perf_playback_paused: bool = False
        self.perf_playback_offset_sec: float = 0.0

        self.playback_pedal_spans: List[dict] = []
        self.playback_ql_timeline: List[Tuple[float, float]] = []
        self.playback_ql_times: List[float] = []
        self.playback_start_clock: float = 0.0
        self.playback_speed_ratio: float = 1.0

        self._rec_loader_thread: Optional[PieceLoaderThread] = None
        self._rec_load_token: int = 0

        self.performance_view: Any = None
        self.education_view: Any = None
        self.top_bar: Any = None
        self.piano_widget: Any = None
        self.edu_ctrl: Any = None

        self.metro_ui_timer = QTimer(parent)
        self.metro_ui_timer.timeout.connect(self.poll_metronome_beat)

        self.pedal_playback_timer = QTimer(parent)
        self.pedal_playback_timer.setInterval(25)
        self.pedal_playback_timer.timeout.connect(self._tick_playback_pedal_bars)

    def attach_views(
        self,
        *,
        performance_view: Any,
        education_view: Any,
        top_bar: Any,
        piano_widget: Any,
        edu_ctrl: Any = None,
    ) -> None:
        self.performance_view = performance_view
        self.education_view = education_view
        self.top_bar = top_bar
        self.piano_widget = piano_widget
        self.edu_ctrl = edu_ctrl

    # --- Metronome ---
    def toggle_metronome(self, checked: bool) -> None:
        tb = self.top_bar
        if tb is None:
            return
        if checked:
            self.metronome.bpm = tb.spn_bpm.value()
            self.metronome.start()
            self.metro_ui_timer.start(40)
            tb.btn_metro_toggle.setText(t("top_bar.metro_stop"))
        else:
            self.metro_ui_timer.stop()
            self.metronome.stop()
            tb.btn_metro_toggle.setText(t("top_bar.metro_start"))
            tb.lbl_metro_beat.setText(t("top_bar.metro_beat_empty"))
        self._clear_focus_cb()

    def on_bpm_changed(self, val: int) -> None:
        self.metronome.bpm = val

    def on_sig_changed(self, txt: str) -> None:
        self.metronome.beats_per_bar = int(txt.split("/")[0])
        self._clear_focus_cb()

    def poll_metronome_beat(self) -> None:
        if self.metronome.stream is not None and self.top_bar is not None:
            self.top_bar.lbl_metro_beat.setText(
                t("top_bar.metro_beat", beat=self.metronome.current_beat, total=self.metronome.beats_per_bar)
            )

    # --- Playback Pedal Bars & Cursor Tracking ---
    def reset_all_pedal_edu_visuals(self) -> None:
        if self.top_bar is None:
            return
        for w in self.top_bar.lbl_pedals.values():
            if hasattr(w, "reset_edu"):
                w.reset_edu()

    def start_pedal_bars_for_playback(
        self,
        events: List[dict],
        speed_ratio: float,
        ql_timeline: Optional[List[Tuple[float, float]]] = None,
        start_offset: float = 0.0,
    ) -> None:
        self.pedal_playback_timer.stop()
        self.playback_pedal_spans = PieceStepParser.extract_pedal_spans_from_events(events)
        if ql_timeline is not None:
            self.playback_ql_timeline = sorted(list(ql_timeline), key=lambda x: x[0])
        else:
            tl = [(float(ev["time"]), float(ev["ql"])) for ev in events if ev.get("type") == "note_on" and "ql" in ev]
            tl.sort(key=lambda x: x[0])
            self.playback_ql_timeline = tl
        self.playback_ql_times = [pt[0] for pt in self.playback_ql_timeline]
        self.playback_speed_ratio = max(0.1, float(speed_ratio))
        self.playback_start_clock = time.perf_counter() - (max(0.0, float(start_offset)) / self.playback_speed_ratio)
        self.pedal_playback_timer.start()

    def _tick_playback_pedal_bars(self) -> None:
        if not self.sequencer.is_playing():
            self.pedal_playback_timer.stop()
            self.reset_all_pedal_edu_visuals()
            return
        piece_now = (time.perf_counter() - self.playback_start_clock) * self.playback_speed_ratio

        notation = self.education_view.notation_view if self.education_view else None
        if self.playback_ql_timeline and notation is not None:
            total_pts = len(self.playback_ql_timeline)
            curr_idx, curr_ql = compute_ql_timeline_position(
                self.playback_ql_timeline, self.playback_ql_times, piece_now
            )
            notation.sync_to_ql(curr_ql, state="flowing")
            if self.edu_ctrl is not None and self.edu_ctrl.edu_preview_playing:
                pct = int(((curr_idx + 1) / max(1, total_pts)) * 100)
                self.education_view.pbar_edu_hold.setValue(pct)
                self.education_view.pbar_edu_hold.setFormat(f"🔊 Previewing: {curr_idx + 1}/{total_pts} ({pct}%)")

        if self.top_bar is not None:
            for p_key, w in self.top_bar.lbl_pedals.items():
                vis = compute_playback_pedal_visual(
                    self.playback_pedal_spans, p_key, piece_now, self.playback_speed_ratio
                )
                if vis is not None:
                    w.set_edu_visual(**vis)
                else:
                    w.reset_edu()

    # --- Recording Library & SMF ---
    def open_external_file_in_performance(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.parent,
            "Open MIDI or MusicXML File",
            PIECES_DIR,
            "Supported Files (*.mid *.midi *.xml *.musicxml *.mxl)",
        )
        if not path:
            self._clear_focus_cb()
            return
        ext = os.path.splitext(path)[1].lower()
        target_dir = PIECES_DIR if ext in (".xml", ".musicxml", ".mxl") else RECORDINGS_DIR
        os.makedirs(target_dir, exist_ok=True)
        dst = os.path.join(target_dir, os.path.basename(path))
        if os.path.abspath(path) != os.path.abspath(dst):
            try:
                shutil.copy2(path, dst)
            except OSError as exc:
                logger.warn(f"Could not copy external file, using source path: {exc}")
                dst = path
        self.refresh_recordings_list_ui(select_filename=os.path.basename(dst))
        self.on_recording_selected_from_list()
        self._clear_focus_cb()

    def refresh_recordings_list_ui(self, select_filename: Optional[str] = None) -> None:
        lst = self.performance_view.lst_recordings
        lst.blockSignals(True)
        lst.clear()
        for label, fname, full_p in list_library_files(RECORDINGS_DIR, PIECES_DIR):
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, full_p)
            lst.addItem(item)
            if select_filename and fname == select_filename:
                lst.setCurrentItem(item)
        lst.blockSignals(False)
        if lst.count() > 0 and not lst.currentItem():
            lst.setCurrentRow(0)
            self.on_recording_selected_from_list()

    def on_recording_selected_from_list(self) -> None:
        if not (item := self.performance_view.lst_recordings.currentItem()):
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        self.recorded_events = []
        if not os.path.exists(fpath):
            return

        fname = os.path.basename(fpath)
        self.performance_view.lbl_rec_status.setText(f"⏳ Parsing: {fname}...")
        if self._rec_loader_thread is not None:
            try:
                self._rec_loader_thread.piece_ready.disconnect()
                self._rec_loader_thread.piece_error.disconnect()
            except (RuntimeError, TypeError) as exc:
                logger.info(f"Recording loader signal disconnect skipped: {exc}")
            if self._rec_loader_thread.isRunning():
                try:
                    self._rec_loader_thread.cancel()
                    self._rec_loader_thread.quit()
                    self._rec_loader_thread.wait(100)
                except RuntimeError as exc:
                    logger.info(f"Recording loader thread stop warning: {exc}")

        self._rec_load_token += 1
        current_token = self._rec_load_token
        thread = PieceLoaderThread(fpath, quantize_ms=45)

        def on_done(parsed: dict, p: str = fpath, tok: int = current_token) -> None:
            if self._rec_load_token != tok:
                return
            self.recorded_events = parsed.get("events", [])
            self.performance_view.lbl_rec_status.setText(f"Ready: {os.path.basename(p)} ({len(self.recorded_events)} events)")

        def on_fail(err: str, p: str = fpath, tok: int = current_token) -> None:
            if self._rec_load_token != tok:
                return
            logger.error(f"File Read Error: {err}")
            self.performance_view.lbl_rec_status.setText(f"Read error: {os.path.basename(p)}")

        thread.piece_ready.connect(on_done)
        thread.piece_error.connect(on_fail)
        self._rec_loader_thread = thread
        thread.start()

    def rename_selected_recording(self) -> None:
        pv = self.performance_view
        if not (item := pv.lst_recordings.currentItem()) or not (new_name := pv.inp_rec_name.text().strip()):
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        if not os.path.exists(fpath):
            return
        try:
            safe_fname = rename_recording_file(fpath, new_name)
            pv.inp_rec_name.clear()
            self.refresh_recordings_list_ui(select_filename=safe_fname)
        except Exception as exc:
            QMessageBox.warning(self.parent, "Error", f"Error: {exc}")
        self._clear_focus_cb()

    def delete_selected_recording(self) -> None:
        pv = self.performance_view
        if not (item := pv.lst_recordings.currentItem()):
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        if delete_recording_file(fpath):
            self.recorded_events.clear()
            self.refresh_recordings_list_ui()
            pv.lbl_rec_status.setText("File deleted.")
        self._clear_focus_cb()

    def write_smf_to_disk(self, filepath: str) -> None:
        write_smf_to_disk(self.recorded_events, filepath)

    def toggle_recording(self, checked: bool) -> None:
        pv = self.performance_view
        if checked:
            self.stop_playback()
            self.recorded_events.clear()
            self.record_start_time = time.perf_counter()
            for p_type, is_on in self._get_pedal_states_cb().items():
                p_cfg = self.global_settings["pedals"][p_type]
                if p_cfg.get("active", True):
                    self.recorded_events.append(
                        {"time": 0.0, "type": "cc", "cc": p_cfg["cc"], "val": p_cfg["val_on"] if is_on else p_cfg["val_off"]}
                    )
            self.is_recording = True
            pv.btn_rec.setText("■ Stop Recording")
            pv.lbl_rec_status.setText("🔴 Recording in SMF format...")
        else:
            self.is_recording = False
            pv.btn_rec.setText("● New Recording")
            if any(e["type"] == "note_on" for e in self.recorded_events):
                end_time = time.perf_counter() - self.record_start_time
                for n in range(21, 109):
                    if n in self.piano_widget.active_notes:
                        self.recorded_events.append({"time": end_time, "type": "note_off", "note": n, "vel": 0})
                custom_title = pv.inp_rec_name.text().strip()
                raw = custom_title if custom_title else f"Recording_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
                safe_fname = "".join(c for c in raw if c.isalnum() or c in (" ", "_", "-")).strip() + ".mid"
                try:
                    self.write_smf_to_disk(os.path.join(RECORDINGS_DIR, safe_fname))
                    pv.inp_rec_name.clear()
                    self.refresh_recordings_list_ui(select_filename=safe_fname)
                    pv.lbl_rec_status.setText(f"Saved as SMF: {safe_fname}")
                except Exception as exc:
                    logger.error(f"SMF Write Error: {exc}")
            else:
                pv.lbl_rec_status.setText("Recording cancelled.")
        self._clear_focus_cb()

    def play_recorded(self) -> None:
        if not self.recorded_events:
            self.on_recording_selected_from_list()
        if not self.recorded_events:
            return
        if self.custom_driver.active:
            self.custom_driver.prewarm_notes(e["note"] for e in self.recorded_events if e.get("type") == "note_on")
        speed_ratio = self._get_tempo_ratio_cb()
        pct = int(speed_ratio * 100)
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        self.performance_view.btn_pause_perf.setText("⏸ Pause")
        self.performance_view.lbl_rec_status.setText(f"▶ Playing (Tempo: {pct}%)...")
        self.start_pedal_bars_for_playback(self.recorded_events, speed_ratio, start_offset=0.0)
        self.sequencer.start_playback(self.recorded_events, speed_ratio=speed_ratio, start_offset=0.0)
        self._clear_focus_cb()

    def stop_playback(self) -> None:
        self.sequencer.stop_playback(reset_pause=True)
        self.pedal_playback_timer.stop()
        if self.edu_ctrl is not None:
            self.edu_ctrl.edu_preview_playing = False
            self.edu_ctrl.edu_preview_paused = False
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        if self.education_view is not None:
            self.education_view.btn_edu_preview.setText("🔊 Preview")
            self.education_view.btn_edu_pause.setText("⏸️ Pause")
        if self.performance_view is not None:
            self.performance_view.btn_pause_perf.setText("⏸ Pause")
            self.performance_view.lbl_rec_status.setText("■ Stopped.")
        self._clean_hanging_voices_cb()
        self.reset_all_pedal_edu_visuals()
        self._clear_focus_cb()

    def on_sequencer_finished(self) -> None:
        self.pedal_playback_timer.stop()
        if self.piano_widget is not None:
            self.piano_widget.active_notes.clear()
            self.piano_widget.request_redraw()
        self._clean_hanging_voices_cb()
        self.reset_all_pedal_edu_visuals()
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        if self.performance_view is not None:
            self.performance_view.btn_pause_perf.setText("⏸ Pause")
            self.performance_view.lbl_rec_status.setText("Playback finished.")
        if self.edu_ctrl is not None and self.edu_ctrl.edu_preview_playing:
            self.edu_ctrl.edu_preview_playing = False
            self.edu_ctrl.edu_preview_paused = False
            self.edu_ctrl.edu_preview_offset_sec = 0.0
            self.edu_ctrl.piece_step_idx = 0
            if self.education_view is not None:
                self.education_view.btn_edu_preview.setText("🔊 Preview")
                self.education_view.btn_edu_pause.setText("⏸️ Pause")

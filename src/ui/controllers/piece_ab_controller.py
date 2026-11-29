"""Parça kütüphanesi ve arka plan MusicXML/MIDI parça yükleyici denetleyicisi."""

import os
import shutil
from typing import Any, Callable, Dict, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QWidget

from src.midi.piece_parser import PieceLoaderThread
from src.utils.constants import PIECES_DIR, RECORDINGS_DIR
from src.utils.edu_options import combo_canonical
from src.utils.i18n import t
from src.utils.logger import logger


class PieceABController:
    """MusicXML/MIDI parça yükleme ve kütüphane yönetimi denetleyicisi."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        custom_driver: Any,
        sequencer: Any,
        ab_ui_ctrl: Any,
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
        clean_hanging_voices_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.custom_driver = custom_driver
        self.sequencer = sequencer
        self.ab_ui_ctrl = ab_ui_ctrl
        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self._clean_hanging_voices_cb = clean_hanging_voices_cb

        self._piece_loader_thread: Optional[PieceLoaderThread] = None
        self._piece_load_token: int = 0

        self.education_view: Any = None
        self.waterfall_view: Any = None
        self.performance_view: Any = None
        self.piano_widget: Any = None
        self.loading_overlay: Any = None
        self.workspace_stack: Any = None
        self.perf_ctrl: Any = None
        self.edu_ctrl: Any = None

    def attach_views(
        self,
        *,
        education_view: Any,
        waterfall_view: Any,
        performance_view: Any,
        piano_widget: Any,
        loading_overlay: Any,
        workspace_stack: Any,
        perf_ctrl: Any,
        edu_ctrl: Any,
    ) -> None:
        self.education_view = education_view
        self.waterfall_view = waterfall_view
        self.performance_view = performance_view
        self.piano_widget = piano_widget
        self.loading_overlay = loading_overlay
        self.workspace_stack = workspace_stack
        self.perf_ctrl = perf_ctrl
        self.edu_ctrl = edu_ctrl

    # --- Kütüphane ve Parça Yükleme ---
    def refresh_pieces_library_ui(self, select_fname: Optional[str] = None) -> None:
        os.makedirs(PIECES_DIR, exist_ok=True)
        valid_exts = (".xml", ".musicxml", ".mxl", ".mid", ".midi")
        files = sorted([f for f in os.listdir(PIECES_DIR) if f.lower().endswith(valid_exts)])
        combos = (
            self.education_view.cmb_edu_library if self.education_view else None,
            self.waterfall_view.cmb_wf_library if self.waterfall_view else None,
        )
        for cmb in combos:
            if cmb is None:
                continue
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItem(t("library.pieces_placeholder"), "")
            for fname in files:
                full_p = os.path.join(PIECES_DIR, fname)
                cmb.addItem(f"📄 {fname}", full_p)
                if select_fname and fname == select_fname:
                    cmb.setCurrentIndex(cmb.count() - 1)
            cmb.blockSignals(False)

    def on_edu_library_piece_selected(self, idx: int) -> None:
        if idx <= 0:
            return
        path = self.education_view.cmb_edu_library.itemData(idx)
        if path and os.path.exists(path):
            self.load_piece_from_path(path, switch_to_piece_mode=True, silent_warning=False)

    def on_wf_library_piece_selected(self, idx: int) -> None:
        if idx <= 0 or self.waterfall_view is None:
            return
        path = self.waterfall_view.cmb_wf_library.itemData(idx)
        if path and os.path.exists(path):
            self.load_piece_from_path(path, switch_to_piece_mode=False, silent_warning=False)

    def load_piece_for_education(self) -> None:
        os.makedirs(PIECES_DIR, exist_ok=True)
        start_dir = PIECES_DIR if os.listdir(PIECES_DIR) else RECORDINGS_DIR
        path, _ = QFileDialog.getOpenFileName(
            self.parent,
            "Select MusicXML or MIDI Piece",
            start_dir,
            "Supported Scores (*.xml *.musicxml *.mxl *.mid *.midi);;MusicXML (*.xml *.musicxml *.mxl);;MIDI (*.mid *.midi)",
        )
        if not path:
            self._clear_focus_cb()
            return
        abs_p = os.path.abspath(path)
        if not abs_p.startswith(os.path.abspath(PIECES_DIR)) and not abs_p.startswith(os.path.abspath(RECORDINGS_DIR)):
            dst_path = os.path.join(PIECES_DIR, os.path.basename(path))
            try:
                if abs_p != os.path.abspath(dst_path):
                    shutil.copy2(path, dst_path)
                path = dst_path
            except OSError as exc:
                logger.warn(f"Could not copy piece to pieces folder: {exc}")
        self.refresh_pieces_library_ui(select_fname=os.path.basename(path))
        is_wf_tab = self.workspace_stack.currentIndex() == 2
        self.load_piece_from_path(path, switch_to_piece_mode=not is_wf_tab, silent_warning=False)

    def load_selected_recording_for_education(self) -> None:
        item = self.performance_view.lst_recordings.currentItem()
        if not item:
            QMessageBox.information(self.parent, "Info", "No MIDI recording selected in the Performance tab.")
            self._clear_focus_cb()
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        if os.path.exists(fpath):
            is_wf_tab = self.workspace_stack.currentIndex() == 2
            self.load_piece_from_path(fpath, switch_to_piece_mode=not is_wf_tab, silent_warning=False)

    def load_piece_from_path(
        self,
        path: str,
        switch_to_piece_mode: bool = True,
        silent_warning: bool = False,
    ) -> None:
        if not path or not os.path.exists(path):
            return
        fname = os.path.basename(path)
        if self.loading_overlay is not None:
            self.loading_overlay.show_loading(
                title=f"⏳ Parsing '{fname}'...",
                subtitle="Processing MusicXML / MIDI structure, measures, and notes in background...",
            )
        if self._piece_loader_thread is not None:
            try:
                self._piece_loader_thread.piece_ready.disconnect()
                self._piece_loader_thread.piece_error.disconnect()
            except (RuntimeError, TypeError) as exc:
                logger.info(f"Piece loader signal disconnect skipped: {exc}")
            if self._piece_loader_thread.isRunning():
                try:
                    self._piece_loader_thread.cancel()
                    self._piece_loader_thread.quit()
                    self._piece_loader_thread.wait(150)
                except RuntimeError as exc:
                    logger.info(f"Piece loader stop warning: {exc}")

        self._piece_load_token += 1
        current_token = self._piece_load_token
        self._piece_loader_thread = PieceLoaderThread(path, quantize_ms=45)
        self._piece_loader_thread.piece_ready.connect(
            lambda parsed, p=path, sm=switch_to_piece_mode, sw=silent_warning, tok=current_token: self._on_piece_loaded_async(
                parsed, p, sm, sw, tok
            )
        )
        self._piece_loader_thread.piece_error.connect(
            lambda err, p=path, sw=silent_warning, tok=current_token: self._on_piece_load_error(p, err, sw, tok)
        )
        self._piece_loader_thread.start()

    def _on_piece_loaded_async(
        self,
        parsed: dict,
        path: str,
        switch_to_piece_mode: bool,
        silent_warning: bool,
        token: Optional[int] = None,
    ) -> None:
        if token is not None and self._piece_load_token != token:
            return
        if self.loading_overlay is not None:
            self.loading_overlay.hide_loading()
        try:
            edu = self.edu_ctrl
            ev = self.education_view
            if edu.edu_preview_playing or self.sequencer.is_playing():
                self.sequencer.stop_playback(reset_pause=True)
                self.perf_ctrl.pedal_playback_timer.stop()
                self._clean_hanging_voices_cb()
                self.perf_ctrl.reset_all_pedal_edu_visuals()
                edu.edu_preview_playing = False
                edu.edu_preview_paused = False
                ev.btn_edu_preview.setText("🔊 Preview")
                ev.btn_edu_pause.setText("⏸️ Pause")

            if self.piano_widget is not None:
                self.piano_widget.edu_finger_hints.clear()
                self.piano_widget.request_redraw()

            edu.piece_data = parsed
            edu.piece_data["filepath"] = path
            self.global_settings["last_piece_path"] = path
            self._save_settings_cb()
            self.refresh_pieces_library_ui(select_fname=os.path.basename(path))

            if self.custom_driver.active and edu.piece_data.get("events"):
                self.custom_driver.prewarm_notes(
                    e["note"] for e in edu.piece_data["events"] if e.get("type") == "note_on"
                )
            if ev.notation_view and edu.piece_data.get("musicxml_str"):
                ev.notation_view.load_musicxml(edu.piece_data["musicxml_str"], edu.piece_data["title"])
            if self.waterfall_view is not None:
                self.waterfall_view.load_piece_data(edu.piece_data)

            edu.piece_step_idx = 0
            edu.edu_preview_offset_sec = 0.0
            edu.edu_flow_offset_sec = 0.0
            tot_st = max(2, len(edu.piece_data.get("steps", [])))
            ev.spn_edu_loop_a.blockSignals(True)
            ev.spn_edu_loop_b.blockSignals(True)
            ev.spn_edu_loop_a.setMaximum(tot_st)
            ev.spn_edu_loop_b.setMaximum(tot_st)
            ev.spn_edu_loop_a.setValue(1)
            ev.spn_edu_loop_b.setValue(tot_st)
            ev.spn_edu_loop_a.blockSignals(False)
            ev.spn_edu_loop_b.blockSignals(False)

            self.ab_ui_ctrl.load_ab_profiles_for_current_piece()

            is_midi = edu.piece_data.get("is_midi", False)
            ev.lbl_midi_warning.setText(edu.piece_data.get("warning", ""))
            ev.lbl_midi_warning.setVisible(False)
            if is_midi and not silent_warning:
                QMessageBox.warning(self.parent, "MIDI Recording Warning", edu.piece_data.get("warning", ""))
            if switch_to_piece_mode and "Parça Çalışması" not in combo_canonical(ev.cmb_edu_mode):
                ev.cmb_edu_mode.blockSignals(True)
                ev.cmb_edu_mode.setCurrentIndex(0)
                ev.cmb_edu_mode.blockSignals(False)
                edu.on_edu_mode_changed(combo_canonical(ev.cmb_edu_mode))

            if edu.edu_active:
                edu.setup_edu_exercise(force_new_random=True)
            else:
                total_steps = len(edu.piece_data.get("steps", []))
                ev.lbl_edu_title.setText(f"🎼 Loaded: {edu.piece_data.get('title', '')} ({total_steps} Steps)")
                ev.pbar_edu_hold.setValue(0)
                ev.pbar_edu_hold.setFormat(f"Ready (0 / {total_steps})")
        except Exception as exc:
            if not silent_warning:
                QMessageBox.critical(self.parent, "Piece Load Error", f"Error transferring piece to UI:\n{exc}")
        self._clear_focus_cb()

    def _on_piece_load_error(self, path: str, err: str, silent_warning: bool, token: Optional[int] = None) -> None:
        if token is not None and self._piece_load_token != token:
            return
        if self.loading_overlay is not None:
            self.loading_overlay.hide_loading()
        if not silent_warning:
            QMessageBox.critical(self.parent, "Piece Read Error", f"Could not parse '{os.path.basename(path)}':\n{err}")
        self._clear_focus_cb()

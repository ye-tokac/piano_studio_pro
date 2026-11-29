"""Şelale (Waterfall) akış ve ritim pratiği görünümü (sıfır ters bağımlılık)."""

import time
from typing import Callable, Dict, Optional

import numpy as np
from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QMessageBox, QVBoxLayout, QWidget

from src.education.ab_loop_manager import ABLoopState
from src.education.waterfall_engine import WaterfallEngine
from src.education.waterfall_types import WaterfallActions, WaterfallConfig
from src.ui.views.waterfall_toolbar import WaterfallToolbarWidget
from src.utils.i18n import t
from src.ui.widgets.overlays import DockableSlidePanel
from src.ui.widgets.piano_keyboard import Piano88Widget
from src.ui.widgets.waterfall_canvas import WaterfallCanvasWidget


class WaterfallView(QWidget):
    """Şelale nota akışı ve araç çubuğu; yan etkileri yalnızca sinyal olarak yayar."""

    settings_changed = pyqtSignal()
    load_piece_requested = pyqtSignal()
    library_piece_selected = pyqtSignal(int)
    load_recording_requested = pyqtSignal()
    report_requested = pyqtSignal()
    piano_toggle_requested = pyqtSignal()
    fullscreen_toggle_requested = pyqtSignal()
    ab_controls_changed = pyqtSignal()
    ab_profile_selected = pyqtSignal()
    ab_profile_save_requested = pyqtSignal()
    ab_profile_delete_requested = pyqtSignal()
    tempo_changed = pyqtSignal(int)
    mode_or_hand_changed = pyqtSignal()
    clear_focus_requested = pyqtSignal()
    clean_voices_requested = pyqtSignal()
    actions_produced = pyqtSignal(object)
    piece_completed = pyqtSignal()

    def __init__(
        self,
        piano_widget: Piano88Widget,
        pedal_states_provider: Optional[Callable[[], Dict[str, bool]]] = None,
        tolerance_sec: float = 0.20,
        parent: QWidget = None,
    ) -> None:
        super().__init__(parent)
        self.engine = WaterfallEngine()
        self.last_tick_perf: float = 0.0
        self._pedal_states_provider = pedal_states_provider or (lambda: {})
        self._tolerance_sec: float = float(tolerance_sec)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 2)
        layout.setSpacing(4)
        self.main_layout = layout

        self.toolbar = WaterfallToolbarWidget(lambda: self.engine.step_idx, self)
        self.wf_controls_widget = self.toolbar
        self._alias_toolbar_widgets()
        self._connect_toolbar_signals()
        layout.addWidget(self.wf_controls_widget)

        self.dockable_wf_controls = DockableSlidePanel(
            self.wf_controls_widget,
            self.main_layout,
            "layout",
            0,
            self,
            "top",
            self.btn_pin,
            initial_pinned=True,
            hide_pin_in_normal_mode=True,
        )

        self.canvas = WaterfallCanvasWidget(piano_widget)
        self.canvas.tolerance_sec = self._tolerance_sec
        self.canvas.seek_delta_requested.connect(self.seek_by_delta)
        self.canvas.clicked_anywhere.connect(self.clear_focus_requested.emit)
        layout.addWidget(self.canvas, 1)

        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)

    def _alias_toolbar_widgets(self) -> None:
        tb = self.toolbar
        self.cmb_wf_library = tb.cmb_wf_library
        self.btn_start_pause = tb.btn_start_pause
        self.cmb_mode = tb.cmb_mode
        self.cmb_hand = tb.cmb_hand
        self.cmb_pedal = tb.cmb_pedal
        self.spn_lookahead = tb.spn_lookahead
        self.spn_tempo = tb.spn_tempo
        self.btn_pin = tb.btn_pin
        self.btn_wf_piano = tb.btn_wf_piano
        self.btn_wf_fs = tb.btn_wf_fs
        self.chk_wf_loop = tb.chk_wf_loop
        self.spn_wf_loop_a = tb.spn_wf_loop_a
        self.spn_wf_loop_b = tb.spn_wf_loop_b
        self.chk_wf_speed_up = tb.chk_wf_speed_up
        self.spn_wf_target_tempo = tb.spn_wf_target_tempo
        self.cmb_wf_ab_profile = tb.cmb_wf_ab_profile
        self.inp_wf_ab_prof_name = tb.inp_wf_ab_prof_name
        self.lbl_status = tb.lbl_status
        self.pbar_timeline = tb.pbar_timeline

    def _connect_toolbar_signals(self) -> None:
        tb = self.toolbar
        tb.load_piece_requested.connect(self.load_piece_requested.emit)
        tb.library_piece_selected.connect(self.library_piece_selected.emit)
        tb.load_recording_requested.connect(self.load_recording_requested.emit)
        tb.start_pause_requested.connect(self.toggle_start_pause)
        tb.stop_reset_requested.connect(self.stop_and_reset)
        tb.mode_or_hand_changed.connect(self._on_mode_or_hand_changed)
        tb.lookahead_changed.connect(self._on_lookahead_changed)
        tb.tempo_changed.connect(self.tempo_changed.emit)
        tb.report_requested.connect(self.report_requested.emit)
        tb.piano_toggle_requested.connect(self.piano_toggle_requested.emit)
        tb.fullscreen_toggle_requested.connect(self.fullscreen_toggle_requested.emit)
        tb.ab_controls_changed.connect(self.ab_controls_changed.emit)
        tb.ab_profile_selected.connect(self.ab_profile_selected.emit)
        tb.ab_profile_save_requested.connect(self.ab_profile_save_requested.emit)
        tb.ab_profile_delete_requested.connect(self.ab_profile_delete_requested.emit)

    @property
    def piece_data(self) -> Optional[dict]:
        return self.engine.piece_data

    @property
    def is_running(self) -> bool:
        return self.engine.is_running

    @property
    def is_paused(self) -> bool:
        return self.engine.is_paused

    @property
    def current_sec(self) -> float:
        return self.engine.current_sec

    @property
    def total_sec(self) -> float:
        return self.engine.total_sec

    @property
    def step_idx(self) -> int:
        return self.engine.step_idx

    def set_tolerance_sec(self, tol_sec: float) -> None:
        self._tolerance_sec = max(0.02, float(tol_sec))
        self.canvas.tolerance_sec = self._tolerance_sec

    def apply_saved_preferences(
        self,
        lookahead_ms: int,
        mode_idx: int,
        hand_idx: int,
        pedal_idx: int = 0,
        tempo_pct: int = 100,
    ) -> None:
        for widget, val, lo, hi in (
            (self.spn_lookahead, lookahead_ms, 1000, 6000),
            (self.spn_tempo, tempo_pct, 25, 300),
        ):
            widget.blockSignals(True)
            widget.setValue(int(np.clip(val, lo, hi)))
            widget.blockSignals(False)
        self.canvas.lookahead_sec = self.spn_lookahead.value() / 1000.0
        for cmb, idx in ((self.cmb_mode, mode_idx), (self.cmb_hand, hand_idx), (self.cmb_pedal, pedal_idx)):
            cmb.blockSignals(True)
            cmb.setCurrentIndex(int(np.clip(idx, 0, 2)))
            cmb.blockSignals(False)

    def _build_config(self) -> WaterfallConfig:
        return WaterfallConfig(
            mode_idx=self.cmb_mode.currentIndex(),
            hand_idx=self.cmb_hand.currentIndex(),
            pedal_idx=self.cmb_pedal.currentIndex(),
            tempo_pct=self.spn_tempo.value(),
            tolerance_sec=self._tolerance_sec,
            loop=ABLoopState(
                enabled=self.chk_wf_loop.isChecked(),
                start_step=self.spn_wf_loop_a.value(),
                end_step=self.spn_wf_loop_b.value(),
                speed_up=self.chk_wf_speed_up.isChecked(),
                target_tempo=self.spn_wf_target_tempo.value(),
            ),
        )

    def _sync_canvas_state(self) -> None:
        self.canvas.current_time = self.engine.current_sec
        self.canvas.waiting_target_notes = set(self.engine.waiting_target_notes)
        self.canvas.active_user_notes = set(self.engine.active_user_notes)
        self.canvas.wrong_user_notes = set(self.engine.wrong_user_notes)

    def _dispatch_actions(self, actions: WaterfallActions) -> None:
        if actions.new_tempo_pct is not None:
            self.spn_tempo.setValue(actions.new_tempo_pct)
        if actions.reset_tick_clock:
            self.last_tick_perf = time.perf_counter()
        if actions.status_text is not None:
            self.lbl_status.setText(actions.status_text)
        self.actions_produced.emit(actions)

    def _on_lookahead_changed(self, val: int) -> None:
        self.canvas.lookahead_sec = max(0.8, val / 1000.0)
        self.canvas.update()
        self.settings_changed.emit()

    def _on_mode_or_hand_changed(self, _idx: int) -> None:
        self.engine.clear_waiting_state()
        self._sync_canvas_state()
        self.mode_or_hand_changed.emit()
        self.clean_voices_requested.emit()
        self.settings_changed.emit()
        self.canvas.update()
        self.clear_focus_requested.emit()

    def load_piece_data(self, piece_data: Optional[dict]) -> None:
        self.stop_and_reset()
        note_bars, pedal_spans, total_sec, total_st = self.engine.load_piece_data(piece_data)
        if not piece_data or not piece_data.get("events"):
            self.canvas.set_visual_data([], [], 1.0)
            self.lbl_status.setText(t("waterfall.waiting_piece"))
            return
        self.spn_wf_loop_a.setMaximum(total_st)
        self.spn_wf_loop_b.setMaximum(total_st)
        self.spn_wf_loop_a.setValue(1)
        self.spn_wf_loop_b.setValue(total_st)
        self.canvas.set_visual_data(note_bars, pedal_spans, total_sec)
        self.lbl_status.setText(t("library.loaded_wf", title=piece_data["title"], steps=len(piece_data.get("steps", []))))
        self._update_progress_ui()

    def toggle_start_pause(self) -> None:
        if not self.engine.piece_data or not self.engine.piece_data.get("steps"):
            QMessageBox.information(self, t("common.info"), t("waterfall.load_piece_warning"))
            self.clear_focus_requested.emit()
            return
        if self.engine.is_running and not self.engine.is_paused:
            self.engine.is_paused = True
            self.timer.stop()
            self.clean_voices_requested.emit()
            self.btn_start_pause.setText(t("waterfall.resume"))
            self.lbl_status.setText(f"⏸ {self.engine.current_sec:.1f} s")
        else:
            self.engine.prepare_resume_if_ended()
            self.last_tick_perf = time.perf_counter()
            self.btn_start_pause.setText(t("waterfall.pause"))
            self.timer.start()
        self.clear_focus_requested.emit()

    def stop_and_reset(self) -> None:
        self.timer.stop()
        actions = self.engine.stop_and_reset()
        self._sync_canvas_state()
        self.btn_start_pause.setText(t("waterfall.start"))
        self._dispatch_actions(actions)
        self._update_progress_ui()
        self.canvas.update()
        self.clear_focus_requested.emit()

    def retranslate_ui(self) -> None:
        """Şelale görünümü araç çubuğunu aktif dile göre yeniler."""
        self.toolbar.retranslate_ui()

    def seek_by_delta(self, delta_sec: float) -> None:
        if not self.engine.piece_data:
            return
        actions = self.engine.seek_by_delta(delta_sec)
        self._sync_canvas_state()
        self._dispatch_actions(actions)
        self._update_progress_ui()
        self.canvas.update()

    def _update_progress_ui(self) -> None:
        pct_1000 = int(np.clip((self.engine.current_sec / max(0.1, self.engine.total_sec)) * 1000, 0, 1000))
        self.pbar_timeline.setValue(pct_1000)
        self.pbar_timeline.setFormat(
            t("library.timeline_fmt", cur=self.engine.current_sec, tot=self.engine.total_sec, pct=pct_1000 // 10)
        )

    def _tick(self) -> None:
        if not self.engine.is_running or self.engine.is_paused or not self.engine.piece_data:
            return
        now = time.perf_counter()
        dt = min(0.08, now - self.last_tick_perf)
        self.last_tick_perf = now
        actions = self.engine.tick(dt, self._build_config(), self._pedal_states_provider())
        self._dispatch_actions(actions)
        self._sync_canvas_state()
        self._update_progress_ui()
        self.canvas.update()
        if actions.completed_piece:
            self.timer.stop()
            self.btn_start_pause.setText(t("waterfall.start"))
            self.piece_completed.emit()

    def on_user_note_event(self, midi_note: int, pressed: bool, user_vel: int = 85) -> None:
        actions = self.engine.on_user_note_event(
            midi_note, pressed, user_vel, self._build_config(), self._pedal_states_provider()
        )
        self._dispatch_actions(actions)
        self._sync_canvas_state()
        self.canvas.update()

    def on_user_pedal_event(self, _p_type: str, is_down: bool) -> None:
        actions = self.engine.on_user_pedal_event(is_down, self._build_config(), self._pedal_states_provider())
        self._dispatch_actions(actions)
        self._sync_canvas_state()
        self.canvas.update()

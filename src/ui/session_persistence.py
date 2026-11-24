"""Oturum arayüz durumu ve splitter boyutları kaydetme/geri yükleme yöneticisi."""

import os
from typing import Any, Callable, Dict

import numpy as np
from PyQt6.QtCore import Qt, QTimer

from src.education.ab_loop_manager import ABLoopState
from src.utils.logger import logger


class SessionPersistenceManager:
    """Kullanıcının son çalışma modu, sekme, eğitim ve şelale tercihlerini saklar ve geri yükler."""

    def __init__(
        self,
        global_settings: Dict[str, Any],
        save_settings_cb: Callable[[], None],
    ) -> None:
        self.global_settings = global_settings
        self._save_settings_cb = save_settings_cb

    def save_splitter_states(
        self,
        main_splitter: Any,
        horizontal_main_splitter: Any,
        education_view: Any,
    ) -> None:
        if main_splitter is not None:
            self.global_settings["splitter_main_v"] = main_splitter.sizes()
        if horizontal_main_splitter is not None:
            self.global_settings["splitter_main_h"] = horizontal_main_splitter.sizes()
        if education_view is not None and education_view.dockable_edu_left.is_pinned:
            s_sizes = education_view.edu_splitter.sizes()
            if len(s_sizes) == 2 and s_sizes[0] > 0 and s_sizes[1] > 0:
                self.global_settings["splitter_edu_h"] = [min(320, s_sizes[0]), s_sizes[1]]
        self._save_settings_cb()

    def save_ui_state(
        self,
        *,
        workspace_stack: Any,
        tabs: Any,
        current_profile_name: str,
        performance_view: Any,
        education_view: Any,
        base_kb_view: Any,
        waterfall_view: Any,
        chrome: Any,
    ) -> None:
        try:
            gs = self.global_settings
            gs["active_workspace_idx"] = int(workspace_stack.currentIndex())
            gs["active_settings_tab_idx"] = int(tabs.currentIndex())
            gs["active_profile_name"] = current_profile_name
            gs["perf_bpm"] = int(performance_view.spn_bpm.value())
            gs["perf_signature"] = performance_view.cmb_signature.currentText()
            if item := performance_view.lst_recordings.currentItem():
                gs["last_selected_recording"] = item.data(Qt.ItemDataRole.UserRole) or ""

            gs["edu_mode_txt"] = education_view.cmb_edu_mode.currentText()
            gs["edu_hand_txt"] = education_view.cmb_edu_hand.currentText()
            gs["edu_pedal_txt"] = education_view.cmb_edu_pedal.currentText()
            gs["edu_tempo_pct"] = int(education_view.spn_edu_tempo_pct.value())
            gs["edu_root_txt"] = education_view.cmb_edu_root.currentText()
            gs["edu_octave"] = int(education_view.spn_edu_octave.value())
            gs["edu_type_txt"] = education_view.cmb_edu_type.currentText()
            gs["edu_dir_txt"] = education_view.cmb_edu_dir.currentText()
            gs["edu_ab_loop"] = bool(education_view.chk_edu_ab_loop.isChecked())
            gs["edu_loop_a"] = int(education_view.spn_edu_loop_a.value())
            gs["edu_loop_b"] = int(education_view.spn_edu_loop_b.value())
            gs["edu_speed_trainer"] = bool(education_view.chk_edu_speed_trainer.isChecked())
            gs["edu_target_tempo"] = int(education_view.spn_edu_target_tempo.value())
            if base_kb_view is not None:
                gs["note_press_tolerance_ms"] = int(base_kb_view.spn_note_tolerance.value())
            if waterfall_view is not None:
                gs["waterfall_lookahead_ms"] = int(waterfall_view.spn_lookahead.value())
                gs["waterfall_mode"] = int(waterfall_view.cmb_mode.currentIndex())
                gs["waterfall_hand"] = int(waterfall_view.cmb_hand.currentIndex())
                gs["waterfall_pedal"] = int(waterfall_view.cmb_pedal.currentIndex())
                gs["waterfall_tempo_pct"] = int(waterfall_view.spn_tempo.value())
            if chrome is not None and not chrome.canvas_fullscreen_active:
                if chrome.dockable_sidebar is not None:
                    gs["sidebar_pinned"] = bool(chrome.dockable_sidebar.is_pinned)
                if chrome.dockable_top_bar is not None:
                    gs["top_bar_pinned"] = bool(chrome.dockable_top_bar.is_pinned)
            self._save_settings_cb()
        except Exception as exc:
            logger.warn(f"Durum kaydetme uyarısı: {exc}")

    def restore_session_state(
        self,
        *,
        profiles: list,
        top_bar: Any,
        performance_view: Any,
        education_view: Any,
        base_kb_view: Any,
        waterfall_view: Any,
        sidebar_view: Any,
        tabs: Any,
        get_note_tolerance_ms_cb: Callable[[], int],
        apply_ab_state_cb: Callable[[ABLoopState], None],
        on_edu_mode_changed_cb: Callable[[str], None],
        load_piece_async_cb: Callable[[str], None],
        refresh_scale_preview_cb: Callable[[], None],
        switch_workspace_cb: Callable[[int], None],
    ) -> None:
        try:
            gs = self.global_settings
            saved_prof = gs.get("active_profile_name", "Varsayılan")
            if saved_prof in profiles:
                top_bar.cmb_profile.setCurrentText(saved_prof)

            performance_view.spn_bpm.setValue(int(gs.get("perf_bpm", 120)))
            sig_txt = gs.get("perf_signature", "4/4")
            if performance_view.cmb_signature.findText(sig_txt) >= 0:
                performance_view.cmb_signature.setCurrentText(sig_txt)

            last_rec = gs.get("last_selected_recording", "")
            if last_rec:
                for i in range(performance_view.lst_recordings.count()):
                    it = performance_view.lst_recordings.item(i)
                    if it and it.data(Qt.ItemDataRole.UserRole) == last_rec:
                        performance_view.lst_recordings.setCurrentRow(i)
                        break

            for cmb, key, default in (
                (education_view.cmb_edu_hand, "edu_hand_txt", ""),
                (education_view.cmb_edu_pedal, "edu_pedal_txt", ""),
                (education_view.cmb_edu_root, "edu_root_txt", "C"),
            ):
                cmb.blockSignals(True)
                txt = gs.get(key, default)
                if cmb.findText(txt) >= 0:
                    cmb.setCurrentText(txt)
                cmb.blockSignals(False)

            education_view.spn_edu_tempo_pct.setValue(int(gs.get("edu_tempo_pct", 100)))
            tol_ms = get_note_tolerance_ms_cb()
            base_kb_view.spn_note_tolerance.blockSignals(True)
            base_kb_view.spn_note_tolerance.setValue(tol_ms)
            base_kb_view.spn_note_tolerance.blockSignals(False)
            waterfall_view.set_tolerance_sec(tol_ms / 1000.0)

            education_view.spn_edu_octave.blockSignals(True)
            education_view.spn_edu_octave.setValue(int(gs.get("edu_octave", 4)))
            education_view.spn_edu_octave.blockSignals(False)

            m_txt = gs.get("edu_mode_txt", "")
            if education_view.cmb_edu_mode.findText(m_txt) >= 0:
                education_view.cmb_edu_mode.blockSignals(True)
                education_view.cmb_edu_mode.setCurrentText(m_txt)
                education_view.cmb_edu_mode.blockSignals(False)
            on_edu_mode_changed_cb(education_view.cmb_edu_mode.currentText())

            for cmb, key in ((education_view.cmb_edu_type, "edu_type_txt"), (education_view.cmb_edu_dir, "edu_dir_txt")):
                txt = gs.get(key, "")
                if cmb.findText(txt) >= 0:
                    cmb.blockSignals(True)
                    cmb.setCurrentText(txt)
                    cmb.blockSignals(False)

            la_v = int(gs.get("edu_loop_a", 1))
            apply_ab_state_cb(
                ABLoopState(
                    enabled=bool(gs.get("edu_ab_loop", False)),
                    start_step=la_v,
                    end_step=max(la_v + 1, int(gs.get("edu_loop_b", 16))),
                    speed_up=bool(gs.get("edu_speed_trainer", False)),
                    target_tempo=int(gs.get("edu_target_tempo", 100)),
                )
            )

            last_piece = gs.get("last_piece_path", "")
            if last_piece and os.path.exists(last_piece):
                QTimer.singleShot(600, lambda p=last_piece: load_piece_async_cb(p))
            elif (
                "Parça Çalışması" not in education_view.cmb_edu_mode.currentText()
                and "Kulak Eğitimi" not in education_view.cmb_edu_mode.currentText()
            ):
                refresh_scale_preview_cb()

            st_tab = int(np.clip(gs.get("active_settings_tab_idx", 0), 0, max(0, tabs.count() - 1)))
            tabs.setCurrentIndex(st_tab)

            ws_idx = int(np.clip(gs.get("active_workspace_idx", 0), 0, 3))
            if 0 <= ws_idx < len(sidebar_view.sidebar_buttons):
                sidebar_view.sidebar_buttons[ws_idx].setChecked(True)
            switch_workspace_cb(ws_idx)
        except Exception as exc:
            logger.warn(f"Oturum durumu geri yükleme uyarısı: {exc}")

"""A-B loop UI synchronization, per-piece loop profiles, and preference persistence controller."""

from typing import Any, Callable, Dict

from PyQt6.QtWidgets import QMessageBox, QWidget

from src.education.ab_loop_manager import (
    ABLoopManager,
    ABLoopState,
    build_notation_ab_highlight,
)
from src.utils.edu_options import combo_canonical
from src.utils.i18n import t


class ABLoopUIController:
    """Manages bidirectional synchronization between Education and Waterfall A-B loop controls."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        get_piece_data_cb: Callable[[], Any],
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self._get_piece_data_cb = get_piece_data_cb
        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb

        self._syncing_ab_controls: bool = False
        self.education_view: Any = None
        self.waterfall_view: Any = None

    def attach_views(self, *, education_view: Any, waterfall_view: Any) -> None:
        self.education_view = education_view
        self.waterfall_view = waterfall_view

    def save_notation_preferences(self, zoom_pct: int, horizontal: bool, follow_cursor: bool) -> None:
        self.global_settings["notation_zoom_pct"] = int(zoom_pct)
        self.global_settings["notation_horizontal"] = bool(horizontal)
        self.global_settings["notation_follow_cursor"] = bool(follow_cursor)
        self._save_settings_cb()

    def save_waterfall_preferences(self) -> None:
        wf = self.waterfall_view
        if wf is None:
            return
        self.global_settings["waterfall_lookahead_ms"] = int(wf.spn_lookahead.value())
        self.global_settings["waterfall_mode"] = int(wf.cmb_mode.currentIndex())
        self.global_settings["waterfall_hand"] = int(wf.cmb_hand.currentIndex())
        self.global_settings["waterfall_pedal"] = int(wf.cmb_pedal.currentIndex())
        self.global_settings["waterfall_tempo_pct"] = int(wf.spn_tempo.value())
        self._save_settings_cb()

    def apply_ab_state_to_ui(self, state: ABLoopState) -> None:
        ev = self.education_view
        wf = self.waterfall_view
        self._syncing_ab_controls = True
        try:
            ev.chk_edu_ab_loop.setChecked(state.enabled)
            ev.spn_edu_loop_a.setValue(state.start_step)
            ev.spn_edu_loop_b.setValue(state.end_step)
            ev.chk_edu_speed_trainer.setChecked(state.speed_up)
            ev.spn_edu_target_tempo.setValue(state.target_tempo)
            if wf is not None:
                wf.chk_wf_loop.setChecked(state.enabled)
                wf.spn_wf_loop_a.setValue(state.start_step)
                wf.spn_wf_loop_b.setValue(state.end_step)
                wf.chk_wf_speed_up.setChecked(state.speed_up)
                wf.spn_wf_target_tempo.setValue(state.target_tempo)
        finally:
            self._syncing_ab_controls = False

    def update_notation_ab_highlight(self) -> None:
        ev = self.education_view
        if ev is None or ev.notation_view is None:
            return
        piece_data = self._get_piece_data_cb()
        is_piece = "Parça Çalışması" in combo_canonical(ev.cmb_edu_mode)
        steps = piece_data.get("steps", []) if piece_data else []
        enabled, ql_a, ql_b, lbl_a, lbl_b = build_notation_ab_highlight(
            bool(ev.chk_edu_ab_loop.isChecked()),
            is_piece,
            steps,
            ev.spn_edu_loop_a.value(),
            ev.spn_edu_loop_b.value(),
            ev.cmb_edu_ab_profile.currentText(),
        )
        ev.notation_view.set_ab_loop_highlight(enabled, ql_a, ql_b, label_a=lbl_a, label_b=lbl_b)

    def on_ab_loop_controls_changed(self, from_waterfall: bool = False) -> None:
        if self._syncing_ab_controls:
            return
        if from_waterfall and self.waterfall_view is not None:
            wf = self.waterfall_view
            val_a = wf.spn_wf_loop_a.value()
            state = ABLoopState(
                enabled=wf.chk_wf_loop.isChecked(),
                start_step=val_a,
                end_step=max(val_a + 1, wf.spn_wf_loop_b.value()),
                speed_up=wf.chk_wf_speed_up.isChecked(),
                target_tempo=wf.spn_wf_target_tempo.value(),
            )
        else:
            ev = self.education_view
            val_a = ev.spn_edu_loop_a.value()
            state = ABLoopState(
                enabled=ev.chk_edu_ab_loop.isChecked(),
                start_step=val_a,
                end_step=max(val_a + 1, ev.spn_edu_loop_b.value()),
                speed_up=ev.chk_edu_speed_trainer.isChecked(),
                target_tempo=ev.spn_edu_target_tempo.value(),
            )
        self.apply_ab_state_to_ui(state)
        ABLoopManager.sync_state_to_settings(self.global_settings, self._get_piece_data_cb(), state)
        self.update_notation_ab_highlight()
        self._save_settings_cb()

    def load_ab_profiles_for_current_piece(self) -> None:
        names, active_p, state = ABLoopManager.load_piece_profiles(self.global_settings, self._get_piece_data_cb())
        for cmb in (
            self.education_view.cmb_edu_ab_profile if self.education_view else None,
            self.waterfall_view.cmb_wf_ab_profile if self.waterfall_view else None,
        ):
            if cmb is None:
                continue
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItem(t("library.custom_range"))
            for pname in names:
                cmb.addItem(pname)
            if active_p:
                cmb.setCurrentText(active_p)
            cmb.blockSignals(False)
        if state is not None:
            self.apply_ab_state_to_ui(state)
        self.update_notation_ab_highlight()

    def save_ab_profile_for_current_piece(self, from_waterfall: bool = False) -> None:
        piece_data = self._get_piece_data_cb()
        if not piece_data:
            QMessageBox.information(self.parent, "Info", "Please load a piece first before saving an A-B loop profile.")
            self._clear_focus_cb()
            return
        ev, wf = self.education_view, self.waterfall_view
        inp = wf.inp_wf_ab_prof_name if (from_waterfall and wf is not None) else ev.inp_edu_ab_prof_name
        pname = inp.text().strip()
        if not pname:
            cmb = wf.cmb_wf_ab_profile if (from_waterfall and wf is not None) else ev.cmb_edu_ab_profile
            curr_t = cmb.currentText()
            if curr_t and not curr_t.startswith("—"):
                pname = curr_t
        if not pname:
            QMessageBox.information(self.parent, "Info", "Please enter a name for the loop profile (e.g., Intro, Hard Passage).")
            self._clear_focus_cb()
            return

        state = ABLoopState(
            enabled=True,
            start_step=ev.spn_edu_loop_a.value(),
            end_step=ev.spn_edu_loop_b.value(),
            speed_up=ev.chk_edu_speed_trainer.isChecked(),
            target_tempo=ev.spn_edu_target_tempo.value(),
        )
        self.apply_ab_state_to_ui(state)
        ABLoopManager.save_profile(self.global_settings, piece_data, pname, state)
        inp.clear()
        self._save_settings_cb()
        self.load_ab_profiles_for_current_piece()
        self._clear_focus_cb()

    def on_ab_profile_selected(self, from_waterfall: bool = False) -> None:
        piece_data = self._get_piece_data_cb()
        if not piece_data:
            return
        cmb = self.waterfall_view.cmb_wf_ab_profile if (from_waterfall and self.waterfall_view) else self.education_view.cmb_edu_ab_profile
        selected = ABLoopManager.select_profile(self.global_settings, piece_data, cmb.currentText())
        self._save_settings_cb()
        if selected:
            self.load_ab_profiles_for_current_piece()
        else:
            self.update_notation_ab_highlight()
        self._clear_focus_cb()

    def delete_ab_profile_for_current_piece(self, from_waterfall: bool = False) -> None:
        piece_data = self._get_piece_data_cb()
        if not piece_data:
            return
        cmb = self.waterfall_view.cmb_wf_ab_profile if (from_waterfall and self.waterfall_view) else self.education_view.cmb_edu_ab_profile
        if ABLoopManager.delete_profile(self.global_settings, piece_data, cmb.currentText()):
            self._save_settings_cb()
            self.load_ab_profiles_for_current_piece()
        self._clear_focus_cb()

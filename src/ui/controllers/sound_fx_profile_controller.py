"""Multi-Sample parameter reset and Pedalboard FX profile/preset management controller."""

from __future__ import annotations

import copy
from typing import Any, Callable, Dict

from PyQt6.QtWidgets import QMessageBox, QWidget

from src.storage.profile_repository import BUILTIN_FX_PRESETS, sanitize_profile_name
from src.utils.constants import DEFAULT_PEDALBOARD_FX_PARAMS, DEFAULT_SAMPLER_PARAMS


class SoundFxProfileController:
    """Manages Multi-Sample parameter resets and Pedalboard FX profiles (CRUD)."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        profile_repos: Dict[str, Any],
        custom_driver: Any,
        audio_ctrl: Any,
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.profile_repos = profile_repos
        self.custom_driver = custom_driver
        self.audio_ctrl = audio_ctrl
        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self.engine_view: Any = None

    def attach_view(self, engine_view: Any) -> None:
        self.engine_view = engine_view

    def reset_sampler_params(self) -> None:
        sp = self.global_settings.setdefault("sampler_params", {})
        sp.clear()
        sp.update(DEFAULT_SAMPLER_PARAMS)
        self.engine_view.sampler_panel.apply_params_dict(sp)
        self.audio_ctrl.commit_sampler_params_to_engine()
        self._clear_focus_cb()

    def on_fx_profile_changed(self, name: str) -> None:
        if not name:
            return
        self.global_settings["active_fx_profile"] = name
        params = copy.deepcopy(self.profile_repos["fx"].load(name))
        self.global_settings["pedalboard_fx_params"].clear()
        self.global_settings["pedalboard_fx_params"].update(params)
        self.engine_view.fx_panel.apply_params_dict(params)
        self.audio_ctrl.commit_fx_params_to_engine()
        self._clear_focus_cb()

    def save_new_fx_profile(self) -> None:
        rp = self.engine_view.routing_panel
        name = rp.inp_new_fx_profile.text().strip()
        if not name:
            curr = rp.cmb_fx_profile.currentText()
            if curr and curr not in BUILTIN_FX_PRESETS:
                name = curr
        if not name or name == "Varsayılan":
            QMessageBox.information(
                self.parent, "Info", "Please enter a new FX profile name (e.g., Grand Cathedral, Lo-Fi Piano)."
            )
            self._clear_focus_cb()
            return
        safe_name = sanitize_profile_name(name)
        if not safe_name:
            return
        if self.profile_repos["fx"].save(safe_name, self.global_settings["pedalboard_fx_params"]):
            if rp.cmb_fx_profile.findText(safe_name) < 0:
                rp.cmb_fx_profile.addItem(safe_name)
            rp.cmb_fx_profile.blockSignals(True)
            rp.cmb_fx_profile.setCurrentText(safe_name)
            rp.cmb_fx_profile.blockSignals(False)
            self.global_settings["active_fx_profile"] = safe_name
            self._save_settings_cb()
            rp.inp_new_fx_profile.clear()
        else:
            QMessageBox.warning(self.parent, "Error", f"Could not save FX profile: {safe_name}")
        self._clear_focus_cb()

    def delete_selected_fx_profile(self) -> None:
        rp = self.engine_view.routing_panel
        name = rp.cmb_fx_profile.currentText()
        if self.profile_repos["fx"].is_protected(name):
            QMessageBox.warning(self.parent, "Warning", f"'{name}' is a built-in FX profile and cannot be deleted.")
            self._clear_focus_cb()
            return
        self.profile_repos["fx"].delete(name)
        idx = rp.cmb_fx_profile.findText(name)
        if idx >= 0:
            rp.cmb_fx_profile.removeItem(idx)
        rp.cmb_fx_profile.setCurrentText("Varsayılan")
        self._clear_focus_cb()

    def reset_fx_params(self) -> None:
        rp = self.engine_view.routing_panel
        rp.cmb_fx_profile.blockSignals(True)
        rp.cmb_fx_profile.setCurrentText("Varsayılan")
        rp.cmb_fx_profile.blockSignals(False)
        self.global_settings["active_fx_profile"] = "Varsayılan"
        fx_p = self.global_settings.setdefault("pedalboard_fx_params", {})
        fx_p.clear()
        fx_p.update(DEFAULT_PEDALBOARD_FX_PARAMS)
        self.engine_view.fx_panel.apply_params_dict(fx_p)
        self.audio_ctrl.commit_fx_params_to_engine()
        self._clear_focus_cb()

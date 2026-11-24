"""Fiziksel ses tasarımı ve Pedalboard FX profil/önayar yönetimi denetleyicisi."""

import copy
from typing import Any, Callable, Dict

from PyQt6.QtWidgets import QMessageBox, QWidget

from src.storage.profile_repository import BUILTIN_FX_PRESETS, sanitize_profile_name
from src.utils.constants import DEFAULT_ACOUSTIC_PARAMS, DEFAULT_PEDALBOARD_FX_PARAMS


class SoundFxProfileController:
    """Ses ve FX profillerini (CRUD, sıfırlama, Piano162 V2 önayarları) yönetir."""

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

    def reset_synth_params(self) -> None:
        rp = self.engine_view.routing_panel
        rp.btn_unleash_all.blockSignals(True)
        rp.btn_unleash_all.setChecked(False)
        rp.btn_unleash_all.blockSignals(False)
        rp.cmb_sound_profile.blockSignals(True)
        rp.cmb_sound_profile.setCurrentText("Varsayılan")
        rp.cmb_sound_profile.blockSignals(False)
        self.global_settings["active_sound_profile"] = "Varsayılan"
        ac = self.global_settings["synth_acoustic_params"]
        ac.clear()
        ac.update(DEFAULT_ACOUSTIC_PARAMS)
        self.engine_view.acoustic_panel.apply_params_dict(ac)
        self.audio_ctrl.commit_synth_params_to_engine()
        self._clear_focus_cb()

    def on_hybrid_v2_toggled(self, checked: bool) -> None:
        self.global_settings["piano162_v2_enabled"] = bool(checked)
        self.custom_driver.set_hybrid_v2_enabled(bool(checked), rebuild=True)
        self._save_settings_cb()
        self._clear_focus_cb()

    def apply_hybrid_v2_preset(self, preset_key: str) -> None:
        eng = self.custom_driver.hybrid_v2_engine
        if eng is None or preset_key not in eng.presets:
            return
        self.engine_view.routing_panel.chk_p162_v2.setChecked(True)
        pr = eng.presets[preset_key]
        ac = DEFAULT_ACOUSTIC_PARAMS.copy()
        ac.update(pr.get("acoustic") or {})
        self.global_settings["synth_acoustic_params"].clear()
        self.global_settings["synth_acoustic_params"].update(ac)
        self.engine_view.acoustic_panel.apply_params_dict(ac)

        fx = DEFAULT_PEDALBOARD_FX_PARAMS.copy()
        fx.update(pr.get("fx") or {})
        self.global_settings["pedalboard_fx_params"].clear()
        self.global_settings["pedalboard_fx_params"].update(fx)
        self.engine_view.fx_panel.apply_params_dict(fx)
        self.audio_ctrl.commit_synth_params_to_engine()
        self.audio_ctrl.commit_fx_params_to_engine()
        self._clear_focus_cb()

    def on_sound_profile_changed(self, name: str) -> None:
        if not name:
            return
        self.global_settings["active_sound_profile"] = name
        params = copy.deepcopy(self.profile_repos["sound"].load(name))
        self.global_settings["synth_acoustic_params"].clear()
        self.global_settings["synth_acoustic_params"].update(params)
        self.engine_view.acoustic_panel.apply_params_dict(params)
        self.audio_ctrl.commit_synth_params_to_engine()
        self._clear_focus_cb()

    def save_new_sound_profile(self) -> None:
        rp = self.engine_view.routing_panel
        name = rp.inp_new_sound_profile.text().strip()
        if not name:
            curr = rp.cmb_sound_profile.currentText()
            if curr and curr != "Varsayılan":
                name = curr
        if not name or name == "Varsayılan":
            QMessageBox.information(self.parent, "Bilgi", "Lütfen yeni bir ses profili adı yazın (Örn: Parlak Konser, Koyu Jazz).")
            self._clear_focus_cb()
            return
        safe_name = sanitize_profile_name(name)
        if not safe_name:
            return
        if self.profile_repos["sound"].save(safe_name, self.global_settings["synth_acoustic_params"]):
            if rp.cmb_sound_profile.findText(safe_name) < 0:
                rp.cmb_sound_profile.addItem(safe_name)
            rp.cmb_sound_profile.blockSignals(True)
            rp.cmb_sound_profile.setCurrentText(safe_name)
            rp.cmb_sound_profile.blockSignals(False)
            self.global_settings["active_sound_profile"] = safe_name
            self._save_settings_cb()
            rp.inp_new_sound_profile.clear()
        else:
            QMessageBox.warning(self.parent, "Hata", f"Ses profili kaydedilemedi: {safe_name}")
        self._clear_focus_cb()

    def delete_selected_sound_profile(self) -> None:
        rp = self.engine_view.routing_panel
        name = rp.cmb_sound_profile.currentText()
        if self.profile_repos["sound"].is_protected(name):
            QMessageBox.warning(self.parent, "Uyarı", "'Varsayılan' ses profili silinemez.")
            self._clear_focus_cb()
            return
        self.profile_repos["sound"].delete(name)
        idx = rp.cmb_sound_profile.findText(name)
        if idx >= 0:
            rp.cmb_sound_profile.removeItem(idx)
        rp.cmb_sound_profile.setCurrentText("Varsayılan")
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
            QMessageBox.information(self.parent, "Bilgi", "Lütfen yeni bir efekt profili adı yazın (Örn: Büyük Katedral, Lo-Fi Piyano).")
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
            QMessageBox.warning(self.parent, "Hata", f"Efekt profili kaydedilemedi: {safe_name}")
        self._clear_focus_cb()

    def delete_selected_fx_profile(self) -> None:
        rp = self.engine_view.routing_panel
        name = rp.cmb_fx_profile.currentText()
        if self.profile_repos["fx"].is_protected(name):
            QMessageBox.warning(self.parent, "Uyarı", f"'{name}' yerleşik bir efekt profilidir ve silinemez.")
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

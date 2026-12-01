"""Scene profiles, PC/MIDI velocity rules, and custom key/chord mapping table controller."""

import copy
import os
import subprocess
import sys
from typing import Any, Callable, Dict, List

from PyQt6.QtWidgets import QMessageBox, QTableWidgetItem, QWidget

from src.utils.constants import (
    CONFIG_DIR,
    DEFAULT_PEDALBOARD_FX_PARAMS,
    DEFAULT_PROFILE,
    DEFAULT_SAMPLER_PARAMS,
    PIECES_DIR,
    PROFILES_DIR,
    RECORDINGS_DIR,
)
from src.utils.i18n import t
from src.utils.music_theory import spn_to_midi

IS_WINDOWS = sys.platform.startswith("win")


class ProfileController:
    """Controller for scene profile CRUD and velocity/custom key mapping table editing."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        profile_repos: Dict[str, Any],
        calib_ctrl: Any,
        audio_ctrl: Any,
        input_ctrl: Any,
        clear_focus_cb: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.profile_repos = profile_repos
        self.calib_ctrl = calib_ctrl
        self.audio_ctrl = audio_ctrl
        self.input_ctrl = input_ctrl
        self._clear_focus_cb = clear_focus_cb

        self.profiles: List[str] = self.profile_repos["scene"].scan()
        self.current_profile_name: str = "Varsayılan"
        self.profile_data: Dict[str, Any] = self.load_profile("Varsayılan")
        self._updating_tables: bool = False

        self.top_bar: Any = None
        self.performance_view: Any = None
        self.profile_vel_view: Any = None

    def attach_views(
        self,
        *,
        top_bar: Any,
        performance_view: Any,
        profile_vel_view: Any,
    ) -> None:
        self.top_bar = top_bar
        self.performance_view = performance_view
        self.profile_vel_view = profile_vel_view

    def load_profile(self, name: str) -> Dict[str, Any]:
        prof, scene_extras = self.profile_repos["scene"].load(name)
        if isinstance(scene_extras, dict):
            if "calib_profile_data" in scene_extras:
                self.calib_ctrl.calib_profile_data.update(scene_extras["calib_profile_data"])
            if "sampler_params" in scene_extras:
                self.global_settings["sampler_params"].update(scene_extras["sampler_params"])
            if "pedalboard_fx_params" in scene_extras:
                self.global_settings["pedalboard_fx_params"].update(scene_extras["pedalboard_fx_params"])
        return prof

    def save_profile(self, name: str) -> None:
        if not name or name == "Varsayılan":
            return
        payload = {
            "driver_mode": self.global_settings.get("driver_mode", "multisample"),
            "keyboard_profile": copy.deepcopy(self.profile_data),
            "calib_profile_data": copy.deepcopy(self.calib_ctrl.calib_profile_data),
            "sampler_params": copy.deepcopy(
                self.global_settings.get("sampler_params", DEFAULT_SAMPLER_PARAMS)
            ),
            "pedalboard_fx_params": copy.deepcopy(
                self.global_settings.get("pedalboard_fx_params", DEFAULT_PEDALBOARD_FX_PARAMS)
            ),
        }
        if self.profile_repos["scene"].save(name, payload) and name not in self.profiles:
            self.profiles.append(name)
            if self.top_bar is not None:
                self.top_bar.cmb_profile.addItem(name)

    def delete_current_scene_profile(self) -> None:
        name = self.top_bar.cmb_profile.currentText()
        if not name or name == "Varsayılan":
            return
        self.profile_repos["scene"].delete(name)
        if name in self.profiles:
            self.profiles.remove(name)
        idx = self.top_bar.cmb_profile.findText(name)
        if idx >= 0:
            self.top_bar.cmb_profile.removeItem(idx)
        self.top_bar.cmb_profile.setCurrentText("Varsayılan")
        self._clear_focus_cb()

    def open_profiles_folder(self) -> None:
        for d in (CONFIG_DIR, PROFILES_DIR, RECORDINGS_DIR, PIECES_DIR):
            os.makedirs(d, exist_ok=True)
        if IS_WINDOWS:
            os.startfile(CONFIG_DIR)
        else:
            subprocess.Popen(["xdg-open", CONFIG_DIR])
        self._clear_focus_cb()

    def refresh_profile_ui(self) -> None:
        self._updating_tables = True
        pv = self.performance_view
        for spn, val in (
            (pv.spn_octave, self.profile_data.get("octave", 4)),
            (pv.spn_transpose, self.profile_data.get("transpose", 0)),
            (pv.spn_def_vel, self.profile_data.get("default_velocity", 100)),
            (pv.spn_humanize, self.profile_data.get("humanize", 0)),
        ):
            spn.blockSignals(True)
            spn.setValue(int(val))
            spn.blockSignals(False)

        pvv = self.profile_vel_view
        pvv.tbl_pc_vel.setRowCount(0)
        for r in self.profile_data.get("pc_velocity_rules", []):
            row = pvv.tbl_pc_vel.rowCount()
            pvv.tbl_pc_vel.insertRow(row)
            pvv.tbl_pc_vel.setItem(row, 0, QTableWidgetItem(r.get("start", "")))
            pvv.tbl_pc_vel.setItem(row, 1, QTableWidgetItem(r.get("end", "")))
            pvv.tbl_pc_vel.setItem(row, 2, QTableWidgetItem(str(r.get("vel", 100))))

        pvv.tbl_midi_offsets.setRowCount(0)
        for r in self.profile_data.get("midi_velocity_offsets", []):
            row = pvv.tbl_midi_offsets.rowCount()
            pvv.tbl_midi_offsets.insertRow(row)
            pvv.tbl_midi_offsets.setItem(row, 0, QTableWidgetItem(r.get("start", "")))
            pvv.tbl_midi_offsets.setItem(row, 1, QTableWidgetItem(r.get("end", "")))
            pvv.tbl_midi_offsets.setItem(row, 2, QTableWidgetItem(str(r.get("offset", 0))))

        pvv.tbl_custom_map.setRowCount(0)
        for k, spn_list in self.profile_data.get("custom_mapping", {}).items():
            row = pvv.tbl_custom_map.rowCount()
            pvv.tbl_custom_map.insertRow(row)
            pvv.tbl_custom_map.setItem(row, 0, QTableWidgetItem(k))
            pvv.tbl_custom_map.setItem(row, 1, QTableWidgetItem(", ".join(spn_list)))
        self._updating_tables = False

    def update_profile_from_ui(self) -> None:
        pv = self.performance_view
        self.profile_data["octave"] = pv.spn_octave.value()
        self.profile_data["transpose"] = pv.spn_transpose.value()
        self.profile_data["default_velocity"] = pv.spn_def_vel.value()
        self.profile_data["humanize"] = pv.spn_humanize.value()
        self.save_profile(self.current_profile_name)

    def on_profile_changed(self, name: str) -> None:
        if not name:
            return
        self.current_profile_name = name
        if name == "Varsayılan":
            self.profile_data = copy.deepcopy(DEFAULT_PROFILE)
        else:
            self.profile_data = self.load_profile(name)
            self.audio_ctrl.engine_view.sampler_panel.apply_params_dict(self.global_settings["sampler_params"])
            self.audio_ctrl.engine_view.fx_panel.apply_params_dict(self.global_settings["pedalboard_fx_params"])
            self.calib_ctrl.refresh_calib_ui()
            self.calib_ctrl.build_velocity_map()
            self.audio_ctrl.commit_sampler_params_to_engine()
            self.audio_ctrl.commit_fx_params_to_engine()
        self.refresh_profile_ui()
        self._clear_focus_cb()

    def reset_current_if_default(self) -> None:
        self.top_bar.cmb_profile.setCurrentText("Varsayılan")
        self.profile_data = copy.deepcopy(DEFAULT_PROFILE)
        self.refresh_profile_ui()
        self._clear_focus_cb()

    def on_save_profile_clicked(self) -> None:
        name = self.top_bar.inp_new_profile.text().strip()
        if not name or name == "Varsayılan":
            QMessageBox.information(self.parent, "Info", "The 'Varsayılan' profile cannot be modified.\nEnter a new name and save.")
            return
        self.current_profile_name = name
        self.save_profile(name)
        self.top_bar.cmb_profile.setCurrentText(name)
        self.top_bar.inp_new_profile.clear()
        self._clear_focus_cb()

    def on_tbl_pc_vel_edited(self, _item: QTableWidgetItem) -> None:
        if self._updating_tables:
            return
        tbl = self.profile_vel_view.tbl_pc_vel
        new_rules = []
        for row in range(tbl.rowCount()):
            it_s, it_e, it_v = tbl.item(row, 0), tbl.item(row, 1), tbl.item(row, 2)
            if not (it_s and it_v):
                continue
            s_txt = it_s.text().strip().upper()
            e_txt = it_e.text().strip().upper() if it_e else ""
            if spn_to_midi(s_txt) is None or (e_txt and spn_to_midi(e_txt) is None):
                continue
            try:
                vel = max(1, min(127, int(it_v.text().strip())))
            except ValueError:
                vel = 100
            new_rules.append({"start": s_txt, "end": e_txt, "vel": vel})
        self.profile_data["pc_velocity_rules"] = new_rules
        self.save_profile(self.current_profile_name)
        self._clear_focus_cb()

    def on_tbl_midi_offsets_edited(self, _item: QTableWidgetItem) -> None:
        if self._updating_tables:
            return
        tbl = self.profile_vel_view.tbl_midi_offsets
        new_offsets = []
        for row in range(tbl.rowCount()):
            it_s, it_e, it_o = tbl.item(row, 0), tbl.item(row, 1), tbl.item(row, 2)
            if not (it_s and it_o):
                continue
            s_txt = it_s.text().strip().upper()
            e_txt = it_e.text().strip().upper() if it_e else ""
            if spn_to_midi(s_txt) is None or (e_txt and spn_to_midi(e_txt) is None):
                continue
            try:
                offset = max(-127, min(127, int(it_o.text().strip())))
            except ValueError:
                offset = 0
            if offset != 0:
                new_offsets.append({"start": s_txt, "end": e_txt, "offset": offset})
        self.profile_data["midi_velocity_offsets"] = new_offsets
        self.save_profile(self.current_profile_name)
        self._clear_focus_cb()

    def on_tbl_custom_map_edited(self, _item: QTableWidgetItem) -> None:
        if self._updating_tables:
            return
        tbl = self.profile_vel_view.tbl_custom_map
        new_map = {}
        for row in range(tbl.rowCount()):
            it_k, it_s = tbl.item(row, 0), tbl.item(row, 1)
            if not (it_k and it_s):
                continue
            k = it_k.text().strip().lower()
            spns = [s.strip().upper() for s in it_s.text().split(",") if spn_to_midi(s.strip()) is not None]
            if k and spns:
                new_map[k] = spns
        self.profile_data["custom_mapping"] = new_map
        self.save_profile(self.current_profile_name)
        self._clear_focus_cb()

    def add_pc_velocity_rule(self) -> None:
        pvv = self.profile_vel_view
        s_txt = pvv.inp_pc_vel_start.text().strip().upper()
        e_txt = pvv.inp_pc_vel_end.text().strip().upper()
        vel = pvv.spn_pc_vel_val.value()
        if spn_to_midi(s_txt) is None:
            QMessageBox.warning(self.parent, "Invalid Note", "Please enter a valid start/single note (e.g., C4, F#3).")
            return
        if e_txt and spn_to_midi(e_txt) is None:
            QMessageBox.warning(self.parent, "Invalid End Note", "End note is invalid! Leave the second box completely empty for a single note.")
            return
        rules = self.profile_data.setdefault("pc_velocity_rules", [])
        for r in rules:
            if r.get("start") == s_txt and r.get("end", "") == e_txt:
                r["vel"] = vel
                break
        else:
            rules.append({"start": s_txt, "end": e_txt, "vel": vel})
        self.save_profile(self.current_profile_name)
        self.refresh_profile_ui()
        pvv.inp_pc_vel_start.clear()
        pvv.inp_pc_vel_end.clear()
        self._clear_focus_cb()

    def del_pc_velocity_rule(self) -> None:
        if (row := self.profile_vel_view.tbl_pc_vel.currentRow()) >= 0:
            self.profile_data["pc_velocity_rules"].pop(row)
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
        self._clear_focus_cb()

    def add_midi_offset_rule(self) -> None:
        pvv = self.profile_vel_view
        s_txt = pvv.inp_midi_vel_start.text().strip().upper()
        e_txt = pvv.inp_midi_vel_end.text().strip().upper()
        offset = pvv.spn_midi_offset.value()
        if spn_to_midi(s_txt) is None:
            QMessageBox.warning(self.parent, "Invalid Note", "Please enter a valid start/single note (e.g., C4, A2).")
            return
        if e_txt and spn_to_midi(e_txt) is None:
            QMessageBox.warning(self.parent, "Invalid End Note", "End note is invalid! Leave the second box completely empty for a single note.")
            return
        if offset == 0:
            return
        rules = self.profile_data.setdefault("midi_velocity_offsets", [])
        for r in rules:
            if r.get("start") == s_txt and r.get("end", "") == e_txt:
                r["offset"] = offset
                break
        else:
            rules.append({"start": s_txt, "end": e_txt, "offset": offset})
        self.save_profile(self.current_profile_name)
        self.refresh_profile_ui()
        pvv.inp_midi_vel_start.clear()
        pvv.inp_midi_vel_end.clear()
        pvv.spn_midi_offset.setValue(0)
        self._clear_focus_cb()

    def del_midi_offset_rule(self) -> None:
        if (row := self.profile_vel_view.tbl_midi_offsets.currentRow()) >= 0:
            self.profile_data["midi_velocity_offsets"].pop(row)
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
        self._clear_focus_cb()

    def pick_key_for_custom_map(self) -> None:
        btn = self.profile_vel_view.btn_pick_custom_key
        if self.input_ctrl.waiting_for_key_callback is not None and btn in self.input_ctrl.active_capture_widgets:
            self.input_ctrl.cancel_active_listening_modes()
            return
        self.input_ctrl.cancel_active_listening_modes()
        self.input_ctrl.active_capture_widgets = {btn}
        btn.setText(t("common.press_key"))

        def captured(k: str) -> None:
            self.input_ctrl.active_capture_widgets.clear()
            btn.setText(k)

        self.input_ctrl.waiting_for_key_callback = captured

    def add_custom_key_map(self) -> None:
        pvv = self.profile_vel_view
        k = pvv.btn_pick_custom_key.text()
        if k in ("Tuş Seç", "Basın...", t("profile_vel.pick_key"), t("common.press_key")):
            return
        spns = [s.strip().upper() for s in pvv.inp_custom_spn.text().split(",") if spn_to_midi(s.strip()) is not None]
        if spns:
            self.profile_data["custom_mapping"][k] = spns
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
            pvv.inp_custom_spn.clear()
        self._clear_focus_cb()

    def del_custom_key_map(self) -> None:
        tbl = self.profile_vel_view.tbl_custom_map
        if (row := tbl.currentRow()) >= 0:
            self.profile_data["custom_mapping"].pop(tbl.item(row, 0).text(), None)
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
        self._clear_focus_cb()

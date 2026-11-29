"""MIDI kalibrasyon profilleri, 5 kademeli vuruş yakalama ve velocity eğrisi denetleyicisi."""

from typing import Any, Callable, Dict, List, Optional, Set

import numpy as np
from PyQt6.QtWidgets import QMessageBox, QWidget

from src.ui.widgets.velocity_curve_graph import VelocityCurveGraphWidget


class CalibrationController:
    """MIDI kalibrasyon profillerini, 5 kademeli yakalamayı ve velocity LUT haritasını yönetir."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        calib_repo: Any,
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
        cancel_all_listening_cb: Callable[[], bool],
        set_capture_widgets_cb: Callable[[Set[Any]], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.calib_repo = calib_repo
        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self._cancel_all_listening_cb = cancel_all_listening_cb
        self._set_capture_widgets_cb = set_capture_widgets_cb

        self.calib_profiles: List[str] = self.calib_repo.scan()
        self.current_calib_profile_name: str = str(
            self.global_settings.get("active_calibration_profile", "Varsayılan")
        )
        self.calib_profile_data: Dict[str, Any] = self.calib_repo.load(self.current_calib_profile_name)
        self.calibration_step: Optional[str] = None
        self.velocity_map: np.ndarray = np.arange(128)
        self.view: Any = None

    def attach_view(self, midi_calib_view: Any) -> None:
        self.view = midi_calib_view
        self.build_velocity_map()

    def save_calib_profile(self, name: str) -> None:
        if self.calib_repo.save(name, self.calib_profile_data) and name not in self.calib_profiles:
            self.calib_profiles.append(name)
            if self.view is not None:
                self.view.cmb_calib_profile.addItem(name)

    def on_calib_profile_changed(self, name: str) -> None:
        if not name:
            return
        self.current_calib_profile_name = name
        self.calib_profile_data = self.calib_repo.load(name)
        self.global_settings["active_calibration_profile"] = name
        self._save_settings_cb()
        self.refresh_calib_ui()
        self.build_velocity_map()
        self._clear_focus_cb()

    def refresh_calib_ui(self) -> None:
        if self.view is None:
            return
        self.view.calib_graph.load_from_profile_dict(self.calib_profile_data)
        for level, row_w in self.view.calibration_rows.items():
            val = self.calib_profile_data.get(level, "-")
            row_w["current_val"] = val if val != "-" else None
            row_w["val_lbl"].setText(str(val))

    def save_new_calib_profile(self) -> None:
        name = self.view.inp_new_calib_profile.text().strip()
        if not name or name == "Varsayılan":
            QMessageBox.information(self.parent, "Info", "Please enter a new and distinct calibration profile name.")
            return
        self.view.calib_graph.export_to_profile_dict(self.calib_profile_data)
        self.current_calib_profile_name = name
        self.global_settings["active_calibration_profile"] = name
        self.save_calib_profile(name)
        self._save_settings_cb()
        self.view.cmb_calib_profile.setCurrentText(name)
        self.view.inp_new_calib_profile.clear()
        self._clear_focus_cb()

    def delete_calib_profile(self) -> None:
        name = self.view.cmb_calib_profile.currentText()
        if self.calib_repo.is_protected(name):
            QMessageBox.warning(self.parent, "Warning", "The 'Varsayılan' profile cannot be deleted.")
            return
        if self.calib_repo.delete(name):
            if name in self.calib_profiles:
                self.calib_profiles.remove(name)
            idx = self.view.cmb_calib_profile.findText(name)
            if idx >= 0:
                self.view.cmb_calib_profile.removeItem(idx)
            self.view.cmb_calib_profile.setCurrentText("Varsayılan")
        self._clear_focus_cb()

    def apply_calib_preset(self, preset_code: str) -> None:
        self.view.sld_global_slope.blockSignals(True)
        self.view.sld_global_slope.setValue(0)
        self.view.lbl_global_slope_val.setText("0.00")
        self.view.sld_global_slope.blockSignals(False)
        self.view.calib_graph.apply_preset(preset_code)
        self._clear_focus_cb()

    def on_calib_graph_interacted(self) -> None:
        self.view.calib_graph.export_to_profile_dict(self.calib_profile_data)
        for idx, level in enumerate(VelocityCurveGraphWidget.LEVEL_NAMES):
            xv = self.view.calib_graph.x_points[idx]
            self.view.calibration_rows[level]["current_val"] = xv
            self.view.calibration_rows[level]["val_lbl"].setText(str(xv))
        self.build_velocity_map()

    def build_velocity_map(self) -> None:
        if self.view is not None:
            self.view.calib_graph._recompute_lut()
            self.velocity_map = self.view.calib_graph.lut.copy()
            return
        pts = self.calib_profile_data
        if all(isinstance(pts.get(k), int) for k in VelocityCurveGraphWidget.LEVEL_NAMES):
            x_points = [0] + [pts[k] for k in VelocityCurveGraphWidget.LEVEL_NAMES] + [127]
            y_pts = pts.get("y_points", [15, 45, 75, 105, 127])
            y_points = [0] + list(y_pts) + [127]
            self.velocity_map = np.clip(np.interp(np.arange(128), x_points, y_points), 0, 127).astype(int)
        else:
            self.velocity_map = np.arange(128)

    def start_listening(self, level: str) -> None:
        self._cancel_all_listening_cb()
        self.calibration_step = level
        row_w = self.view.calibration_rows[level]
        self._set_capture_widgets_cb({row_w["listen_btn"], row_w["confirm_btn"]})
        self.view.lbl_calib_status.setText(
            f"Waiting for '{level}'... Press the key and click Confirm if suitable (Cancel: Click empty space)."
        )
        self.view.lbl_calib_status.setStyleSheet("color: #e76f51; font-weight: bold;")
        for lv, widgets in self.view.calibration_rows.items():
            widgets["listen_btn"].setEnabled(lv != level)
            widgets["confirm_btn"].setEnabled(lv == level)

    def confirm_listening(self, level: str) -> None:
        val = self.view.calibration_rows[level]["current_val"]
        if val is not None:
            self.calib_profile_data[level] = val
            self.view.calib_graph.set_node_x_from_level(level, val)
            self.view.calib_graph.export_to_profile_dict(self.calib_profile_data)
            self.save_calib_profile(self.current_calib_profile_name)
            self.build_velocity_map()
        self.calibration_step = None
        self._set_capture_widgets_cb(set())
        for widgets in self.view.calibration_rows.values():
            widgets["listen_btn"].setEnabled(True)
            widgets["confirm_btn"].setEnabled(False)
        self.view.lbl_calib_status.setText(f"'{level}' confirmed and applied to the curve.")
        self.view.lbl_calib_status.setStyleSheet("color: #06d6a0; font-weight: bold;")
        self._clear_focus_cb()

    def cancel_listening(self) -> bool:
        if self.calibration_step is None:
            return False
        lvl = self.calibration_step
        self.calibration_step = None
        if self.view is not None:
            if lvl in self.view.calibration_rows:
                saved_v = self.calib_profile_data.get(lvl, "-")
                self.view.calibration_rows[lvl]["current_val"] = saved_v if saved_v != "-" else None
                self.view.calibration_rows[lvl]["val_lbl"].setText(str(saved_v))
            for widgets in self.view.calibration_rows.values():
                widgets["listen_btn"].setEnabled(True)
                widgets["confirm_btn"].setEnabled(False)
            self.view.lbl_calib_status.setText("Listening mode disabled.")
            self.view.lbl_calib_status.setStyleSheet("color: #8ecae6; font-weight: bold;")
        return True

    def apply_calibration(self) -> None:
        self.view.calib_graph.export_to_profile_dict(self.calib_profile_data)
        self.save_calib_profile(self.current_calib_profile_name)
        self.build_velocity_map()
        QMessageBox.information(self.parent, "Success", f"Calibration curve '{self.current_calib_profile_name}' saved and activated!")
        self._clear_focus_cb()

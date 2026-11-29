"""Ses motoru yönlendirme, Multi-Sample ses paketi, SFZ köprüsü ve gerçek zamanlı FX denetleyicisi."""

from __future__ import annotations

import os
import shutil
import sys
from typing import Any, Callable, Dict, List

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QWidget

from src.audio.engine_router import (
    SfizzProcessManager,
    apply_pulse_default_sink,
    scan_unified_audio_outputs,
)
from src.audio.sampler.sample_pack import scan_available_sample_packs

IS_LINUX = sys.platform.startswith("linux")


class AudioController:
    """Ses sürücüsü geçişi, çıkış aygıtları, Multi-Sample paketi ve Pedalboard FX yönetimi."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        profile_repos: Dict[str, Any],
        custom_driver: Any,
        metronome: Any,
        sfizz_manager: SfizzProcessManager,
        save_settings_cb: Callable[[], None],
        clear_focus_cb: Callable[[], None],
        sync_pedals_cb: Callable[[], None],
        trigger_note_cb: Callable[..., None],
        get_midi_ports_cb: Callable[[], List[str]],
        select_midi_port_cb: Callable[[str], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.profile_repos = profile_repos
        self.custom_driver = custom_driver
        self.metronome = metronome
        self.sfizz_manager = sfizz_manager

        self._save_settings_cb = save_settings_cb
        self._clear_focus_cb = clear_focus_cb
        self._sync_pedals_cb = sync_pedals_cb
        self._trigger_note_cb = trigger_note_cb
        self._get_midi_ports_cb = get_midi_ports_cb
        self._select_midi_port_cb = select_midi_port_cb

        self.unified_audio_outputs: Dict[str, Dict[str, Any]] = {}
        self.engine_view: Any = None
        self.top_bar: Any = None

        self._settings_save_timer = QTimer(parent)
        self._settings_save_timer.setSingleShot(True)
        self._settings_save_timer.setInterval(320)
        self._settings_save_timer.timeout.connect(self._save_settings_cb)

    def attach_views(self, engine_view: Any, top_bar: Any) -> None:
        self.engine_view = engine_view
        self.top_bar = top_bar

    def refresh_audio_targets_ui(self) -> None:
        self.unified_audio_outputs = scan_unified_audio_outputs()
        cmb = self.engine_view.routing_panel.cmb_audio_target
        cmb.blockSignals(True)
        cmb.clear()
        for label in self.unified_audio_outputs.keys():
            cmb.addItem(label)
        saved_target = self.global_settings.get("global_audio_output", "")
        if saved_target in self.unified_audio_outputs:
            cmb.setCurrentText(saved_target)
        cmb.blockSignals(False)

    def apply_global_audio_output(self) -> None:
        target_label = self.engine_view.routing_panel.cmb_audio_target.currentText()
        if not target_label or target_label not in self.unified_audio_outputs:
            return
        self.global_settings["global_audio_output"] = target_label
        self._save_settings_cb()
        info = self.unified_audio_outputs[target_label]
        apply_pulse_default_sink(info.get("pa_sink"))
        self.custom_driver.output_device = info["sd_dev"]
        if self.custom_driver.active:
            self.custom_driver.start(info["sd_dev"])
        self.metronome.output_device = info["sd_dev"]
        if self.metronome.stream is not None:
            self.metronome.start(info["sd_dev"])
        if IS_LINUX and self.sfizz_manager.is_running():
            self._route_sfizz_through_pedalboard_bridge()
        self._clear_focus_cb()

    def stop_sfizz_cleanly(self) -> None:
        self.sfizz_manager.stop_cleanly()

    def switch_driver_easy(self, mode: str) -> None:
        if mode == "custom_synth":
            mode = "multisample"
        rp = self.engine_view.routing_panel
        self.global_settings["driver_mode"] = mode
        self._save_settings_cb()
        for rb, flag in (
            (rp.rb_drv_sampler, mode == "multisample"),
            (rp.rb_drv_sfizz, mode == "sfizz_builtin"),
            (rp.rb_drv_carla, mode == "carla_external"),
        ):
            rb.blockSignals(True)
            rb.setChecked(flag)
            rb.blockSignals(False)

        self.custom_driver.stop()
        self.stop_sfizz_cleanly()
        badge = self.top_bar.lbl_driver_badge

        if mode == "multisample":
            self.custom_driver.start()
            self._sync_pedals_cb()
            if self.custom_driver.has_pack:
                badge.setText("🎹 Active: Multi-Sample Piano (C++)")
                badge.setStyleSheet(
                    "background-color: #2a9d8f; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
                )
            else:
                badge.setText("⏳ Multi-Sample (Awaiting Pack)")
                badge.setStyleSheet(
                    "background-color: #b45309; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
                )
        elif mode == "sfizz_builtin":
            sfz = rp.inp_sfz_path.text().strip()
            if not sfz or not os.path.exists(sfz):
                path, _ = QFileDialog.getOpenFileName(self.parent, "Select SFZ Piano", "", "SFZ Files (*.sfz)")
                if path:
                    rp.inp_sfz_path.setText(path)
                    self.global_settings["sfz_path"] = path
                    self._save_settings_cb()
                    sfz = path
                else:
                    self.switch_driver_easy("multisample")
                    return
            if not shutil.which("sfizz_jack"):
                QMessageBox.warning(self.parent, "Not Installed", "'sfizz_jack' was not found. Falling back to the Multi-Sample engine.")
                self.switch_driver_easy("multisample")
                return
            target_label = rp.cmb_audio_target.currentText()
            info = self.unified_audio_outputs.get(
                target_label, {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": None}
            )
            try:
                self.sfizz_manager.start(sfz, info)
                badge.setText("🎼 Connecting SFZ...")
                badge.setStyleSheet(
                    "background-color: #d97706; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
                )
                QTimer.singleShot(800, self._verify_and_autoconnect_sfizz)
            except Exception as exc:
                QMessageBox.critical(self.parent, "Error", f"Failed to start sfizz:\n{exc}")
                self.switch_driver_easy("multisample")
        elif mode == "carla_external":
            self._sync_pedals_cb()
            badge.setText("🎛️ Active: Carla / External MIDI")
            badge.setStyleSheet(
                "background-color: #0077b6; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
            )
        self._clear_focus_cb()

    def refresh_sample_packs_ui(self) -> None:
        if self.engine_view is None:
            return
        rp = self.engine_view.routing_panel
        active_path = (
            self.custom_driver.pack_path
            or self.global_settings.get("sample_pack_path", "")
        )
        extra = (active_path,) if active_path else ()
        packs = scan_available_sample_packs(extra_paths=extra)
        rp.set_available_sample_packs(packs, active_path=os.path.abspath(active_path) if active_path else "")
        rp.update_pack_status(self.custom_driver.get_pack_status())

    def on_sample_pack_selected(self, pack_path: str) -> None:
        if not pack_path or not os.path.isfile(pack_path):
            return
        abs_path = os.path.abspath(pack_path)
        if self.engine_view is not None:
            self.engine_view.routing_panel.inp_pack_path.setText(abs_path)
        self.global_settings["sample_pack_path"] = abs_path
        self._save_settings_cb()
        self.reload_sample_pack()

    def browse_sample_pack_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self.parent, "Select Multi-Sample Sound Pack", "", "Piano Studio Pack (*.pspk);;All Files (*)"
        )
        if path:
            abs_path = os.path.abspath(path)
            self.engine_view.routing_panel.inp_pack_path.setText(abs_path)
            self.global_settings["sample_pack_path"] = abs_path
            self._save_settings_cb()
            self.reload_sample_pack()
            self.refresh_sample_packs_ui()
        self._clear_focus_cb()

    def reload_sample_pack(self) -> None:
        rp = self.engine_view.routing_panel
        preferred = rp.inp_pack_path.text().strip() or self.global_settings.get("sample_pack_path", "")
        ok = self.custom_driver.reload_default_pack(preferred_path=preferred, async_load=True)
        status = self.custom_driver.get_pack_status()
        rp.update_pack_status(status)
        if ok and self.global_settings.get("driver_mode", "multisample") == "multisample":
            self.top_bar.lbl_driver_badge.setText("🎹 Active: Multi-Sample Piano (C++)")
            self.top_bar.lbl_driver_badge.setStyleSheet(
                "background-color: #2a9d8f; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
            )
            QTimer.singleShot(700, lambda: rp.update_pack_status(self.custom_driver.get_pack_status()))
        self._clear_focus_cb()

    def browse_sfz_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self.parent, "Select SFZ", "", "SFZ Files (*.sfz)")
        if path:
            self.engine_view.routing_panel.inp_sfz_path.setText(path)
            self.global_settings["sfz_path"] = path
            self._save_settings_cb()
            if self.global_settings.get("driver_mode") == "sfizz_builtin":
                self.switch_driver_easy("sfizz_builtin")
        self._clear_focus_cb()

    def _route_sfizz_through_pedalboard_bridge(self) -> None:
        target_label = self.engine_view.routing_panel.cmb_audio_target.currentText()
        info = self.unified_audio_outputs.get(
            target_label, {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": None}
        )
        if self.sfizz_manager.route_through_pedalboard_bridge(info):
            self.top_bar.lbl_driver_badge.setText("🎼 Active: SFZ + 🎛️ Pedalboard FX")

    def _verify_and_autoconnect_sfizz(self) -> None:
        if self.sfizz_manager.process is None:
            return
        if not self.sfizz_manager.is_running():
            self.stop_sfizz_cleanly()
            err_detail = self.sfizz_manager.read_error_tail()
            QMessageBox.critical(self.parent, "Error", f"sfizz closed unexpectedly.\n\nDetails:\n{err_detail}")
            self.switch_driver_easy("multisample")
            return
        badge = self.top_bar.lbl_driver_badge
        badge.setText("🎼 Active: SFZ + 🎛️ Pedalboard FX")
        badge.setStyleSheet(
            "background-color: #06d6a0; color: #000; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
        )
        self.refresh_audio_targets_ui()
        self.apply_global_audio_output()
        cmb_midi = self.engine_view.routing_panel.cmb_midi_port
        cmb_midi.blockSignals(True)
        cmb_midi.clear()
        ports = self._get_midi_ports_cb()
        cmb_midi.addItems(ports)
        if sfz_port := next((p for p in ports if "PianoStudioPro_SFZ" in p or "sfizz" in p.lower()), None):
            cmb_midi.setCurrentText(sfz_port)
            self._select_midi_port_cb(sfz_port)
        else:
            self.sfizz_manager.connect_midi_via_pipewire()
        cmb_midi.blockSignals(False)
        self._sync_pedals_cb()
        self._route_sfizz_through_pedalboard_bridge()

    # --- Multi-Sample Gerçek Zamanlı Parametreler & Pedalboard FX ---
    def on_sampler_param_changed(self, key: str, value: int) -> None:
        self.global_settings["sampler_params"][key] = int(value)
        self.custom_driver.sampler_params[key] = int(value)
        self._settings_save_timer.start()

    def on_stereo_perspective_changed(self, idx: int) -> None:
        val = 1 if int(idx) == 1 else 0
        self.global_settings["sampler_params"]["stereo_perspective"] = val
        self.custom_driver.sampler_params["stereo_perspective"] = val
        self._save_settings_cb()
        self._clear_focus_cb()

    def test_stereo_stage_sweep(self) -> None:
        for i, note in enumerate((33, 45, 60, 76, 96)):
            QTimer.singleShot(i * 360, lambda n=note: self._trigger_note_cb(n, True, custom_vel=96, from_sequencer=True))
            QTimer.singleShot(i * 360 + 300, lambda n=note: self._trigger_note_cb(n, False, 0, from_sequencer=True))
        self._clear_focus_cb()

    def commit_sampler_params_to_engine(self) -> None:
        self.custom_driver.update_params(self.global_settings["sampler_params"])
        self._save_settings_cb()

    def on_fx_param_changed(self, key: str, val: int) -> None:
        self.global_settings["pedalboard_fx_params"][key] = int(val)
        self.commit_fx_params_to_engine()

    def commit_fx_params_to_engine(self) -> None:
        fx_dict = self.global_settings["pedalboard_fx_params"]
        self.custom_driver.update_fx_params(fx_dict)
        if self.engine_view is not None:
            self.engine_view.fx_panel.refresh_graphs()
        self._settings_save_timer.start()

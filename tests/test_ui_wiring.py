"""Headless Qt UI signal/slot wiring integration tests."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

from PyQt6.QtWidgets import QApplication

import piano_studio_pro
from src.education.waterfall_types import WaterfallActions
from src.storage.profile_repository import build_default_profile_repositories
from src.storage.settings_store import SettingsStore
from src.ui.main_window import PianoStudioPro


class TestUiWiringHeadless(unittest.TestCase):
    """Instantiates the real PianoStudioPro window offscreen without hardware and verifies signal/slot flow."""

    app: QApplication
    _tmpdir: tempfile.TemporaryDirectory
    win: PianoStudioPro

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication(["piano_studio_test"])
        cls._tmpdir = tempfile.TemporaryDirectory()
        root = cls._tmpdir.name

        def _temp_settings_store(_config_dir: str) -> SettingsStore:
            return SettingsStore(os.path.join(root, "config"))

        def _temp_repos(_config_dir: str = "") -> dict:
            return build_default_profile_repositories(os.path.join(root, "config"))

        with (
            patch("src.ui.main_window.SettingsStore", side_effect=_temp_settings_store),
            patch("src.ui.main_window.build_default_profile_repositories", side_effect=_temp_repos),
        ):
            cls.win = PianoStudioPro(splash_ref=None, start_hardware=False)
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.win.close()
            cls.app.removeEventFilter(cls.win)
            cls.app.processEvents()
        finally:
            cls._tmpdir.cleanup()

    def setUp(self) -> None:
        self._slot_errors: list[BaseException] = []
        self._orig_excepthook = sys.excepthook

        def _capture_slot_exc(exc_type, exc_val, exc_tb) -> None:
            self._slot_errors.append(exc_val)
            self._orig_excepthook(exc_type, exc_val, exc_tb)

        sys.excepthook = _capture_slot_exc

    def tearDown(self) -> None:
        sys.excepthook = self._orig_excepthook
        self.assertEqual(self._slot_errors, [], f"Uncaught exception occurred inside Qt slot: {self._slot_errors}")

    def test_entrypoint_exports_main_window(self) -> None:
        self.assertIs(piano_studio_pro.PianoStudioPro, PianoStudioPro)
        self.assertTrue(len(piano_studio_pro.REQUIRED_PACKAGES) >= 10)

    def test_bootstrap_webengine_overrides_system_resources_path_for_venv_pyqt6(self) -> None:
        """Verifies that /usr/share/qt6/resources inherited from system Python is overridden by the .venv PyQt6 path."""
        from src.bootstrap import configure_webengine_env

        orig_res = os.environ.get("QTWEBENGINE_RESOURCES_PATH")
        try:
            os.environ["QTWEBENGINE_RESOURCES_PATH"] = "/usr/share/qt6/resources"
            configure_webengine_env()
            active_res = os.environ.get("QTWEBENGINE_RESOURCES_PATH", "")
            self.assertNotEqual(active_res, "/usr/share/qt6/resources")
            self.assertTrue(os.path.isfile(os.path.join(active_res, "icudtl.dat")))
        finally:
            if orig_res is None:
                os.environ.pop("QTWEBENGINE_RESOURCES_PATH", None)
            else:
                os.environ["QTWEBENGINE_RESOURCES_PATH"] = orig_res

    def test_sidebar_workspace_switch_and_piano_dock_visibility(self) -> None:
        # 3: Sound Engine & Acoustic Design -> piano dock is hidden automatically
        self.win.sidebar_view.workspace_selected.emit(3)
        self.app.processEvents()
        self.assertEqual(self.win.workspace_stack.currentIndex(), 3)
        self.assertTrue(self.win.piano_group.isHidden())

        # 0: Stage & Performance -> piano dock becomes visible again
        self.win.sidebar_view.workspace_selected.emit(0)
        self.app.processEvents()
        self.assertEqual(self.win.workspace_stack.currentIndex(), 0)
        self.assertFalse(self.win.piano_group.isHidden())

    def test_top_bar_ui_scale_wiring(self) -> None:
        bkv = self.win.base_kb_view
        initial = bkv.spn_ui_scale.value()
        bkv.scale_delta_requested.emit(10)
        self.app.processEvents()
        expected = min(145, initial + 10)
        self.assertEqual(bkv.spn_ui_scale.value(), expected)
        self.assertEqual(self.win.global_settings["ui_scale_pct"], expected)

        bkv.scale_value_changed.emit(100)
        self.app.processEvents()
        self.assertEqual(self.win.global_settings["ui_scale_pct"], 100)

    def test_engine_studio_sampler_and_fx_wiring(self) -> None:
        sp = self.win.engine_view.sampler_panel
        fp = self.win.engine_view.fx_panel

        sp.param_changed.emit("stereo_width", 112)
        self.app.processEvents()
        self.assertEqual(self.win.global_settings["sampler_params"]["stereo_width"], 112)
        self.assertEqual(self.win.custom_driver.sampler_params["stereo_width"], 112)

        sp.param_changed.emit("brightness", 70)
        self.app.processEvents()
        self.assertEqual(self.win.global_settings["sampler_params"]["brightness"], 70)
        self.assertEqual(self.win.custom_driver.sampler_params["brightness"], 70)

        sp.perspective_changed.emit(1)
        self.app.processEvents()
        self.assertEqual(self.win.custom_driver.sampler_params["stereo_perspective"], 1)

        fp.fx_param_changed.emit("reverb_wet_level", 42)
        self.app.processEvents()
        self.assertEqual(self.win.global_settings["pedalboard_fx_params"]["reverb_wet_level"], 42)

        sp.reset_sampler_requested.emit()
        self.app.processEvents()
        self.assertEqual(self.win.custom_driver.sampler_params["stereo_perspective"], 0)

    def test_education_waterfall_tempo_ab_loop_and_actions_wiring(self) -> None:
        wf = self.win.waterfall_view
        ev = self.win.education_view
        pv = self.win.performance_view

        # Load synthetic 4-step piece (tests the _on_piece_loaded_async flow end-to-end)
        steps = [
            {"time": 0.0, "ql": 0.0, "notes": [60], "rh": [60], "lh": [], "measure": 1, "beat": 1.0, "start_ql": 0.0, "duration": 0.5, "fingers": {60: 1}},
            {"time": 0.5, "ql": 1.0, "notes": [64], "rh": [64], "lh": [], "measure": 2, "beat": 1.0, "start_ql": 4.0, "duration": 0.5, "fingers": {64: 3}},
            {"time": 1.0, "ql": 2.0, "notes": [67], "rh": [67], "lh": [], "measure": 3, "beat": 1.0, "start_ql": 8.0, "duration": 0.5, "fingers": {67: 5}},
            {"time": 1.5, "ql": 3.0, "notes": [72], "rh": [72], "lh": [], "measure": 4, "beat": 1.0, "start_ql": 12.0, "duration": 0.5, "fingers": {72: 5}},
        ]
        events = [
            {"time": 0.0, "type": "note_on", "note": 60, "vel": 80, "hand": "RH", "step_idx": 0},
            {"time": 0.5, "type": "note_off", "note": 60, "vel": 0, "hand": "RH", "step_idx": 0},
            {"time": 0.5, "type": "note_on", "note": 64, "vel": 80, "hand": "RH", "step_idx": 1},
            {"time": 1.0, "type": "note_off", "note": 64, "vel": 0, "hand": "RH", "step_idx": 1},
            {"time": 1.0, "type": "note_on", "note": 67, "vel": 80, "hand": "RH", "step_idx": 2},
            {"time": 1.5, "type": "note_off", "note": 67, "vel": 0, "hand": "RH", "step_idx": 2},
            {"time": 1.5, "type": "note_on", "note": 72, "vel": 80, "hand": "RH", "step_idx": 3},
            {"time": 2.0, "type": "note_off", "note": 72, "vel": 0, "hand": "RH", "step_idx": 3},
        ]
        parsed = {
            "title": "Test_Piece.mid",
            "steps": steps,
            "events": events,
            "pedal_spans": [],
            "bpm": 120.0,
            "is_midi": False,
            "warning": "",
            "musicxml_str": "",
        }
        self.win.piece_ctrl._on_piece_loaded_async(
            parsed, "/tmp/test_piece.mid", switch_to_piece_mode=True, silent_warning=True
        )
        self.app.processEvents()

        # Waterfall tempo change -> should sync to Education & Performance tempo spinboxes
        wf.tempo_changed.emit(85)
        self.app.processEvents()
        self.assertEqual(ev.spn_edu_tempo_pct.value(), 85)
        self.assertEqual(pv.spn_perf_tempo_pct.value(), 85)

        # Waterfall A-B loop change -> should reflect in the Education A-B panel
        wf.chk_wf_loop.setChecked(True)
        wf.spn_wf_loop_a.setValue(2)
        wf.spn_wf_loop_b.setValue(3)
        wf.ab_controls_changed.emit()
        self.app.processEvents()
        self.assertTrue(ev.chk_edu_ab_loop.isChecked())
        self.assertEqual(ev.spn_edu_loop_a.value(), 2)
        self.assertEqual(ev.spn_edu_loop_b.value(), 3)

        # Waterfall action bridge -> piano target highlights
        wf.actions_produced.emit(
            WaterfallActions(
                piano_highlights={
                    "guide": set(),
                    "target": {60, 64},
                    "correct": set(),
                    "wrong": set(),
                    "fingers": {60: 1, 64: 3},
                }
            )
        )
        self.app.processEvents()
        self.assertEqual(self.win.piano_widget.edu_target_notes, {60, 64})

        # Start and stop education mode + clear hanging highlights
        ev.cmb_edu_mode.setCurrentIndex(1)  # Scale Exercise
        ev.edu_toggled.emit(True)
        self.app.processEvents()
        self.assertTrue(self.win.edu_ctrl.edu_active)

        ev.edu_toggled.emit(False)
        self.app.processEvents()
        self.assertFalse(self.win.edu_ctrl.edu_active)
        self.assertEqual(self.win.piano_widget.edu_target_notes, set())

    def test_calibration_preset_and_base_keyboard_tolerance_wiring(self) -> None:
        mcv = self.win.midi_calib_view
        bkv = self.win.base_kb_view

        mcv.preset_requested.emit("soft")
        self.app.processEvents()
        # Soft curve should yield a higher output than linear at mid velocity (64)
        self.assertGreater(self.win.calib_ctrl.velocity_map[64], 64)

        bkv.spn_note_tolerance.setValue(320)
        bkv.note_tolerance_changed.emit(320)
        self.app.processEvents()
        self.assertEqual(self.win.global_settings["note_press_tolerance_ms"], 320)
        self.assertAlmostEqual(self.win.waterfall_view.canvas.tolerance_sec, 0.32, places=3)

    def test_chrome_double_click_default_reset(self) -> None:
        sld = self.win.engine_view.sampler_panel.sampler_sliders["brightness"][0]
        default_val = sld.property("default_val")
        self.assertIsNotNone(default_val)
        changed_val = int(default_val) + 10 if int(default_val) + 10 <= sld.maximum() else int(default_val) - 10
        sld.setValue(changed_val)
        self.assertEqual(sld.value(), changed_val)

        reset_ok = self.win.chrome.reset_single_widget_to_default(sld)
        self.assertTrue(reset_ok)
        self.assertEqual(sld.value(), int(default_val))

    def test_start_hardware_startup_path_calls_midi_audio_and_keyboard_bridge(self) -> None:
        """Verifies that the start_hardware=True startup path calls MidiIOManager/driver/kb_bridge."""
        with tempfile.TemporaryDirectory() as hw_tmp:
            cfg_dir = os.path.join(hw_tmp, "config")
            with (
                patch("src.ui.main_window.SettingsStore", side_effect=lambda _d: SettingsStore(cfg_dir)),
                patch("src.ui.main_window.build_default_profile_repositories", side_effect=lambda _d="": build_default_profile_repositories(cfg_dir)),
                patch("src.midi.midi_io.MidiIOManager.init_outputs") as mock_init_out,
                patch("src.audio.sampler.driver.MultiSamplePianoDriver.start") as mock_drv_start,
                patch("src.ui.main_window.CrossPlatformKeyboardBridge") as mock_kb_cls,
            ):
                hw_win = PianoStudioPro(splash_ref=None, start_hardware=True)
                self.app.processEvents()
                try:
                    mock_init_out.assert_called_once()
                    mock_drv_start.assert_called_once()
                    mock_kb_cls.assert_called_once()
                finally:
                    hw_win.close()
                    self.app.removeEventFilter(hw_win)
                    self.app.processEvents()

    def test_stuck_note_cleanup_and_education_view_fallback_logging(self) -> None:
        ev = self.win.education_view
        wf = self.win.waterfall_view
        edu = self.win.edu_ctrl

        # 1) EducationView.set_form_row_visible fallback logs via logger.warn without AttributeError
        with (
            patch.object(ev.fl_edu_cfg, "setRowVisible", side_effect=RuntimeError("form err")),
            patch("src.ui.views.education_view.logger.warn") as mock_warn,
        ):
            ev.set_form_row_visible(ev.cmb_edu_root, False)
        mock_warn.assert_called_once()
        ev.set_form_row_visible(ev.cmb_edu_root, True)

        # 2) WaterfallView._on_mode_or_hand_changed emits clean_voices_requested
        clean_hits: list[bool] = []
        on_clean = lambda: clean_hits.append(True)
        wf.clean_voices_requested.connect(on_clean)
        try:
            wf._on_mode_or_hand_changed(1)
            self.app.processEvents()
            self.assertEqual(clean_hits, [True])
        finally:
            wf.clean_voices_requested.disconnect(on_clean)

        # 3) EducationController.on_edu_pedal_changed cleans hanging voices / latched sustain
        with patch.object(edu, "clean_all_hanging_voices") as mock_clean:
            edu.on_edu_pedal_changed("Pedal Rehberi (Görsel + Serbest)")
        mock_clean.assert_called_once()

        # 4) EducationController.on_edu_mode_changed stops active preview playback cleanly
        edu.edu_preview_playing = True
        with patch.object(self.win.perf_ctrl, "stop_playback") as mock_stop_pb:
            edu.on_edu_mode_changed("Gam Çalışması")
        mock_stop_pb.assert_called_once()
        edu.edu_preview_playing = False

        # 5) switch_workspace_mode leaving education (1) clears step timers even when edu_active=False
        self.win.workspace_stack.setCurrentIndex(1)
        edu.edu_active = False
        with patch.object(edu, "clear_step_timers") as mock_clear_timers:
            self.win.switch_workspace_mode(0)
        mock_clear_timers.assert_called_once()

    def test_live_language_switch_retranslates_views(self) -> None:
        win = self.win
        try:
            self.assertEqual(win.global_settings["language"], "en")
            self.assertIn("Studio & Acoustic Piano", win.windowTitle())
            self.assertEqual(win.piano_group.title(), "88-Key Piano (A0 - C8)")
            self.assertIn("Free Play", win.sidebar_view.sidebar_buttons[0].text())
            self.assertIn("Velocity", win.tabs.tabText(0))
            self.assertIn("Metronome", win.top_bar.btn_metro_toggle.toolTip())
            self.assertIn("Delete Scene", win.top_bar.act_delete_scene.text())
            self.assertIn("Appearance & Language", win.base_kb_view.grp_appearance.title())
            self.assertIn("Load Piece", win.waterfall_view.toolbar.btn_load.text())
            self.assertIn("Sound Engine", win.engine_view.routing_panel.grp_engine.title())
            self.assertIn("Enable Computer Keyboard", win.base_kb_view.chk_pc_active.text())
            self.assertIn("Training Settings", win.education_view.grp_edu_cfg.title())

            # Phase 2: education selectors display English labels while preserving canonical itemData
            ev = win.education_view
            self.assertIn("Piece Practice", ev.cmb_edu_mode.itemText(0))
            self.assertEqual(ev.cmb_edu_mode.itemData(0), "Parça Çalışması: Beklemeli (Adım Adım)")
            self.assertIn("Both Hands", ev.cmb_edu_hand.itemText(0))
            self.assertIn("Pedal Guide", ev.cmb_edu_pedal.itemText(0))
            self.assertIn("Major", ev.cmb_edu_type.itemText(0))
            self.assertIn("Sheet Music", ev.notation_view.lbl_engine.text())
            self.assertIn("Page View", ev.notation_view.cmb_layout_mode.itemText(0))
            self.assertIn("Cursor Follow", ev.notation_view.btn_follow_cursor.text())
            self.assertIn("Piece Library", ev.cmb_edu_library.itemText(0))
            self.assertIn("Room", win.engine_view.fx_panel.reverb_xy_pad.xlbl)

            # Switching Scale -> Chord in English mode must also work seamlessly via canonical itemData
            ev.cmb_edu_mode.setCurrentIndex(3)  # Chord Practice
            self.app.processEvents()
            self.assertIn("Major Triad", ev.cmb_edu_type.itemText(0))
            self.assertEqual(ev.cmb_edu_type.itemData(0), "Majör Üçlü (Maj)")
            self.assertIn("Root Position", ev.cmb_edu_dir.itemText(0))
            ev.cmb_edu_mode.setCurrentIndex(0)
            self.app.processEvents()

            tr_idx = win.base_kb_view.cmb_language.findData("tr")
            self.assertGreaterEqual(tr_idx, 0)
            win.base_kb_view.cmb_language.setCurrentIndex(tr_idx)
            self.app.processEvents()
            self.assertIn("Stüdyo & Akustik Piyano", win.windowTitle())
            self.assertIn("Serbest Çalım", win.sidebar_view.sidebar_buttons[0].text())
        finally:
            win.set_language("en")
            self.app.processEvents()
        self.assertIn("Studio & Acoustic Piano", win.windowTitle())
        self.assertIn("Free Play", win.sidebar_view.sidebar_buttons[0].text())

    def test_top_bar_scene_add_popup_and_metronome_wiring(self) -> None:
        win = self.win
        tb = win.top_bar
        pv = win.performance_view

        # Metronome controls must be removed from Free Play and hosted in TopBarView
        self.assertFalse(hasattr(pv, "grp_metro"))
        self.assertFalse(hasattr(pv, "spn_bpm"))
        self.assertFalse(hasattr(pv, "cmb_signature"))
        self.assertFalse(hasattr(pv, "btn_metro_toggle"))

        self.assertEqual(tb.btn_add_prof.text(), "+")
        self.assertIsNotNone(tb.scene_add_popup)

        from unittest.mock import patch

        emitted: list[bool] = []
        cb = lambda: emitted.append(True)
        tb.save_profile_requested.connect(cb)
        try:
            with patch("src.ui.controllers.profile_controller.QMessageBox.information"):
                tb.inp_new_profile.setText("")
                tb._submit_new_scene()
                self.app.processEvents()
        finally:
            tb.save_profile_requested.disconnect(cb)
        self.assertEqual(len(emitted), 1)
        self.assertFalse(tb.scene_add_popup.isVisible())

        orig_bpm = tb.spn_bpm.value()
        orig_sig = tb.cmb_signature.currentText()
        try:
            tb.spn_bpm.setValue(144)
            tb.cmb_signature.setCurrentText("6/8")
            self.app.processEvents()
            self.assertEqual(win.metronome.bpm, 144)
            self.assertEqual(win.metronome.beats_per_bar, 6)

            win.save_all_ui_state_to_settings()
            self.assertEqual(win.global_settings["perf_bpm"], 144)
            self.assertEqual(win.global_settings["perf_signature"], "6/8")
        finally:
            tb.spn_bpm.setValue(orig_bpm)
            tb.cmb_signature.setCurrentText(orig_sig)
            self.app.processEvents()

        # Scene overflow menu actions & responsive tier switching
        del_emitted: list[bool] = []
        rst_emitted: list[bool] = []
        fld_emitted: list[bool] = []
        tb.delete_profile_requested.connect(lambda: del_emitted.append(True))
        tb.reset_default_requested.connect(lambda: rst_emitted.append(True))
        tb.open_profiles_folder_requested.connect(lambda: fld_emitted.append(True))
        with (
            patch("src.ui.controllers.profile_controller.QMessageBox.warning"),
            patch("src.ui.controllers.profile_controller.QMessageBox.information"),
            patch("src.ui.controllers.profile_controller.subprocess.Popen"),
        ):
            tb.act_delete_scene.trigger()
            tb.act_reset_default.trigger()
            tb.act_open_folder.trigger()
        self.assertEqual(len(del_emitted), 1)
        self.assertEqual(len(rst_emitted), 1)
        self.assertEqual(len(fld_emitted), 1)

        tb.apply_responsive_layout(950)
        self.assertEqual(tb._responsive_tier, "narrow")
        self.assertTrue(tb.lbl_scene.isHidden())
        self.assertEqual(tb.btn_metro_toggle.text(), "🥁")
        self.assertTrue(tb.lbl_pedals["sustain"]._compact)

        tb.apply_responsive_layout(1300)
        self.assertEqual(tb._responsive_tier, "wide")
        self.assertFalse(tb.lbl_scene.isHidden())
        self.assertFalse(tb.lbl_pedals["sustain"]._compact)


if __name__ == "__main__":
    unittest.main()

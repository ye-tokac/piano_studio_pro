"""Piano Studio Pro main application window — thin coordinator (Composition + Signal/Slot)."""

import os
import sys
from typing import Any, Optional

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QGroupBox,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.audio.engine_router import SfizzProcessManager
from src.audio.metronome import MetronomeEngine
from src.audio.sampler.driver import MultiSamplePianoDriver
from src.audio.sfizz_bridge import SfizzPedalboardBridge
from src.midi.keyboard_bridge import CrossPlatformKeyboardBridge
from src.midi.midi_io import MidiIOManager
from src.midi.sequencer import SequencerPlayer
from src.storage.profile_repository import build_default_profile_repositories
from src.storage.settings_store import SettingsStore
from src.ui.studio_assembler import (
    attach_views_and_configure_docks,
    build_studio_controllers,
    build_workspace_views,
    retranslate_studio_views,
)
from src.ui.views.sidebar import SidebarView
from src.ui.views.top_bar import TopBarView
from src.ui.widgets.about_dialog import AboutLicensesDialog
from src.ui.widgets.piano_keyboard import Piano88Widget
from src.utils.constants import (
    CALIB_PROFILES_DIR,
    CONFIG_DIR,
    DEFAULT_PEDALBOARD_FX_PARAMS,
    DEFAULT_SAMPLER_PARAMS,
    FX_PROFILES_DIR,
    PIECES_DIR,
    PROFILES_DIR,
    RECORDINGS_DIR,
)
from src.utils.i18n import get_language, set_language as set_i18n_language, t
from src.utils.logger import logger

IS_LINUX = sys.platform.startswith("linux")


class PianoStudioPro(QMainWindow):
    """Main window connecting all services, controllers, and views via composition."""

    def __init__(self, splash_ref: Any = None, start_hardware: bool = True) -> None:
        super().__init__()
        self.splash_ref = splash_ref
        self.start_hardware = start_hardware
        self.setWindowTitle("Piano Studio Pro — Studio & Acoustic Piano Design Center")
        self.resize(1380, 900)
        self.setMinimumSize(940, 620)
        self._update_splash(5, "📁 Loading Folders and Persistent Settings...")

        for d in (
            CONFIG_DIR,
            PROFILES_DIR,
            CALIB_PROFILES_DIR,
            FX_PROFILES_DIR,
            RECORDINGS_DIR,
            PIECES_DIR,
        ):
            os.makedirs(d, exist_ok=True)

        self.settings_store = SettingsStore(CONFIG_DIR)
        self.profile_repos = build_default_profile_repositories(CONFIG_DIR)
        self.global_settings = self.settings_store.load()
        active_lang = set_i18n_language(str(self.global_settings.get("language", "en")))
        self.global_settings["language"] = active_lang
        self.setWindowTitle(t("app.title"))

        self._update_splash(35, t("chrome.splash_audio"))
        self._init_services()
        build_studio_controllers(self)

        self._update_splash(55, t("chrome.splash_ui"))
        self._setup_ui()

        self._update_splash(85, t("chrome.splash_midi"))
        if self.start_hardware:
            saved_mode = self.global_settings.get("driver_mode", "multisample")
            if saved_mode == "custom_synth" or saved_mode not in ("multisample", "sfizz_builtin", "carla_external"):
                saved_mode = "multisample"
            self.audio_ctrl.switch_driver_easy(saved_mode)
        self._update_splash(98, t("chrome.splash_stage"))

        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self.on_focus_changed)
            app.installEventFilter(self)

        self.kb_bridge: Optional[CrossPlatformKeyboardBridge] = None
        if self.start_hardware:
            self.kb_bridge = CrossPlatformKeyboardBridge()
            self.kb_bridge.key_pressed.connect(self.input_ctrl.on_key_press)
            self.kb_bridge.key_released.connect(self.input_ctrl.on_key_release)
            self.kb_bridge.permission_error.connect(self.show_evdev_warning)

        self.clear_all_focus()

    def _update_splash(self, pct: int, msg: str = "") -> None:
        if self.splash_ref is not None:
            try:
                self.splash_ref.set_progress(pct, msg)
            except RuntimeError as exc:
                logger.info(f"Splash screen update skipped: {exc}")

    def _init_services(self) -> None:
        self.custom_driver = MultiSamplePianoDriver(
            pack_path=str(self.global_settings.get("sample_pack_path", "")),
            auto_load=True,
            async_load=True,
        )
        self.custom_driver.update_params(self.global_settings.get("sampler_params", DEFAULT_SAMPLER_PARAMS))
        self.custom_driver.update_fx_params(self.global_settings.get("pedalboard_fx_params", DEFAULT_PEDALBOARD_FX_PARAMS))
        self.sfizz_fx_bridge = SfizzPedalboardBridge(self.custom_driver.fx_rack)
        self.sfizz_manager = SfizzProcessManager(self.sfizz_fx_bridge)

        self.midi_io = MidiIOManager()
        if self.start_hardware:
            self.midi_io.init_outputs()
            saved_port = self.global_settings.get("midi_port_name", "")
            if saved_port:
                self.midi_io.select_output_port(saved_port)
        self.metronome = MetronomeEngine()
        self.sequencer = SequencerPlayer()

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        self.top_bar = TopBarView(
            self.profile_ctrl.profiles,
            int(self.global_settings.get("ui_scale_pct", 100)),
        )
        main_layout.addWidget(self.top_bar)

        self.fs_shortcut = QShortcut(QKeySequence("F11"), self)
        self.fs_shortcut.activated.connect(self.chrome.toggle_canvas_fullscreen)
        self.esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.esc_shortcut.activated.connect(
            lambda: self.chrome.toggle_canvas_fullscreen() if self.chrome.canvas_fullscreen_active else None
        )
        self.piano_toggle_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self.piano_toggle_shortcut.activated.connect(self.chrome.toggle_piano_visibility)

        self.piano_group = QGroupBox(t("app.piano_group"))
        self.piano_group.setMinimumHeight(125)
        self.piano_group.setMaximumHeight(380)
        p_layout = QVBoxLayout(self.piano_group)
        p_layout.setContentsMargins(6, 6, 6, 6)
        self.piano_widget = Piano88Widget()
        p_layout.addWidget(self.piano_widget)

        self.horizontal_main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.horizontal_main_splitter.setChildrenCollapsible(False)
        self.sidebar_view = SidebarView()

        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setMinimumWidth(580)
        self.workspace_stack = QStackedWidget()
        self.workspace_stack.setMinimumHeight(220)
        self.tabs = QTabWidget()
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabs.currentChanged.connect(lambda _: self.clear_all_focus())

        build_workspace_views(self)
        attach_views_and_configure_docks(self, central, main_layout)

        self.chrome.apply_ui_scale(int(self.global_settings.get("ui_scale_pct", 100)))
        self.profile_ctrl.refresh_profile_ui()
        self.kb_backup_ctrl.refresh_base_keymap_table()
        self.audio_ctrl.refresh_sample_packs_ui()
        if self.start_hardware:
            self.audio_ctrl.refresh_audio_targets_ui()
            self.input_ctrl.refresh_midi_in_ports()
        self.perf_ctrl.refresh_recordings_list_ui()
        self.piece_ctrl.refresh_pieces_library_ui()
        QTimer.singleShot(1500, self.chrome.register_all_widget_defaults)
        self.restore_saved_session_state()

    def is_user_holding_note(self, midi_note: int) -> bool:
        return (midi_note in self.edu_ctrl.edu_user_held_notes) or (
            hasattr(self, "waterfall_view") and midi_note in self.waterfall_view.engine.active_user_notes
        )

    def save_global_settings(self) -> None:
        self.settings_store.save(self.global_settings)

    def set_language(self, lang_code: str) -> None:
        """Updates the active application language, saves it to settings, and refreshes the entire UI live."""
        active_lang = set_i18n_language(lang_code)
        self.global_settings["language"] = active_lang
        self.save_global_settings()
        retranslate_studio_views(self)
        if hasattr(self, "base_kb_view") and self.base_kb_view is not None:
            self.base_kb_view.set_language(active_lang)
        self.clear_all_focus()

    def save_splitter_states(self) -> None:
        self.session_mgr.save_splitter_states(self.main_splitter, self.horizontal_main_splitter, self.education_view)

    def save_all_ui_state_to_settings(self) -> None:
        self.session_mgr.save_ui_state(
            workspace_stack=self.workspace_stack,
            tabs=self.tabs,
            current_profile_name=self.profile_ctrl.current_profile_name,
            top_bar=self.top_bar,
            performance_view=self.performance_view,
            education_view=self.education_view,
            base_kb_view=self.base_kb_view,
            waterfall_view=self.waterfall_view,
            chrome=self.chrome,
        )

    def restore_saved_session_state(self) -> None:
        self.session_mgr.restore_session_state(
            profiles=self.profile_ctrl.profiles,
            top_bar=self.top_bar,
            performance_view=self.performance_view,
            education_view=self.education_view,
            base_kb_view=self.base_kb_view,
            waterfall_view=self.waterfall_view,
            sidebar_view=self.sidebar_view,
            tabs=self.tabs,
            get_note_tolerance_ms_cb=self.kb_backup_ctrl.get_note_press_tolerance_ms,
            apply_ab_state_cb=self.ab_ui_ctrl.apply_ab_state_to_ui,
            on_edu_mode_changed_cb=self.edu_ctrl.on_edu_mode_changed,
            load_piece_async_cb=lambda p: self.piece_ctrl.load_piece_from_path(
                p, switch_to_piece_mode=False, silent_warning=True
            ),
            refresh_scale_preview_cb=self.edu_ctrl.refresh_scale_chord_notation_preview,
            switch_workspace_cb=self.switch_workspace_mode,
        )

    def on_zip_imported(self) -> None:
        self.perf_ctrl.refresh_recordings_list_ui()
        self.piece_ctrl.refresh_pieces_library_ui()
        self.restore_saved_session_state()

    def select_midi_port(self, port_name: str) -> None:
        if not port_name:
            return
        self.global_settings["midi_port_name"] = port_name
        self.save_global_settings()
        self.midi_io.select_output_port(port_name)
        self.clear_all_focus()

    def switch_workspace_mode(self, mode_idx: int) -> None:
        prev_idx = self.workspace_stack.currentIndex()
        if prev_idx != mode_idx:
            if prev_idx == 2 and self.waterfall_view.is_running and not self.waterfall_view.is_paused:
                self.waterfall_view.toggle_start_pause()
            elif prev_idx == 1:
                self.edu_ctrl.clear_step_timers()
                if self.edu_ctrl.edu_preview_playing and self.sequencer.is_playing():
                    self.edu_pb_ctrl.toggle_pause_playback(auto_reason=t("chrome.tab_changed"))
                elif self.edu_ctrl.edu_active and self.edu_ctrl.edu_flow_active and not self.edu_ctrl.edu_flow_paused:
                    self.edu_pb_ctrl.toggle_pause_playback(auto_reason=t("chrome.tab_changed"))
                elif self.edu_ctrl.edu_active:
                    self.edu_ctrl.release_all_auto_hand_notes()
                    self.input_ctrl.clean_all_hanging_voices()
            elif prev_idx == 0 and self.sequencer.is_playing() and not self.edu_ctrl.edu_preview_playing:
                self.edu_pb_ctrl.toggle_pause_playback(auto_reason=t("chrome.tab_changed"))
            self.edu_ctrl.release_all_auto_hand_notes()
            self.piano_widget.clear_education_highlights()

        self.workspace_stack.setCurrentIndex(mode_idx)
        self.piano_group.setVisible(mode_idx != 3)
        self.global_settings["active_workspace_idx"] = int(mode_idx)
        self.save_global_settings()
        if mode_idx == 1 and self.education_view.notation_view and self.education_view.notation_view.page_ready:
            QTimer.singleShot(
                60,
                lambda: self.education_view.notation_view.web_view.page().runJavaScript(
                    "if (window.checkDeferredRender) window.checkDeferredRender();"
                ),
            )
            QTimer.singleShot(100, self.ab_ui_ctrl.update_notation_ab_highlight)
        self.clear_all_focus()

    def focusNextPrevChild(self, _next_child: bool) -> bool:
        return False

    def clear_all_focus(self) -> None:
        self.input_ctrl.cancel_active_listening_modes()
        if fw := QApplication.focusWidget():
            fw.clearFocus()
        if hasattr(self, "piano_widget") and self.piano_widget is not None:
            self.piano_widget.setFocus()
        if hasattr(self, "top_bar") and self.top_bar is not None:
            self.update_mode_indicator()

    def on_focus_changed(self, _old: Any, _now: Any) -> None:
        self.update_mode_indicator()

    def update_mode_indicator(self) -> None:
        btn = self.top_bar.btn_focus_mode
        if self.input_ctrl.is_typing_mode():
            btn.setText(t("app.typing_mode"))
            btn.setStyleSheet("background-color: #e76f51; color: #000; font-weight: bold;")
        else:
            btn.setText(t("app.piano_mode"))
            btn.setStyleSheet("background-color: #2a9d8f; color: #fff; font-weight: bold;")

    def eventFilter(self, obj: Any, event: Any) -> bool:
        etype = event.type()
        if etype == QEvent.Type.MouseMove:
            if hasattr(event, "globalPosition") and self.centralWidget():
                lp = self.centralWidget().mapFromGlobal(event.globalPosition().toPoint())
                self.chrome.handle_edge_hover(lp)
        elif etype == QEvent.Type.MouseButtonDblClick:
            if isinstance(obj, QWidget) and self.chrome.reset_single_widget_to_default(obj):
                return True
        elif etype in (QEvent.Type.WindowDeactivate, QEvent.Type.ApplicationDeactivate):
            if self.input_ctrl.waiting_for_key_callback is not None or self.calib_ctrl.calibration_step is not None:
                self.input_ctrl.cancel_active_listening_modes()
        elif etype == QEvent.Type.MouseButtonPress:
            if self.input_ctrl.waiting_for_key_callback is not None or self.calib_ctrl.calibration_step is not None:
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else None
                clicked_w = QApplication.widgetAt(gp) if gp is not None else (obj if isinstance(obj, QWidget) else None)
                if not self.input_ctrl.is_inside_active_capture_widgets(clicked_w):
                    self.input_ctrl.cancel_active_listening_modes()
        return super().eventFilter(obj, event)

    def wheelEvent(self, event: Any) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.chrome.adjust_ui_scale(5 if event.angleDelta().y() > 0 else -5)
            event.accept()
            return
        super().wheelEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        self.clear_all_focus()
        super().mousePressEvent(event)

    def show_evdev_warning(self) -> None:
        if IS_LINUX:
            QMessageBox.warning(self, t("app.evdev_title"), t("app.evdev_body"))

    def show_about_dialog(self) -> None:
        """Open the About, Licenses & Attributions dialog."""
        dlg = AboutLicensesDialog(
            pack_status=self.custom_driver.get_pack_status(),
            parent=self,
        )
        dlg.exec()

    def closeEvent(self, event: Any) -> None:
        self.save_all_ui_state_to_settings()
        self.save_splitter_states()
        self.perf_ctrl.stop_playback()
        self.metronome.stop()
        self.custom_driver.stop()
        self.audio_ctrl.stop_sfizz_cleanly()
        if self.kb_bridge is not None:
            self.kb_bridge.stop()
        self.midi_io.close_all()
        event.accept()

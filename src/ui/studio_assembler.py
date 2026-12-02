"""Controller, view, and splitter setup factory for PianoStudioPro."""

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from src.education.auto_hand_scheduler import AutoHandScheduler
from src.ui.controllers.ab_loop_ui_controller import ABLoopUIController
from src.ui.controllers.audio_controller import AudioController
from src.ui.controllers.calibration_controller import CalibrationController
from src.ui.controllers.education_controller import EducationController
from src.ui.controllers.education_playback_controller import EducationPlaybackController
from src.ui.controllers.export_controller import ExportController
from src.ui.controllers.input_controller import InputController
from src.ui.controllers.keyboard_backup_controller import KeyboardBackupController
from src.ui.controllers.performance_controller import PerformanceController
from src.ui.controllers.piece_ab_controller import PieceABController
from src.ui.controllers.profile_controller import ProfileController
from src.ui.controllers.sound_fx_profile_controller import SoundFxProfileController
from src.ui.controllers.waterfall_bridge import WaterfallActionBridge
from src.ui.session_persistence import SessionPersistenceManager
from src.ui.signal_wiring import wire_studio_signals
from src.ui.views.base_keyboard_view import BaseKeyboardView
from src.ui.views.education_view import EducationView
from src.ui.views.engine_studio_view import EngineStudioView
from src.ui.views.midi_calibration_view import MidiCalibrationView
from src.ui.views.performance_view import PerformanceView
from src.ui.views.profile_velocity_view import ProfileVelocityView
from src.ui.views.waterfall_view import WaterfallView
from src.ui.widgets.overlays import AsyncLoadingOverlay, DockableSlidePanel
from src.ui.window_chrome import WindowChromeManager
from src.utils.constants import DEFAULT_PEDALBOARD_FX_PARAMS, DEFAULT_SAMPLER_PARAMS
from src.utils.i18n import get_language, t


def build_studio_controllers(win: Any) -> None:
    """Creates all domain controllers belonging to the main window via composition."""
    win.session_mgr = SessionPersistenceManager(win.global_settings, win.save_global_settings)
    win.chrome = WindowChromeManager(win, win.global_settings, win.save_global_settings, win.clear_all_focus)

    win.auto_hand_scheduler = AutoHandScheduler(
        note_trigger_cb=lambda n, p, v: win.input_ctrl.trigger_note(n, p, custom_vel=v, from_sequencer=True),
        is_user_holding_cb=win.is_user_holding_note,
        parent=win,
    )

    win.input_ctrl = InputController(
        window=win,
        global_settings=win.global_settings,
        midi_io=win.midi_io,
        custom_driver=win.custom_driver,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
        get_profile_data_cb=lambda: win.profile_ctrl.profile_data,
        get_velocity_map_cb=lambda: win.calib_ctrl.velocity_map,
        get_calibration_step_cb=lambda: win.calib_ctrl.calibration_step,
        cancel_calibration_cb=lambda: win.calib_ctrl.cancel_listening(),
        record_event_cb=lambda ev: win.perf_ctrl.recorded_events.append(ev),
        is_recording_cb=lambda: win.perf_ctrl.is_recording,
        get_record_start_time_cb=lambda: win.perf_ctrl.record_start_time,
        on_edu_note_cb=lambda n, p, v: win.edu_ctrl.process_education_input(n, p, v),
        on_edu_pedal_cb=lambda pt, dn, v: win.edu_ctrl.process_education_pedal_input(pt, dn, v),
        release_auto_hand_notes_cb=win.auto_hand_scheduler.release_all_auto_notes,
    )

    win.audio_ctrl = AudioController(
        parent=win,
        global_settings=win.global_settings,
        profile_repos=win.profile_repos,
        custom_driver=win.custom_driver,
        metronome=win.metronome,
        sfizz_manager=win.sfizz_manager,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
        sync_pedals_cb=win.input_ctrl.sync_pedals_to_active_engine,
        trigger_note_cb=win.input_ctrl.trigger_note,
        get_midi_ports_cb=win.midi_io.get_output_ports,
        select_midi_port_cb=win.select_midi_port,
    )
    win.sound_fx_ctrl = SoundFxProfileController(
        parent=win,
        global_settings=win.global_settings,
        profile_repos=win.profile_repos,
        custom_driver=win.custom_driver,
        audio_ctrl=win.audio_ctrl,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
    )
    win.calib_ctrl = CalibrationController(
        parent=win,
        global_settings=win.global_settings,
        calib_repo=win.profile_repos["calib"],
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
        cancel_all_listening_cb=win.input_ctrl.cancel_active_listening_modes,
        set_capture_widgets_cb=lambda ws: setattr(win.input_ctrl, "active_capture_widgets", set(ws)),
    )
    win.profile_ctrl = ProfileController(
        parent=win,
        global_settings=win.global_settings,
        profile_repos=win.profile_repos,
        calib_ctrl=win.calib_ctrl,
        audio_ctrl=win.audio_ctrl,
        input_ctrl=win.input_ctrl,
        clear_focus_cb=win.clear_all_focus,
    )
    win.kb_backup_ctrl = KeyboardBackupController(
        parent=win,
        global_settings=win.global_settings,
        settings_store=win.settings_store,
        profile_repos=win.profile_repos,
        profile_ctrl=win.profile_ctrl,
        calib_ctrl=win.calib_ctrl,
        audio_ctrl=win.audio_ctrl,
        input_ctrl=win.input_ctrl,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
        save_all_ui_state_cb=win.save_all_ui_state_to_settings,
        on_zip_imported_cb=win.on_zip_imported,
    )
    win.perf_ctrl = PerformanceController(
        parent=win,
        global_settings=win.global_settings,
        metronome=win.metronome,
        sequencer=win.sequencer,
        custom_driver=win.custom_driver,
        get_pedal_states_cb=lambda: win.input_ctrl.pedal_states,
        get_tempo_ratio_cb=lambda: win.edu_ctrl.get_current_tempo_ratio(),
        clean_hanging_voices_cb=win.input_ctrl.clean_all_hanging_voices,
        clear_focus_cb=win.clear_all_focus,
    )
    win.export_ctrl = ExportController(
        parent=win,
        global_settings=win.global_settings,
        custom_driver=win.custom_driver,
        sequencer=win.sequencer,
        get_recorded_events_cb=lambda: win.perf_ctrl.recorded_events,
        ensure_recording_loaded_cb=win.perf_ctrl.on_recording_selected_from_list,
        write_smf_cb=win.perf_ctrl.write_smf_to_disk,
    )
    win.ab_ui_ctrl = ABLoopUIController(
        parent=win,
        global_settings=win.global_settings,
        get_piece_data_cb=lambda: win.edu_ctrl.piece_data,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
    )
    win.edu_ctrl = EducationController(
        parent=win,
        global_settings=win.global_settings,
        custom_driver=win.custom_driver,
        sequencer=win.sequencer,
        auto_hand_scheduler=win.auto_hand_scheduler,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
        get_note_tolerance_sec_cb=win.kb_backup_ctrl.get_note_press_tolerance_sec,
        update_notation_ab_cb=win.ab_ui_ctrl.update_notation_ab_highlight,
    )
    win.piece_ctrl = PieceABController(
        parent=win,
        global_settings=win.global_settings,
        custom_driver=win.custom_driver,
        sequencer=win.sequencer,
        ab_ui_ctrl=win.ab_ui_ctrl,
        save_settings_cb=win.save_global_settings,
        clear_focus_cb=win.clear_all_focus,
        clean_hanging_voices_cb=win.input_ctrl.clean_all_hanging_voices,
    )
    win.edu_pb_ctrl = EducationPlaybackController(
        parent=win,
        custom_driver=win.custom_driver,
        sequencer=win.sequencer,
        input_ctrl=win.input_ctrl,
        perf_ctrl=win.perf_ctrl,
        edu_ctrl=win.edu_ctrl,
        clear_focus_cb=win.clear_all_focus,
    )
    win.wf_bridge = WaterfallActionBridge(
        parent=win,
        input_ctrl=win.input_ctrl,
        edu_ctrl=win.edu_ctrl,
        clear_focus_cb=win.clear_all_focus,
    )


def build_workspace_views(win: Any) -> None:
    """Creates all workspace and settings tab views and places them into the stack."""
    gs = win.global_settings
    win.performance_view = PerformanceView()
    win.education_view = EducationView(current_step_provider=lambda: win.edu_ctrl.piece_step_idx)
    nv = win.education_view.notation_view
    nv.apply_saved_preferences(
        int(gs.get("notation_zoom_pct", 92)),
        bool(gs.get("notation_horizontal", False)),
        bool(gs.get("notation_follow_cursor", True)),
    )
    win.chrome.piano_toggle_buttons.append(nv.btn_notation_piano)
    win.chrome.fullscreen_buttons.append(nv.btn_notation_fs)

    win.waterfall_view = WaterfallView(
        piano_widget=win.piano_widget,
        pedal_states_provider=lambda: win.input_ctrl.pedal_states,
        tolerance_sec=win.kb_backup_ctrl.get_note_press_tolerance_sec(),
    )
    win.waterfall_view.apply_saved_preferences(
        int(gs.get("waterfall_lookahead_ms", 2800)),
        int(gs.get("waterfall_mode", 0)),
        int(gs.get("waterfall_hand", 0)),
        int(gs.get("waterfall_pedal", 0)),
        int(gs.get("waterfall_tempo_pct", 100)),
    )
    win.chrome.piano_toggle_buttons.append(win.waterfall_view.btn_wf_piano)
    win.chrome.fullscreen_buttons.append(win.waterfall_view.btn_wf_fs)

    win.profile_vel_view = ProfileVelocityView()
    win.midi_calib_view = MidiCalibrationView(
        calib_profiles=win.calib_ctrl.calib_profiles,
        current_calib_profile=win.calib_ctrl.current_calib_profile_name,
        calib_profile_data=win.calib_ctrl.calib_profile_data,
    )
    win.engine_view = EngineStudioView(
        sample_pack_path=gs.get("sample_pack_path", ""),
        pack_status=win.custom_driver.get_pack_status(),
        sfz_path=gs.get("sfz_path", ""),
        midi_ports=win.midi_io.get_output_ports() if win.start_hardware else [],
        fx_profiles=win.profile_repos["fx"].scan(),
        active_fx_profile=gs.get("active_fx_profile", "Default"),
        sampler_params=gs.setdefault("sampler_params", DEFAULT_SAMPLER_PARAMS.copy()),
        fx_params=gs.setdefault("pedalboard_fx_params", DEFAULT_PEDALBOARD_FX_PARAMS.copy()),
    )
    win.base_kb_view = BaseKeyboardView(
        pc_keyboard_active=bool(gs.get("pc_keyboard_active", True)),
        pedals_cfg=gs["pedals"],
        note_tolerance_ms=win.kb_backup_ctrl.get_note_press_tolerance_ms(),
        initial_scale_pct=int(gs.get("ui_scale_pct", 100)),
        initial_language=get_language(),
    )

    win.tabs.addTab(win.profile_vel_view, t("tabs.profile_vel"))
    win.tabs.addTab(win.midi_calib_view, t("tabs.midi_calib"))
    win.tabs.addTab(win.engine_view, t("tabs.engine_studio"))
    win.tabs.addTab(win.base_kb_view, t("tabs.base_kb"))

    win.settings_scroll = QScrollArea()
    win.settings_scroll.setWidgetResizable(True)
    win.settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
    win.settings_scroll.setWidget(win.tabs)

    win.workspace_stack.addWidget(win.performance_view)
    win.workspace_stack.addWidget(win.education_view)
    win.workspace_stack.addWidget(win.waterfall_view)
    win.workspace_stack.addWidget(win.settings_scroll)


def attach_views_and_configure_docks(win: Any, central: QWidget, main_layout: QVBoxLayout) -> None:
    """Attaches views to controllers, configures splitters/drawers, and wires signals."""
    gs = win.global_settings
    win.main_splitter.addWidget(win.workspace_stack)
    win.main_splitter.addWidget(win.piano_group)
    win.main_splitter.setStretchFactor(0, 3)
    win.main_splitter.setStretchFactor(1, 1)
    saved_v = gs.get("splitter_main_v", [540, 210])
    win.main_splitter.setSizes([int(saved_v[0]), int(saved_v[1])] if isinstance(saved_v, list) and len(saved_v) == 2 else [540, 210])
    win.main_splitter.splitterMoved.connect(lambda *_: win.save_splitter_states())

    win.horizontal_main_splitter.addWidget(win.sidebar_view)
    win.horizontal_main_splitter.addWidget(win.main_splitter)
    win.horizontal_main_splitter.setStretchFactor(0, 0)
    win.horizontal_main_splitter.setStretchFactor(1, 1)
    saved_h = gs.get("splitter_main_h", [185, 1100])
    win.horizontal_main_splitter.setSizes([int(saved_h[0]), int(saved_h[1])] if isinstance(saved_h, list) and len(saved_h) == 2 else [185, 1100])
    win.horizontal_main_splitter.splitterMoved.connect(lambda *_: win.save_splitter_states())

    win.loading_overlay = AsyncLoadingOverlay(win.workspace_stack)
    win.dockable_sidebar = DockableSlidePanel(
        win.sidebar_view, win.horizontal_main_splitter, "splitter", 0, central, "left",
        win.sidebar_view.btn_sidebar_pin, initial_pinned=bool(gs.get("sidebar_pinned", True)),
        hide_pin_in_normal_mode=False,
    )
    win.dockable_top_bar = DockableSlidePanel(
        win.top_bar, main_layout, "layout", 0, central, "top",
        win.top_bar.btn_top_bar_pin, initial_pinned=bool(gs.get("top_bar_pinned", True)),
        hide_pin_in_normal_mode=False,
    )
    win.dockable_sidebar.on_pin_changed = lambda p: (gs.update({"sidebar_pinned": bool(p)}), win.save_global_settings())
    win.dockable_top_bar.on_pin_changed = lambda p: (gs.update({"top_bar_pinned": bool(p)}), win.save_global_settings())
    main_layout.addWidget(win.horizontal_main_splitter, 1)

    win.audio_ctrl.attach_views(win.engine_view, win.top_bar)
    win.sound_fx_ctrl.attach_view(win.engine_view)
    win.calib_ctrl.attach_view(win.midi_calib_view)
    win.input_ctrl.attach_views(
        top_bar=win.top_bar, piano_widget=win.piano_widget, waterfall_view=win.waterfall_view,
        profile_vel_view=win.profile_vel_view, base_kb_view=win.base_kb_view, midi_calib_view=win.midi_calib_view,
    )
    win.profile_ctrl.attach_views(top_bar=win.top_bar, performance_view=win.performance_view, profile_vel_view=win.profile_vel_view)
    win.kb_backup_ctrl.attach_views(base_kb_view=win.base_kb_view, top_bar=win.top_bar, waterfall_view=win.waterfall_view)
    win.perf_ctrl.attach_views(
        performance_view=win.performance_view, education_view=win.education_view,
        top_bar=win.top_bar, piano_widget=win.piano_widget, edu_ctrl=win.edu_ctrl,
    )
    win.export_ctrl.attach_views(win.performance_view, win.engine_view)
    win.ab_ui_ctrl.attach_views(education_view=win.education_view, waterfall_view=win.waterfall_view)
    win.edu_ctrl.attach_views(
        education_view=win.education_view, performance_view=win.performance_view, waterfall_view=win.waterfall_view,
        top_bar=win.top_bar, piano_widget=win.piano_widget, input_ctrl=win.input_ctrl, perf_ctrl=win.perf_ctrl,
    )
    win.piece_ctrl.attach_views(
        education_view=win.education_view, waterfall_view=win.waterfall_view, performance_view=win.performance_view,
        piano_widget=win.piano_widget, loading_overlay=win.loading_overlay, workspace_stack=win.workspace_stack,
        perf_ctrl=win.perf_ctrl, edu_ctrl=win.edu_ctrl,
    )
    win.edu_pb_ctrl.attach_views(
        education_view=win.education_view, performance_view=win.performance_view,
        waterfall_view=win.waterfall_view, top_bar=win.top_bar, piano_widget=win.piano_widget,
    )
    win.wf_bridge.attach_views(waterfall_view=win.waterfall_view, top_bar=win.top_bar, piano_widget=win.piano_widget)
    win.chrome.attach_views(
        workspace_stack=win.workspace_stack, piano_group=win.piano_group, piano_widget=win.piano_widget,
        sidebar_frame=win.sidebar_view, top_bar=win.top_bar, education_view=win.education_view,
        waterfall_view=win.waterfall_view, performance_view=win.performance_view, midi_calib_view=win.midi_calib_view,
        dockable_sidebar=win.dockable_sidebar, dockable_top_bar=win.dockable_top_bar,
    )
    wire_studio_signals(win)


def retranslate_studio_views(win: Any) -> None:
    """Refreshes the UI text of all views, settings tabs, and slide panel buttons."""
    win.setWindowTitle(t("app.title"))
    if hasattr(win, "piano_group") and win.piano_group is not None:
        win.piano_group.setTitle(t("app.piano_group"))
    if hasattr(win, "tabs") and win.tabs is not None:
        for idx, key in enumerate(("tabs.profile_vel", "tabs.midi_calib", "tabs.engine_studio", "tabs.base_kb")):
            if idx < win.tabs.count():
                win.tabs.setTabText(idx, t(key))
    for attr in (
        "top_bar",
        "sidebar_view",
        "performance_view",
        "education_view",
        "waterfall_view",
        "profile_vel_view",
        "midi_calib_view",
        "engine_view",
        "base_kb_view",
        "chrome",
    ):
        view = getattr(win, attr, None)
        if view is not None and hasattr(view, "retranslate_ui"):
            view.retranslate_ui()
    edu_view = getattr(win, "education_view", None)
    notation_view = getattr(edu_view, "notation_view", None)
    if notation_view is not None and hasattr(notation_view, "retranslate_ui"):
        notation_view.retranslate_ui()
    for dock in (
        getattr(win, "dockable_sidebar", None),
        getattr(win, "dockable_top_bar", None),
        getattr(edu_view, "dockable_edu_left", None),
        getattr(notation_view, "dockable_ctrl_bar", None),
        getattr(getattr(win, "waterfall_view", None), "dockable_wf_controls", None),
    ):
        if dock is not None and hasattr(dock, "update_pin_button_text"):
            dock.update_pin_button_text()
    for cmb_lib in (
        getattr(edu_view, "cmb_edu_library", None),
        getattr(getattr(win, "waterfall_view", None), "cmb_wf_library", None),
    ):
        if cmb_lib is not None and cmb_lib.count() > 0:
            cmb_lib.setItemText(0, t("library.pieces_placeholder"))
    for cmb_ab in (
        getattr(edu_view, "cmb_edu_ab_profile", None),
        getattr(getattr(win, "waterfall_view", None), "cmb_wf_ab_profile", None),
    ):
        if cmb_ab is not None and cmb_ab.count() > 0:
            cmb_ab.setItemText(0, t("library.custom_range"))
    win.update_mode_indicator()

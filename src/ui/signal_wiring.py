"""Ana penceredeki tüm görünüm sinyallerini ilgili denetleyicilere bağlayan kablolama modülü."""

from typing import Any


def wire_studio_signals(win: Any) -> None:
    """Tüm görünüm ve servis sinyallerini ilgili denetleyici slotlarına bağlar."""
    _wire_top_and_sidebar(win)
    _wire_performance_and_engine(win)
    _wire_profile_calib_and_keyboard(win)
    _wire_education_and_waterfall(win)


def _wire_top_and_sidebar(win: Any) -> None:
    tb = win.top_bar
    tb.profile_changed.connect(win.profile_ctrl.on_profile_changed)
    tb.save_profile_requested.connect(win.profile_ctrl.on_save_profile_clicked)
    tb.delete_profile_requested.connect(win.profile_ctrl.delete_current_scene_profile)
    tb.reset_default_requested.connect(win.profile_ctrl.reset_current_if_default)
    tb.open_profiles_folder_requested.connect(win.profile_ctrl.open_profiles_folder)
    tb.scale_delta_requested.connect(win.chrome.adjust_ui_scale)
    tb.scale_value_changed.connect(win.chrome.apply_ui_scale)

    win.sidebar_view.workspace_selected.connect(win.switch_workspace_mode)
    win.piano_widget.note_clicked.connect(lambda n, pressed: win.input_ctrl.trigger_note(n, pressed))
    win.piano_widget.clicked_anywhere.connect(win.clear_all_focus)

    win.sequencer.note_event.connect(lambda n, p, v: win.input_ctrl.trigger_note(n, p, v, from_sequencer=True))
    win.sequencer.finger_event.connect(win.edu_pb_ctrl.on_sequencer_finger_event)
    win.sequencer.cc_event.connect(win.input_ctrl.on_sequencer_cc_event)
    win.sequencer.playback_finished.connect(win.perf_ctrl.on_sequencer_finished)


def _wire_performance_and_engine(win: Any) -> None:
    pv = win.performance_view
    pv.profile_params_changed.connect(win.profile_ctrl.update_profile_from_ui)
    pv.bpm_changed.connect(win.perf_ctrl.on_bpm_changed)
    pv.signature_changed.connect(win.perf_ctrl.on_sig_changed)
    pv.metronome_toggled.connect(win.perf_ctrl.toggle_metronome)
    pv.recording_toggled.connect(win.perf_ctrl.toggle_recording)
    pv.open_external_file_requested.connect(win.perf_ctrl.open_external_file_in_performance)
    pv.recording_selection_changed.connect(win.perf_ctrl.on_recording_selected_from_list)
    pv.play_requested.connect(win.perf_ctrl.play_recorded)
    pv.pause_requested.connect(win.edu_pb_ctrl.toggle_pause_playback)
    pv.stop_requested.connect(win.perf_ctrl.stop_playback)
    pv.tempo_pct_changed.connect(win.edu_ctrl.sync_tempo_from_perf)
    pv.rename_recording_requested.connect(win.perf_ctrl.rename_selected_recording)
    pv.delete_recording_requested.connect(win.perf_ctrl.delete_selected_recording)
    pv.export_wav_smart_requested.connect(win.export_ctrl.export_wav_smart)
    pv.export_wav_live_requested.connect(win.export_ctrl.export_wav_live_carla)

    rp = win.engine_view.routing_panel
    rp.driver_selected.connect(win.audio_ctrl.switch_driver_easy)
    rp.audio_target_changed.connect(win.audio_ctrl.apply_global_audio_output)
    rp.refresh_audio_targets_requested.connect(win.audio_ctrl.refresh_audio_targets_ui)
    rp.browse_sfz_requested.connect(win.audio_ctrl.browse_sfz_file)
    rp.midi_out_port_changed.connect(win.select_midi_port)
    rp.sound_profile_changed.connect(win.sound_fx_ctrl.on_sound_profile_changed)
    rp.save_sound_profile_requested.connect(win.sound_fx_ctrl.save_new_sound_profile)
    rp.delete_sound_profile_requested.connect(win.sound_fx_ctrl.delete_selected_sound_profile)
    rp.export_88_wav_requested.connect(win.export_ctrl.export_all_synth_notes_to_wav)
    rp.hybrid_v2_toggled.connect(win.sound_fx_ctrl.on_hybrid_v2_toggled)
    rp.hybrid_v2_preset_requested.connect(win.sound_fx_ctrl.apply_hybrid_v2_preset)
    rp.fx_profile_changed.connect(win.sound_fx_ctrl.on_fx_profile_changed)
    rp.save_fx_profile_requested.connect(win.sound_fx_ctrl.save_new_fx_profile)
    rp.delete_fx_profile_requested.connect(win.sound_fx_ctrl.delete_selected_fx_profile)
    rp.reset_fx_requested.connect(win.sound_fx_ctrl.reset_fx_params)
    rp.extreme_mode_toggled.connect(win.engine_view.acoustic_panel.set_all_extreme)
    rp.reset_synth_requested.connect(win.sound_fx_ctrl.reset_synth_params)

    ap = win.engine_view.acoustic_panel
    ap.param_changed.connect(win.audio_ctrl.on_acoustic_param_changed)
    ap.perspective_changed.connect(win.audio_ctrl.on_stereo_perspective_changed)
    ap.test_stereo_stage_requested.connect(win.audio_ctrl.test_stereo_stage_sweep)

    fp = win.engine_view.fx_panel
    fp.fx_param_changed.connect(win.audio_ctrl.on_fx_param_changed)
    fp.reset_fx_requested.connect(win.sound_fx_ctrl.reset_fx_params)


def _wire_profile_calib_and_keyboard(win: Any) -> None:
    pvv = win.profile_vel_view
    pvv.pc_vel_item_edited.connect(win.profile_ctrl.on_tbl_pc_vel_edited)
    pvv.add_pc_vel_requested.connect(win.profile_ctrl.add_pc_velocity_rule)
    pvv.del_pc_vel_requested.connect(win.profile_ctrl.del_pc_velocity_rule)
    pvv.midi_offset_item_edited.connect(win.profile_ctrl.on_tbl_midi_offsets_edited)
    pvv.add_midi_offset_requested.connect(win.profile_ctrl.add_midi_offset_rule)
    pvv.del_midi_offset_requested.connect(win.profile_ctrl.del_midi_offset_rule)
    pvv.custom_map_item_edited.connect(win.profile_ctrl.on_tbl_custom_map_edited)
    pvv.pick_custom_key_requested.connect(win.profile_ctrl.pick_key_for_custom_map)
    pvv.add_custom_map_requested.connect(win.profile_ctrl.add_custom_key_map)
    pvv.del_custom_map_requested.connect(win.profile_ctrl.del_custom_key_map)

    mcv = win.midi_calib_view
    mcv.calib_profile_changed.connect(win.calib_ctrl.on_calib_profile_changed)
    mcv.save_calib_profile_requested.connect(win.calib_ctrl.save_new_calib_profile)
    mcv.delete_calib_profile_requested.connect(win.calib_ctrl.delete_calib_profile)
    mcv.midi_in_port_changed.connect(win.input_ctrl.select_midi_in_port)
    mcv.refresh_midi_in_requested.connect(win.input_ctrl.refresh_midi_in_ports)
    mcv.start_listening_requested.connect(win.calib_ctrl.start_listening)
    mcv.confirm_listening_requested.connect(win.calib_ctrl.confirm_listening)
    mcv.apply_calibration_requested.connect(win.calib_ctrl.apply_calibration)
    mcv.curve_interacted.connect(win.calib_ctrl.on_calib_graph_interacted)
    mcv.preset_requested.connect(win.calib_ctrl.apply_calib_preset)

    bkv = win.base_kb_view
    bkv.pc_active_changed.connect(win.kb_backup_ctrl.save_pc_active)
    bkv.base_map_item_edited.connect(win.kb_backup_ctrl.on_tbl_base_map_edited)
    bkv.pick_base_key_requested.connect(win.kb_backup_ctrl.pick_key_for_base_map)
    bkv.add_or_update_base_requested.connect(win.kb_backup_ctrl.add_or_update_base_keymap)
    bkv.delete_base_requested.connect(win.kb_backup_ctrl.delete_base_keymap)
    bkv.reset_base_requested.connect(win.kb_backup_ctrl.reset_base_keymap)
    bkv.pedal_ui_changed.connect(win.kb_backup_ctrl.save_pedal_ui)
    bkv.assign_pedal_key_requested.connect(win.kb_backup_ctrl.assign_pedal_key)
    bkv.note_tolerance_changed.connect(win.kb_backup_ctrl.save_note_tolerance)
    bkv.export_zip_requested.connect(win.kb_backup_ctrl.export_user_data_zip)
    bkv.import_zip_requested.connect(win.kb_backup_ctrl.import_user_data_zip)


def _wire_education_and_waterfall(win: Any) -> None:
    ev = win.education_view
    ev.mode_changed.connect(win.edu_ctrl.on_edu_mode_changed)
    ev.load_piece_requested.connect(win.piece_ctrl.load_piece_for_education)
    ev.load_recording_requested.connect(win.piece_ctrl.load_selected_recording_for_education)
    ev.library_piece_selected.connect(win.piece_ctrl.on_edu_library_piece_selected)
    ev.refresh_library_requested.connect(win.piece_ctrl.refresh_pieces_library_ui)
    ev.hand_changed.connect(win.edu_ctrl.on_edu_hand_changed)
    ev.pedal_mode_changed.connect(win.edu_ctrl.on_edu_pedal_changed)
    ev.tempo_changed.connect(win.edu_ctrl.on_edu_tempo_changed)
    ev.scale_chord_param_changed.connect(win.edu_ctrl.on_scale_chord_param_changed)
    ev.ab_profile_selected.connect(lambda: win.ab_ui_ctrl.on_ab_profile_selected(from_waterfall=False))
    ev.ab_profile_save_requested.connect(lambda: win.ab_ui_ctrl.save_ab_profile_for_current_piece(from_waterfall=False))
    ev.ab_profile_delete_requested.connect(lambda: win.ab_ui_ctrl.delete_ab_profile_for_current_piece(from_waterfall=False))
    ev.ab_controls_changed.connect(lambda: win.ab_ui_ctrl.on_ab_loop_controls_changed(from_waterfall=False))
    ev.edu_toggled.connect(win.edu_ctrl.toggle_education_mode)
    ev.preview_requested.connect(win.edu_pb_ctrl.preview_current_exercise)
    ev.pause_requested.connect(win.edu_pb_ctrl.toggle_pause_playback)
    ev.reset_to_start_requested.connect(win.edu_ctrl.on_edu_reset_to_start_clicked)
    ev.ear_replay_requested.connect(win.edu_ctrl.replay_ear_training_prompt)
    ev.ear_hint_requested.connect(win.edu_ctrl.reveal_ear_training_hint)
    ev.report_requested.connect(win.wf_bridge.show_performance_report_dialog)
    ev.reset_stats_requested.connect(win.edu_ctrl.reset_edu_stats)
    ev.splitter_moved.connect(win.save_splitter_states)

    nv = ev.notation_view
    nv.piano_toggle_requested.connect(win.chrome.toggle_piano_visibility)
    nv.fullscreen_toggle_requested.connect(win.chrome.toggle_canvas_fullscreen)
    nv.preferences_changed.connect(win.ab_ui_ctrl.save_notation_preferences)
    nv.seek_requested.connect(win.edu_pb_ctrl.on_notation_seek_requested)
    nv.render_will_start.connect(win.edu_pb_ctrl.on_notation_render_will_start)

    wf = win.waterfall_view
    wf.settings_changed.connect(win.ab_ui_ctrl.save_waterfall_preferences)
    wf.load_piece_requested.connect(win.piece_ctrl.load_piece_for_education)
    wf.library_piece_selected.connect(win.piece_ctrl.on_wf_library_piece_selected)
    wf.load_recording_requested.connect(win.piece_ctrl.load_selected_recording_for_education)
    wf.report_requested.connect(win.wf_bridge.show_performance_report_dialog)
    wf.piano_toggle_requested.connect(win.chrome.toggle_piano_visibility)
    wf.fullscreen_toggle_requested.connect(win.chrome.toggle_canvas_fullscreen)
    wf.ab_controls_changed.connect(lambda: win.ab_ui_ctrl.on_ab_loop_controls_changed(from_waterfall=True))
    wf.ab_profile_selected.connect(lambda: win.ab_ui_ctrl.on_ab_profile_selected(from_waterfall=True))
    wf.ab_profile_save_requested.connect(lambda: win.ab_ui_ctrl.save_ab_profile_for_current_piece(from_waterfall=True))
    wf.ab_profile_delete_requested.connect(lambda: win.ab_ui_ctrl.delete_ab_profile_for_current_piece(from_waterfall=True))
    wf.tempo_changed.connect(win.edu_ctrl.sync_tempo_from_waterfall)
    wf.mode_or_hand_changed.connect(win.edu_ctrl.release_all_auto_hand_notes)
    wf.clear_focus_requested.connect(win.clear_all_focus)
    wf.clean_voices_requested.connect(win.input_ctrl.clean_all_hanging_voices)
    wf.actions_produced.connect(win.wf_bridge.apply_waterfall_actions)
    wf.piece_completed.connect(win.wf_bridge.on_waterfall_piece_completed)

"""Uygulama genelinde kullanılan platform ve dizin sabitleri."""

import os
import sys

IS_WINDOWS: bool = sys.platform == "win32"
IS_LINUX: bool = sys.platform.startswith("linux")
BASE_DIR: str = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def _resolve_config_dir(base_dir: str) -> str:
    """Platforma uygun yazılabilir yapılandırma/veri dizinini belirler."""
    if IS_WINDOWS:
        appdata = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
        candidate = os.path.join(appdata, "PianoStudioPro")
    elif sys.platform == "darwin":
        candidate = os.path.expanduser("~/Library/Application Support/PianoStudioPro")
    else:
        xdg_config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        candidate = os.path.join(xdg_config, "PianoStudioPro")

    try:
        os.makedirs(candidate, exist_ok=True)
        probe_file = os.path.join(candidate, ".write_check")
        with open(probe_file, "w", encoding="utf-8") as handle:
            handle.write("1")
        os.remove(probe_file)
        return candidate
    except OSError:
        fallback = os.path.join(base_dir, "data")
        os.makedirs(fallback, exist_ok=True)
        return fallback


CONFIG_DIR: str = _resolve_config_dir(BASE_DIR)
PROFILES_DIR: str = os.path.join(CONFIG_DIR, "profiles")
CALIB_PROFILES_DIR: str = os.path.join(CONFIG_DIR, "calibration_profiles")
SOUND_PROFILES_DIR: str = os.path.join(CONFIG_DIR, "sound_profiles")
FX_PROFILES_DIR: str = os.path.join(CONFIG_DIR, "fx_profiles")
RECORDINGS_DIR: str = os.path.join(CONFIG_DIR, "recordings")
PIECES_DIR: str = os.path.join(CONFIG_DIR, "pieces")
LOG_FILE_PATH: str = os.path.join(CONFIG_DIR, "last_session.log")
SFIZZ_LOG_PATH: str = os.path.join(CONFIG_DIR, "sfizz_engine.log")

for _directory in (
    PROFILES_DIR,
    CALIB_PROFILES_DIR,
    SOUND_PROFILES_DIR,
    FX_PROFILES_DIR,
    RECORDINGS_DIR,
    PIECES_DIR,
):
    os.makedirs(_directory, exist_ok=True)

DEFAULT_BASE_KEYMAP: dict[str, int] = {
    "1": 12, "2": 14, "3": 16, "4": 17, "5": 19, "6": 21, "7": 23, "8": 24, "9": 26, "0": 28,
    "q": 29, "w": 31, "e": 33, "r": 35, "t": 36, "y": 38, "u": 40, "apostrophe": 41, "o": 43, "p": 45,
    "a": 47, "s": 48, "d": 50, "f": 52, "g": 53, "h": 55, "j": 57, "k": 59, "l": 60,
    "z": 62, "x": 64, "c": 65, "v": 67, "b": 69, "n": 71, "m": 72,
}

DEFAULT_ACOUSTIC_PARAMS: dict[str, int] = {
    "sub_bass_boost": 88,
    "low_mid_warmth": 65,
    "brightness": 72,
    "high_treble_boost": 65,
    "timbre_tilt": 50,
    "strike_position": 50,
    "even_harmonics": 55,
    "treble_bell_body": 70,
    "hammer_click": 70,
    "detune_width": 50,
    "attack_ms": 3,
    "sustain_decay": 82,
    "release_ms": 230,
    "master_gain": 85,
    "stereo_width": 75,
    "stereo_perspective": 0,
    "bass_mono_focus": 30,
    "pan_curve_tilt": 0,
    "mech_stereo_link": 85,
    "mech_key_down": 35,
    "mech_key_up": 25,
    "mech_damper": 30,
    "mech_pedal": 35,
    "mech_unacorda": 30,
    "mech_sostenuto": 25,
}

DEFAULT_PEDALBOARD_FX_PARAMS: dict[str, int] = {
    "fx_master_enable": 1,
    "eq_enable": 1,
    "eq_hpf_hz": 28,
    "eq_low_shelf_db": 15,
    "eq_low_shelf_hz": 95,
    "eq_low_mid_db": 10,
    "eq_low_mid_hz": 320,
    "eq_high_mid_db": 5,
    "eq_high_mid_hz": 2400,
    "eq_high_shelf_db": 15,
    "eq_high_shelf_hz": 6500,
    "eq_lpf_hz": 18500,
    "comp_enable": 1,
    "comp_threshold_db": -18,
    "comp_ratio": 25,
    "comp_attack_ms": 15,
    "comp_release_ms": 140,
    "reverb_enable": 1,
    "reverb_room_size": 42,
    "reverb_damping": 48,
    "reverb_wet_level": 24,
    "reverb_dry_level": 92,
    "reverb_width": 100,
    "reverb_freeze": 0,
    "delay_enable": 0,
    "delay_seconds_ms": 280,
    "delay_feedback": 22,
    "delay_mix": 15,
    "chorus_enable": 0,
    "chorus_rate_hz": 85,
    "chorus_depth": 22,
    "chorus_centre_delay_ms": 7,
    "chorus_feedback": 10,
    "chorus_mix": 18,
    "phaser_enable": 0,
    "phaser_rate_hz": 60,
    "phaser_depth": 35,
    "phaser_centre_hz": 1100,
    "phaser_feedback": 15,
    "phaser_mix": 20,
    "drive_enable": 0,
    "drive_db": 40,
    "drive_mix": 25,
    "clip_enable": 1,
    "clip_threshold_db": -10,
    "limiter_enable": 1,
    "limiter_threshold_db": -10,
    "limiter_release_ms": 60,
    "fx_output_gain_db": 0,
}

DEFAULT_GLOBAL_SETTINGS: dict = {
    "driver_mode": "custom_synth",
    "global_audio_output": "default",
    "midi_port_name": "Virtual (Carla)",
    "midi_in_port_name": "Yok",
    "sfz_path": "",
    "active_calibration_profile": "Varsayılan",
    "active_sound_profile": "Varsayılan",
    "active_fx_profile": "Varsayılan",
    "ui_scale_pct": 100,
    "notation_zoom_pct": 92,
    "notation_horizontal": False,
    "notation_follow_cursor": True,
    "waterfall_lookahead_ms": 2800,
    "note_press_tolerance_ms": 200,
    "waterfall_mode": 0,
    "waterfall_hand": 0,
    "waterfall_pedal": 0,
    "waterfall_tempo_pct": 100,
    "waterfall_ab_loop": False,
    "waterfall_loop_a": 1,
    "waterfall_loop_b": 16,
    "waterfall_speed_up": False,
    "waterfall_target_tempo": 100,
    "active_workspace_idx": 0,
    "active_settings_tab_idx": 0,
    "active_profile_name": "Varsayılan",
    "last_piece_path": "",
    "last_selected_recording": "",
    "perf_bpm": 120,
    "perf_signature": "4/4",
    "edu_mode_txt": "Parça Çalışması: Beklemeli (Adım Adım)",
    "edu_hand_txt": "İki El Birlikte (Tam)",
    "edu_pedal_txt": "Pedal Rehberi (Görsel + Serbest)",
    "edu_tempo_pct": 100,
    "edu_root_txt": "C",
    "edu_octave": 4,
    "edu_type_txt": "Majör (Ionian)",
    "edu_dir_txt": "Çıkıcı ve İnici (Tam)",
    "edu_ab_loop": False,
    "edu_loop_a": 1,
    "edu_loop_b": 16,
    "edu_speed_trainer": False,
    "edu_target_tempo": 100,
    "piece_ab_profiles": {},
    "splitter_main_v": [540, 210],
    "splitter_main_h": [185, 1100],
    "splitter_edu_h": [320, 760],
    "pc_keyboard_active": True,
    "synth_acoustic_params": DEFAULT_ACOUSTIC_PARAMS.copy(),
    "pedalboard_fx_params": DEFAULT_PEDALBOARD_FX_PARAMS.copy(),
    "pedals": {
        "sustain":   {"key": "space",  "mode": "hold",   "cc": 64, "val_on": 127, "val_off": 0, "active": True},
        "sostenuto": {"key": "alt_l",  "mode": "hold",   "cc": 66, "val_on": 127, "val_off": 0, "active": True},
        "soft":      {"key": "ctrl_l", "mode": "toggle", "cc": 67, "val_on": 100, "val_off": 0, "active": True},
    },
    "base_keymap": DEFAULT_BASE_KEYMAP.copy(),
}

DEFAULT_PROFILE: dict = {
    "octave": 4,
    "transpose": 0,
    "default_velocity": 100,
    "humanize": 0,
    "pc_velocity_rules": [],
    "midi_velocity_offsets": [],
    "custom_mapping": {},
}

DEFAULT_CALIB_PROFILE: dict = {
    "En Hafif": 15,
    "Hafif": 45,
    "Normal": 75,
    "Ağır": 105,
    "En Ağır": 127,
    "y_points": [15, 45, 75, 105, 127],
    "slopes": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
}

"""Dry (FX-free) WAV export module with a -72 dBFS silence threshold for the physical synthesizer."""

import os
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.utils.music_theory import midi_to_spn

EXPORT_MODE_PIANO = "piano"
EXPORT_MODE_MECHANICAL = "mechanical"
EXPORT_MODE_COMBINED = "piano_and_mechanical"
EXPORT_MODES: Tuple[str, ...] = (EXPORT_MODE_PIANO, EXPORT_MODE_MECHANICAL, EXPORT_MODE_COMBINED)

VELOCITY_LAYERS_SINGLE: List[Tuple[str, int]] = [("mf", 92)]
VELOCITY_LAYERS_TRIPLE: List[Tuple[str, int]] = [("pp", 42), ("mf", 88), ("ff", 120)]

MECHANICAL_PARAM_KEYS: Tuple[str, ...] = (
    "mech_key_down", "mech_key_up", "mech_damper",
    "mech_pedal", "mech_unacorda", "mech_sostenuto",
)
DEFAULT_MECHANICAL_LEVELS: Dict[str, float] = {
    "mech_key_down": 35.0, "mech_key_up": 25.0, "mech_damper": 30.0,
    "mech_pedal": 35.0, "mech_unacorda": 30.0, "mech_sostenuto": 25.0,
}

DEFAULT_SILENCE_THRESHOLD_DB = -72.0
MAX_NOTE_RENDER_SEC = 45.0
MAX_MECH_RENDER_SEC = 2.0

RenderFn = Callable[..., bool]
ProgressCb = Callable[[int, int, str], bool]


def db_to_linear(db_value: float) -> float:
    """Converts a decibel value to linear amplitude."""
    return float(10.0 ** (float(db_value) / 20.0))


def format_sample_filename(midi_note: int, layer_name: str) -> str:
    """Generates a sorted WAV filename for a note and dynamic layer."""
    spn = midi_to_spn(midi_note).replace("#", "s")
    return f"{midi_note:03d}_{spn}_{layer_name}.wav"


def build_single_note_events(
    midi_note: int, velocity: int, hold_sec: Optional[float] = None
) -> List[dict]:
    """Creates an offline WAV render event list for a single note."""
    vel = max(1, min(127, int(velocity)))
    events: List[dict] = [{"time": 0.0, "type": "note_on", "note": int(midi_note), "vel": vel}]
    if hold_sec is not None:
        events.append({"time": float(hold_sec), "type": "note_off", "note": int(midi_note), "vel": 0})
    return events


def build_mode_mech_overrides(
    mode: str,
    base_params: Optional[Dict[str, Any]] = None,
    active_mech_key: Optional[str] = None,
) -> Dict[str, float]:
    """Prepares mechanical parameter values according to the selected export mode."""
    params = base_params or {}
    if mode == EXPORT_MODE_PIANO:
        return {k: 0.0 for k in MECHANICAL_PARAM_KEYS}
    if mode == EXPORT_MODE_COMBINED:
        return {
            k: (float(params[k]) if abs(float(params.get(k, 0.0))) > 0.01 else DEFAULT_MECHANICAL_LEVELS[k])
            for k in MECHANICAL_PARAM_KEYS
        }
    if mode == EXPORT_MODE_MECHANICAL:
        overrides = {k: 0.0 for k in MECHANICAL_PARAM_KEYS}
        keys = (active_mech_key,) if active_mech_key else MECHANICAL_PARAM_KEYS
        for key in keys:
            if key in overrides:
                raw = float(params.get(key, DEFAULT_MECHANICAL_LEVELS[key]))
                overrides[key] = raw if abs(raw) > 0.01 else DEFAULT_MECHANICAL_LEVELS[key]
        return overrides
    raise ValueError(f"Unsupported export mode: {mode}")


def trim_audio_at_threshold(
    audio: np.ndarray,
    sample_rate: int,
    threshold_db: float = DEFAULT_SILENCE_THRESHOLD_DB,
    min_duration_sec: float = 0.08,
    fade_out_ms: float = 8.0,
    trim_leading: bool = False,
) -> np.ndarray:
    """Trims audio once it drops below the specified dBFS threshold and applies a smooth fade-out."""
    if audio.size == 0:
        return audio
    arr = np.asarray(audio, dtype=np.float32)
    mono_abs = np.max(np.abs(arr), axis=1) if arr.ndim == 2 else np.abs(arr)
    thr_lin = db_to_linear(threshold_db)

    if trim_leading:
        above = np.flatnonzero(mono_abs >= thr_lin)
        if above.size > 0:
            start_idx = max(0, int(above[0]) - int(sample_rate * 0.002))
            arr = arr[start_idx:]
            mono_abs = mono_abs[start_idx:]

    n_samples = len(mono_abs)
    if n_samples == 0:
        return arr

    win = max(64, int(sample_rate * 0.05))
    hop = max(32, win // 2)
    min_samples = min(n_samples, max(win, int(sample_rate * min_duration_sec)))
    end_idx, quiet_streak = n_samples, 0
    for pos in range(min_samples, n_samples, hop):
        seg = mono_abs[pos:min(n_samples, pos + win)]
        if float(np.sqrt(np.mean(seg * seg))) < thr_lin:
            quiet_streak += 1
            if quiet_streak >= 3:
                end_idx = min(n_samples, pos + hop)
                break
        else:
            quiet_streak = 0

    trimmed = arr[:end_idx].copy()
    fade_n = min(len(trimmed), max(0, int(sample_rate * (fade_out_ms / 1000.0))))
    if fade_n > 1:
        fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32)))
        trimmed[-fade_n:] *= fade[:, None] if trimmed.ndim == 2 else fade
    return trimmed


def _mech_task(
    filename: str,
    events: List[dict],
    mech_key: str,
    base_params: Optional[Dict[str, Any]],
    trim_leading: bool = False,
) -> Dict[str, Any]:
    """Creates a single isolated mechanical export task dictionary."""
    return {
        "filename": filename,
        "events": events,
        "mech_overrides": build_mode_mech_overrides(EXPORT_MODE_MECHANICAL, base_params, mech_key),
        "trim_leading": trim_leading,
    }


def _build_key_mechanical_tasks(
    layer_name: str, vel: int, base_params: Optional[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Generates key/backrail/damper mechanical tasks for a single dynamic layer."""
    tasks: List[Dict[str, Any]] = []
    for zone_name, midi_note in (("bass", 24), ("mid", 60), ("treble", 96)):
        down_ev = [{"time": 0.0, "type": "note_on", "note": midi_note, "vel": vel}]
        rel_ev = down_ev + [{"time": 0.05, "type": "note_off", "note": midi_note, "vel": 0}]
        tasks.append(_mech_task(f"mech_key_down_{zone_name}_{layer_name}.wav", down_ev, "mech_key_down", base_params))
        tasks.append(_mech_task(f"mech_key_up_backrail_{zone_name}_{layer_name}.wav", rel_ev, "mech_key_up", base_params, True))
        if midi_note <= 89:
            tasks.append(_mech_task(f"mech_key_up_damper_{zone_name}_{layer_name}.wav", rel_ev, "mech_damper", base_params, True))
    return tasks


def _build_pedal_mechanical_tasks(
    layer_name: str, vel: int, base_params: Optional[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Generates sustain, una corda, and sostenuto tasks for a single dynamic layer."""
    ped_val = build_mode_mech_overrides(EXPORT_MODE_MECHANICAL, base_params, "mech_pedal")["mech_pedal"]
    pedal_up_ev = [
        {"time": 0.0, "type": "set_param", "key": "mech_pedal", "val": 0.0},
        {"time": 0.0, "type": "cc", "cc": 64, "val": vel},
        {"time": 0.05, "type": "set_param", "key": "mech_pedal", "val": ped_val},
        {"time": 0.05, "type": "cc", "cc": 64, "val": 0},
    ]
    return [
        _mech_task(f"mech_pedal_down_{layer_name}.wav", [{"time": 0.0, "type": "cc", "cc": 64, "val": vel}], "mech_pedal", base_params),
        _mech_task(f"mech_pedal_up_{layer_name}.wav", pedal_up_ev, "mech_pedal", base_params, True),
        _mech_task(f"mech_unacorda_{layer_name}.wav", [{"time": 0.0, "type": "cc", "cc": 67, "val": vel}], "mech_unacorda", base_params),
        _mech_task(f"mech_sostenuto_{layer_name}.wav", [{"time": 0.0, "type": "cc", "cc": 66, "val": vel}], "mech_sostenuto", base_params),
    ]


def build_mechanical_export_tasks(
    layers: Sequence[Tuple[str, int]],
    base_params: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Creates an isolated mechanical sound task list across different key velocities."""
    tasks: List[Dict[str, Any]] = []
    for layer_name, vel in layers:
        clamped_vel = max(1, min(127, int(vel)))
        tasks.extend(_build_key_mechanical_tasks(layer_name, clamped_vel, base_params))
        tasks.extend(_build_pedal_mechanical_tasks(layer_name, clamped_vel, base_params))
    return tasks


def build_export_plan(
    modes: Sequence[str],
    layers: Sequence[Tuple[str, int]],
    base_params: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Generates the full export task list for the selected modes and key velocity layers."""
    plan: List[Dict[str, Any]] = []
    for mode in modes:
        if mode == EXPORT_MODE_MECHANICAL:
            plan.extend(
                {"mode": mode, "subdir": mode, "mute_strings": True,
                 "max_duration_sec": MAX_MECH_RENDER_SEC, "min_duration_sec": 0.05, **item}
                for item in build_mechanical_export_tasks(layers, base_params)
            )
        elif mode in (EXPORT_MODE_PIANO, EXPORT_MODE_COMBINED):
            overrides = build_mode_mech_overrides(mode, base_params)
            plan.extend(
                {
                    "mode": mode, "subdir": mode, "filename": format_sample_filename(midi_note, layer_name),
                    "events": build_single_note_events(midi_note, vel, hold_sec=None),
                    "mech_overrides": overrides, "mute_strings": False, "trim_leading": False,
                    "max_duration_sec": MAX_NOTE_RENDER_SEC, "min_duration_sec": 0.25,
                }
                for layer_name, vel in layers
                for midi_note in range(21, 109)
            )
        else:
            raise ValueError(f"Unsupported export mode: {mode}")
    return plan


def export_synth_dataset(
    render_fn: RenderFn,
    out_dir: str,
    modes: Sequence[str],
    layers: Optional[Sequence[Tuple[str, int]]] = None,
    base_params: Optional[Dict[str, Any]] = None,
    threshold_db: float = DEFAULT_SILENCE_THRESHOLD_DB,
    progress_cb: Optional[ProgressCb] = None,
) -> Dict[str, int]:
    """Exports piano, mechanical, and combined sounds dry (no FX) with a -72 dBFS threshold."""
    plan = build_export_plan(modes, list(layers or VELOCITY_LAYERS_TRIPLE), base_params)
    use_subdirs = len(modes) > 1
    total, exported = len(plan), 0
    for idx, task in enumerate(plan, start=1):
        rel_name = os.path.join(task["subdir"], task["filename"]) if use_subdirs else task["filename"]
        if progress_cb is not None and not progress_cb(idx, total, rel_name):
            break
        target_dir = os.path.join(out_dir, task["subdir"]) if use_subdirs else out_dir
        os.makedirs(target_dir, exist_ok=True)
        if render_fn(
            task["events"], os.path.join(target_dir, task["filename"]),
            bypass_fx=True, mute_strings=task["mute_strings"], mech_overrides=task["mech_overrides"],
            stop_threshold_db=threshold_db, max_duration_sec=task["max_duration_sec"],
            min_duration_sec=task["min_duration_sec"], trim_leading=task["trim_leading"],
        ):
            exported += 1
    return {"exported": exported, "total": total}

"""Sabit-güçlü stereo sahne genişliği, dinleyici perspektifi ve pedal pan hesapları."""

from __future__ import annotations

from typing import Any

import numpy as np


def get_signed_stereo_width(acoustic_params: dict[str, Any]) -> float:
    """Perspektif işaretli stereo genişlik katsayısını döner."""
    width = float(np.clip(acoustic_params.get("stereo_width", 75) / 100.0, 0.0, 1.5))
    dir_sign = -1.0 if int(acoustic_params.get("stereo_perspective", 0)) == 1 else 1.0
    return float(width * dir_sign)


def compute_note_stereo_pan(
    acoustic_params: dict[str, Any],
    note: int,
    is_mech: bool = False,
) -> tuple[float, float]:
    """Nota veya tuş mekaniği için sabit-güçlü `(left_gain, right_gain)` pan değerlerini hesaplar."""
    width = float(np.clip(acoustic_params.get("stereo_width", 75) / 100.0, 0.0, 1.5))
    dir_sign = -1.0 if int(acoustic_params.get("stereo_perspective", 0)) == 1 else 1.0

    key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
    bipolar = 2.0 * key_pos - 1.0
    bridge_pos = 0.72 * bipolar + 0.28 * float(np.tanh(1.65 * bipolar))

    if is_mech:
        mech_link = float(np.clip(acoustic_params.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
        effective_width = width * mech_link
    else:
        bass_focus = float(np.clip(acoustic_params.get("bass_mono_focus", 30) / 100.0, 0.0, 1.0))
        low_bass_weight = float(np.clip((45.0 - note) / 24.0, 0.0, 1.0)) ** 1.3
        effective_width = width * (1.0 - 0.55 * bass_focus * low_bass_weight)

    tilt_shift = float(np.clip(acoustic_params.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.45
    pan_pos = float(np.clip(bridge_pos * (effective_width * 0.68) * dir_sign + tilt_shift, -0.88, 0.88))

    angle = (pan_pos + 1.0) * (np.pi * 0.25)
    norm_energy = 0.820243866
    return float(norm_energy * np.cos(angle)), float(norm_energy * np.sin(angle))


def compute_pedal_stereo_pan(acoustic_params: dict[str, Any], cc: int) -> tuple[float, float]:
    """Pedal mekanik sesi (67: Sol, 66: Orta, 64: Sağ) için stereo pan hesaplar."""
    width = float(np.clip(acoustic_params.get("stereo_width", 75) / 100.0, 0.0, 1.5))
    mech_link = float(np.clip(acoustic_params.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
    dir_sign = -1.0 if int(acoustic_params.get("stereo_perspective", 0)) == 1 else 1.0
    tilt_shift = float(np.clip(acoustic_params.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.35

    base_pedal_pos = -0.32 if cc == 67 else (0.32 if cc == 64 else 0.0)
    pan_pos = float(np.clip(base_pedal_pos * width * mech_link * dir_sign + tilt_shift, -0.90, 0.90))
    angle = (pan_pos + 1.0) * (np.pi * 0.25)
    return float(0.88 * np.cos(angle)), float(0.88 * np.sin(angle))

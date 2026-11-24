"""Stulov keçe çekiç darbesi ve köprü/dubleks ahşap rezonans modeli."""

from __future__ import annotations

from typing import Any

import numpy as np

from src.audio.synth.dsp_tables import convolve_with_soundboard, modal_wood_resonator


def synthesize_hammer_thump(
    driver: Any,
    note: int,
    f0: float,
    key_pos: float,
    high_t_ness: float,
    nyquist_limit: float,
    hammer_raw: float,
    treble_bell: float,
    warmth_raw: float,
    body_wave: np.ndarray,
    bright_wave: np.ndarray,
) -> None:
    """Stulov keçe darbesi + köprü/dubleks ahşap rezonansını dalga tablolarına ekler."""
    w_dur = 0.028
    w_len = min(driver.string_len, int(driver.sr * w_dur))
    tw = np.linspace(0.0, w_dur, w_len, endpoint=False, dtype=np.float32)

    tau_imp = max(0.00045, 0.0016 - 0.00090 * key_pos)
    tau_soft = tau_imp * 1.65
    tau_hard = max(0.00028, tau_imp * 0.68)

    felt_pulse_soft = ((tw / tau_soft) ** 1.3) * np.exp(1.3 * (1.0 - tw / tau_soft)) * np.exp(-tw * (180.0 + 160.0 * key_pos))
    felt_pulse_hard = ((tw / tau_hard) ** 1.5) * np.exp(1.5 * (1.0 - tw / tau_hard)) * np.exp(-tw * (320.0 + 300.0 * key_pos))

    bell_factor = float(np.clip(0.4 + 0.6 * treble_bell, 0.1, 2.2))
    low_thump_w = max(0.22, 1.0 - 0.72 * high_t_ness)
    bridge_modes_soft = [
        (88.0 + 115.0 * key_pos, 85.0, 0.85 * low_thump_w),
        (185.0 + 210.0 * key_pos, 110.0, 0.50 * low_thump_w),
    ]
    bridge_modes_hard = [
        (88.0 + 115.0 * key_pos, 95.0, 0.75 * low_thump_w),
        (185.0 + 210.0 * key_pos, 130.0, 0.80 * low_thump_w),
        (360.0 + 340.0 * key_pos, 185.0, 0.55 * (0.45 + 0.55 * low_thump_w)),
        (min(nyquist_limit * 0.75, max(160.0, f0 * 0.50)), 160.0 + 110.0 * key_pos, 0.35 * bell_factor),
    ]
    if high_t_ness > 0.15:
        duplex_g = 0.14 * high_t_ness * bell_factor
        f_dup1 = min(nyquist_limit * 0.78, max(1200.0, f0 * 1.50))
        f_dup2 = min(nyquist_limit * 0.82, max(2400.0, f0 * 2.02))
        bridge_modes_hard.append((f_dup1, 420.0 + 180.0 * high_t_ness, duplex_g))
        if f_dup2 < nyquist_limit * 0.80:
            bridge_modes_hard.append((f_dup2, 540.0 + 220.0 * high_t_ness, duplex_g * 0.45))

    wood_thump_soft = modal_wood_resonator(felt_pulse_soft.astype(np.float32), driver.sr, bridge_modes_soft)
    wood_thump_soft = convolve_with_soundboard(wood_thump_soft, driver.sb_ir_short, wet=0.55)
    wood_thump_soft /= np.max(np.abs(wood_thump_soft)) + 1e-8

    wood_thump_hard = modal_wood_resonator(felt_pulse_hard.astype(np.float32), driver.sr, bridge_modes_hard)
    wood_thump_hard = convolve_with_soundboard(
        wood_thump_hard, driver.sb_ir_short, wet=max(0.38, 0.50 - 0.10 * high_t_ness)
    )
    wood_thump_hard /= np.max(np.abs(wood_thump_hard)) + 1e-8

    ramp_in = min(24, w_len // 4)
    r_in = np.linspace(0.0, 1.0, ramp_in, dtype=np.float32)
    wood_thump_soft[:ramp_in] *= r_in
    wood_thump_soft *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.8
    wood_thump_hard[:ramp_in] *= r_in
    wood_thump_hard *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.6

    h_eff = 1.8 * np.tanh(hammer_raw / 1.8)
    thump_gain_base = (
        h_eff
        * (0.16 + 0.14 * (1.0 - 0.4 * high_t_ness))
        * float(np.clip(0.80 + 0.20 * warmth_raw, 0.35, 1.4))
    )
    bass_attack_boost = 1.0 + 0.40 * max(0.0, (48.0 - note) / 27.0)
    body_wave[:w_len] += wood_thump_soft * (thump_gain_base * 0.20)
    bright_wave[:w_len] += wood_thump_hard * (thump_gain_base * 1.15 * bass_attack_boost)

"""Ses tahtası IR, modal ahşap rezonatör, mekanik ses bankaları ve gecikme tamponları."""

from __future__ import annotations

import ctypes
from typing import Any, Optional

import numpy as np


def convolve_with_soundboard(sig: np.ndarray, sb_ir_short: np.ndarray, wet: float = 0.55) -> np.ndarray:
    """Kısa sinyali ses tahtası dürtü tepkisiyle RMS-dengelemeli konvolüsyondan geçirir."""
    n = len(sig)
    if n == 0:
        return sig
    n_fft = int(2 ** np.ceil(np.log2(n + len(sb_ir_short))))
    s_fft = np.fft.rfft(sig, n=n_fft)
    h_fft = np.fft.rfft(sb_ir_short, n=n_fft)
    conv = np.fft.irfft(s_fft * h_fft, n=n_fft)[:n].astype(np.float32)
    rms_in = np.sqrt(np.mean(sig ** 2)) + 1e-8
    rms_conv = np.sqrt(np.mean(conv ** 2)) + 1e-8
    conv *= rms_in / rms_conv
    return ((1.0 - wet) * sig + wet * conv).astype(np.float32)


def modal_wood_resonator(exc: np.ndarray, sr: int, modes: list[tuple[float, float, float]]) -> np.ndarray:
    """Uyarma sinyalini mod frekans/bant-genişliği/kazanç üçlüleriyle ahşap rezonatörden geçirir."""
    n = len(exc)
    t = np.arange(n, dtype=np.float32) / float(sr)
    out = np.zeros(n, dtype=np.float32)
    n_fft = int(2 ** np.ceil(np.log2(n * 2)))
    e_fft = np.fft.rfft(exc, n=n_fft)
    for freq, bw, gain in modes:
        kern = (gain * np.sin(2.0 * np.pi * freq * t) * np.exp(-bw * t)).astype(np.float32)
        k_fft = np.fft.rfft(kern, n=n_fft)
        out += np.fft.irfft(e_fft * k_fft, n=n_fft)[:n].astype(np.float32)
    return out


def _build_soundboard_ir(
    sr: int,
    string_len: int,
    rng: np.random.Generator,
) -> tuple[int, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    ir_dur = 0.18
    ir_len = int(sr * ir_dur)
    t_ir = np.linspace(0.0, ir_dur, ir_len, endpoint=False, dtype=np.float32)
    sb_ir = np.zeros(ir_len, dtype=np.float32)
    lx, ly, c_x, c_y, c_xy = 1.48, 1.12, 142.0, 48.0, 74.0
    mode_freqs = []
    for m in range(1, 13):
        for n in range(1, 10):
            geom_warp = 1.0 + 0.045 * np.sin(m * 1.3 + n * 0.7)
            f_mn = (
                0.5
                * np.sqrt(
                    (c_x * (m / lx) ** 2) ** 2
                    + 2.0 * (c_xy * (m / lx) * (n / ly)) ** 2
                    + (c_y * (n / ly) ** 2) ** 2
                )
                * geom_warp
            )
            if 52.0 <= f_mn <= 4200.0:
                mode_freqs.append((f_mn, m, n))

    for f_mn, m, n in mode_freqs:
        decay_mn = 28.0 + 0.018 * (f_mn ** 1.15) + rng.uniform(-3.0, 5.0)
        bridge_coupling = (0.85 if (m % 2 == 1) else 0.42) / ((m * n) ** 0.55)
        phase_mn = rng.uniform(0.0, 2.0 * np.pi)
        sb_ir += (bridge_coupling * np.sin(2.0 * np.pi * f_mn * t_ir + phase_mn) * np.exp(-decay_mn * t_ir)).astype(
            np.float32
        )

    sb_ir /= np.max(np.abs(sb_ir)) + 1e-8
    direct_tap = np.zeros(ir_len, dtype=np.float32)
    direct_tap[0] = 1.0
    for tap_ms, tap_gain in ((0.42, -0.28), (1.15, 0.22), (2.10, -0.15), (3.35, 0.11)):
        direct_tap[min(ir_len - 1, int(sr * (tap_ms * 0.001)))] += tap_gain

    fft_len = int(2 ** np.ceil(np.log2(string_len + ir_len)))
    composite_ir = (direct_tap * 0.74 + sb_ir * 0.26).astype(np.float32)
    sb_h = np.fft.rfft(composite_ir, n=fft_len)
    sb_h /= np.sqrt(np.mean(np.abs(sb_h) ** 2)) + 1e-8
    soundboard_ir_fft = sb_h.astype(np.complex64)
    bridge_freqs_grid = np.fft.rfftfreq(fft_len, d=1.0 / sr).astype(np.float32)
    bridge_admittance_curve = (np.abs(sb_h) ** 1.35).astype(np.float32)
    return fft_len, composite_ir, soundboard_ir_fft, bridge_freqs_grid, bridge_admittance_curve


def _build_mechanical_samples(
    sr: int,
    sb_ir_short: np.ndarray,
    rng: np.random.Generator,
) -> dict[str, Any]:
    knock_len = int(sr * 0.038)
    tk = np.linspace(0.0, 0.038, knock_len, endpoint=False, dtype=np.float32)
    exc_knock = rng.standard_normal(knock_len).astype(np.float32) * np.exp(-tk * 520.0)
    exc_knock[0] += 1.6
    wood_knock = modal_wood_resonator(
        exc_knock,
        sr,
        [(78.0, 115.0, 0.65), (146.0, 160.0, 0.75), (275.0, 210.0, 0.55), (510.0, 310.0, 0.35), (860.0, 450.0, 0.18)],
    )
    wood_knock /= np.max(np.abs(wood_knock)) + 1e-8
    soundboard_knock = (wood_knock * 0.72).astype(np.float32)

    mech_key_down_bank: list[np.ndarray] = []
    kd_len = int(sr * 0.032)
    t_kd = np.linspace(0.0, 0.032, kd_len, endpoint=False, dtype=np.float32)
    lp_kernel = np.hanning(45).astype(np.float32)
    lp_kernel /= np.sum(lp_kernel)

    for v_idx in range(4):
        sub_thud = (t_kd / 0.0016) * np.exp(1.0 - t_kd / 0.0016) * np.exp(-t_kd * (340.0 + v_idx * 18.0))
        velvet_tex = np.convolve(rng.standard_normal(kd_len).astype(np.float32), lp_kernel, mode="same")
        felt_imp = sub_thud * (0.88 + 0.12 * velvet_tex)
        t_esc = np.maximum(0.0, t_kd - (0.0022 + v_idx * 0.00025))
        esc_imp = (t_esc / 0.0004) * np.exp(1.0 - t_esc / 0.0004) * np.exp(-t_esc * 1100.0) * (t_kd >= 0.0022)
        modes_kd = [
            (48.0 + v_idx * 1.5, 135.0, 0.85),
            (96.0 + v_idx * 3.0, 190.0, 0.55),
            (185.0 + v_idx * 6.0, 280.0, 0.22),
        ]
        kd_wave = modal_wood_resonator((felt_imp + esc_imp * 0.24).astype(np.float32), sr, modes_kd)
        kd_wave = convolve_with_soundboard(kd_wave, sb_ir_short, wet=0.35)
        kd_wave /= np.max(np.abs(kd_wave)) + 1e-8
        kd_wave *= np.linspace(1.0, 0.0, kd_len, dtype=np.float32) ** 0.5
        mech_key_down_bank.append((kd_wave * 0.19).astype(np.float32))

    def _make_mech(dur: float, tau: float, dec: float, modes: list[tuple[float, float, float]], wet: float, scale: float) -> np.ndarray:
        length = int(sr * dur)
        t_v = np.linspace(0.0, dur, length, endpoint=False, dtype=np.float32)
        env = (t_v / tau) * np.exp(1.0 - t_v / tau) * np.exp(-t_v * dec)
        wave = convolve_with_soundboard(modal_wood_resonator(env.astype(np.float32), sr, modes), sb_ir_short, wet=wet)
        wave /= np.max(np.abs(wave)) + 1e-8
        wave *= scale
        return wave

    return {
        "soundboard_knock": soundboard_knock,
        "mech_key_down_bank": mech_key_down_bank,
        "mech_key_up_backrail": _make_mech(0.045, 0.0028, 240.0, [(46.0, 130.0, 0.80), (92.0, 210.0, 0.40)], 0.32, 0.14),
        "mech_key_up_damper": _make_mech(0.045, 0.0032, 180.0, [(68.0, 140.0, 0.70), (136.0, 210.0, 0.32)], 0.42, 0.16),
        "mech_pedal_down_thud": _make_mech(0.14, 0.0040, 85.0, [(42.0, 80.0, 0.90), (84.0, 125.0, 0.45)], 0.45, 0.22),
        "mech_pedal_harp_wash": _make_mech(0.26, 0.012, 28.0, [(65.0, 55.0, 0.55), (130.0, 75.0, 0.35)], 0.55, 0.090),
        "mech_pedal_up_thud": _make_mech(0.12, 0.0035, 105.0, [(48.0, 90.0, 0.80), (96.0, 140.0, 0.40)], 0.42, 0.19),
        "mech_unacorda_shift": _make_mech(0.080, 0.0038, 145.0, [(58.0, 115.0, 0.70), (124.0, 185.0, 0.30)], 0.38, 0.16),
        "mech_sostenuto_click": _make_mech(0.055, 0.0018, 230.0, [(78.0, 155.0, 0.65), (165.0, 240.0, 0.25)], 0.38, 0.15),
    }


def build_dsp_tables(
    sr: int,
    blocksize: int,
    look_len: int,
    sin_table: Optional[np.ndarray] = None,
) -> dict[str, Any]:
    """Verilen örnekleme hızı için tüm sentez, mekanik, sempatik arp ve FDN reverb tablolarını üretir."""
    env_step = 32
    raw_len = int(sr * 4.5)
    string_len = (raw_len // env_step) * env_step
    t_uint32 = np.arange(string_len, dtype=np.uint32)
    dur_sec = string_len / float(sr)
    t_sec = np.linspace(0.0, dur_sec, string_len, endpoint=False, dtype=np.float32)
    if sin_table is None:
        sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
    t_env = t_sec[::env_step].copy()

    rng = np.random.default_rng(104729)
    fft_len, sb_ir_short, soundboard_ir_fft, bridge_freqs_grid, bridge_admittance_curve = _build_soundboard_ir(
        sr, string_len, rng
    )
    mech = _build_mechanical_samples(sr, sb_ir_short, rng)

    symp_freqs = [65.41, 98.00, 146.83, 220.00, 329.63, 493.88]
    symp_delays = [max(32, int(round(sr / f))) for f in symp_freqs]
    scale = sr / 48000.0
    rev_delays = [max(blocksize + 128, int(d * scale)) for d in [1499, 2111, 2897, 3761]]

    return {
        "env_step": env_step,
        "string_len": string_len,
        "t_uint32": t_uint32,
        "sin_table": sin_table,
        "t_env": t_env,
        "env_len": len(t_env),
        "fft_len": fft_len,
        "sb_ir_short": sb_ir_short,
        "soundboard_ir_fft": soundboard_ir_fft,
        "bridge_freqs_grid": bridge_freqs_grid,
        "bridge_admittance_curve": bridge_admittance_curve,
        **mech,
        "_mech_round_robin": 0,
        "symp_delays": symp_delays,
        "symp_buffers": [np.zeros(d, dtype=np.float32) for d in symp_delays],
        "_symp_lens_c": (ctypes.c_int32 * 6)(*symp_delays),
        "_symp_ptrs_c": (ctypes.c_int32 * 6)(0, 0, 0, 0, 0, 0),
        "_symp_lp_c": np.zeros(6, dtype=np.float32),
        "_symp_dc_in_c": np.zeros(6, dtype=np.float32),
        "_symp_dc_out_c": np.zeros(6, dtype=np.float32),
        "rev_delays": rev_delays,
        "rev_buffers": [np.zeros(d, dtype=np.float32) for d in rev_delays],
        "rev_ptrs": [0, 0, 0, 0],
        "_rev_ptrs_c": (ctypes.c_int32 * 4)(0, 0, 0, 0),
        "rev_lp_hist": [np.zeros(2, dtype=np.float32) for _ in range(4)],
        "_rev_lp_flat": np.zeros(8, dtype=np.float32),
        "_look_l": np.zeros(look_len, dtype=np.float32),
        "_look_r": np.zeros(look_len, dtype=np.float32),
        "_look_ptr_c": ctypes.c_int32(0),
        "_lim_env_c": ctypes.c_float(0.0),
        "_lim_gain_smooth_c": ctypes.c_float(1.0),
    }

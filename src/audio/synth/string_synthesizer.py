"""Fiziksel tel modeli dalga tablosu sentezleyicisi (soft/hard çift uyarma + ses tahtası + çekiç)."""

from __future__ import annotations

from typing import Any

import numpy as np

from src.audio.synth.hammer_model import synthesize_hammer_thump


def synthesize_physical_string_pair(
    driver: Any,
    note: int,
) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Saf fiziksel modelleme ile tek nota için `(body_wave, bright_wave, loop_start, loop_end)` üretir."""
    # perf-hotpath: 72 harmonikli vektörel fiziksel tel sentezi
    p = driver.acoustic_params
    bright_raw = p.get("brightness", 72) / 100.0
    sub_raw = p.get("sub_bass_boost", 88) / 100.0
    warmth_raw = p.get("low_mid_warmth", 65) / 100.0
    treble_raw = p.get("high_treble_boost", 65) / 100.0
    timbre_tilt = p.get("timbre_tilt", 50) / 100.0
    strike_pos_param = p.get("strike_position", 50) / 100.0
    even_harm_param = p.get("even_harmonics", 55) / 100.0
    treble_bell = p.get("treble_bell_body", 70) / 100.0
    inharm_raw = p.get("detune_width", 50) / 100.0
    hammer_raw = p.get("hammer_click", 70) / 100.0
    atk_ms = p.get("attack_ms", 3)

    bright_pos = max(0.02, 1.0 + bright_raw) if bright_raw < 0 else (0.05 + bright_raw)
    inharm_pos = max(0.0, inharm_raw)

    key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
    bass_ness = float(1.0 / (1.0 + np.exp((note - 43.0) / 5.5)))
    mid_ness = float(np.exp(-0.5 * ((note - 55.0) / 15.0) ** 2))
    t_ness = float(1.0 / (1.0 + np.exp((58.0 - note) / 7.5)))
    high_t_ness = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))

    norm_key = (note - 60.0) / 44.0
    treble_stretch_tame = max(0.20, 1.0 - 0.55 * (high_t_ness ** 1.3))
    stretch_cents = (
        (1.4 * norm_key + 9.0 * (norm_key ** 3))
        * (0.40 + 0.65 * float(np.clip(inharm_raw, -3.0, 4.0)))
        * treble_stretch_tame
    )
    stretch = 2.0 ** (float(np.clip(stretch_cents, -120.0, 150.0)) / 1200.0)

    b_raw = (
        0.000055 * np.exp((note - 60.0) / 18.5)
        + 0.000160 * np.exp((38.0 - note) / 11.5)
    ) * (1.0 + 0.12 * np.tanh((note - 40.5) * 1.2))
    treble_b_boost = 1.0 + 1.15 * (high_t_ness ** 1.80)
    b_coeff = float(np.clip(b_raw * max(0.0, 0.30 + 0.85 * inharm_raw) * treble_b_boost, 0.0, 0.0085))
    f0 = 440.0 * (2.0 ** ((note - 69.0) / 12.0)) * stretch

    nyquist_limit = driver.sr * 0.45
    max_partials = int(max(10, round(72 * ((1.0 - 0.52 * high_t_ness) ** 1.15))))
    k_arr = np.arange(1, min(max_partials, int(nyquist_limit / f0)) + 1, dtype=np.float32)
    fk_arr = k_arr * f0 * np.sqrt(1.0 + b_coeff * (k_arr * k_arr - 1.0))
    valid_mask = fk_arr < nyquist_limit
    k_arr, fk_arr = k_arr[valid_mask], fk_arr[valid_mask]
    num_partials = len(k_arr)
    if num_partials == 0:
        z = np.zeros(driver.string_len, dtype=np.float32)
        return z, z, driver.string_len - driver.env_step * 4, driver.string_len

    strike_ratio = float(np.clip((0.06 + 0.18 * strike_pos_param) * (1.0 - 0.25 * key_pos), 0.01, 0.45))
    contact_width = (0.014 + 0.022 * (high_t_ness ** 1.15)) / max(0.25, 0.55 + 0.45 * bright_pos)
    contact_width_soft = contact_width * 1.65
    contact_width_hard = contact_width * 0.42
    strike_filter_soft = (np.abs(np.sin(k_arr * np.pi * strike_ratio)) + 0.08 * high_t_ness) * (
        np.clip(np.sinc(k_arr * contact_width_soft), 0.01, 1.0) ** (1.20 + 0.55 * high_t_ness)
    )
    strike_filter_hard = (np.abs(np.sin(k_arr * np.pi * strike_ratio)) + 0.14 * high_t_ness) * (
        np.clip(np.sinc(k_arr * contact_width_hard), 0.03, 1.0) ** (0.58 + 0.20 * high_t_ness)
    )

    is_even = (k_arr % 2 == 0).astype(np.float32)
    is_odd_overtone = ((k_arr > 1) & (k_arr % 2 == 1)).astype(np.float32)
    even_odd_weight = np.exp(
        np.clip(
            (even_harm_param - 0.55) * (1.10 * is_even - 0.65 * is_odd_overtone)
            - 0.18 * high_t_ness * is_odd_overtone,
            -2.5,
            2.0,
        )
    )

    fc_base = f0 * (2.2 + 10.5 * np.exp(-(note - 21.0) / 32.0) + 0.85 * high_t_ness)
    warmth_scale = float(np.exp(np.clip(warmth_raw * 0.45, -1.5, 1.8)))
    spec_soft = 1.0 / (
        (1.0 + (fk_arr / (fc_base * 0.62 * warmth_scale)) ** 2.0)
        ** float(np.clip(1.25 + 0.45 * high_t_ness - 0.30 * timbre_tilt, 0.35, 4.0))
    )
    spec_hard = 1.0 / (
        (1.0 + (fk_arr / (fc_base * max(0.25, 1.85 + 2.35 * bright_pos) * (1.0 - 0.12 * high_t_ness))) ** 2.0)
        ** float(np.clip(0.78 + 0.14 * high_t_ness - 0.25 * timbre_tilt, 0.25, 3.5))
    )

    sub_shape = 1.45 * np.exp(-((k_arr - 2.6) / 1.8) ** 2) - 0.28 * (k_arr == 1)
    mid_shape = 0.65 * np.exp(-((k_arr - 2.0) / 1.6) ** 2)
    treb_shape = (
        0.55 * (1.25 * treble_bell + 0.65 * treble_raw) * np.exp(-((k_arr - 1.0) / 2.2) ** 2)
        + 0.25 * warmth_raw * (k_arr <= 2)
    )
    exponent_boost = bass_ness * sub_raw * sub_shape + mid_ness * warmth_raw * mid_shape + t_ness * treb_shape
    modal_boost = np.exp(np.clip(exponent_boost * 0.65, -2.8, 2.6)) * even_odd_weight

    tilt_shift = float(np.clip((0.50 - timbre_tilt) * 0.65, -1.2, 1.8))
    rolloff_body = max(0.18, 0.52 + 0.44 * (high_t_ness ** 1.15) + tilt_shift)
    rolloff_bright = max(0.12, 0.34 + 0.18 * (high_t_ness ** 1.15) + tilt_shift * 0.85)

    amp_body_k = strike_filter_soft * spec_soft * modal_boost / (k_arr ** rolloff_body)
    amp_bright_k = (
        strike_filter_hard * spec_hard * max(0.35, 0.70 + 0.60 * bright_raw) * modal_boost / (k_arr ** rolloff_bright)
    )

    is_unlooped_treble = note >= 88
    if is_unlooped_treble:
        loop_start = driver.string_len - driver.env_step * 4
        loop_end = driver.string_len
    else:
        loop_start = (int(driver.sr * 2.35) // driver.env_step) * driver.env_step
        loop_len = max(driver.env_step * 16, int(round(max(1, int(round(1.90 * f0))) * (driver.sr / f0))))
        if loop_len > driver.string_len - loop_start - int(driver.sr * 0.18):
            loop_len = max(
                driver.env_step * 8,
                ((driver.string_len - loop_start - int(driver.sr * 0.18)) // driver.env_step) * driver.env_step,
            )
        loop_end = loop_start + loop_len

    if is_unlooped_treble:
        t_decay = driver.t_env[None, :]
    else:
        t_decay = np.where(
            driver.t_env < 2.15,
            driver.t_env,
            2.15 + 0.45 * np.tanh((driver.t_env - 2.15) / 0.45),
        ).astype(np.float32)[None, :]

    treble_harm_damping = 1.0 + high_t_ness * float(np.clip(0.38 - 0.12 * timbre_tilt, 0.12, 1.6)) * ((k_arr - 1.0) ** 1.30)
    gamma_vertical = (
        (0.055 + 0.55 * np.exp(min(note - 60.0, 26.0) / 23.0))
        + (0.00028 + 0.00022 * float(np.clip(1.0 - bright_raw, 0.0, 2.5))) * fk_arr * treble_harm_damping
        + (2.4e-8 + 2.2e-8 * min(1.0, b_coeff * 400.0)) * (fk_arr ** 2)
        + (0.35 - 0.10 * high_t_ness)
        * np.interp(fk_arr, driver.bridge_freqs_grid, driver.bridge_admittance_curve)
        * ((f0 / 260.0) ** 0.48)
    )

    rng_note = np.random.default_rng(1000 + note * 37)
    ds_scale = max(0.28, 1.0 - 0.45 * high_t_ness)
    ds = max(0.0, 0.16 + 0.40 * inharm_raw) * (f0 ** 0.56) * 0.0080 * ds_scale
    mds = (max(0.22, 1.0 - 0.32 * high_t_ness) / (1.0 + 0.18 * ((k_arr - 1.0) ** 1.35)))[:, None]

    if note < 29:
        beating_matrix = 1.0 - mds * 0.14 * (
            1.0 - np.cos(2.0 * np.pi * np.minimum(1.5, (0.03 + 0.045 * inharm_pos) * k_arr)[:, None] * t_decay)
        )
    elif note < 40:
        fk_diff = 1.35 * np.tanh(
            (
                k_arr
                * (f0 + ds * rng_note.uniform(0.75, 1.20))
                * np.sqrt(1.0 + (b_coeff + b_coeff * rng_note.uniform(-0.015, 0.015) * inharm_pos) * (k_arr ** 2 - 1.0))
                - fk_arr
            )
            / 1.35
        )
        beating_matrix = 1.0 - mds * 0.18 * (
            1.0 - np.cos(2.0 * np.pi * fk_diff[:, None] * t_decay + rng_note.uniform(-0.20, 0.20, size=(num_partials, 1)).astype(np.float32))
        )
    else:
        max_beat_hz = max(0.45, (1.65 + 0.35 * min(3.0, inharm_pos)) * (1.0 - 0.35 * high_t_ness))
        fk_diff1 = max_beat_hz * np.tanh(
            (
                k_arr
                * (f0 + ds * rng_note.uniform(0.65, 1.15))
                * np.sqrt(1.0 + (b_coeff + b_coeff * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0))
                - fk_arr
            )
            / max_beat_hz
        )
        fk_diff2 = max_beat_hz * np.tanh(
            (
                k_arr
                * (f0 - ds * rng_note.uniform(0.70, 1.20))
                * np.sqrt(1.0 + (b_coeff + b_coeff * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0))
                - fk_arr
            )
            / max_beat_hz
        )
        beating_matrix = 1.0 - mds * (
            0.14 * (1.0 - np.cos(2.0 * np.pi * fk_diff1[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
            + 0.12 * (1.0 - np.cos(2.0 * np.pi * fk_diff2[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
        )

    horiz_share = np.clip(
        (0.32 + 0.18 * high_t_ness + 0.50 / (1.0 + np.exp((note - 48.0) / 8.5)))
        * np.exp(-((k_arr - 1.0) / 6.5) ** 1.45),
        0.04,
        0.78,
    )[:, None]
    two_stage_decay = (
        (1.0 - horiz_share) * np.exp(-gamma_vertical[:, None] * t_decay) * beating_matrix
        + horiz_share
        * np.exp(
            -(gamma_vertical[:, None] * 0.16 + 0.028 + 0.00055 * fk_arr[:, None] + 1.1e-7 * (fk_arr[:, None] ** 2))
            * t_decay
        )
    ).astype(np.float32)

    body_wave = np.zeros(driver.string_len, dtype=np.float32)
    bright_wave = np.zeros(driver.string_len, dtype=np.float32)
    body_2d = body_wave.reshape(driver.env_len, driver.env_step)
    bright_2d = bright_wave.reshape(driver.env_len, driver.env_step)

    fp_scale = (65536.0 * 65536.0) / driver.sr
    glide_phase_offset = (
        (0.0018 * np.exp(-(65.0 - min(65, note)) / 22.0) * fp_scale * f0)
        * (1.0 - np.exp(-np.arange(driver.string_len, dtype=np.float32) / (driver.sr * 0.022)))
    ).astype(np.uint32)

    t_tail_u32 = np.arange(driver.string_len - loop_start, dtype=np.uint32) if not is_unlooped_treble else None
    loop_len = loop_end - loop_start

    for idx_k in range(num_partials):
        k_val = int(k_arr[idx_k])
        phase_acc = (
            driver.t_uint32 * np.uint32(int(round(float(fk_arr[idx_k]) * fp_scale)) & 0xFFFFFFFF)
            + np.uint32(int((k_val * 0.618033988749895 * 65536.0) * 65536.0) & 0xFFFFFFFF)
            + glide_phase_offset * np.uint32(k_val)
        )
        if not is_unlooped_treble and t_tail_u32 is not None:
            cyc = max(1, int(round(float(fk_arr[idx_k]) * (loop_len / float(driver.sr)))))
            phase_acc[loop_start:] = phase_acc[loop_start] + t_tail_u32 * np.uint32(
                int(round((cyc * 65536.0 * 65536.0) / float(loop_len))) & 0xFFFFFFFF
            )
        carrier_2d = driver.sin_table[(phase_acc >> np.uint32(16)) & np.uint32(0xFFFF)].reshape(
            driver.env_len, driver.env_step
        )
        body_2d += carrier_2d * (two_stage_decay[idx_k] * amp_body_k[idx_k])[:, None]
        bright_2d += carrier_2d * (two_stage_decay[idx_k] * amp_bright_k[idx_k])[:, None]

    if note < 66:
        f_long_0 = f0 * (4.35 + 1.85 * np.exp(-(note - 21.0) / 28.0))
        long_strength = (0.040 + 0.055 * float(np.clip(bright_pos, 0.0, 2.5))) * np.clip((66.0 - note) / 40.0, 0.0, 1.0)
        for m_long in range(1, 5):
            f_lm = m_long * f_long_0 * np.sqrt(1.0 + 0.00012 * (m_long ** 2 - 1.0))
            if f_lm >= nyquist_limit:
                break
            lut_l = (
                (driver.t_uint32 * np.uint32(int(round(f_lm * fp_scale)) & 0xFFFFFFFF) + np.uint32((m_long * 987654321) & 0xFFFFFFFF))
                >> np.uint32(16)
            ) & np.uint32(0xFFFF)
            long_2d = (
                driver.sin_table[lut_l].reshape(driver.env_len, driver.env_step)
                * (np.exp(-(14.5 + 0.0085 * f_lm) * driver.t_env) * (long_strength / (m_long ** 0.90))).astype(np.float32)[:, None]
            )
            bright_2d += long_2d * 1.15
            body_2d += long_2d * 0.04

    conv_b = np.fft.irfft(np.fft.rfft(body_wave, n=driver.fft_len) * driver.soundboard_ir_fft, n=driver.fft_len)[
        :driver.string_len
    ].astype(np.float32)
    conv_br = np.fft.irfft(np.fft.rfft(bright_wave, n=driver.fft_len) * driver.soundboard_ir_fft, n=driver.fft_len)[
        :driver.string_len
    ].astype(np.float32)
    direct_mix = float(np.clip(0.10 * high_t_ness + 0.08 * (high_t_ness ** 1.4), 0.0, 0.20))
    body_wave = ((1.0 - direct_mix) * conv_b + direct_mix * body_wave).astype(np.float32)
    bright_wave = ((1.0 - direct_mix) * conv_br + direct_mix * bright_wave).astype(np.float32)

    if atk_ms >= 0:
        atk_samples_soft = max(12, int(driver.sr * (max(0.8, atk_ms * 1.10 * (1.0 - 0.45 * high_t_ness)) / 1000.0)))
        body_wave[:atk_samples_soft] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_soft, dtype=np.float32)))).astype(np.float32)
        atk_samples_hard = max(6, int(driver.sr * (max(0.3, atk_ms * 0.45 * (1.0 - 0.55 * high_t_ness)) / 1000.0)))
        bright_wave[:atk_samples_hard] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_hard, dtype=np.float32)))).astype(np.float32)
    else:
        micro_s = max(8, int(driver.sr * 0.0005))
        micro_r = np.linspace(0.0, 1.0, micro_s, dtype=np.float32)
        body_wave[:micro_s] *= micro_r
        bright_wave[:micro_s] *= micro_r
        punch_len = min(driver.string_len, int(driver.sr * 0.015))
        bright_wave[:punch_len] *= 1.0 + min(2.2, abs(atk_ms) / 40.0) * np.exp(-np.linspace(0.0, 4.0, punch_len, dtype=np.float32))

    if not is_unlooped_treble:
        xfade_len = min(int(driver.sr * 0.10), loop_len // 4)
        if xfade_len > 16:
            w_fade = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xfade_len, dtype=np.float32)))).astype(np.float32)
            body_wave[loop_end - xfade_len:loop_end] = (
                body_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + body_wave[loop_start - xfade_len:loop_start] * w_fade
            )
            bright_wave[loop_end - xfade_len:loop_end] = (
                bright_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + bright_wave[loop_start - xfade_len:loop_start] * w_fade
            )
    else:
        fade_out_len = int(driver.sr * 0.08)
        fade_out = np.linspace(1.0, 0.0, fade_out_len, dtype=np.float32)
        body_wave[-fade_out_len:] *= fade_out
        bright_wave[-fade_out_len:] *= fade_out

    if abs(hammer_raw) > 0.005:
        synthesize_hammer_thump(
            driver, note, f0, key_pos, high_t_ness, nyquist_limit,
            hammer_raw, treble_bell, warmth_raw, body_wave, bright_wave,
        )

    if high_t_ness > 0.0:
        s0, s1 = int(driver.sr * 0.015), min(driver.string_len, int(driver.sr * 0.18))
        rms_b = float(np.sqrt(np.mean(body_wave[s0:s1] ** 2))) + 1e-6
        rms_br = float(np.sqrt(np.mean(bright_wave[s0:s1] ** 2))) + 1e-6
        pk_b = float(np.max(np.abs(body_wave))) + 1e-6
        pk_br = float(np.max(np.abs(bright_wave))) + 1e-6
        target_rms = 0.32
        body_wave *= min(1.05 / pk_b, (1.0 - high_t_ness) * (1.0 / pk_b) + high_t_ness * (target_rms / rms_b))
        bright_wave *= min(1.10 / pk_br, (1.0 - high_t_ness) * (1.0 / pk_br) + high_t_ness * (target_rms / rms_br))
    else:
        body_wave /= max(0.05, float(np.max(np.abs(body_wave))))
        bright_wave /= max(0.05, float(np.max(np.abs(bright_wave))))

    pk_all = float(max(np.max(np.abs(body_wave)), np.max(np.abs(bright_wave))))
    if pk_all > 1.2:
        body_wave /= pk_all
        bright_wave /= pk_all

    return (
        np.ascontiguousarray(body_wave, dtype=np.float32),
        np.ascontiguousarray(bright_wave, dtype=np.float32),
        loop_start,
        loop_end,
    )

"""Gerçek zamanlı ses geri-çağırım (audio callback) çekirdeği."""

from __future__ import annotations

import ctypes
from typing import Any

import numpy as np

from src.audio.pedalboard_rack import HAS_PEDALBOARD
from src.audio.synth.command_processor import process_commands
from src.audio.synth.fdn_reverb import apply_fdn_reverb
from src.audio.synth.stereo_field import get_signed_stereo_width


def audio_callback(driver: Any, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
    """Gerçek zamanlı ses geri-çağırımı (sıfır I/O, sıfır GUI, sıfır bloklayıcı kilit)."""
    # perf-hotpath: gerçek zamanlı ses bloğu işleme
    _ = (time_info, status)
    outdata.fill(0)
    process_commands(driver)
    p = driver.acoustic_params
    fx_p = driver.fx_rack.params if (hasattr(driver, "fx_rack") and driver.fx_rack is not None) else {}
    rev_amount = max(0.0, fx_p.get("reverb_wet_level", 24) / 100.0) if int(fx_p.get("reverb_enable", 1)) else 0.0
    master_gain = max(0.0, p.get("master_gain", 85) / 100.0) * 0.34
    mix_l = np.zeros(frames, dtype=np.float32)
    mix_r = np.zeros(frames, dtype=np.float32)
    bridge_bus = np.zeros(frames, dtype=np.float32)
    held_keys_count = 0

    if driver.voices:
        base_rel_s = max(8, p.get("release_ms", 230)) / 1000.0
        rel_mul = float(np.exp(-4.6 / (base_rel_s * driver.sr)))
        retrig_mul = float(np.exp(-4.6 / (0.007 * driver.sr)))
        use_half = 0.03 < driver.sustain_level < 0.92
        half_mul = float(np.exp(-4.6 / (base_rel_s * (16.0 ** (driver.sustain_level ** 0.85)) * driver.sr))) if use_half else rel_mul

        effective_poly = sum(v["rel_env"] * v["sustain_env"] for v in driver.voices if not v["retriggered"])
        target_poly_scale = master_gain / np.sqrt(1.0 + max(0.0, effective_poly - 1.0) * 0.12)
        if driver._smooth_poly_scale is None:
            driver._smooth_poly_scale = target_poly_scale
        poly_start = float(driver._smooth_poly_scale)
        poly_end = float(target_poly_scale)
        driver._smooth_poly_scale = poly_end

        if driver.cpp_lib is not None:
            n_v = min(64, len(driver.voices))
            c_arr = driver._cpp_voice_array
            for idx in range(n_v):
                v = driver.voices[idx]
                if v["key_down"]:
                    held_keys_count += 1
                st = c_arr[idx]
                st.body = v["body"].ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                st.bright = v["bright"].ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                st.string_len = len(v["body"])
                st.loop_start = int(v["loop_start"])
                st.loop_end = int(v["loop_end"])
                st.pos = int(v["pos"])
                st.amp_body = float(v["amp_body"])
                st.amp_bright = float(v["amp_bright"])
                st.rel_env = float(v["rel_env"])
                st.sustain_env = float(v["sustain_env"])
                st.bright_env = float(v["bright_env"])
                st.blk_rate_body = float(v["blk_rate_body"])
                st.blk_rate_bright = float(v["blk_rate_bright"])
                st.l_pan = float(v["l_pan"])
                st.r_pan = float(v["r_pan"])
                st.lp_state = float(v.get("lp_state", 0.0))
                st.lp_coeff_base = float(v.get("lp_coeff_base", 0.75))
                st.lp_coeff_Current = float(v.get("lp_coeff_Current", 0.90))
                st.lp_decay_mul = float(v.get("lp_decay_mul", 0.9998))
                st.note = int(v["note"])
                st.key_down = 1 if v["key_down"] else 0
                st.retriggered = 1 if v["retriggered"] else 0
                st.sostenuto_captured = 1 if v["sostenuto_captured"] else 0
                st.alive = 1

            driver.cpp_lib.render_voices_cpp(
                c_arr, n_v,
                mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                frames, poly_start, poly_end,
                float(driver.sustain_level), float(driver.sostenuto_level),
                rel_mul, retrig_mul, half_mul, 1 if use_half else 0,
            )

            alive_voices = []
            for idx in range(n_v):
                st = c_arr[idx]
                if st.alive:
                    v = driver.voices[idx]
                    v["pos"] = int(st.pos)
                    v["rel_env"] = float(st.rel_env)
                    v["sustain_env"] = float(st.sustain_env)
                    v["bright_env"] = float(st.bright_env)
                    v["lp_state"] = float(st.lp_state)
                    v["lp_coeff_Current"] = float(st.lp_coeff_Current)
                    alive_voices.append(v)
            driver.voices = alive_voices
        else:
            alive_voices = []
            t_idx = np.arange(frames, dtype=np.float32)
            rel_vec = (rel_mul ** t_idx).astype(np.float32)
            retrig_vec = (retrig_mul ** t_idx).astype(np.float32)
            half_vec = (half_mul ** t_idx).astype(np.float32) if use_half else None
            poly_scale = np.linspace(poly_start, poly_end, frames, dtype=np.float32) if abs(poly_end - poly_start) > 1e-6 else poly_end
            for v in driver.voices:
                if v["key_down"]:
                    held_keys_count += 1
                pos, loop_start, loop_end = v["pos"], v["loop_start"], v["loop_end"]
                loop_len = loop_end - loop_start
                if pos + frames <= loop_end:
                    b_slice, br_slice = v["body"][pos:pos + frames], v["bright"][pos:pos + frames]
                    new_pos = pos + frames
                    if new_pos >= loop_end:
                        new_pos = loop_start + (new_pos - loop_start) % loop_len
                else:
                    b_slice, br_slice = np.empty(frames, dtype=np.float32), np.empty(frames, dtype=np.float32)
                    rem_to_fill, write_idx, curr_p = frames, 0, pos
                    while rem_to_fill > 0:
                        if curr_p >= loop_end:
                            curr_p = loop_start + (curr_p - loop_start) % loop_len
                        chunk = min(rem_to_fill, loop_end - curr_p)
                        b_slice[write_idx:write_idx + chunk] = v["body"][curr_p:curr_p + chunk]
                        br_slice[write_idx:write_idx + chunk] = v["bright"][curr_p:curr_p + chunk]
                        write_idx += chunk
                        rem_to_fill -= chunk
                        curr_p += chunk
                    if curr_p >= loop_end:
                        curr_p = loop_start + (curr_p - loop_start) % loop_len
                    new_pos = curr_p
                v["pos"] = new_pos
                if pos >= loop_start:
                    v["sustain_env"] *= v["blk_rate_body"]
                    v["bright_env"] *= v["blk_rate_bright"]
                sig = b_slice * (v["amp_body"] * v["sustain_env"]) + br_slice * (v["amp_bright"] * v["bright_env"])
                undamped_tail = 0.95 if v["note"] >= 90 else (0.35 if v["note"] >= 86 else 0.0)
                ped_hold_lvl = max(driver.sustain_level, driver.sostenuto_level if v["sostenuto_captured"] else 0.0, undamped_tail)
                if v["retriggered"]:
                    env_c = v["rel_env"] * retrig_vec
                    v["rel_env"] = float(env_c[-1])
                    if v["rel_env"] < 0.0008:
                        continue
                    sig = sig * env_c
                elif v["key_down"] or ped_hold_lvl >= 0.92:
                    if v["sustain_env"] < 0.0005:
                        continue
                    sig = sig * v["rel_env"]
                elif ped_hold_lvl > 0.03 and half_vec is not None:
                    env_c = v["rel_env"] * half_vec
                    v["rel_env"] = float(env_c[-1])
                    if v["rel_env"] < 0.0008 or v["sustain_env"] < 0.0005:
                        continue
                    sig = sig * env_c
                else:
                    env_c = v["rel_env"] * rel_vec
                    v["rel_env"] = float(env_c[-1])
                    if v["rel_env"] < 0.0008:
                        continue
                    sig = sig * env_c
                mix_l += sig * (v["l_pan"] * poly_scale)
                mix_r += sig * (v["r_pan"] * poly_scale)
                alive_voices.append(v)
            driver.voices = alive_voices

    if driver.cpp_lib is not None:
        symp_activity = max(driver.sustain_level, min(0.55, max(0, held_keys_count - 1) * 0.14))
        symp_mul = float(driver.hybrid_v2_engine.sympathetic_scale) if (driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled) else 1.0
        symp_gain = float(symp_activity * (0.015 + 0.020 * min(1.5, rev_amount)) * symp_mul)
        if symp_gain > 0.0004 or driver.sustain_level > 0.05:
            fb_symp = float(0.74 + 0.10 * symp_activity)
            damp_symp = float(np.clip(0.25 + 0.15 * (p.get("brightness", 72) / 100.0), 0.08, 0.65))
            driver.cpp_lib.process_sympathetic_harp_cpp(
                bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                frames, symp_gain, fb_symp, damp_symp, float(get_signed_stereo_width(p)),
                driver.symp_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[4].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[5].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver._symp_lens_c, driver._symp_ptrs_c,
                driver._symp_lp_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver._symp_dc_in_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver._symp_dc_out_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            )

    if driver.mute_strings:
        mix_l.fill(0.0)
        mix_r.fill(0.0)

    if driver.mech_voices:
        alive_mech = []
        t_idx = np.arange(frames, dtype=np.float32)
        mech_rel_vec = (float(np.exp(-4.6 / (0.075 * driver.sr))) ** t_idx).astype(np.float32)
        for mv in driver.mech_voices:
            rem = len(mv["buf"]) - mv["pos"]
            if rem <= 0:
                continue
            n_copy = min(frames, rem)
            m_slice = mv["buf"][mv["pos"]:mv["pos"] + n_copy]
            mv["pos"] += n_copy
            if mv["releasing"]:
                env_m = mv["env"] * mech_rel_vec[:n_copy]
                mv["env"] = float(env_m[-1])
                if mv["env"] < 0.001:
                    continue
                m_slice = m_slice * env_m
            mix_l[:n_copy] += m_slice * (mv["gain_l"] * master_gain * 1.35)
            mix_r[:n_copy] += m_slice * (mv["gain_r"] * master_gain * 1.35)
            if mv["pos"] < len(mv["buf"]):
                alive_mech.append(mv)
        driver.mech_voices = alive_mech

    decorr_delay = max(16, int(driver.sr * 0.0016))
    if not hasattr(driver, "_decorr_buf_l") or len(driver._decorr_buf_l) != decorr_delay:
        driver._decorr_buf_l = np.zeros(decorr_delay, dtype=np.float32)
        driver._decorr_buf_r = np.zeros(decorr_delay, dtype=np.float32)
    delayed_l = np.concatenate((driver._decorr_buf_l, mix_l))[:frames]
    delayed_r = np.concatenate((driver._decorr_buf_r, mix_r))[:frames]
    driver._decorr_buf_l = np.concatenate((driver._decorr_buf_l, mix_l))[-decorr_delay:]
    driver._decorr_buf_r = np.concatenate((driver._decorr_buf_r, mix_r))[-decorr_delay:]
    mix_l = mix_l + 0.16 * delayed_r
    mix_r = mix_r - 0.16 * delayed_l

    if driver.bypass_fx:
        np.clip(mix_l, -1.0, 1.0, out=outdata[:, 0])
        np.clip(mix_r, -1.0, 1.0, out=outdata[:, 1])
        if driver.recording_audio:
            driver.recorded_chunks.append(outdata.copy())
        return

    pb_active = (
        HAS_PEDALBOARD
        and hasattr(driver, "fx_rack")
        and driver.fx_rack is not None
        and int(driver.fx_rack.params.get("fx_master_enable", 1)) == 1
    )
    if pb_active:
        driver.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
        if driver.cpp_lib is not None:
            _call_cpp_master_fdn_limiter(driver, mix_l, mix_r, frames, 0.0)
        else:
            np.clip(mix_l, -0.95, 0.95, out=mix_l)
            np.clip(mix_r, -0.95, 0.95, out=mix_r)
        outdata[:, 0] = mix_l
        outdata[:, 1] = mix_r
    elif driver.cpp_lib is not None:
        _call_cpp_master_fdn_limiter(driver, mix_l, mix_r, frames, float(rev_amount))
        outdata[:, 0] = mix_l
        outdata[:, 1] = mix_r
    else:
        mix_l, mix_r = apply_fdn_reverb(
            mix_l, mix_r, frames, rev_amount, driver.sustain_level,
            driver.rev_buffers, driver.rev_delays, driver.rev_ptrs, driver.rev_lp_hist,
        )
        np.clip(mix_l, -0.92, 0.92, out=outdata[:, 0])
        np.clip(mix_r, -0.92, 0.92, out=outdata[:, 1])

    if driver.recording_audio:
        driver.recorded_chunks.append(outdata.copy())


def _call_cpp_master_fdn_limiter(
    driver: Any,
    mix_l: np.ndarray,
    mix_r: np.ndarray,
    frames: int,
    rev_amount: float,
) -> None:
    driver.cpp_lib.process_master_fdn_and_limiter_cpp(
        mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        frames, rev_amount, float(driver.sustain_level),
        driver.rev_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver.rev_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver.rev_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver.rev_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        int(driver.rev_delays[0]), int(driver.rev_delays[1]),
        int(driver.rev_delays[2]), int(driver.rev_delays[3]),
        driver._rev_ptrs_c,
        driver._rev_lp_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        ctypes.byref(driver._lim_env_c),
        ctypes.byref(driver._lim_gain_smooth_c),
        driver._look_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver._look_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        ctypes.byref(driver._look_ptr_c),
        int(driver._look_len),
    )

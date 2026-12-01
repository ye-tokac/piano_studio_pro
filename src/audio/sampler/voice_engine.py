"""Multi-Sample piano engine real-time command processor and audio callback kernel."""

from __future__ import annotations

import ctypes
from typing import Any

import numpy as np

from src.audio.pedalboard_rack import HAS_PEDALBOARD
from src.audio.sampler.cpp_sampler_kernel import render_sampler_voices_numpy

MAX_POLYPHONY: int = 64
MAX_MECH_VOICES: int = 12
MAX_MECH_POLYPHONY: int = MAX_MECH_VOICES
_NULL_I16_PTR: Any = ctypes.POINTER(ctypes.c_int16)()


def _enqueue_mech_voice(driver: Any, clip: Any, gain: float, stop_on_pedal_up: bool = False) -> None:
    if clip is None or gain <= 0.002:
        return
    while len(driver.mech_voices) >= MAX_MECH_VOICES:
        del driver.mech_voices[0]
    driver.mech_voices.append({
        "clip": clip,
        "pos": 0.0,
        "step": float(clip.sr) / float(max(1, driver.sr)),
        "gain": float(gain) * float(getattr(clip, "gain", 1.0)),
        "env": 1.0,
        "releasing": False,
        "stop_on_pedal_up": bool(stop_on_pedal_up),
    })


def _compute_voice_lp_coeff(sr: int, brightness_pct: float, soft_level: float) -> float:
    """Computes a single-pole LPF coefficient for the brightness setting and Una Corda (soft pedal)."""
    bright_norm = float(np.clip(brightness_pct / 100.0, 0.05, 1.5))
    # brightness=100 and soft=0 -> nearly transparent (bypass); smooth LPF when soft pedal is pressed
    if bright_norm >= 0.98 and soft_level <= 0.01:
        return 1.0
    fc_bright = 1800.0 * (12.0 ** min(1.0, bright_norm))
    if soft_level > 0.01:
        fc_soft = 1600.0 + (1.0 - soft_level) * 8500.0
        fc = min(fc_bright, fc_soft)
    else:
        fc = fc_bright
    fc = float(np.clip(fc, 600.0, sr * 0.45))
    return float(1.0 - np.exp(-2.0 * np.pi * fc / float(max(1, sr))))


def process_sampler_commands(driver: Any) -> None:
    """Processes the lock-free MIDI command queue in real time."""
    # perf-hotpath: real-time audio thread command loop
    p = driver.sampler_params
    bright_pct = float(p.get("brightness", 100))
    sus_pct = float(np.clip(p.get("sustain_decay", 100), 20, 200))

    while driver.cmd_queue:
        try:
            cmd = driver.cmd_queue.popleft()
        except IndexError:
            break

        kind = cmd[0]
        if kind == "note_on":
            _, note, vel, clip_a, w_a, clip_b, w_b, pitch_step = cmd
            # Real multi-sample recordings carry their own natural dynamics; no double attenuation
            amp = float(clip_a.gain)
            if driver.soft_level > 0.01:
                amp *= 1.0 - 0.34 * driver.soft_level

            # If the same key is struck again, smoothly fade out the old voice within 7 ms
            for v in driver.voices:
                if v["note"] == note:
                    v["key_down"] = False
                    v["retriggered"] = True

            if len(driver.voices) >= MAX_POLYPHONY - 4:
                # Instead of cutting abruptly (click), fade out the quietest/oldest inactive voices over 7 ms
                candidates = [v for v in driver.voices if not v["retriggered"]]
                candidates.sort(key=lambda x: (x["key_down"], x["rel_env"] * x["sustain_env"]))
                for old_v in candidates[:6]:
                    old_v["key_down"] = False
                    old_v["retriggered"] = True
                if len(driver.voices) >= MAX_POLYPHONY:
                    driver.voices.sort(
                        key=lambda x: (not x["retriggered"], x["key_down"], x["rel_env"] * x["sustain_env"]),
                        reverse=True,
                    )
                    driver.voices = driver.voices[: MAX_POLYPHONY - 1]

            # If sustain_decay < 100, apply additional natural decay to the sample tail
            if sus_pct >= 99.5:
                blk_decay_mul = 1.0
            else:
                extra_t60 = max(0.35, 14.0 * ((sus_pct / 100.0) ** 1.6))
                blk_decay_mul = float(np.exp(-6.907755 * driver.blocksize / (extra_t60 * driver.sr)))

            lp_coeff = _compute_voice_lp_coeff(driver.sr, bright_pct, driver.soft_level)
            driver.voices.append({
                "note": int(note),
                "clip_a": clip_a,
                "clip_b": clip_b,
                "l_a_ptr": clip_a.left.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
                "r_a_ptr": clip_a.right.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
                "len_a": len(clip_a.left),
                "l_b_ptr": clip_b.left.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)) if clip_b is not None else _NULL_I16_PTR,
                "r_b_ptr": clip_b.right.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)) if clip_b is not None else _NULL_I16_PTR,
                "len_b": len(clip_b.left) if clip_b is not None else 0,
                "w_a": float(w_a),
                "w_b": float(w_b),
                "pos": 0.0,
                "pitch_step": float(pitch_step),
                "gain": float(amp),
                "rel_env": 1.0,
                "sustain_env": 1.0,
                "blk_decay_mul": blk_decay_mul,
                "lp_l": 0.0,
                "lp_r": 0.0,
                "lp_coeff": lp_coeff,
                "key_down": True,
                "retriggered": False,
                "sostenuto_captured": False,
            })

        elif kind == "note_off":
            _, note = cmd[0:2]
            rel_clip = cmd[2] if len(cmd) > 2 else None
            released_energy = 0.0
            was_down = False
            sostenuto_held = False
            for v in driver.voices:
                if v["note"] == note and v["key_down"]:
                    v["key_down"] = False
                    was_down = True
                    if v.get("sostenuto_captured") and driver.sostenuto_on:
                        sostenuto_held = True
                    e = v["rel_env"] * v["sustain_env"] * min(1.0, v["gain"])
                    if e > released_energy:
                        released_energy = e
            rel_lvl = max(0.0, float(p.get("mech_release", 100)) / 100.0)
            if (
                was_down
                and not driver.sustain_on
                and not sostenuto_held
                and rel_clip is not None
                and rel_lvl > 0.01
                and released_energy > 0.02
            ):
                # Real original key release recording (zero artificial elongation/effects)
                _enqueue_mech_voice(driver, rel_clip, rel_lvl * 0.14 * min(1.0, 0.35 + 0.65 * released_energy))

        elif kind == "cc":
            _, cc, val = cmd[0:3]
            ped_down = cmd[3] if len(cmd) > 3 else None
            ped_up = cmd[4] if len(cmd) > 4 else None
            lvl = float(np.clip(val / 127.0, 0.0, 1.0))
            is_on = lvl >= 0.05
            if cc == 64:
                was_on = driver.sustain_on
                driver.sustain_level = lvl
                driver.sustain_on = is_on
                ped_lvl = max(0.0, float(p.get("mech_pedal", 100)) / 100.0)
                if is_on != was_on:
                    if not is_on:
                        for mv in driver.mech_voices:
                            if mv.get("stop_on_pedal_up"):
                                mv["releasing"] = True
                    if ped_lvl > 0.01:
                        clip = ped_down if is_on else ped_up
                        ped_gain = ped_lvl * (0.25 if is_on else 0.35)
                        # Real original pedal recording (zero artificial elongation/effects)
                        _enqueue_mech_voice(driver, clip, ped_gain, stop_on_pedal_up=is_on)
            elif cc == 66:
                driver.sostenuto_level = lvl
                if is_on != driver.sostenuto_on:
                    driver.sostenuto_on = is_on
                    for v in driver.voices:
                        v["sostenuto_captured"] = bool(is_on and v["key_down"])
            elif cc == 67:
                driver.soft_level = lvl
                driver.soft_on = is_on

        elif kind == "panic":
            for v in driver.voices:
                v["key_down"] = False
                v["retriggered"] = True
            driver.mech_voices.clear()
            driver.sustain_on = False
            driver.sostenuto_on = False
            driver.soft_on = False
            driver.sustain_level = 0.0
            driver.sostenuto_level = 0.0
            driver.soft_level = 0.0


def _apply_ms_stereo_field(
    mix_l: np.ndarray,
    mix_r: np.ndarray,
    width_pct: float,
    perspective: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Applies M/S width and Pianist/Audience perspective without degrading the true stereo recording."""
    if int(perspective) == 1:
        mix_l, mix_r = mix_r, mix_l
    width = float(np.clip(width_pct / 100.0, 0.0, 1.5))
    if abs(width - 1.0) > 0.005:
        mid = 0.5 * (mix_l + mix_r)
        side = 0.5 * (mix_l - mix_r) * width
        mix_l[:] = mid + side
        mix_r[:] = mid - side
    return mix_l, mix_r


def sampler_audio_callback(driver: Any, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
    """Real-time stereo multi-sample audio callback (zero I/O, zero GUI, zero locks)."""
    # perf-hotpath: real-time audio block processing
    _ = time_info
    if status and (getattr(status, "output_underflow", False) or bool(status)):
        driver.xrun_count = int(getattr(driver, "xrun_count", 0)) + 1
    outdata.fill(0)
    process_sampler_commands(driver)

    p = driver.sampler_params
    # Safe concert headroom to prevent clipping/overdrive under dense chords and sustain load
    master_gain = max(0.0, float(p.get("master_gain", 90)) / 100.0) * 0.56
    mix_l = getattr(driver, "_mix_l", None)
    mix_r = getattr(driver, "_mix_r", None)
    if (
        mix_l is None
        or mix_r is None
        or len(mix_l) != frames
        or len(mix_r) != frames
        or getattr(driver, "_mix_l_ptr", None) is None
        or getattr(driver, "_mix_r_ptr", None) is None
    ):
        mix_l = np.zeros(frames, dtype=np.float32)
        mix_r = np.zeros(frames, dtype=np.float32)
        driver._mix_l = mix_l
        driver._mix_r = mix_r
        driver._mix_l_ptr = mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        driver._mix_r_ptr = mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    else:
        mix_l.fill(0.0)
        mix_r.fill(0.0)

    if driver.voices:
        base_rel_s = max(10.0, float(p.get("release_ms", 220))) / 1000.0
        rel_mul = float(np.exp(-4.6 / (base_rel_s * driver.sr)))
        retrig_mul = float(np.exp(-4.6 / (0.007 * driver.sr)))
        use_half = 0.03 < driver.sustain_level < 0.92
        half_mul = (
            float(np.exp(-4.6 / (base_rel_s * (16.0 ** (driver.sustain_level ** 0.85)) * driver.sr)))
            if use_half
            else rel_mul
        )

        # Fixed, pump-free gain (level does not fluctuate when playing chords, just like a real piano)
        if driver._smooth_poly_scale is None:
            driver._smooth_poly_scale = float(master_gain)
        poly_start = float(driver._smooth_poly_scale)
        poly_end = float(master_gain)
        driver._smooth_poly_scale = poly_end

        if driver.cpp_lib is not None:
            n_v = min(MAX_POLYPHONY, len(driver.voices))
            c_arr = driver._cpp_voice_array
            for idx in range(n_v):
                v = driver.voices[idx]
                st = c_arr[idx]
                st.l_a = v["l_a_ptr"]
                st.r_a = v["r_a_ptr"]
                st.len_a = v["len_a"]
                st.l_b = v["l_b_ptr"]
                st.r_b = v["r_b_ptr"]
                st.len_b = v["len_b"]
                st.pos = float(v["pos"])
                st.pitch_step = float(v["pitch_step"])
                st.w_a = float(v["w_a"])
                st.w_b = float(v["w_b"])
                st.gain = float(v["gain"])
                st.rel_env = float(v["rel_env"])
                st.sustain_env = float(v["sustain_env"])
                st.blk_decay_mul = float(v["blk_decay_mul"])
                st.lp_l = float(v["lp_l"])
                st.lp_r = float(v["lp_r"])
                st.lp_coeff = float(v["lp_coeff"])
                st.note = int(v["note"])
                st.key_down = 1 if v["key_down"] else 0
                st.retriggered = 1 if v["retriggered"] else 0
                st.sostenuto_captured = 1 if v["sostenuto_captured"] else 0
                st.alive = 1

            driver.cpp_lib.render_sampler_voices_cpp(
                c_arr, n_v,
                driver._mix_l_ptr,
                driver._mix_r_ptr,
                frames, poly_start, poly_end,
                float(driver.sustain_level), float(driver.sostenuto_level),
                rel_mul, retrig_mul, half_mul, 1 if use_half else 0,
            )

            alive_voices = []
            for idx in range(n_v):
                st = c_arr[idx]
                if st.alive:
                    v = driver.voices[idx]
                    v["pos"] = float(st.pos)
                    v["rel_env"] = float(st.rel_env)
                    v["sustain_env"] = float(st.sustain_env)
                    v["lp_l"] = float(st.lp_l)
                    v["lp_r"] = float(st.lp_r)
                    alive_voices.append(v)
            driver.voices = alive_voices
        else:
            driver.voices = render_sampler_voices_numpy(
                driver.voices, mix_l, mix_r, frames,
                poly_start, poly_end,
                float(driver.sustain_level), float(driver.sostenuto_level),
                rel_mul, retrig_mul, half_mul, use_half,
            )

        mix_l, mix_r = _apply_ms_stereo_field(
            mix_l, mix_r,
            float(p.get("stereo_width", 100)),
            int(p.get("stereo_perspective", 0)),
        )

    if getattr(driver, "mech_voices", None):
        alive_mech = []
        t_idx = getattr(driver, "_t_idx", None)
        if t_idx is None or len(t_idx) != frames:
            t_idx = np.arange(frames, dtype=np.float64)
            driver._t_idx = t_idx
            driver._mech_rel_sr = 0
        mech_rel_vec = getattr(driver, "_mech_rel_vec", None)
        if (
            mech_rel_vec is None
            or len(mech_rel_vec) != frames
            or getattr(driver, "_mech_rel_sr", 0) != driver.sr
        ):
            decay_base = float(np.exp(-4.6 / (0.075 * max(1, driver.sr))))
            mech_rel_vec = (decay_base ** t_idx.astype(np.float32)).astype(np.float32)
            driver._mech_rel_vec = mech_rel_vec
            driver._mech_rel_sr = int(driver.sr)
        inv_i16 = np.float32(1.0 / 32768.0) * master_gain
        for mv in driver.mech_voices:
            clip = mv["clip"]
            n_len = len(clip.left)
            if mv["pos"] >= n_len - 1:
                continue
            pos_arr = mv["pos"] + t_idx * mv["step"]
            valid = pos_arr < (n_len - 1)
            safe_pos = np.clip(pos_arr, 0.0, float(n_len - 2))
            idx = safe_pos.astype(np.int32)
            frac = (safe_pos - idx).astype(np.float32)
            env_scale: Any = mv.get("env", 1.0)
            if mv.get("releasing"):
                env_vec = float(mv.get("env", 1.0)) * mech_rel_vec
                mv["env"] = float(env_vec[-1])
                if mv["env"] < 0.001:
                    continue
                env_scale = env_vec
            w = valid.astype(np.float32) * (mv["gain"] * inv_i16) * env_scale
            mix_l += (clip.left[idx].astype(np.float32) * (1.0 - frac) + clip.left[idx + 1].astype(np.float32) * frac) * w
            mix_r += (clip.right[idx].astype(np.float32) * (1.0 - frac) + clip.right[idx + 1].astype(np.float32) * frac) * w
            mv["pos"] = float(mv["pos"] + frames * mv["step"])
            if mv["pos"] < n_len - 1:
                alive_mech.append(mv)
        driver.mech_voices = alive_mech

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

    # No hidden internal limiter/clipper: Pedalboard manages all effects; output is only clamped to safe [-1, 1]
    np.clip(mix_l, -1.0, 1.0, out=outdata[:, 0])
    np.clip(mix_r, -1.0, 1.0, out=outdata[:, 1])

    if driver.recording_audio:
        driver.recorded_chunks.append(outdata.copy())

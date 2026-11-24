"""Gerçek zamanlı ses motoru komut kuyruğu işleyicisi (note_on, note_off, cc, panic)."""

from __future__ import annotations

from typing import Any

import numpy as np

from src.audio.synth.stereo_field import compute_note_stereo_pan, compute_pedal_stereo_pan


def process_commands(driver: Any) -> None:
    """Kilit-serbest komut kuyruğunu gerçek zamanlı olarak işler."""
    # perf-hotpath: gerçek zamanlı ses iş parçacığı komut döngüsü
    p = driver.acoustic_params
    sub_boost = p.get("sub_bass_boost", 88) / 100.0
    warmth = p.get("low_mid_warmth", 65) / 100.0
    sus_setting = p.get("sustain_decay", 82) / 100.0
    treble_boost = p.get("high_treble_boost", 65) / 100.0
    bright_param = p.get("brightness", 72) / 100.0

    m_kd_amt = p.get("mech_key_down", 35) / 100.0
    m_ku_amt = p.get("mech_key_up", 25) / 100.0
    m_dmp_amt = p.get("mech_damper", 30) / 100.0
    m_ped_amt = p.get("mech_pedal", 35) / 100.0
    m_uc_amt = p.get("mech_unacorda", 30) / 100.0
    m_so_amt = p.get("mech_sostenuto", 25) / 100.0

    while driver.cmd_queue:
        try:
            cmd = driver.cmd_queue.popleft()
        except IndexError:
            break
        if cmd[0] == "note_on":
            _, note, vel, body_arr, bright_arr, loop_start, loop_end = cmd
            vel_norm = float(np.clip(vel / 127.0, 0.01, 1.0))
            amp = vel_norm ** 1.32
            if note <= 36:
                amp *= float(np.clip(1.0 + ((37 - note) / 16.0) * (0.75 * sub_boost), 0.10, 3.0))
            elif note <= 52:
                amp *= float(np.clip(1.0 + ((53 - note) / 16.0) * (0.35 * warmth) + 0.18, 0.15, 2.8))
            elif note <= 64:
                amp *= float(np.clip(1.26 + 0.14 * warmth, 0.20, 2.8))
            else:
                t_ness = (note - 64.0) / 44.0
                amp *= float(np.clip(1.20 + t_ness * (0.28 + 0.38 * treble_boost), 0.10, 3.0))
            if driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled:
                amp *= driver.hybrid_v2_engine.get_note_gain_mul(note)

            pan = (note - 21) / 87.0
            l_pan, r_pan = compute_note_stereo_pan(p, note, is_mech=False)
            if abs(m_kd_amt) > 0.005 and len(driver.voices) < 32:
                driver._mech_round_robin += 1
                kd_l, kd_r = compute_note_stereo_pan(p, note, is_mech=True)
                kd_gain = m_kd_amt * (vel_norm ** 1.85) * (1.05 - 0.30 * pan)
                driver._spawn_mech_voice(
                    driver.mech_key_down_bank[driver._mech_round_robin & 3],
                    kd_gain * kd_l,
                    kd_gain * kd_r,
                )

            if driver.soft_level > 0.01:
                amp *= 1.0 - 0.38 * driver.soft_level
                vel_norm *= 1.0 - 0.55 * driver.soft_level

            w_soft = float(max(0.05, 1.0 - 0.95 * (vel_norm ** 1.40)))
            w_hard = float(min(1.55, 1.50 * (vel_norm ** 2.20)))

            existing_energy = 0.0
            inherited_lp_state = 0.0
            for v in driver.voices:
                if v["note"] == note:
                    e_rem = v["rel_env"] * v["sustain_env"]
                    if e_rem > existing_energy:
                        existing_energy = e_rem
                        inherited_lp_state = v.get("lp_state", 0.0) * 0.25
                    v["key_down"] = False
                    v["retriggered"] = True

            if len(driver.voices) >= 64:
                driver.voices.sort(
                    key=lambda x: (not x["retriggered"], x["key_down"], x["rel_env"] * x["sustain_env"]),
                    reverse=True,
                )
                driver.voices = driver.voices[:58]

            sus_pos = max(0.05, 1.0 + sus_setting) if sus_setting < 0 else max(0.05, sus_setting)
            if note >= 88:
                blk_rate_body = 1.0
                blk_rate_bright = 1.0
            else:
                t60_sec = max(
                    0.35,
                    float((44.0 * ((0.20) ** np.clip((note - 21.0) / 87.0, 0.0, 1.0))) * (0.25 + 1.15 * (sus_pos ** 1.2))),
                )
                if driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled:
                    t60_sec = driver.hybrid_v2_engine.get_t60_sec(note, t60_sec, sus_pos)
                blk_rate_body = float(np.exp(-6.907755 * driver.blocksize / (t60_sec * driver.sr)))
                blk_rate_bright = float(np.exp(-6.907755 * driver.blocksize / (max(0.20, t60_sec * 0.55) * driver.sr)))

            t_boost = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))
            if driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled:
                w_soft, w_hard, lp_coeff_base, lp_coeff_init, lp_decay_mul = driver.hybrid_v2_engine.compute_velocity_and_filter(
                    note, vel_norm, driver.sr, bright_param
                )
            else:
                f0_est = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
                br_factor = float(np.clip(0.6 + 0.65 * bright_param, 0.05, 3.2))
                fc_steady = float(np.clip(
                    f0_est * (0.95 + (10.5 - 2.5 * t_boost) * (vel_norm ** 2.10) * br_factor) + 90.0 + 950.0 * (vel_norm ** 2.20),
                    160.0, driver.sr * 0.43,
                ))
                fc_strike = float(np.clip(fc_steady * (1.10 + 1.85 * (vel_norm ** 1.40)), 220.0, driver.sr * 0.45))
                lp_coeff_base = float(1.0 - np.exp(-2.0 * np.pi * fc_steady / float(driver.sr)))
                lp_coeff_init = float(1.0 - np.exp(-2.0 * np.pi * fc_strike / float(driver.sr)))
                decay_time_s = max(0.085, 0.22 * (1.0 - 0.45 * t_boost))
                lp_decay_mul = float(np.exp(-1.0 / (decay_time_s * driver.sr)))

            driver.voices.append({
                "note": note, "body": body_arr, "bright": bright_arr,
                "loop_start": loop_start, "loop_end": loop_end, "pos": 0,
                "amp_body": float(amp * w_soft * (1.0 + 0.25 * t_boost)),
                "amp_bright": float(amp * w_hard * (1.0 + 0.15 * t_boost)),
                "rel_env": 1.0, "sustain_env": 1.0, "bright_env": 1.0,
                "blk_rate_body": blk_rate_body, "blk_rate_bright": blk_rate_bright,
                "lp_state": float(inherited_lp_state),
                "lp_coeff_base": lp_coeff_base, "lp_coeff_Current": lp_coeff_init,
                "lp_decay_mul": lp_decay_mul,
                "l_pan": l_pan, "r_pan": r_pan,
                "key_down": True, "retriggered": False, "sostenuto_captured": False,
            })
        elif cmd[0] == "note_off":
            _, note = cmd
            released_energy, was_down, sostenuto_held = 0.0, False, False
            for v in driver.voices:
                if v["note"] == note and v["key_down"]:
                    v["key_down"] = False
                    was_down = True
                    sostenuto_held = v["sostenuto_captured"]
                    if (e := v["rel_env"] * v["sustain_env"] * min(1.2, v["amp_body"])) > released_energy:
                        released_energy = e
            if was_down and len(driver.voices) < 28 and released_energy > 0.015:
                pan = (note - 21) / 87.0
                l_pan, r_pan = compute_note_stereo_pan(p, note, is_mech=True)
                e_scale = min(1.0, released_energy * 1.2)
                if abs(m_ku_amt) > 0.005:
                    rail_gain = m_ku_amt * (0.30 + 0.70 * e_scale) * (1.05 - 0.30 * pan)
                    driver._spawn_mech_voice(driver.mech_key_up_backrail, rail_gain * l_pan, rail_gain * r_pan)
                if (
                    abs(m_dmp_amt) > 0.005
                    and driver.sustain_level < 0.15
                    and not (driver.sostenuto_level >= 0.15 and sostenuto_held)
                    and note <= 89
                ):
                    dmp_gain = m_dmp_amt * (1.0 - driver.sustain_level) * (1.10 - 0.55 * ((note - 21.0) / 68.0)) * e_scale
                    driver._spawn_mech_voice(driver.mech_key_up_damper, dmp_gain * l_pan, dmp_gain * r_pan)
        elif cmd[0] == "cc":
            _, cc, val = cmd
            lvl = float(np.clip(val / 127.0, 0.0, 1.0))
            is_on = lvl >= 0.05
            if cc == 64:
                prev_lvl = driver.sustain_level
                driver.sustain_level = lvl
                if is_on != driver.sustain_on or abs(lvl - prev_lvl) > 0.35:
                    was_on = driver.sustain_on
                    driver.sustain_on = is_on
                    if abs(m_ped_amt) > 0.005:
                        delta_g = max(0.25, abs(lvl - prev_lvl))
                        ped_l, ped_r = compute_pedal_stereo_pan(p, 64)
                        if is_on and not was_on:
                            driver._spawn_mech_voice(driver.mech_pedal_down_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
                            driver._spawn_mech_voice(driver.mech_pedal_harp_wash, m_ped_amt * 0.55 * lvl, m_ped_amt * 0.55 * lvl, stop_on_pedal_up=True)
                        elif not is_on and was_on:
                            for mv in driver.mech_voices:
                                if mv["stop_on_pedal_up"]:
                                    mv["releasing"] = True
                            driver._spawn_mech_voice(driver.mech_pedal_up_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
            elif cc == 66:
                driver.sostenuto_level = lvl
                if is_on != driver.sostenuto_on:
                    driver.sostenuto_on = is_on
                    for v in driver.voices:
                        if v["key_down"]:
                            v["sostenuto_captured"] = is_on
                    if not is_on:
                        for v in driver.voices:
                            v["sostenuto_captured"] = False
                    if abs(m_so_amt) > 0.005:
                        so_l, so_r = compute_pedal_stereo_pan(p, 66)
                        driver._spawn_mech_voice(driver.mech_sostenuto_click, m_so_amt * so_l * max(0.35, lvl), m_so_amt * so_r * max(0.35, lvl))
            elif cc == 67:
                driver.soft_level = lvl
                if is_on != driver.soft_on:
                    driver.soft_on = is_on
                    if abs(m_uc_amt) > 0.005:
                        uc_l, uc_r = compute_pedal_stereo_pan(p, 67)
                        driver._spawn_mech_voice(driver.mech_unacorda_shift, m_uc_amt * uc_l * max(0.35, lvl), m_uc_amt * uc_r * max(0.35, lvl))
        elif cmd[0] == "panic":
            for v in driver.voices:
                v["key_down"] = False
                v["retriggered"] = True
            driver.mech_voices.clear()
            driver.sustain_on = False
            driver.sostenuto_on = False
            driver.sustain_level = 0.0
            driver.sostenuto_level = 0.0
            for b in driver.symp_buffers:
                b.fill(0.0)

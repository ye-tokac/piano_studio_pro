"""Çevrimdışı (offline) WAV işleme sürücüsü."""

from __future__ import annotations

from typing import Any, Optional

import numpy as np
import soundfile as sf

from src.audio.sample_exporter import db_to_linear, trim_audio_at_threshold


def create_offline_driver(
    source_driver: Any,
    events: list[dict[str, Any]],
    bypass_fx: bool = False,
    mute_strings: bool = False,
    mech_overrides: Optional[dict[str, Any]] = None,
) -> Any:
    """Çevrimdışı WAV render için yalıtılmış geçici sentezleyici sürücüsü hazırlar."""
    driver_cls = type(source_driver)
    temp = driver_cls(prewarm=False)
    temp.sr = source_driver.sr
    temp._init_DSP_tables_and_reverb()
    temp.acoustic_params = source_driver.acoustic_params.copy()
    if mech_overrides:
        temp.acoustic_params.update(mech_overrides)
    temp.mute_strings = bool(mute_strings)
    temp.bypass_fx = bool(bypass_fx)
    if hasattr(source_driver, "fx_rack") and source_driver.fx_rack is not None:
        temp.fx_rack.set_samplerate(source_driver.sr)
        fx_params = source_driver.fx_rack.params.copy()
        if bypass_fx:
            fx_params["fx_master_enable"] = 0
            fx_params["reverb_enable"] = 0
            fx_params["reverb_wet_level"] = 0
        temp.fx_rack.update_params(fx_params)
    temp.hybrid_v2_engine = source_driver.hybrid_v2_engine
    temp.hybrid_v2_enabled = source_driver.hybrid_v2_enabled
    temp.string_cache = source_driver.string_cache
    temp.loop_points_cache = source_driver.loop_points_cache
    temp.cache_version = source_driver.cache_version
    temp.active_note_table = source_driver.active_note_table.copy()
    for ev in events:
        if ev.get("type") == "note_on" and ev["note"] not in temp.active_note_table:
            p_b, p_br = temp.get_or_synthesize_string(ev["note"], target_ver=temp.cache_version)
            lp_s, lp_e = temp.loop_points_cache.get((temp.cache_version, ev["note"]), (int(temp.sr * 2.15), len(p_b)))
            temp.active_note_table[ev["note"]] = (p_b, p_br, lp_s, lp_e)
    return temp


def dispatch_offline_event(driver: Any, ev: dict[str, Any]) -> None:
    """Çevrimdışı render sırasında tek bir MIDI/parametre olayını sürücüye uygular."""
    ev_type = ev.get("type")
    if ev_type == "note_on":
        driver.note_on(ev["note"], ev["vel"])
    elif ev_type == "note_off":
        driver.note_off(ev["note"])
    elif ev_type == "cc":
        driver.set_cc(ev["cc"], ev["val"])
    elif ev_type == "set_param":
        driver.acoustic_params[ev["key"]] = ev["val"]


def render_events_offline_to_wav(
    source_driver: Any,
    events: list[dict[str, Any]],
    out_wav: str,
    bypass_fx: bool = False,
    mute_strings: bool = False,
    mech_overrides: Optional[dict[str, Any]] = None,
    stop_threshold_db: Optional[float] = None,
    max_duration_sec: Optional[float] = None,
    min_duration_sec: float = 0.25,
    trim_leading: bool = False,
) -> bool:
    """MIDI olay dizisini gerçek zaman dışı bloklarla WAV dosyasına işler."""
    if not events:
        return False
    sorted_ev = sorted(events, key=lambda x: x["time"])
    temp = create_offline_driver(
        source_driver,
        sorted_ev,
        bypass_fx=bypass_fx,
        mute_strings=mute_strings,
        mech_overrides=mech_overrides,
    )
    duration = float(max_duration_sec) if max_duration_sec is not None else float(sorted_ev[-1]["time"] + 3.5)
    max_frames = max(source_driver.blocksize, int(duration * source_driver.sr))
    thr_lin = db_to_linear(stop_threshold_db) if stop_threshold_db is not None else None
    min_stop_time = max(float(sorted_ev[-1]["time"]) + 0.06, float(min_duration_sec))

    chunks: list[np.ndarray] = []
    ev_idx, quiet_blocks = 0, 0
    for frame_start in range(0, max_frames, source_driver.blocksize):
        curr_time = frame_start / float(source_driver.sr)
        while ev_idx < len(sorted_ev) and sorted_ev[ev_idx]["time"] <= curr_time:
            dispatch_offline_event(temp, sorted_ev[ev_idx])
            ev_idx += 1
        n_f = min(source_driver.blocksize, max_frames - frame_start)
        buf = np.zeros((n_f, 2), dtype=np.float32)
        temp._audio_callback(buf, n_f, None, None)
        chunks.append(buf)
        if thr_lin is not None and ev_idx >= len(sorted_ev) and curr_time >= min_stop_time:
            blk_rms = float(np.sqrt(np.mean(buf * buf)))
            quiet_blocks = (quiet_blocks + 1) if blk_rms < thr_lin else 0
            if quiet_blocks >= 4:
                break

    output = np.concatenate(chunks, axis=0) if chunks else np.zeros((0, 2), dtype=np.float32)
    if stop_threshold_db is not None and output.size > 0:
        output = trim_audio_at_threshold(
            output,
            source_driver.sr,
            threshold_db=stop_threshold_db,
            min_duration_sec=min_duration_sec,
            trim_leading=trim_leading,
        )
    sf.write(out_wav, output, source_driver.sr)
    return True

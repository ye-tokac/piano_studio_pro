#!/usr/bin/env python3
"""Piano in 162 SFZ dosyalarından V2 Hibrit `.npz` modeli derleyen çevrimdışı CLI aracı."""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
import json
import math
import os
import sys
import time
from typing import Any, Optional

import numpy as np

from src.audio.piano162.hybrid_engine import MAX_PARTIALS, RESIDUAL_SR
from tools.piano162_analyzer import (
    ENV_TIMES,
    HAS_SOUNDFILE,
    NUM_ENV_FRAMES,
    RESIDUAL_LEN,
    analyze_single_note_worker,
)
from tools.piano162_sfz_parser import midi_name, parse_sfz_regions

DEFAULT_SFZ_DIR: str = "/home/yunus/Ivy Audio - Piano in 162 sfz"
NOTES_88: list[int] = list(range(21, 109))


def _moving_median(arr: np.ndarray, half_win: int = 2) -> np.ndarray:
    n = len(arr)
    return np.array(
        [float(np.median(arr[max(0, i - half_win):min(n, i + half_win + 1)])) for i in range(n)],
        dtype=np.float64,
    )


def _gaussian_smooth(arr: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    if sigma <= 0.05 or len(arr) < 3:
        return arr.copy()
    radius = max(1, int(math.ceil(sigma * 3.0)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= np.sum(kernel)
    return np.convolve(np.pad(arr, radius, mode="edge"), kernel, mode="valid")


def _default_v2_presets() -> dict[str, Any]:
    return {
        "close": {
            "acoustic": {
                "sub_bass_boost": 82, "low_mid_warmth": 68, "brightness": 72,
                "high_treble_boost": 64, "timbre_tilt": 50, "strike_position": 50,
                "even_harmonics": 55, "treble_bell_body": 68, "hammer_click": 70,
                "detune_width": 50, "attack_ms": 2, "sustain_decay": 82,
                "release_ms": 240, "master_gain": 88, "stereo_width": 66,
                "stereo_perspective": 0, "bass_mono_focus": 32, "pan_curve_tilt": 0,
            },
            "fx": {
                "fx_master_enable": 1, "eq_enable": 1, "eq_hpf_hz": 24,
                "eq_low_shelf_db": 6, "eq_low_shelf_hz": 95,
                "eq_low_mid_db": 6, "eq_low_mid_hz": 280,
                "eq_high_mid_db": 0, "eq_high_mid_hz": 2500,
                "eq_high_shelf_db": 4, "eq_high_shelf_hz": 7500, "eq_lpf_hz": 18500,
                "comp_enable": 1, "comp_threshold_db": -20, "comp_ratio": 16,
                "comp_attack_ms": 25, "comp_release_ms": 180,
                "reverb_enable": 1, "reverb_room_size": 34, "reverb_damping": 55,
                "reverb_wet_level": 16, "reverb_dry_level": 95, "reverb_width": 80,
            },
        },
        "concert": {
            "acoustic": {
                "sub_bass_boost": 84, "low_mid_warmth": 72, "brightness": 68,
                "high_treble_boost": 62, "timbre_tilt": 48, "strike_position": 50,
                "even_harmonics": 56, "treble_bell_body": 66, "hammer_click": 65,
                "detune_width": 52, "attack_ms": 3, "sustain_decay": 86,
                "release_ms": 270, "master_gain": 88, "stereo_width": 72,
                "stereo_perspective": 0, "bass_mono_focus": 30, "pan_curve_tilt": 0,
            },
            "fx": {
                "fx_master_enable": 1, "eq_enable": 1, "eq_hpf_hz": 24,
                "eq_low_shelf_db": 10, "eq_low_shelf_hz": 105,
                "eq_low_mid_db": 10, "eq_low_mid_hz": 300,
                "eq_high_mid_db": -4, "eq_high_mid_hz": 2600,
                "eq_high_shelf_db": -4, "eq_high_shelf_hz": 7200, "eq_lpf_hz": 17500,
                "comp_enable": 1, "comp_threshold_db": -20, "comp_ratio": 18,
                "comp_attack_ms": 24, "comp_release_ms": 190,
                "reverb_enable": 1, "reverb_room_size": 58, "reverb_damping": 46,
                "reverb_wet_level": 28, "reverb_dry_level": 90, "reverb_width": 92,
            },
        },
    }


def build_v2_hybrid_model(
    sfz_dir: str,
    out_npz_path: str,
    ambient_mix: float = 0.22,
    workers: Optional[int] = None,
) -> dict[str, Any]:
    """88 tuşun Close + Ambient + PedalOn FLAC dosyalarından V2 hibrit `.npz` modeli derler."""
    if not HAS_SOUNDFILE:
        raise RuntimeError("'soundfile' kütüphanesi kurulu değil.")
    if not os.path.isdir(sfz_dir):
        raise FileNotFoundError(f"SFZ klasörü bulunamadı: {sfz_dir}")

    t0 = time.time()
    print(f"[V2 1/3] SFZ kayıtları indeksleniyor: {sfz_dir}")
    all_regs = parse_sfz_regions(sfz_dir)
    if not all_regs:
        raise RuntimeError("SFZ klasöründe geçerli ses kaydı bulunamadı.")

    by_note_cat: dict[tuple[int, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in all_regs:
        by_note_cat[(r["note"], r["mic"], r["pedal"])].append(r)

    tasks = []
    for n in NOTES_88:
        c_off = by_note_cat.get((n, "close", "pedal_off"), []) or by_note_cat.get((n, "other", "pedal_off"), [])
        if c_off:
            tasks.append({
                "note": n,
                "close_off": c_off,
                "ambient_off": by_note_cat.get((n, "ambient", "pedal_off"), []),
                "close_on": by_note_cat.get((n, "close", "pedal_on"), []),
                "ambient_mix": float(np.clip(ambient_mix, 0.0, 0.6)),
            })

    n_workers = min(
        workers if (workers is not None and workers >= 1) else max(1, (os.cpu_count() or 2) - 1),
        len(tasks),
    )
    print(f"[V2 2/3] {len(tasks)} tuş paralel analiz ediliyor ({n_workers} çekirdek, Ambient=%{int(ambient_mix * 100)})...")

    results_by_note: dict[int, dict[str, Any]] = {}
    done = 0
    if n_workers == 1:
        for tsk in tasks:
            res = analyze_single_note_worker(tsk)
            results_by_note[res["note"]] = res
            done += 1
            if done == 1 or done % 11 == 0 or done == len(tasks):
                print(f"         İlerleme: {done:2d}/{len(tasks)} ({done / len(tasks) * 100:5.1f}%) - {midi_name(res['note'])}")
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            futs = [pool.submit(analyze_single_note_worker, tsk) for tsk in tasks]
            for fut in as_completed(futs):
                res = fut.result()
                results_by_note[res["note"]] = res
                done += 1
                if done == 1 or done % 11 == 0 or done == len(tasks):
                    print(f"         İlerleme: {done:2d}/{len(tasks)} ({done / len(tasks) * 100:5.1f}%) - {midi_name(res['note'])}")

    print("[V2 3/3] 88 tuş fiziksel eğrileri birleştiriliyor ve sıkıştırılıyor...")
    notes_arr = np.array(NOTES_88, dtype=np.float64)
    n88 = len(NOTES_88)

    cents_raw = np.zeros(n88, dtype=np.float64)
    b_raw = np.zeros(n88, dtype=np.float64)
    b_valid_mask = np.zeros(n88, dtype=bool)
    t60_raw = np.zeros(n88, dtype=np.float64)
    rms_raw = np.zeros(n88, dtype=np.float64)
    env_soft_all = np.zeros((n88, MAX_PARTIALS, NUM_ENV_FRAMES), dtype=np.float32)
    env_hard_all = np.zeros((n88, MAX_PARTIALS, NUM_ENV_FRAMES), dtype=np.float32)
    res_soft_all = np.zeros((n88, RESIDUAL_LEN), dtype=np.float32)
    res_hard_all = np.zeros((n88, RESIDUAL_LEN), dtype=np.float32)

    pedal_boosts, amb_t60s, present_idx = [], [], []
    for i, n in enumerate(NOTES_88):
        if n in results_by_note:
            r = results_by_note[n]
            present_idx.append(i)
            cents_raw[i] = float(np.clip(r["cents"], -55.0, 45.0))
            b_raw[i] = float(r["B"])
            b_valid_mask[i] = bool(r["B_valid"])
            t60_raw[i] = float(r["t60"])
            rms_raw[i] = float(r["rms_db"])
            env_soft_all[i] = r["env_soft"]
            env_hard_all[i] = r["env_hard"]
            res_soft_all[i] = r["res_soft"]
            res_hard_all[i] = r["res_hard"]
            if r["pedal_boost"] is not None:
                pedal_boosts.append(r["pedal_boost"])
            if r["amb_t60"] is not None:
                amb_t60s.append(r["amb_t60"])

    if len(present_idx) < n88 and present_idx:
        p_arr = np.array(present_idx, dtype=np.float64)
        idx_all = np.arange(n88, dtype=np.float64)
        cents_raw = np.interp(idx_all, p_arr, cents_raw[present_idx])
        b_raw = np.interp(idx_all, p_arr, b_raw[present_idx])
        t60_raw = np.interp(idx_all, p_arr, t60_raw[present_idx])
        rms_raw = np.interp(idx_all, p_arr, rms_raw[present_idx])
        for i in range(n88):
            if NOTES_88[i] not in results_by_note:
                nearest_i = min(present_idx, key=lambda x: abs(x - i))
                env_soft_all[i] = env_soft_all[nearest_i]
                env_hard_all[i] = env_hard_all[nearest_i]
                res_soft_all[i] = res_soft_all[nearest_i]
                res_hard_all[i] = res_hard_all[nearest_i]

    c_smooth = _gaussian_smooth(_moving_median(cents_raw, 2), sigma=2.6)
    cents_cal = (c_smooth + np.clip(cents_raw - c_smooth, -7.0, 7.0) * 0.35).astype(np.float32)

    fit_m = b_valid_mask & (notes_arr >= 48) & (notes_arr <= 96)
    if int(np.sum(fit_m)) >= 10:
        slope_b, inter_b = np.polyfit(notes_arr[fit_m], np.log(np.maximum(b_raw[fit_m], 1e-6)), 1)
    else:
        slope_b, inter_b = 1.0 / 11.34, math.log(0.000314) - (60.0 / 11.34)

    for i, n in enumerate(NOTES_88):
        b_ext = float(np.clip(math.exp(slope_b * n + inter_b), 0.00005, 0.024))
        if n >= 97 or not b_valid_mask[i]:
            b_raw[i] = 0.5 * b_raw[i] + 0.5 * b_ext if (b_valid_mask[i] and abs(math.log(max(b_raw[i], 1e-6) / b_ext)) < 0.45) else b_ext
    b_cal = np.clip(np.exp(_gaussian_smooth(_moving_median(np.log(np.maximum(b_raw, 1e-6)), 1), sigma=1.0)), 0.00005, 0.024).astype(np.float32)

    for i, n in enumerate(NOTES_88):
        if n >= 96:
            t60_raw[i] = min(t60_raw[i], max(0.45, 2.8 * (0.86 ** (n - 96))))
    t60_cal = np.clip(_gaussian_smooth(_moving_median(t60_raw, 2), sigma=2.0), 0.45, 32.0).astype(np.float32)

    rms_sm = _gaussian_smooth(_moving_median(rms_raw, 2), sigma=3.0)
    ref_mid = float(np.median(rms_sm[(notes_arr >= 48) & (notes_arr <= 72)]))
    gain_db_cal = np.clip((rms_sm - ref_mid) * 0.50, -3.5, 3.5).astype(np.float32)

    env_soft_sm, env_hard_sm = env_soft_all.copy(), env_hard_all.copy()
    for i in range(1, n88 - 1):
        env_soft_sm[i] = 0.76 * env_soft_all[i] + 0.12 * env_soft_all[i - 1] + 0.12 * env_soft_all[i + 1]
        env_hard_sm[i] = 0.76 * env_hard_all[i] + 0.12 * env_hard_all[i - 1] + 0.12 * env_hard_all[i + 1]

    symp_scale = float(np.clip(np.median(pedal_boosts), 1.0, 2.0)) if pedal_boosts else 1.35
    meta = {
        "schema_version": 2,
        "profile_name": "Ivy Audio - Piano in 162 (Steinway Model B) V2 Hibrit",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "elapsed_sec": round(time.time() - t0, 2),
        "ambient_mix": round(float(ambient_mix), 3),
        "measured_notes": len(results_by_note),
        "residual_sr": RESIDUAL_SR,
        "residual_len": RESIDUAL_LEN,
        "sympathetic_scale": round(symp_scale, 3),
        "ambient_mean_t60": round(float(np.median(amb_t60s)), 2) if amb_t60s else 10.5,
        "presets": _default_v2_presets(),
    }

    out_dir = os.path.dirname(os.path.abspath(out_npz_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    np.savez_compressed(
        out_npz_path,
        meta_json=np.array(json.dumps(meta, ensure_ascii=False)),
        env_times=ENV_TIMES.astype(np.float32),
        cents=cents_cal,
        cents_raw=cents_raw.astype(np.float32),
        B=b_cal,
        t60=t60_cal,
        gain_db=gain_db_cal,
        env_soft=env_soft_sm.astype(np.float16),
        env_hard=env_hard_sm.astype(np.float16),
        res_soft=res_soft_all.astype(np.float16),
        res_hard=res_hard_all.astype(np.float16),
    )
    sz_mb = os.path.getsize(out_npz_path) / (1024.0 * 1024.0)
    print(f"[OK] V2 Hibrit Model oluşturuldu: {os.path.abspath(out_npz_path)} ({sz_mb:.2f} MB, {time.time() - t0:.1f} sn)")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Piano in 162 SFZ dosyalarından V2 Hibrit Model (.npz) derler.")
    parser.add_argument("--sfz-dir", default=DEFAULT_SFZ_DIR)
    parser.add_argument("--out", default="data/piano162_v2_model.npz")
    parser.add_argument("--ambient-mix", type=float, default=0.22)
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()
    build_v2_hybrid_model(args.sfz_dir, args.out, ambient_mix=args.ambient_mix, workers=args.workers)
    return 0


if __name__ == "__main__":
    sys.exit(main())

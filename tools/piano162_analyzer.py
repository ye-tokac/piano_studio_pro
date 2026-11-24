"""Piano in 162 çevrimdışı akustik DSP ölçüm ve SMS ayrıştırma fonksiyonları."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np

from src.audio.piano162.hybrid_engine import MAX_PARTIALS, RESIDUAL_SR, resample_fft

try:
    import soundfile as sf
    HAS_SOUNDFILE = True
except ImportError:
    sf = None
    HAS_SOUNDFILE = False

RESIDUAL_DUR_SEC: float = 0.12
RESIDUAL_LEN: int = int(RESIDUAL_SR * RESIDUAL_DUR_SEC)
ENV_TIMES: np.ndarray = np.unique(np.concatenate([
    np.linspace(0.005, 0.050, 10),
    np.linspace(0.065, 0.280, 10),
    np.linspace(0.340, 1.200, 14),
    np.linspace(1.350, 4.450, 18),
])).astype(np.float32)
NUM_ENV_FRAMES: int = len(ENV_TIMES)


def highpass_fft(sig: np.ndarray, sr: int, cutoff_hz: float = 28.0) -> np.ndarray:
    n = len(sig)
    if n < 64:
        return sig.astype(np.float32)
    n_fft = 1 << int(math.ceil(math.log2(n * 2)))
    spec = np.fft.rfft(sig.astype(np.float64), n=n_fft)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    gain = (freqs ** 2) / (freqs ** 2 + cutoff_hz ** 2 + 1e-12)
    gain[0] = 0.0
    return np.fft.irfft(spec * gain, n=n_fft)[:n].astype(np.float32)


def find_onset(mono: np.ndarray, sr: int) -> int:
    abs_s = np.abs(mono)
    pk = float(np.max(abs_s))
    if pk < 1e-6:
        return 0
    thr = pk * (10.0 ** (-38.0 / 20.0))
    above = np.flatnonzero(abs_s >= thr)
    return max(0, int(above[0]) - int(sr * 0.002)) if above.size else 0


def read_mono_onset(path: str, offset: int = 0, max_sec: float = 6.2) -> tuple[np.ndarray, int, float]:
    with sf.SoundFile(path) as handle:
        sr = handle.samplerate
        total = len(handle)
        if 0 < offset < total:
            handle.seek(offset)
        n_read = min(total - max(0, offset), int(sr * max_sec))
        data = handle.read(frames=n_read, dtype="float32", always_2d=True)
    mono = (0.5 * (data[:, 0] + data[:, 1])) if data.shape[1] >= 2 else data[:, 0]
    mono = mono[find_onset(mono, sr):]
    if sr != RESIDUAL_SR:
        mono = resample_fft(mono, sr, RESIDUAL_SR)
        sr = RESIDUAL_SR
    r0, r1 = int(sr * 0.015), min(len(mono), int(sr * 0.25))
    rms = float(np.sqrt(np.mean(mono[r0:r1] ** 2))) + 1e-9 if r1 > r0 else 1e-9
    return mono, sr, rms


def parabolic_peak(mag_db: np.ndarray, idx: int) -> tuple[float, float]:
    if idx <= 0 or idx >= len(mag_db) - 1:
        return float(idx), float(mag_db[idx])
    y0, y1, y2 = float(mag_db[idx - 1]), float(mag_db[idx]), float(mag_db[idx + 1])
    denom = y0 - 2.0 * y1 + y2
    if abs(denom) < 1e-12:
        return float(idx), y1
    delta = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))
    return float(idx) + delta, float(y1 - 0.25 * (y0 - y2) * delta)


def estimate_f0_and_B(mono: np.ndarray, sr: int, note: int, tune_cents: float = 0.0) -> tuple[float, float, int, float]:
    """Kısmi ton tepelerinden gürbüz (Huber) sıralı f0 ve B tahmini."""
    f_et = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
    f_nom = f_et * (2.0 ** (tune_cents / 1200.0))

    if note < 45:
        s0, dur = int(sr * 0.10), int(sr * 1.35)
    elif note < 76:
        s0, dur = int(sr * 0.06), int(sr * 0.75)
    else:
        s0, dur = int(sr * 0.025), int(sr * 0.35)

    seg = mono[min(len(mono) - 1, s0):min(len(mono), s0 + dur)]
    if len(seg) < 1024:
        seg = mono[:min(len(mono), max(1024, int(sr * 0.25)))]

    win = np.hanning(len(seg)).astype(np.float32)
    n_fft = 1 << int(math.ceil(math.log2(max(len(seg) * 2, 65536))))
    mag_db = 20.0 * np.log10(np.abs(np.fft.rfft(seg * win, n=n_fft)) + 1e-12)
    bin_hz = sr / float(n_fft)
    nyq = sr * 0.45

    b_prior = (
        0.000314 * math.exp((note - 60.0) / 11.34)
        if note >= 48
        else (0.000125 + 0.00020 * (((48.0 - note) / 27.0) ** 2.4))
    )
    b_prior = max(0.00005, min(0.018, b_prior))

    max_k = min(14, int(nyq / max(f_nom, 20.0)))
    peaks: list[tuple[int, float, float]] = []
    f0_trk, b_trk, last_pk = f_nom, b_prior, 0.0

    for k in range(1, max_k + 1):
        f_pred = k * f0_trk * math.sqrt(1.0 + b_trk * (k * k - 1.0))
        if f_pred >= nyq:
            break
        half_span = min(f0_trk * 0.40, f_pred * (0.030 + 0.002 * k))
        lo_hz = max(bin_hz * 2.0, f_pred - half_span)
        if last_pk > 0.0:
            lo_hz = max(lo_hz, last_pk + f0_trk * 0.55)
        hi_hz = min(nyq, f_pred + half_span)
        if hi_hz <= lo_hz + bin_hz * 2.0:
            continue
        lo_b = max(1, int(lo_hz / bin_hz))
        hi_b = min(len(mag_db) - 2, int(hi_hz / bin_hz))
        if hi_b <= lo_b + 1:
            continue
        sl = mag_db[lo_b:hi_b + 1]
        pk_b, pk_db = parabolic_peak(mag_db, lo_b + int(np.argmax(sl)))
        snr = pk_db - float(np.median(sl))
        if snr >= 10.0:
            pk_hz = pk_b * bin_hz
            peaks.append((k, pk_hz, snr))
            last_pk = pk_hz
            if k == 1 and note >= 36:
                f0_trk = pk_hz

    if len(peaks) < 3:
        return f_nom, b_prior, len(peaks), 99.0

    ks = np.array([p[0] for p in peaks], dtype=np.float64)
    fs = np.array([p[1] for p in peaks], dtype=np.float64)
    ws = np.array([min(40.0, max(1.0, p[2])) for p in peaks], dtype=np.float64)
    ws /= np.sum(ws) + 1e-12

    def eval_b(b_v: float, ka: np.ndarray, fa: np.ndarray, wa: np.ndarray) -> tuple[float, float, np.ndarray]:
        den = ka * np.sqrt(1.0 + b_v * (ka * ka - 1.0))
        f0_e = float(np.sum(wa * (fa / den)))
        ce = 1200.0 * np.log2(np.maximum(fa, 1e-6) / np.maximum(f0_e * den, 1e-6))
        ae = np.abs(ce)
        hub = np.where(ae <= 8.0, 0.5 * ae * ae, 8.0 * (ae - 4.0))
        return f0_e, float(np.sum(wa * hub)), ce

    def solve(ka: np.ndarray, fa: np.ndarray, wa: np.ndarray) -> tuple[float, float, np.ndarray]:
        best_b = b_prior
        best_f0, best_err, best_ce = eval_b(best_b, ka, fa, wa)
        grid = np.concatenate([
            np.linspace(0.00004, 0.0008, 80),
            np.linspace(0.0008, 0.0040, 80),
            np.linspace(0.0040, 0.0150, 80),
        ])
        for bc in grid:
            f0_c, err_c, ce_c = eval_b(float(bc), ka, fa, wa)
            if err_c < best_err:
                best_err, best_b, best_f0, best_ce = err_c, float(bc), f0_c, ce_c
        for bc in np.linspace(max(0.00004, best_b - 0.0002), min(0.020, best_b + 0.0002), 60):
            f0_c, err_c, ce_c = eval_b(float(bc), ka, fa, wa)
            if err_c < best_err:
                best_err, best_b, best_f0, best_ce = err_c, float(bc), f0_c, ce_c
        return best_f0, best_b, best_ce

    f0_est, b_est, ce = solve(ks, fs, ws)
    inl = np.abs(ce) <= 15.0
    if 3 <= int(np.sum(inl)) < len(ks):
        wi = ws[inl] / (np.sum(ws[inl]) + 1e-12)
        f0_est, b_est, ce = solve(ks[inl], fs[inl], wi)
        cnt = int(np.sum(inl))
    else:
        cnt = len(ks)
    rms_c = float(np.sqrt(np.mean(ce * ce))) if len(ce) else 99.0
    return f0_est, b_est, cnt, rms_c


def estimate_late_t60(mono: np.ndarray, sr: int, note: int) -> tuple[float, float]:
    """Erken ve geç sönümleme sürelerini (T60) tahmin eder."""
    hop = max(256, int(sr * 0.05))
    win = hop * 2
    if len(mono) < win * 4:
        return 1.0, 1.5
    ts, dbs = [], []
    for pos in range(0, len(mono) - win, hop):
        seg = mono[pos:pos + win]
        ts.append((pos + win * 0.5) / float(sr))
        dbs.append(20.0 * math.log10(float(np.sqrt(np.mean(seg * seg))) + 1e-10))
    t_arr = np.array(ts, dtype=np.float64)
    db_arr = np.array(dbs, dtype=np.float64)
    floor = float(np.max(db_arr[:min(8, len(db_arr))])) - 48.0

    def fit(t0: float, t1: float) -> Optional[float]:
        mask = (t_arr >= t0) & (t_arr <= t1) & (db_arr >= floor)
        if int(np.sum(mask)) < 4:
            return None
        slope, _ = np.polyfit(t_arr[mask], db_arr[mask], 1)
        return None if slope >= -0.35 else float(np.clip(-60.0 / slope, 0.25, 42.0))

    t_early = fit(0.06, 1.1) or 2.0
    t_late = fit(1.1, float(t_arr[-1]))
    if note >= 88:
        t_use = min(t_late, t_early * 1.5) if (t_late is not None and t_late < 18.0) else (t_early * 1.3)
    else:
        t_use = t_late if t_late is not None else (t_early * 1.8)
    return float(np.clip(t_early, 0.25, 30.0)), float(np.clip(t_use, 0.45, 36.0))


def extract_partial_envelopes(
    mono: np.ndarray,
    sr: int,
    f0: float,
    b_coeff: float,
    max_k: int = MAX_PARTIALS,
) -> np.ndarray:
    """Her kısmi tonun 52 zaman dilimindeki genlik zarfını STFT enerji integrasyonuyla çıkarır."""
    nyq = sr * 0.44
    ks = np.arange(1, max_k + 1, dtype=np.float64)
    fks = ks * f0 * np.sqrt(1.0 + b_coeff * (ks * ks - 1.0))
    valid_n = int(np.sum(fks < nyq))
    amps = np.zeros((max_k, NUM_ENV_FRAMES), dtype=np.float32)
    if valid_n == 0:
        return amps

    min_p_win = max(0.042, 2.4 / max(f0, 25.0))
    for ti, tc in enumerate(ENV_TIMES):
        t_sec = float(tc)
        if t_sec < 0.065:
            w_dur = min(0.055, max(0.022, 1.7 / max(f0, 25.0)))
        elif t_sec < 0.30:
            w_dur = max(0.048, min_p_win)
        else:
            w_dur = max(0.095, min_p_win * 1.45)

        half_n = int(sr * w_dur * 0.5)
        c_idx = int(t_sec * sr)
        s0, s1 = max(0, c_idx - half_n), min(len(mono), c_idx + half_n)
        if s1 - s0 < 128:
            continue

        seg = mono[s0:s1].astype(np.float64)
        win = np.hanning(len(seg))
        n_fft = 1 << int(math.ceil(math.log2(max(len(seg) * 2, 4096))))
        spec = np.fft.rfft(seg * win, n=n_fft)
        mag2 = spec.real * spec.real + spec.imag * spec.imag
        bin_hz = sr / float(n_fft)
        norm_denom = (n_fft * float(np.sum(win * win))) * 0.25 + 1e-18
        lobe_hz = 2.2 * (sr / float(len(seg)))

        for idx_k in range(valid_n):
            fk = float(fks[idx_k])
            bw_hz = min(f0 * 0.35, max(lobe_hz, fk * 0.012))
            lo = max(1, int(math.floor((fk - bw_hz) / bin_hz)))
            hi = min(len(mag2) - 1, int(math.ceil((fk + bw_hz) / bin_hz)))
            if hi < lo:
                continue
            e_band = float(np.sum(mag2[lo:hi + 1]))
            n_bins = hi - lo + 1
            side_lo = max(1, lo - max(3, n_bins))
            side_hi = min(len(mag2) - 1, hi + max(3, n_bins))
            side_vals = np.concatenate([mag2[side_lo:lo], mag2[hi + 1:side_hi + 1]])
            if side_vals.size >= 4:
                e_clean = max(0.0, e_band - float(np.median(side_vals)) * n_bins * 1.8)
            else:
                e_clean = e_band
            amps[idx_k, ti] = float(math.sqrt(e_clean / norm_denom))

    pk_all = float(np.max(amps))
    if pk_all > 1e-7:
        amps[amps < pk_all * (10.0 ** (-54.0 / 20.0))] = 0.0
    return amps


def extract_attack_residual(mono: np.ndarray, sr: int, f0: float, b_coeff: float) -> np.ndarray:
    """İlk 120 ms'deki armonik bileşeni çıkarıp gerçek atak artığını izole eder."""
    n_res = min(len(mono), RESIDUAL_LEN)
    if n_res < 256:
        return np.zeros(RESIDUAL_LEN, dtype=np.float32)

    seg_all = highpass_fft(mono[:n_res], sr, cutoff_hz=32.0).astype(np.float64)
    nyq = sr * 0.44
    ks = np.arange(1, 45, dtype=np.float64)
    fks = ks * f0 * np.sqrt(1.0 + b_coeff * (ks * ks - 1.0))
    fks = fks[fks < nyq]
    if len(fks) == 0:
        out = np.zeros(RESIDUAL_LEN, dtype=np.float32)
        out[:n_res] = seg_all.astype(np.float32)
        return out

    frame_len = (int(sr * max(0.022, min(0.056, 2.0 / max(f0, 26.0)))) // 2) * 2
    hop = max(64, frame_len // 4)
    win = np.hanning(frame_len)
    t_f = np.arange(frame_len, dtype=np.float64) / sr

    fks_use = fks[:min(len(fks), max(6, frame_len // 14))]
    arg = 2.0 * np.pi * np.outer(t_f, fks_use)
    b_mat = np.hstack([np.cos(arg), np.sin(arg)])
    w_sqrt = np.sqrt(win)[:, None]
    bw = b_mat * w_sqrt
    gram = bw.T @ bw + 2e-4 * np.eye(bw.shape[1])
    pinv_w = np.linalg.solve(gram, bw.T)

    harm_recon = np.zeros(n_res + frame_len, dtype=np.float64)
    win_acc = np.zeros(n_res + frame_len, dtype=np.float64)
    padded = np.pad(seg_all, (0, frame_len), mode="constant")
    for pos in range(0, n_res, hop):
        chunk = padded[pos:pos + frame_len]
        coeffs = pinv_w @ (chunk * w_sqrt[:, 0])
        harm_recon[pos:pos + frame_len] += (b_mat @ coeffs) * win
        win_acc[pos:pos + frame_len] += win

    residual = seg_all - (harm_recon[:n_res] / np.maximum(win_acc[:n_res], 1e-8))
    in_n = min(n_res // 8, int(sr * 0.0015))
    if in_n > 2:
        residual[:in_n] *= np.linspace(0.0, 1.0, in_n)
    fade_start = int(n_res * 0.55)
    fade_len = n_res - fade_start
    if fade_len > 4:
        residual[fade_start:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_len)))

    out = np.zeros(RESIDUAL_LEN, dtype=np.float32)
    out[:n_res] = residual.astype(np.float32)
    return out


def pick_layer_regions(regs: list[dict[str, Any]], vel_lo: float, vel_hi: float) -> list[dict[str, Any]]:
    hits = [r for r in regs if vel_lo <= r["vel_mid"] <= vel_hi]
    hits.sort(key=lambda r: (r["seq_pos"], r["lorand"], r["path"]))
    return hits


def analyze_single_note_worker(task: dict[str, Any]) -> dict[str, Any]:
    """Tek bir MIDI notasının Close + Ambient + PedalOn kayıtlarını paralel işler."""
    note = int(task["note"])
    close_off = task["close_off"]
    amb_off = task["ambient_off"]
    close_on = task["close_on"]
    amb_mix = float(task["ambient_mix"])

    loud_c = pick_layer_regions(close_off, 80.0, 127.0) or close_off
    f0_list, b_list, t60_list = [], [], []
    for r in loud_c[:3]:
        mono, sr, _ = read_mono_onset(r["path"], r["offset"], max_sec=6.0)
        f0_e, b_e, cnt, r_c = estimate_f0_and_B(mono, sr, note, r["tune_cents"])
        if cnt >= 3 and r_c <= 10.0:
            f0_list.append(f0_e)
            if cnt >= 5 and r_c <= 6.0 and b_e >= 5e-5:
                b_list.append(b_e)
        _, t_late = estimate_late_t60(mono, sr, note)
        t60_list.append(t_late)

    f_et = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
    f0_use = float(np.median(f0_list)) if f0_list else f_et
    cents_meas = 1200.0 * math.log2(f0_use / f_et)
    b_fallback = (
        0.000314 * math.exp((note - 60.0) / 11.34)
        if note >= 48
        else (0.000125 + 0.00020 * (((48.0 - note) / 27.0) ** 2.4))
    )
    b_use = float(np.median(b_list)) if b_list else b_fallback
    t60_use = float(np.median(t60_list)) if t60_list else 8.0

    layer_rms_dbs = []
    for r in close_off:
        if r["seq_pos"] != 1:
            continue
        _, _, rms_v = read_mono_onset(r["path"], r["offset"], max_sec=0.4)
        layer_rms_dbs.append(20.0 * math.log10(rms_v) + float(r["volume_db"]))
    mean_rms_db = float(np.median(layer_rms_dbs)) if layer_rms_dbs else -30.0

    def build_dynamic_layer(c_regs: list[dict[str, Any]], a_regs: list[dict[str, Any]], weights: list[float]) -> tuple[np.ndarray, np.ndarray]:
        env_acc = np.zeros((MAX_PARTIALS, NUM_ENV_FRAMES), dtype=np.float64)
        res_acc = np.zeros(RESIDUAL_LEN, dtype=np.float64)
        w_sum = 0.0
        for idx, r in enumerate(c_regs):
            w = weights[idx] if idx < len(weights) else 1.0
            mono_c, sr_c, rms_c = read_mono_onset(r["path"], r["offset"], max_sec=5.0)
            mono_norm = mono_c * (1.0 / max(rms_c, 1e-6))
            env_c = extract_partial_envelopes(mono_norm, sr_c, f0_use, b_use, MAX_PARTIALS)
            res_c = extract_attack_residual(mono_norm, sr_c, f0_use, b_use)
            if amb_mix > 0.01 and a_regs:
                best_a = min(a_regs, key=lambda x: abs(x["vel_mid"] - r["vel_mid"]))
                mono_a, sr_a, rms_a = read_mono_onset(best_a["path"], best_a["offset"], max_sec=5.0)
                env_a = extract_partial_envelopes(mono_a / max(rms_a, 1e-6), sr_a, f0_use, b_use, MAX_PARTIALS)
                env_blend = np.sqrt((1.0 - amb_mix) * (env_c ** 2) + amb_mix * (env_a ** 2))
            else:
                env_blend = env_c
            env_acc += w * env_blend
            res_acc += w * res_c
            w_sum += w
        if w_sum > 0.0:
            env_acc /= w_sum
            res_acc /= w_sum
        return env_acc.astype(np.float32), res_acc.astype(np.float32)

    c_piano = pick_layer_regions(close_off, 34.0, 64.0)[:2]
    c_pp = pick_layer_regions(close_off, 0.0, 33.0)[:1]
    soft_c = c_piano + c_pp or close_off[:1]
    soft_w = ([0.36] * len(c_piano)) + ([0.28] * len(c_pp)) if (c_piano or c_pp) else [1.0]
    env_soft, res_soft = build_dynamic_layer(soft_c, pick_layer_regions(amb_off, 20.0, 65.0)[:1], soft_w)

    c_ff = pick_layer_regions(close_off, 102.0, 127.0)[:2]
    c_mf = pick_layer_regions(close_off, 81.0, 101.0)[:1]
    hard_c = c_ff + c_mf or close_off[-1:]
    hard_w = ([0.36] * len(c_ff)) + ([0.28] * len(c_mf)) if (c_ff or c_mf) else [1.0]
    env_hard, res_hard = build_dynamic_layer(hard_c, pick_layer_regions(amb_off, 80.0, 127.0)[:1], hard_w)

    pedal_boost = None
    if close_on and note in (28, 36, 48, 55, 60, 67, 72, 79):
        c_on_ff = pick_layer_regions(close_on, 80.0, 127.0)[:1]
        c_off_ff = pick_layer_regions(close_off, 80.0, 127.0)[:1]
        if c_on_ff and c_off_ff:
            m_on, sr_on, _ = read_mono_onset(c_on_ff[0]["path"], c_on_ff[0]["offset"], max_sec=3.5)
            m_off, sr_off, _ = read_mono_onset(c_off_ff[0]["path"], c_off_ff[0]["offset"], max_sec=3.5)
            e_on = float(np.sqrt(np.mean(m_on[int(sr_on * 0.5):int(sr_on * 2.5)] ** 2)) / (np.sqrt(np.mean(m_on[:int(sr_on * 0.2)] ** 2)) + 1e-8))
            e_off = float(np.sqrt(np.mean(m_off[int(sr_off * 0.5):int(sr_off * 2.5)] ** 2)) / (np.sqrt(np.mean(m_off[:int(sr_off * 0.2)] ** 2)) + 1e-8))
            pedal_boost = float(np.clip(e_on / max(e_off, 1e-5), 0.9, 2.2))

    amb_t60 = None
    if amb_off and note in (48, 55, 60, 67, 72):
        a_f = pick_layer_regions(amb_off, 80.0, 127.0)[:1]
        if a_f:
            ma, sra, _ = read_mono_onset(a_f[0]["path"], a_f[0]["offset"], max_sec=5.5)
            _, amb_t60 = estimate_late_t60(ma, sra, note)

    return {
        "note": note, "cents": cents_meas, "B": b_use, "B_valid": len(b_list) > 0,
        "t60": t60_use, "rms_db": mean_rms_db, "env_soft": env_soft, "env_hard": env_hard,
        "res_soft": res_soft, "res_hard": res_hard, "pedal_boost": pedal_boost, "amb_t60": amb_t60,
    }

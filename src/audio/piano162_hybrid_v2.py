#!/usr/bin/env python3
"""
Piano in 162 (Steinway Model B) — V2 Hibrit Fiziksel-Spektral Sentez Motoru ve Derleyici.

Bu modül, mevcut slider ayarlarını değiştirmek yerine sentezleyicinin ses üretim
çekirdeğini gerçek Steinway Model B akustik verileriyle hibrit hale getirir:

1. Zamana Bağlı 48 Kısmi Ton Zarfı (52 Zaman Dilimi, 0..4.5 sn):
   Her notada her harmoniğin kendi atak yükselişini, vuruşunu (beating) ve
   çift aşamalı sönümlemesini doğrudan Close + Ambient FLAC kayıtlarından ölçer.
2. Gerçek 120 ms Çekiç / Ahşap Atak Dokusu (SMS Sinusoidal Subtraction):
   İlk 120 ms'deki armonik tel sesini en küçük kareler yöntemiyle çıkarıp geriye kalan
   gerçek Steinway keçe darbesi, köprü vuruşu ve dubleks tınısını saklar.
3. Çift Ses Tahtası Filtresinin Kaldırılması:
   Ölçülen zarflar ve atak dokusu gerçek Steinway ses tahtası rengini zaten taşıdığı
   için sentetik dikdörtgen plaka filtresi (soundboard_ir_fft) devre dışı bırakılır.
4. Gerçek 5 Katmanlı Dinamik Tepki + PedalOn Sempatik Rezonans Kalibrasyonu:
   Yumuşak (pp) ve sert (ff) tablolar arasındaki geçiş, dinamik alçak geçiren filtre
   ve PedalOn sempatik rezonans kazancı doğrudan gerçek kayıtlardan kalibre edilir.

Gereksinimler: Sadece Python standart kütüphanesi + numpy + soundfile.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
import json
import math
import os
import re
import sys
import time
from typing import Any, Optional

import numpy as np

try:
    import soundfile as sf
    HAS_SOUNDFILE = True
except ImportError:
    sf = None
    HAS_SOUNDFILE = False


DEFAULT_SFZ_DIR = "/home/yunus/Ivy Audio - Piano in 162 sfz"
NOTES_88 = list(range(21, 109))
MAX_PARTIALS = 48
RESIDUAL_SR = 44100
RESIDUAL_DUR_SEC = 0.12
RESIDUAL_LEN = int(RESIDUAL_SR * RESIDUAL_DUR_SEC)  # 5292 örnek (~120 ms)

# 0.005s .. 4.45s arası 52 noktalı log-benzeri zaman ızgarası (atakta sık, kuyrukta dengeli)
ENV_TIMES = np.unique(np.concatenate([
    np.linspace(0.005, 0.050, 10),
    np.linspace(0.065, 0.280, 10),
    np.linspace(0.340, 1.200, 14),
    np.linspace(1.350, 4.450, 18),
])).astype(np.float32)
NUM_ENV_FRAMES = len(ENV_TIMES)

HEADER_RE = re.compile(r"<(control|global|master|group|region|curve|effect|midi)>", re.IGNORECASE)
OPCODE_RE = re.compile(r"(?<!\S)([a-zA-Z][a-zA-Z0-9_]*)\s*=")
NOTE_BASE_SEMITONE = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _midi_name(n: int) -> str:
    return f"{NOTE_NAMES[n % 12]}{(n // 12) - 1}"


def _parse_sfz_note(val: Optional[str]) -> Optional[int]:
    if not val:
        return None
    s = val.strip().lower()
    try:
        n = int(s)
        return n if 0 <= n <= 127 else None
    except ValueError:
        pass
    m = re.match(r"^([a-g])([#b]?)(-?\d)$", s)
    if not m:
        return None
    letter, acc, oct_s = m.groups()
    semi = NOTE_BASE_SEMITONE[letter] + (1 if acc == "#" else (-1 if acc == "b" else 0))
    midi = (int(oct_s) + 1) * 12 + semi
    return midi if 0 <= midi <= 127 else None


def _parse_float(val: Optional[str], default: float = 0.0) -> float:
    try:
        return float(val.strip()) if val is not None else default
    except ValueError:
        return default


def _parse_int(val: Optional[str], default: int = 0) -> int:
    try:
        return int(float(val.strip())) if val is not None else default
    except ValueError:
        return default


# =============================================================================
# 1. SFZ İNDEKSLEYİCİ (CLOSE + AMBIENT + PEDAL_ON / PEDAL_OFF)
# =============================================================================


def _build_file_map(root_dir: str) -> tuple[list[str], dict[str, str], dict[str, list[str]]]:
    sfz_files: list[str] = []
    rel_map: dict[str, str] = {}
    base_map: dict[str, list[str]] = defaultdict(list)
    root_abs = os.path.abspath(root_dir)
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames.sort()
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root_abs).replace("\\", "/")
            rel_map[rel.lower()] = full
            base_map[fn.lower()].append(full)
            if fn.lower().endswith(".sfz"):
                sfz_files.append(full)
    return sfz_files, rel_map, base_map


def _resolve_sample(root_abs: str, sfz_dir: str, rel_map: dict[str, str], base_map: dict[str, list[str]], raw: str) -> Optional[str]:
    cleaned = raw.strip().strip('"').strip("'").replace("\\", "/")
    if not cleaned:
        return None
    cand = os.path.normpath(os.path.join(sfz_dir, cleaned))
    if os.path.isfile(cand):
        return cand
    try:
        rel_r = os.path.relpath(cand, root_abs).replace("\\", "/").lower()
        if rel_r in rel_map:
            return rel_map[rel_r]
    except ValueError:
        pass
    hit = rel_map.get(cleaned.lstrip("./").lower())
    if hit:
        return hit
    cands = base_map.get(os.path.basename(cleaned).lower(), [])
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        parts = set(p.lower() for p in cleaned.split("/") if p)
        return max(cands, key=lambda c: len(parts & set(c.replace("\\", "/").lower().split("/"))))
    return None


def _parse_sfz_regions(root_dir: str) -> list[dict[str, Any]]:
    root_abs = os.path.abspath(root_dir)
    sfz_files, rel_map, base_map = _build_file_map(root_abs)
    all_regs: list[dict[str, Any]] = []

    for sfz_path in sfz_files:
        try:
            with open(sfz_path, "r", encoding="utf-8", errors="replace") as f:
                raw = f.read()
        except OSError:
            continue
        raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
        text = "\n".join(line.split("//", 1)[0] for line in raw.splitlines())
        sfz_dir = os.path.dirname(sfz_path)
        sfz_name = os.path.basename(sfz_path).lower()

        default_path = ""
        g_ops: dict[str, str] = {}
        m_ops: dict[str, str] = {}
        grp_ops: dict[str, str] = {}

        parts = HEADER_RE.split(text)
        for i in range(1, len(parts), 2):
            hdr = parts[i].lower()
            body = parts[i + 1] if i + 1 < len(parts) else ""
            matches = list(OPCODE_RE.finditer(body))
            ops: dict[str, str] = {}
            for j, m in enumerate(matches):
                k = m.group(1).lower()
                v_end = matches[j + 1].start() if j + 1 < len(matches) else len(body)
                ops[k] = " ".join(body[m.end():v_end].strip().split())

            if hdr == "control" and "default_path" in ops:
                default_path = ops["default_path"].replace("\\", "/")
            elif hdr == "global":
                g_ops, m_ops, grp_ops = ops, {}, {}
            elif hdr == "master":
                m_ops, grp_ops = ops, {}
            elif hdr == "group":
                grp_ops = ops
            elif hdr == "region":
                merged = {}
                merged.update(g_ops)
                merged.update(m_ops)
                merged.update(grp_ops)
                merged.update(ops)
                s_raw = merged.get("sample", "")
                if not s_raw or s_raw.startswith("*"):
                    continue
                if merged.get("trigger", "attack").lower() != "attack":
                    continue
                comb = os.path.join(default_path, s_raw.replace("\\", "/")) if (default_path and not os.path.isabs(s_raw)) else s_raw.replace("\\", "/")
                path = _resolve_sample(root_abs, sfz_dir, rel_map, base_map, comb) or _resolve_sample(root_abs, sfz_dir, rel_map, base_map, s_raw)
                if not path:
                    continue

                note = _parse_sfz_note(merged.get("pitch_keycenter")) or _parse_sfz_note(merged.get("key")) or _parse_sfz_note(merged.get("lokey"))
                if note is None or not (21 <= note <= 108):
                    continue
                lovel = _parse_int(merged.get("lovel"), 0)
                hivel = _parse_int(merged.get("hivel"), 127)
                rel_s = os.path.relpath(path, root_abs).replace("\\", "/").lower()
                tag_str = f"{sfz_name} {merged.get('group_label', '').lower()} {rel_s}"
                mic = "close" if "close" in tag_str else ("ambient" if ("ambient" in tag_str or "room" in tag_str) else "other")

                locc64 = merged.get("locc64") or merged.get("lo_cc64")
                hicc64 = merged.get("hicc64") or merged.get("hi_cc64")
                if locc64 is not None and _parse_int(locc64, 0) >= 64:
                    pedal = "pedal_on"
                elif hicc64 is not None and _parse_int(hicc64, 127) <= 63:
                    pedal = "pedal_off"
                elif "pedalon" in tag_str or "pedal_on" in tag_str:
                    pedal = "pedal_on"
                else:
                    pedal = "pedal_off"

                all_regs.append({
                    "note": note,
                    "path": path,
                    "mic": mic,
                    "pedal": pedal,
                    "lovel": lovel,
                    "hivel": hivel,
                    "vel_mid": 0.5 * (lovel + hivel),
                    "tune_cents": _parse_float(merged.get("tune"), 0.0),
                    "volume_db": _parse_float(merged.get("volume"), 0.0),
                    "offset": _parse_int(merged.get("offset"), 0),
                    "seq_pos": _parse_int(merged.get("seq_position"), 1),
                    "lorand": _parse_float(merged.get("lorand"), 0.0),
                })
    return all_regs


# =============================================================================
# 2. ÇEKİRDEK DSP ÖLÇÜM VE SMS (SİNÜZOİDAL + ARTIK ATAK) AYRIŞTIRMA
# =============================================================================


def _resample_fft(sig: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr or len(sig) == 0:
        return np.asarray(sig, dtype=np.float32)
    n_src = len(sig)
    n_dst = max(1, int(round(n_src * (float(dst_sr) / float(src_sr)))))
    spec = np.fft.rfft(sig.astype(np.float64))
    out_spec = np.zeros(n_dst // 2 + 1, dtype=np.complex128)
    m = min(len(spec), len(out_spec))
    out_spec[:m] = spec[:m]
    out = np.fft.irfft(out_spec, n=n_dst) * (float(n_dst) / float(n_src))
    return out.astype(np.float32)


def _highpass_fft(sig: np.ndarray, sr: int, cutoff_hz: float = 28.0) -> np.ndarray:
    n = len(sig)
    if n < 64:
        return sig.astype(np.float32)
    n_fft = 1 << int(math.ceil(math.log2(n * 2)))
    spec = np.fft.rfft(sig.astype(np.float64), n=n_fft)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    # 2. derece yumuşak yüksek geçiren geçiş (DC ve oda uğultusu temizliği)
    gain = (freqs ** 2) / (freqs ** 2 + cutoff_hz ** 2 + 1e-12)
    gain[0] = 0.0
    out = np.fft.irfft(spec * gain, n=n_fft)[:n]
    return out.astype(np.float32)


def _find_onset(mono: np.ndarray, sr: int) -> int:
    abs_s = np.abs(mono)
    pk = float(np.max(abs_s))
    if pk < 1e-6:
        return 0
    thr = pk * (10.0 ** (-38.0 / 20.0))
    above = np.flatnonzero(abs_s >= thr)
    if above.size == 0:
        return 0
    return max(0, int(above[0]) - int(sr * 0.002))


def _read_mono_onset(path: str, offset: int = 0, max_sec: float = 6.2) -> tuple[np.ndarray, int, float]:
    with sf.SoundFile(path) as f:
        sr = f.samplerate
        total = len(f)
        if 0 < offset < total:
            f.seek(offset)
        n_read = min(total - max(0, offset), int(sr * max_sec))
        data = f.read(frames=n_read, dtype="float32", always_2d=True)
    mono = (0.5 * (data[:, 0] + data[:, 1])) if data.shape[1] >= 2 else data[:, 0]
    onset = _find_onset(mono, sr)
    mono = mono[onset:]
    if sr != RESIDUAL_SR:
        mono = _resample_fft(mono, sr, RESIDUAL_SR)
        sr = RESIDUAL_SR
    r0, r1 = int(sr * 0.015), min(len(mono), int(sr * 0.25))
    rms = float(np.sqrt(np.mean(mono[r0:r1] ** 2))) + 1e-9 if r1 > r0 else 1e-9
    return mono, sr, rms


def _parabolic_peak(mag_db: np.ndarray, idx: int) -> tuple[float, float]:
    if idx <= 0 or idx >= len(mag_db) - 1:
        return float(idx), float(mag_db[idx])
    y0, y1, y2 = float(mag_db[idx - 1]), float(mag_db[idx]), float(mag_db[idx + 1])
    denom = y0 - 2.0 * y1 + y2
    if abs(denom) < 1e-12:
        return float(idx), y1
    d = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))
    return float(idx) + d, float(y1 - 0.25 * (y0 - y2) * d)


def _estimate_f0_and_B(mono: np.ndarray, sr: int, note: int, tune_cents: float = 0.0) -> tuple[float, float, int, float]:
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
        idx = lo_b + int(np.argmax(sl))
        pk_b, pk_db = _parabolic_peak(mag_db, idx)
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
    ws /= (np.sum(ws) + 1e-12)

    def eval_b(b_v: float, ka: np.ndarray, fa: np.ndarray, wa: np.ndarray):
        den = ka * np.sqrt(1.0 + b_v * (ka * ka - 1.0))
        f0_e = float(np.sum(wa * (fa / den)))
        ce = 1200.0 * np.log2(np.maximum(fa, 1e-6) / np.maximum(f0_e * den, 1e-6))
        ae = np.abs(ce)
        hub = np.where(ae <= 8.0, 0.5 * ae * ae, 8.0 * (ae - 4.0))
        return f0_e, float(np.sum(wa * hub)), ce

    def solve(ka: np.ndarray, fa: np.ndarray, wa: np.ndarray):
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


def _estimate_late_t60(mono: np.ndarray, sr: int, note: int) -> tuple[float, float]:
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
    pk = float(np.max(db_arr[:min(8, len(db_arr))]))
    floor = pk - 48.0

    def fit(t0: float, t1: float) -> Optional[float]:
        m = (t_arr >= t0) & (t_arr <= t1) & (db_arr >= floor)
        if int(np.sum(m)) < 4:
            return None
        sl, _ = np.polyfit(t_arr[m], db_arr[m], 1)
        if sl >= -0.35:
            return None
        return float(np.clip(-60.0 / sl, 0.25, 42.0))

    t_early = fit(0.06, 1.1) or 2.0
    t_late = fit(1.1, float(t_arr[-1]))
    if note >= 88:
        t_use = min(t_late, t_early * 1.5) if (t_late is not None and t_late < 18.0) else (t_early * 1.3)
    else:
        t_use = t_late if t_late is not None else (t_early * 1.8)
    return float(np.clip(t_early, 0.25, 30.0)), float(np.clip(t_use, 0.45, 36.0))


def _extract_partial_envelopes(
    mono: np.ndarray,
    sr: int,
    f0: float,
    B: float,
    max_k: int = MAX_PARTIALS,
) -> np.ndarray:
    """
    Her kısmi tonun 52 zaman dilimindeki gerçek genlik zarfını (MAX_PARTIALS, NUM_ENV_FRAMES)
    Parseval-doğru STFT dar bant enerji integrasyonu + yerel dip gürültüsü temizliğiyle çıkarır.
    """
    nyq = sr * 0.44
    ks = np.arange(1, max_k + 1, dtype=np.float64)
    fks = ks * f0 * np.sqrt(1.0 + B * (ks * ks - 1.0))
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
        s0 = max(0, c_idx - half_n)
        s1 = min(len(mono), c_idx + half_n)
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

            # Yerel gürültü tabanı tahmini (ana lobun hemen yanındaki komşu bin'lerin medyanı)
            n_bins = hi - lo + 1
            side_lo = max(1, lo - max(3, n_bins))
            side_hi = min(len(mag2) - 1, hi + max(3, n_bins))
            side_vals = np.concatenate([mag2[side_lo:lo], mag2[hi + 1:side_hi + 1]])
            if side_vals.size >= 4:
                noise_e = float(np.median(side_vals)) * n_bins * 1.8
                e_clean = max(0.0, e_band - noise_e)
            else:
                e_clean = e_band
            amps[idx_k, ti] = float(math.sqrt(e_clean / norm_denom))

    # Genel nota tepe değerinin -54 dB altındaki dip gürültüsünü temizle
    pk_all = float(np.max(amps))
    if pk_all > 1e-7:
        gate = pk_all * (10.0 ** (-54.0 / 20.0))
        amps[amps < gate] = 0.0
    return amps


def _extract_attack_residual(mono: np.ndarray, sr: int, f0: float, B: float) -> np.ndarray:
    """
    İlk 120 ms içindeki armonik sinüzoidal bileşeni en küçük kareler (WLS) ile çıkarıp
    gerçek Steinway çekiç darbesi + köprü ahşap vuruşu + dubleks geçişini izole eder.
    """
    n_res = min(len(mono), RESIDUAL_LEN)
    if n_res < 256:
        return np.zeros(RESIDUAL_LEN, dtype=np.float32)

    seg_all = _highpass_fft(mono[:n_res], sr, cutoff_hz=32.0).astype(np.float64)
    nyq = sr * 0.44
    ks = np.arange(1, 45, dtype=np.float64)
    fks = ks * f0 * np.sqrt(1.0 + B * (ks * ks - 1.0))
    fks = fks[fks < nyq]
    if len(fks) == 0:
        out = np.zeros(RESIDUAL_LEN, dtype=np.float32)
        out[:n_res] = seg_all.astype(np.float32)
        return out

    frame_len = int(sr * max(0.022, min(0.056, 2.0 / max(f0, 26.0))))
    frame_len = (frame_len // 2) * 2
    hop = max(64, frame_len // 4)
    win = np.hanning(frame_len)
    t_f = np.arange(frame_len, dtype=np.float64) / sr

    max_cols = min(len(fks), max(6, frame_len // 14))
    fks_use = fks[:max_cols]
    arg = 2.0 * np.pi * np.outer(t_f, fks_use)
    B_mat = np.hstack([np.cos(arg), np.sin(arg)])
    w_sqrt = np.sqrt(win)[:, None]
    Bw = B_mat * w_sqrt
    gram = Bw.T @ Bw + 2e-4 * np.eye(Bw.shape[1])
    pinv_w = np.linalg.solve(gram, Bw.T)

    harm_recon = np.zeros(n_res + frame_len, dtype=np.float64)
    win_acc = np.zeros(n_res + frame_len, dtype=np.float64)
    padded = np.pad(seg_all, (0, frame_len), mode="constant")

    for pos in range(0, n_res, hop):
        chunk = padded[pos:pos + frame_len]
        coeffs = pinv_w @ (chunk * w_sqrt[:, 0])
        harm_recon[pos:pos + frame_len] += (B_mat @ coeffs) * win
        win_acc[pos:pos + frame_len] += win

    harm_est = harm_recon[:n_res] / np.maximum(win_acc[:n_res], 1e-8)
    residual = seg_all - harm_est

    # İlk 1.5 ms yumuşak giriş + son %45'te pürüzsüz kosinüs sönümleme (sıfır tıkırtı)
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


# =============================================================================
# 3. ÇOK ÇEKİRDEKLİ NOTA ANALİZ İŞÇİSİ (88 TUŞ PARALEL İŞLEME)
# =============================================================================


def _pick_layer_regions(regs: list[dict[str, Any]], vel_lo: float, vel_hi: float) -> list[dict[str, Any]]:
    hits = [r for r in regs if vel_lo <= r["vel_mid"] <= vel_hi]
    hits.sort(key=lambda r: (r["seq_pos"], r["lorand"], r["path"]))
    return hits


def _analyze_single_note_worker(task: dict[str, Any]) -> dict[str, Any]:
    """Tek bir MIDI notasının Close + Ambient + PedalOn kayıtlarını paralel işler."""
    note = int(task["note"])
    close_off = task["close_off"]
    amb_off = task["ambient_off"]
    close_on = task["close_on"]
    amb_mix = float(task["ambient_mix"])

    # 1. Temiz f0 ve B ölçümü (Forte ve MezzoForte Close kayıtlarından)
    loud_c = _pick_layer_regions(close_off, 80.0, 127.0) or close_off
    f0_list, b_list, rms_c_list, t60_list = [], [], [], []
    fit_partials_max = 0

    for r in loud_c[:3]:
        mono, sr, _ = _read_mono_onset(r["path"], r["offset"], max_sec=6.0)
        f0_e, b_e, cnt, r_c = _estimate_f0_and_B(mono, sr, note, r["tune_cents"])
        fit_partials_max = max(fit_partials_max, cnt)
        if cnt >= 3 and r_c <= 10.0:
            f0_list.append(f0_e)
            if cnt >= 5 and r_c <= 6.0 and b_e >= 5e-5:
                b_list.append(b_e)
        _, t_late = _estimate_late_t60(mono, sr, note)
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
    b_valid = len(b_list) > 0
    t60_use = float(np.median(t60_list)) if t60_list else 8.0

    # 2. 5 katman ses seviyesi dengesi (SFZ volume_db dahil)
    layer_rms_dbs: list[float] = []
    for r in close_off:
        if r["seq_pos"] != 1:
            continue
        _, _, rms_v = _read_mono_onset(r["path"], r["offset"], max_sec=0.4)
        layer_rms_dbs.append(20.0 * math.log10(rms_v) + float(r["volume_db"]))
    mean_rms_db = float(np.median(layer_rms_dbs)) if layer_rms_dbs else -30.0

    # 3. SOFT (pp/p) ve HARD (mf/ff) zarf + gerçek 120 ms atak artığı çıkarımı
    def build_dynamic_layer(c_regs: list[dict[str, Any]], a_regs: list[dict[str, Any]], weights: list[float]):
        env_acc = np.zeros((MAX_PARTIALS, NUM_ENV_FRAMES), dtype=np.float64)
        res_acc = np.zeros(RESIDUAL_LEN, dtype=np.float64)
        w_sum = 0.0
        for idx, r in enumerate(c_regs):
            w = weights[idx] if idx < len(weights) else 1.0
            mono_c, sr_c, rms_c = _read_mono_onset(r["path"], r["offset"], max_sec=5.0)
            # Ham sinyali normalize etmeden önce gövde RMS'e göre standart ölçeğe al
            scale_c = 1.0 / max(rms_c, 1e-6)
            mono_norm = mono_c * scale_c
            env_c = _extract_partial_envelopes(mono_norm, sr_c, f0_use, b_use, MAX_PARTIALS)
            res_c = _extract_attack_residual(mono_norm, sr_c, f0_use, b_use)

            # Aynı katmandan Ambient varsa faz-bağımsız genlik harmanlaması yap
            if amb_mix > 0.01 and a_regs:
                # En yakın velocity'deki Ambient kaydını seç
                best_a = min(a_regs, key=lambda x: abs(x["vel_mid"] - r["vel_mid"]))
                mono_a, sr_a, rms_a = _read_mono_onset(best_a["path"], best_a["offset"], max_sec=5.0)
                env_a = _extract_partial_envelopes(mono_a / max(rms_a, 1e-6), sr_a, f0_use, b_use, MAX_PARTIALS)
                # Enerji-korumalı genlik harmanlaması (sıfır tarak filtresi!)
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

    # Soft: Piano (34-64) ağırlıklı (%72) + Pianissimo (0-33) (%28) -> yüksek SNR + kadife keçe
    c_piano = _pick_layer_regions(close_off, 34.0, 64.0)[:2]
    c_pp = _pick_layer_regions(close_off, 0.0, 33.0)[:1]
    soft_c = c_piano + c_pp
    soft_w = ([0.36] * len(c_piano)) + ([0.28] * len(c_pp))
    if not soft_c:
        soft_c, soft_w = close_off[:1], [1.0]
    a_soft = _pick_layer_regions(amb_off, 20.0, 65.0)[:1]
    env_soft, res_soft = build_dynamic_layer(soft_c, a_soft, soft_w)

    # Hard: Forte (102-127) ağırlıklı (%72) + MezzoForte (81-101) (%28)
    c_ff = _pick_layer_regions(close_off, 102.0, 127.0)[:2]
    c_mf = _pick_layer_regions(close_off, 81.0, 101.0)[:1]
    hard_c = c_ff + c_mf
    hard_w = ([0.36] * len(c_ff)) + ([0.28] * len(c_mf))
    if not hard_c:
        hard_c, hard_w = close_off[-1:], [1.0]
    a_hard = _pick_layer_regions(amb_off, 80.0, 127.0)[:1]
    env_hard, res_hard = build_dynamic_layer(hard_c, a_hard, hard_w)

    # 4. PedalOn sempatik rezonans enerji oranı (seçili çapa notalarda)
    pedal_boost = None
    if close_on and note in (28, 36, 48, 55, 60, 67, 72, 79):
        c_on_ff = _pick_layer_regions(close_on, 80.0, 127.0)[:1]
        c_off_ff = _pick_layer_regions(close_off, 80.0, 127.0)[:1]
        if c_on_ff and c_off_ff:
            m_on, sr_on, _ = _read_mono_onset(c_on_ff[0]["path"], c_on_ff[0]["offset"], max_sec=3.5)
            m_off, sr_off, _ = _read_mono_onset(c_off_ff[0]["path"], c_off_ff[0]["offset"], max_sec=3.5)
            # 0.5s .. 2.5s arası kuyruk / atak RMS oranı karşılaştırması
            e_on = float(np.sqrt(np.mean(m_on[int(sr_on*0.5):int(sr_on*2.5)]**2)) / (np.sqrt(np.mean(m_on[:int(sr_on*0.2)]**2)) + 1e-8))
            e_off = float(np.sqrt(np.mean(m_off[int(sr_off*0.5):int(sr_off*2.5)]**2)) / (np.sqrt(np.mean(m_off[:int(sr_off*0.2)]**2)) + 1e-8))
            pedal_boost = float(np.clip(e_on / max(e_off, 1e-5), 0.9, 2.2))

    # 5. Ambient RT60 tahmini (seçili orta notalarda)
    amb_t60 = None
    if amb_off and note in (48, 55, 60, 67, 72):
        a_f = _pick_layer_regions(amb_off, 80.0, 127.0)[:1]
        if a_f:
            ma, sra, _ = _read_mono_onset(a_f[0]["path"], a_f[0]["offset"], max_sec=5.5)
            _, amb_t60 = _estimate_late_t60(ma, sra, note)

    return {
        "note": note,
        "cents": cents_meas,
        "B": b_use,
        "B_valid": b_valid,
        "t60": t60_use,
        "rms_db": mean_rms_db,
        "env_soft": env_soft,
        "env_hard": env_hard,
        "res_soft": res_soft,
        "res_hard": res_hard,
        "pedal_boost": pedal_boost,
        "amb_t60": amb_t60,
    }


def _moving_median(arr: np.ndarray, half_win: int = 2) -> np.ndarray:
    n = len(arr)
    return np.array([float(np.median(arr[max(0, i - half_win):min(n, i + half_win + 1)])) for i in range(n)], dtype=np.float64)


def _gaussian_smooth(arr: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    if sigma <= 0.05 or len(arr) < 3:
        return arr.copy()
    r = max(1, int(math.ceil(sigma * 3.0)))
    x = np.arange(-r, r + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= np.sum(k)
    return np.convolve(np.pad(arr, r, mode="edge"), k, mode="valid")


def build_v2_hybrid_model(
    sfz_dir: str,
    out_npz_path: str,
    ambient_mix: float = 0.22,
    workers: Optional[int] = None,
) -> dict[str, Any]:
    """Tüm 88 tuşun Close + Ambient + PedalOn FLAC dosyalarından V2 hibrit model (.npz) derler."""
    if not HAS_SOUNDFILE:
        raise RuntimeError("'soundfile' kütüphanesi kurulu değil.")
    if not os.path.isdir(sfz_dir):
        raise FileNotFoundError(f"SFZ klasörü bulunamadı: {sfz_dir}")

    t0 = time.time()
    print(f"[V2 1/3] SFZ kayıtları indeksleniyor: {sfz_dir}")
    all_regs = _parse_sfz_regions(sfz_dir)
    if not all_regs:
        raise RuntimeError("SFZ klasöründe geçerli ses kaydı bulunamadı.")

    by_note_cat: dict[tuple[int, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in all_regs:
        by_note_cat[(r["note"], r["mic"], r["pedal"])].append(r)

    tasks = []
    for n in NOTES_88:
        c_off = by_note_cat.get((n, "close", "pedal_off"), []) or by_note_cat.get((n, "other", "pedal_off"), [])
        a_off = by_note_cat.get((n, "ambient", "pedal_off"), [])
        c_on = by_note_cat.get((n, "close", "pedal_on"), [])
        if c_off:
            tasks.append({
                "note": n,
                "close_off": c_off,
                "ambient_off": a_off,
                "close_on": c_on,
                "ambient_mix": float(np.clip(ambient_mix, 0.0, 0.6)),
            })

    n_workers = workers if (workers is not None and workers >= 1) else max(1, (os.cpu_count() or 2) - 1)
    n_workers = min(n_workers, len(tasks))
    print(f"[V2 2/3] {len(tasks)} tuş paralel analiz ediliyor ({n_workers} çekirdek, Ambient karışımı=%{int(ambient_mix*100)})...")

    results_by_note: dict[int, dict[str, Any]] = {}
    done = 0
    if n_workers == 1:
        for tsk in tasks:
            res = _analyze_single_note_worker(tsk)
            results_by_note[res["note"]] = res
            done += 1
            if done == 1 or done % 11 == 0 or done == len(tasks):
                print(f"         İlerleme: {done:2d}/{len(tasks)} ({done/len(tasks)*100:5.1f}%) - {_midi_name(res['note'])}")
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            futs = [pool.submit(_analyze_single_note_worker, tsk) for tsk in tasks]
            for fut in as_completed(futs):
                res = fut.result()
                results_by_note[res["note"]] = res
                done += 1
                if done == 1 or done % 11 == 0 or done == len(tasks):
                    print(f"         İlerleme: {done:2d}/{len(tasks)} ({done/len(tasks)*100:5.1f}%) - {_midi_name(res['note'])}")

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

    pedal_boosts, amb_t60s = [], []
    present_idx = []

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

    # Eksik tuş varsa enterpole et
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

    # Akort (stretch) yumuşatma
    c_smooth = _gaussian_smooth(_moving_median(cents_raw, 2), sigma=2.6)
    cents_cal = (c_smooth + np.clip(cents_raw - c_smooth, -7.0, 7.0) * 0.35).astype(np.float32)

    # İnharmonisite (B): 48..96 arası üstel yasayı öğren ve 97..108'e güvenle uzat
    fit_m = b_valid_mask & (notes_arr >= 48) & (notes_arr <= 96)
    if int(np.sum(fit_m)) >= 10:
        slope_b, inter_b = np.polyfit(notes_arr[fit_m], np.log(np.maximum(b_raw[fit_m], 1e-6)), 1)
    else:
        slope_b, inter_b = 1.0 / 11.34, math.log(0.000314) - (60.0 / 11.34)

    for i, n in enumerate(NOTES_88):
        b_ext = float(np.clip(math.exp(slope_b * n + inter_b), 0.00005, 0.024))
        if n >= 97 or not b_valid_mask[i]:
            if b_valid_mask[i] and abs(math.log(max(b_raw[i], 1e-6) / b_ext)) < 0.45:
                b_raw[i] = 0.5 * b_raw[i] + 0.5 * b_ext
            else:
                b_raw[i] = b_ext
    b_cal = np.clip(np.exp(_gaussian_smooth(_moving_median(np.log(np.maximum(b_raw, 1e-6)), 1), sigma=1.0)), 0.00005, 0.024).astype(np.float32)

    # T60 yumuşatma + üst tiz fiziksel sınırı
    for i, n in enumerate(NOTES_88):
        if n >= 96:
            t60_raw[i] = min(t60_raw[i], max(0.45, 2.8 * (0.86 ** (n - 96))))
    t60_cal = np.clip(_gaussian_smooth(_moving_median(t60_raw, 2), sigma=2.0), 0.45, 32.0).astype(np.float32)

    # 88 tuş gövde kazanç dengesi
    rms_sm = _gaussian_smooth(_moving_median(rms_raw, 2), sigma=3.0)
    ref_mid = float(np.median(rms_sm[(notes_arr >= 48) & (notes_arr <= 72)]))
    gain_db_cal = np.clip((rms_sm - ref_mid) * 0.50, -3.5, 3.5).astype(np.float32)

    # Komşu tuşlar arası hafif zarf yumuşatması (%75 özgün tuş + %25 komşu ortalaması -> sıfır mikrofonsal çukur)
    env_soft_sm = env_soft_all.copy()
    env_hard_sm = env_hard_all.copy()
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
        "presets": {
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
                    "eq_high_shelf_db": 4, "eq_high_shelf_hz": 7500,
                    "eq_lpf_hz": 18500,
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
                    "eq_high_shelf_db": -4, "eq_high_shelf_hz": 7200,
                    "eq_lpf_hz": 17500,
                    "comp_enable": 1, "comp_threshold_db": -20, "comp_ratio": 18,
                    "comp_attack_ms": 24, "comp_release_ms": 190,
                    "reverb_enable": 1, "reverb_room_size": 58, "reverb_damping": 46,
                    "reverb_wet_level": 28, "reverb_dry_level": 90, "reverb_width": 92,
                },
            },
        },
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


# =============================================================================
# 4. ÇALIŞMA ZAMANI V2 HİBRİT SENTEZ MOTORU (CustomSynthAudioDriver İÇİNE)
# =============================================================================


class Piano162HybridV2Engine:
    """
    piano162_v2_model.npz dosyasını yükleyip CustomSynthAudioDriver için
    tam hibrit SMS (48 zamana bağlı kısmi ton zarfı + 120ms gerçek Steinway atak artığı)
    dalga tabloları sentezler. Çalım anında C++ DSP motoruna sıfır ek CPU yükü bindirir.
    """

    def __init__(self, npz_path: str) -> None:
        self.npz_path = os.path.abspath(npz_path)
        with np.load(self.npz_path, allow_pickle=False) as d:
            self.meta: dict[str, Any] = json.loads(str(d["meta_json"]))
            self.env_times: np.ndarray = d["env_times"].astype(np.float32)
            self.cents: np.ndarray = d["cents"].astype(np.float32)
            self.B: np.ndarray = d["B"].astype(np.float32)
            self.t60: np.ndarray = d["t60"].astype(np.float32)
            self.gain_db: np.ndarray = d["gain_db"].astype(np.float32)
            self.env_soft: np.ndarray = d["env_soft"].astype(np.float32)
            self.env_hard: np.ndarray = d["env_hard"].astype(np.float32)
            self.res_soft_44k: np.ndarray = d["res_soft"].astype(np.float32)
            self.res_hard_44k: np.ndarray = d["res_hard"].astype(np.float32)

        self.residual_sr: int = int(self.meta.get("residual_sr", RESIDUAL_SR))
        self.sympathetic_scale: float = float(self.meta.get("sympathetic_scale", 1.35))
        self.presets: dict[str, Any] = dict(self.meta.get("presets") or {})
        self._resampled_cache: dict[int, tuple[np.ndarray, np.ndarray]] = {}

    @classmethod
    def load(cls, npz_path: str) -> Optional["Piano162HybridV2Engine"]:
        if not npz_path or not os.path.isfile(npz_path):
            return None
        try:
            return cls(npz_path)
        except Exception:
            return None

    def _get_residuals_for_sr(self, sr: int) -> tuple[np.ndarray, np.ndarray]:
        if sr == self.residual_sr:
            return self.res_soft_44k, self.res_hard_44k
        cached = self._resampled_cache.get(sr)
        if cached is not None:
            return cached
        n_dst = max(1, int(round(self.res_soft_44k.shape[1] * (float(sr) / float(self.residual_sr)))))
        rs = np.empty((88, n_dst), dtype=np.float32)
        rh = np.empty((88, n_dst), dtype=np.float32)
        for i in range(88):
            rs[i] = _resample_fft(self.res_soft_44k[i], self.residual_sr, sr)
            rh[i] = _resample_fft(self.res_hard_44k[i], self.residual_sr, sr)
        self._resampled_cache[sr] = (rs, rh)
        return rs, rh

    def _idx(self, note: int) -> int:
        return int(np.clip(note - 21, 0, 87))

    def get_note_gain_mul(self, note: int) -> float:
        db = float(self.gain_db[self._idx(note)])
        return float(10.0 ** (db / 20.0))

    def get_t60_sec(self, note: int, default_t60: float, sustain_setting_norm: float) -> float:
        base_t60 = float(self.t60[self._idx(note)])
        scale = float(np.clip(max(0.15, sustain_setting_norm) / 0.82, 0.25, 2.2))
        return float(np.clip(base_t60 * scale, 0.35, 38.0))

    def compute_velocity_and_filter(
        self,
        note: int,
        vel_norm: float,
        sr: int,
        bright_param: float,
    ) -> tuple[float, float, float, float, float]:
        """
        Gerçek Piano in 162 dinamik tepkisine göre soft/hard harmanlama ve
        Forte harmoniklerini boğmayan açık dinamik alçak geçiren filtre parametreleri.
        """
        v = float(np.clip(vel_norm, 0.01, 1.0))
        # pp'de tamamen gerçek soft Steinway tablosu; mf/ff'de gerçek hard Steinway tablosu hakim
        w_soft = float(max(0.04, (1.0 - (v ** 1.35)) * 1.05))
        w_hard = float(min(1.45, 1.38 * (v ** 1.85)))

        f0_est = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
        t_boost = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))
        br_fac = float(np.clip(0.55 + 0.70 * bright_param, 0.15, 2.8))

        # Gerçek Forte harmoniklerinin (ve 120ms atak artığının) boğulmaması için geniş açılım
        fc_steady = float(np.clip(
            f0_est * (1.8 + (16.0 - 4.0 * t_boost) * (v ** 1.75) * br_fac) + 450.0 + 3800.0 * (v ** 1.85),
            380.0, sr * 0.45
        ))
        fc_strike = float(np.clip(fc_steady * (1.35 + 1.65 * (v ** 1.2)), 520.0, sr * 0.46))
        lp_base = float(1.0 - np.exp(-2.0 * np.pi * fc_steady / float(sr)))
        lp_init = float(1.0 - np.exp(-2.0 * np.pi * fc_strike / float(sr)))
        decay_s = max(0.075, 0.19 * (1.0 - 0.40 * t_boost))
        lp_dec = float(np.exp(-1.0 / (decay_s * sr)))
        return w_soft, w_hard, lp_base, lp_init, lp_dec

    def synthesize_string_pair(
        self,
        note: int,
        sr: int,
        string_len: int,
        env_step: int,
        t_uint32: np.ndarray,
        t_env: np.ndarray,
        sin_table: np.ndarray,
        acoustic_params: dict[str, Any],
    ) -> Optional[tuple[np.ndarray, np.ndarray, int, int]]:
        """
        Tek bir nota için tam V2 Hibrit (body_wave, bright_wave, loop_start, loop_end) üretir.
        Sentetik soundboard konvolüsyonu ve sentetik wood_thump yerine gerçek Steinway verisi kullanır.
        """
        idx = self._idx(note)
        p = acoustic_params
        bright_raw = float(p.get("brightness", 72)) / 100.0
        sub_raw = float(p.get("sub_bass_boost", 88)) / 100.0
        warmth_raw = float(p.get("low_mid_warmth", 65)) / 100.0
        treble_raw = float(p.get("high_treble_boost", 65)) / 100.0
        timbre_tilt = float(p.get("timbre_tilt", 50)) / 100.0
        inharm_raw = float(p.get("detune_width", 50)) / 100.0
        hammer_raw = float(p.get("hammer_click", 70)) / 100.0
        atk_ms = float(p.get("attack_ms", 2))

        # detune_width = 50 (0.50) nötr Steinway referansı
        detune_scale = float(np.clip(0.40 + 1.20 * max(0.0, inharm_raw), 0.15, 2.2))
        stretch_cents = float(self.cents[idx]) * detune_scale
        B = float(np.clip(float(self.B[idx]) * detune_scale, 0.0, 0.025))
        f0 = 440.0 * (2.0 ** ((note - 69.0) / 12.0)) * (2.0 ** (stretch_cents / 1200.0))

        nyq = sr * 0.45
        ks_full = np.arange(1, MAX_PARTIALS + 1, dtype=np.float32)
        fks_full = ks_full * f0 * np.sqrt(1.0 + B * (ks_full * ks_full - 1.0))
        valid = fks_full < nyq
        k_arr = ks_full[valid]
        fk_arr = fks_full[valid]
        num_p = len(k_arr)
        if num_p == 0:
            z = np.zeros(string_len, dtype=np.float32)
            return z, z, string_len - env_step * 4, string_len

        is_unlooped = (note >= 88)
        if is_unlooped:
            loop_start = string_len - env_step * 4
            loop_end = string_len
        else:
            loop_start = (int(sr * 2.35) // env_step) * env_step
            loop_len = max(env_step * 16, int(round(max(1, int(round(1.90 * f0))) * (sr / f0))))
            if loop_len > string_len - loop_start - int(sr * 0.18):
                loop_len = max(env_step * 8, ((string_len - loop_start - int(sr * 0.18)) // env_step) * env_step)
            loop_end = loop_start + loop_len

        # Döngülü notalarda 2.35 sn sonrasında zarfı pürüzsüz düzleştir (çift sönümleme ve loop sıçramasını önler!)
        if is_unlooped:
            t_query = t_env
        else:
            t_loop_s = loop_start / float(sr)
            t_query = np.where(t_env < t_loop_s, t_env, t_loop_s + 0.15 * np.tanh((t_env - t_loop_s) / 0.15)).astype(np.float32)

        # Kullanıcı slider'larının nötr (Close preset) etrafında canlı spektral eğim kontrolü
        d_br = bright_raw - 0.72
        d_tl = timbre_tilt - 0.50
        d_sub = (sub_raw - 0.82) * float(1.0 / (1.0 + np.exp((note - 45.0) / 5.0)))
        d_warm = (warmth_raw - 0.68) * float(np.exp(-0.5 * ((note - 56.0) / 14.0) ** 2))
        d_treb = (treble_raw - 0.64) * float(1.0 / (1.0 + np.exp((64.0 - note) / 7.0)))

        slope_exp = float(np.clip(-(d_br * 0.45 + d_tl * 0.55), -0.85, 1.15))
        tone_mul = (k_arr ** (-slope_exp)).astype(np.float32)
        if abs(d_sub) > 0.01:
            tone_mul *= np.exp(np.clip(d_sub * 0.45 * np.exp(-((k_arr - 2.5) / 2.2) ** 2), -0.8, 0.8)).astype(np.float32)
        if abs(d_warm) > 0.01:
            tone_mul *= np.exp(np.clip(d_warm * 0.35 * np.exp(-((k_arr - 2.0) / 2.0) ** 2), -0.8, 0.8)).astype(np.float32)
        if abs(d_treb) > 0.01:
            tone_mul *= np.exp(np.clip(d_treb * 0.35, -0.6, 0.6)).astype(np.float32)

        # 52 zaman dilimli gerçek Steinway zarflarını t_env'e enterpole et (t=0'da 0'dan başlar -> sıfır click)
        t_grid = np.concatenate([[0.0], self.env_times]).astype(np.float32)
        e_soft_raw = self.env_soft[idx, :num_p]
        e_hard_raw = self.env_hard[idx, :num_p]

        env_len = len(t_env)
        body_wave = np.zeros(string_len, dtype=np.float32)
        bright_wave = np.zeros(string_len, dtype=np.float32)
        body_2d = body_wave.reshape(env_len, env_step)
        bright_2d = bright_wave.reshape(env_len, env_step)

        fp_scale = (65536.0 * 65536.0) / float(sr)
        # Hafif gerçekçi atak perde esnemesi (telin ilk 20ms gerilim kayması)
        glide_u32 = (
            (0.0014 * np.exp(-(65.0 - min(65, note)) / 22.0) * fp_scale * f0)
            * (1.0 - np.exp(-np.arange(string_len, dtype=np.float32) / (sr * 0.020)))
        ).astype(np.uint32)

        if not is_unlooped:
            t_tail_u32 = np.arange(string_len - loop_start, dtype=np.uint32)
            loop_len = loop_end - loop_start

        # Kullanıcı detune_width > 50 yaptıkça hafif ekstra koro canlılığı
        extra_beat = max(0.0, (inharm_raw - 0.50) * 0.22)
        rng_n = np.random.default_rng(2026 + note * 53)

        for k_i in range(num_p):
            es_k = e_soft_raw[k_i]
            eh_k = e_hard_raw[k_i]
            if float(np.max(es_k)) < 1e-6 and float(np.max(eh_k)) < 1e-6:
                continue

            env_s = np.interp(t_query, t_grid, np.concatenate([[0.0], es_k])).astype(np.float32) * (tone_mul[k_i] ** 0.65)
            env_h = np.interp(t_query, t_grid, np.concatenate([[0.0], eh_k])).astype(np.float32) * tone_mul[k_i]

            if extra_beat > 0.005:
                bf = float(rng_n.uniform(0.35, 1.25))
                bmod = (1.0 - extra_beat * (1.0 - np.cos(2.0 * np.pi * bf * t_query))).astype(np.float32)
                env_s *= bmod
                env_h *= bmod

            k_val = int(k_arr[k_i])
            fk_val = float(fk_arr[k_i])
            phase_init = np.uint32(int((k_val * 0.618033988749895 * 65536.0) * 65536.0) & 0xFFFFFFFF)
            phase_acc = t_uint32 * np.uint32(int(round(fk_val * fp_scale)) & 0xFFFFFFFF) + phase_init + glide_u32 * np.uint32(k_val)

            if not is_unlooped:
                cyc = max(1, int(round(fk_val * (loop_len / float(sr)))))
                phase_acc[loop_start:] = phase_acc[loop_start] + t_tail_u32 * np.uint32(int(round((cyc * 65536.0 * 65536.0) / float(loop_len))) & 0xFFFFFFFF)

            carrier_2d = sin_table[(phase_acc >> np.uint32(16)) & np.uint32(0xFFFF)].reshape(env_len, env_step)
            body_2d += carrier_2d * env_s[:, None]
            bright_2d += carrier_2d * env_h[:, None]

        # Döngü geçişi (loop crossfade) veya tiz sönümleme
        if not is_unlooped:
            loop_len = loop_end - loop_start
            xf = min(int(sr * 0.12), loop_len // 4)
            if xf > 16:
                wf = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xf, dtype=np.float32)))).astype(np.float32)
                body_wave[loop_end - xf:loop_end] = body_wave[loop_end - xf:loop_end] * (1.0 - wf) + body_wave[loop_start - xf:loop_start] * wf
                bright_wave[loop_end - xf:loop_end] = bright_wave[loop_end - xf:loop_end] * (1.0 - wf) + bright_wave[loop_start - xf:loop_start] * wf
        else:
            fo = int(sr * 0.08)
            fade = np.linspace(1.0, 0.0, fo, dtype=np.float32)
            body_wave[-fo:] *= fade
            bright_wave[-fo:] *= fade

        # GERÇEK 120 ms STEINWAY ATAK ARTIĞI ENJEKSİYONU (hammer_click=70 -> 1.0x gerçek seviye)
        hammer_scale = float(np.clip(hammer_raw / 0.70, 0.0, 2.5))
        if hammer_scale > 0.01:
            rs_bank, rh_bank = self._get_residuals_for_sr(sr)
            rs_vec = rs_bank[idx]
            rh_vec = rh_bank[idx]
            n_r = min(string_len, len(rs_vec))
            body_wave[:n_r] += rs_vec[:n_r] * (hammer_scale * 0.92)
            bright_wave[:n_r] += rh_vec[:n_r] * (hammer_scale * 1.00)

        # Kullanıcı attack_ms > 4 ms yaparsa ek yumuşatma
        if atk_ms > 4.0:
            atk_n = min(string_len // 4, int(sr * ((atk_ms - 2.0) / 1000.0)))
            if atk_n > 8:
                ramp = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_n, dtype=np.float32)))).astype(np.float32)
                body_wave[:atk_n] *= ramp
                bright_wave[:atk_n] *= ramp

        # Algısal RMS kalibrasyonu (88 tuş boyunca pürüzsüz seviye + tepe kırpma koruması)
        s0, s1 = int(sr * 0.012), min(string_len, int(sr * 0.25))
        rms_b = float(np.sqrt(np.mean(body_wave[s0:s1] ** 2))) + 1e-6
        rms_br = float(np.sqrt(np.mean(bright_wave[s0:s1] ** 2))) + 1e-6
        pk_b = float(np.max(np.abs(body_wave))) + 1e-6
        pk_br = float(np.max(np.abs(bright_wave))) + 1e-6

        target_rms = 0.28
        g_b = min(1.02 / pk_b, target_rms / rms_b)
        g_br = min(1.05 / pk_br, target_rms / rms_br)
        body_wave = np.ascontiguousarray(body_wave * g_b, dtype=np.float32)
        bright_wave = np.ascontiguousarray(bright_wave * g_br, dtype=np.float32)
        return body_wave, bright_wave, loop_start, loop_end


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Piano in 162 SFZ dosyalarından V2 Hibrit Fiziksel-Spektral Model (.npz) derler."
    )
    parser.add_argument("--sfz-dir", default=DEFAULT_SFZ_DIR, help=f"SFZ klasör yolu (varsayılan: {DEFAULT_SFZ_DIR})")
    parser.add_argument("--out", default="data/piano162_v2_model.npz", help="Çıktı model dosyası yolu.")
    parser.add_argument("--ambient-mix", type=float, default=0.22, help="Ambient mikrofon genlik karışım oranı (0.0-0.6, varsayılan: 0.22).")
    parser.add_argument("--workers", type=int, default=None, help="Paralel CPU çekirdek sayısı (varsayılan: çekirdek-1).")
    args = parser.parse_args()

    build_v2_hybrid_model(args.sfz_dir, args.out, ambient_mix=args.ambient_mix, workers=args.workers)
    return 0


if __name__ == "__main__":
    sys.exit(main())

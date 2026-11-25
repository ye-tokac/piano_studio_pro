#!/usr/bin/env python3
"""bitKlavier Grand (.wav klasörü) veya SFZ kütüphanelerinden kompakt `.pspk` paketi derler."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
import io
import json
import os
import re
import sys
import time
from typing import Any, Optional
import zipfile

import numpy as np
import soundfile as sf

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT_PATH = os.path.join(BASE_DIR, "data", "piano_multisample_pack.pspk")

NOTE_BASE_SEMITONE: dict[str, int] = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
NOTE_NAMES: list[str] = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
AUDIO_EXTS: tuple[str, ...] = (".wav", ".flac", ".ogg", ".aif", ".aiff")

# bitKlavier Grand & genel adlandırma: A0v1.wav, C#4v12.wav, Db3_v08.wav, 60v5.wav
NOTE_VEL_RE = re.compile(
    r"(?:^|[_\-\s])([A-Ga-g][#bs]?)(-?\d)[_\-\s]*v(\d{1,3})(?:\D|$)"
)
MIDI_VEL_RE = re.compile(r"(?:^|[_\-\s])(\d{2,3})[_\-\s]*v(\d{1,3})(?:\D|$)")
SKIP_MECH_TOKENS: tuple[str, ...] = (
    "harm", "rel", "release", "ped", "pedal", "hammer", "key", "noise", "thump", "damp",
)
REL_NOTE_RE = re.compile(r"^rel(\d{1,2})$", re.IGNORECASE)
PEDAL_DOWN_RE = re.compile(r"^pedal?d(\d*)$", re.IGNORECASE)
PEDAL_UP_RE = re.compile(r"^pedal?u(\d*)$", re.IGNORECASE)

SFZ_HEADER_RE = re.compile(r"<(control|global|master|group|region|curve|effect|midi)>", re.IGNORECASE)
SFZ_OPCODE_RE = re.compile(r"(?<!\S)([a-zA-Z][a-zA-Z0-9_]*)\s*=")


def midi_name(note: int) -> str:
    return f"{NOTE_NAMES[note % 12]}{(note // 12) - 1}"


def parse_note_token(token: Optional[str]) -> Optional[int]:
    if not token:
        return None
    s = token.strip().lower()
    if s.lstrip("-").isdigit():
        num = int(s)
        return num if 0 <= num <= 127 else None
    m = re.match(r"^([a-g])([#bs]?)(-?\d)$", s)
    if not m:
        return None
    letter, acc, oct_s = m.groups()
    semi = NOTE_BASE_SEMITONE[letter] + (1 if acc in ("#", "s") else (-1 if acc == "b" else 0))
    midi = (int(oct_s) + 1) * 12 + semi
    return midi if 0 <= midi <= 127 else None


def parse_bitklavier_directory(root_dir: str) -> list[dict[str, Any]]:
    """bitKlavier Grand (veya benzeri nota+velocity WAV klasörü) örneklerini indeksler."""
    entries: list[dict[str, Any]] = []
    root_abs = os.path.abspath(root_dir)
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames.sort()
        for fn in sorted(filenames):
            low = fn.lower()
            if not low.endswith(AUDIO_EXTS):
                continue
            stem = os.path.splitext(low)[0]
            if any(tok in stem for tok in SKIP_MECH_TOKENS):
                continue
            m = NOTE_VEL_RE.search(os.path.splitext(fn)[0])
            note: Optional[int] = None
            vel_idx: Optional[int] = None
            if m:
                note = parse_note_token(f"{m.group(1)}{m.group(2)}")
                vel_idx = int(m.group(3))
            else:
                m2 = MIDI_VEL_RE.search(os.path.splitext(fn)[0])
                if m2:
                    note = int(m2.group(1))
                    vel_idx = int(m2.group(2))
            if note is None or vel_idx is None or not (21 <= note <= 108):
                continue
            entries.append({
                "note": note,
                "vel_rank": float(vel_idx),
                "path": os.path.join(dirpath, fn),
            })

    if not entries:
        return []
    max_rank = max(e["vel_rank"] for e in entries)
    min_rank = min(e["vel_rank"] for e in entries)
    span = max(1.0, max_rank - min_rank)
    for e in entries:
        # 1..16 -> 0.08..0.98 arası normalize velocity merkezi
        norm = (e["vel_rank"] - min_rank) / span
        e["vel_center"] = round(0.08 + 0.90 * norm, 4)
    return entries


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


def _resolve_sfz_sample(
    root_abs: str, sfz_dir: str, rel_map: dict[str, str], base_map: dict[str, list[str]], raw: str
) -> Optional[str]:
    cleaned = raw.strip().strip('"').strip("'").replace("\\", "/")
    if not cleaned:
        return None
    cand = os.path.normpath(os.path.join(sfz_dir, cleaned))
    if os.path.isfile(cand):
        return cand
    hit = rel_map.get(cleaned.lstrip("./").lower())
    if hit:
        return hit
    cands = base_map.get(os.path.basename(cleaned).lower(), [])
    return cands[0] if cands else None


def parse_sfz_directory(root_dir: str, sfz_filter: str = "") -> list[dict[str, Any]]:
    """Genel SFZ klasöründen nota/velocity bölgelerini ayrıştırır."""
    root_abs = os.path.abspath(root_dir)
    sfz_files, rel_map, base_map = _build_file_map(root_abs)
    if not sfz_files:
        return []
    filt_low = sfz_filter.strip().lower()
    if filt_low:
        sfz_files = [p for p in sfz_files if filt_low in os.path.basename(p).lower()]
    elif len(sfz_files) > 1:
        close_sfzs = [p for p in sfz_files if "close" in os.path.basename(p).lower()]
        if close_sfzs:
            sfz_files = close_sfzs
    if not sfz_files:
        return []

    best_by_key: dict[tuple[int, int, int], tuple[float, dict[str, Any]]] = {}
    for sfz_path in sfz_files:
        sfz_dir = os.path.dirname(sfz_path)
        with open(sfz_path, "r", encoding="utf-8", errors="ignore") as handle:
            text = handle.read()
        text = re.sub(r"//[^\n]*", "", text)
        global_ops: dict[str, str] = {}
        master_ops: dict[str, str] = {}
        group_ops: dict[str, str] = {}
        default_path = ""
        matches = list(SFZ_HEADER_RE.finditer(text))
        for idx, m in enumerate(matches):
            header = m.group(1).lower()
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            body = text[start:end]
            ops: dict[str, str] = {}
            op_matches = list(SFZ_OPCODE_RE.finditer(body))
            for oi, om in enumerate(op_matches):
                k = om.group(1).lower()
                v_start = om.end()
                v_end = op_matches[oi + 1].start() if oi + 1 < len(op_matches) else len(body)
                ops[k] = body[v_start:v_end].strip()
            if header == "control" and "default_path" in ops:
                default_path = ops["default_path"]
            elif header == "global":
                global_ops.update(ops)
            elif header == "master":
                master_ops = dict(ops)
                group_ops = {}
            elif header == "group":
                group_ops = dict(ops)
            elif header == "region":
                merged = {**global_ops, **master_ops, **group_ops, **ops}
                if merged.get("trigger", "attack").lower() not in ("attack", ""):
                    continue
                if "locc64" in merged and int(float(merged["locc64"])) >= 64:
                    continue
                sample_raw = merged.get("sample", "")
                if not sample_raw:
                    continue
                if default_path and not os.path.isabs(sample_raw):
                    sample_raw = os.path.join(default_path, sample_raw)
                resolved = _resolve_sfz_sample(root_abs, sfz_dir, rel_map, base_map, sample_raw)
                if not resolved:
                    continue
                note = (
                    parse_note_token(merged.get("pitch_keycenter"))
                    or parse_note_token(merged.get("key"))
                    or parse_note_token(merged.get("lokey"))
                )
                if note is None or not (21 <= note <= 108):
                    continue
                lovel = int(float(merged.get("lovel", "0")))
                hivel = int(float(merged.get("hivel", "127")))
                try:
                    lorand = float(merged.get("lorand", "0.0"))
                except ValueError:
                    lorand = 0.0
                try:
                    vol_db = float(merged.get("volume", "0"))
                except ValueError:
                    vol_db = 0.0
                rr_key = (note, lovel, hivel)
                existing = best_by_key.get(rr_key)
                if existing is not None and lorand >= existing[0]:
                    continue
                vel_center = max(0.05, min(1.0, ((lovel + hivel) * 0.5) / 127.0))
                best_by_key[rr_key] = (
                    lorand,
                    {
                        "note": note,
                        "vel_rank": vel_center,
                        "vel_center": round(vel_center, 4),
                        "path": resolved,
                        "gain_db": vol_db,
                    },
                )

    entries: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for _lorand, entry in best_by_key.values():
        key = (int(entry["note"]), str(entry["path"]))
        if key in seen:
            continue
        seen.add(key)
        entries.append(entry)
    return entries


def select_target_notes_and_layers(
    entries: list[dict[str, Any]],
    num_layers: int = 4,
    semitone_step: int = 3,
) -> list[dict[str, Any]]:
    """Kök notaları (minor-3rd veya mevcut nota aralığı) ve dengeli velocity katmanlarını seçer."""
    by_note: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for e in entries:
        by_note[int(e["note"])].append(e)

    avail_notes = sorted(by_note.keys())
    if not avail_notes:
        return []

    # Eğer kaynak zaten seyrekse (ör. bitKlavier Grand 30 kök nota), hepsini koru
    if len(avail_notes) <= 36 or semitone_step <= 1:
        chosen_notes = avail_notes
    else:
        chosen_notes = []
        last_n = -999
        for n in avail_notes:
            if n - last_n >= semitone_step or n == avail_notes[-1]:
                chosen_notes.append(n)
                last_n = n

    selected: list[dict[str, Any]] = []
    for n in chosen_notes:
        cands = sorted(by_note[n], key=lambda x: float(x["vel_center"]))
        if len(cands) <= num_layers:
            picked = cands
        else:
            # En yumuşak ve en sert katmanları dengeli temsil edecek eşit aralıklı seçim
            idxs = np.linspace(0, len(cands) - 1, num_layers)
            picked_indices = sorted({int(round(i)) for i in idxs})
            picked = [cands[i] for i in picked_indices]
        for layer_idx, item in enumerate(picked):
            norm_v = (
                0.5
                if len(picked) == 1
                else (0.14 + 0.80 * (layer_idx / float(len(picked) - 1)))
            )
            selected.append({
                "note": n,
                "layer_idx": layer_idx,
                "vel_center": round(norm_v, 4),
                "path": item["path"],
                "gain_db": float(item.get("gain_db", 0.0)),
            })
    return selected


def resample_stereo_fft(audio: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    """Stereo float32 dizisini FFT tabanlı bant-sınırlı yeniden örnekler."""
    if src_sr == dst_sr or len(audio) == 0:
        return audio.astype(np.float32, copy=False)
    n_src = audio.shape[0]
    n_dst = max(1, int(round(n_src * (float(dst_sr) / float(src_sr)))))
    out = np.empty((n_dst, 2), dtype=np.float32)
    scale = float(n_dst) / float(n_src)
    for ch in range(2):
        spec = np.fft.rfft(audio[:, ch].astype(np.float64))
        out_spec = np.zeros(n_dst // 2 + 1, dtype=np.complex128)
        m = min(len(spec), len(out_spec))
        out_spec[:m] = spec[:m]
        out[:, ch] = (np.fft.irfft(out_spec, n=n_dst) * scale).astype(np.float32)
    return out


def target_tail_seconds(midi_note: int, tail_scale: float = 1.0) -> float:
    """Nota bölgesine göre Steinway D uzun doğal piyano kuyruk süresi (saniye) döner."""
    if midi_note <= 40:
        base = 14.0
    elif midi_note <= 55:
        base = 11.5
    elif midi_note <= 72:
        base = 9.5
    elif midi_note <= 88:
        base = 6.5
    else:
        base = 3.8
    return max(1.0, base * float(tail_scale))


def _encode_stereo_bytes(
    stereo: np.ndarray,
    target_sr: int,
    codec: str = "vorbis",
    vorbis_quality: float = 0.9,
) -> tuple[bytes, str]:
    """Stereo float32 dizisini yüksek kaliteli OGG Vorbis veya kayıpsız FLAC baytlarına kodlar."""
    codec_low = codec.strip().lower()
    buf = io.BytesIO()
    if codec_low == "flac":
        sf.write(buf, stereo, target_sr, format="FLAC", subtype="PCM_16")
        return buf.getvalue(), ".flac"
    # libsndfile OGG/VORBIS compression_level Vorbis kalitesine göre terstir:
    # 0.0 -> q=1.0 (~500 kbps), 0.1 -> q=0.9 (~357 kbps), 1.0 -> q=0.0 (~80 kbps)
    comp_level = float(np.clip(1.0 - float(vorbis_quality), 0.0, 1.0))
    sf.write(buf, stereo, target_sr, format="OGG", subtype="VORBIS", compression_level=comp_level)
    return buf.getvalue(), ".ogg"


def process_clip_to_ogg_bytes(
    src_path: str,
    midi_note: int,
    target_sr: int = 44100,
    tail_scale: float = 1.0,
    codec: str = "vorbis",
    vorbis_quality: float = 0.9,
    gain_db: float = 0.0,
) -> bytes:
    """Tek bir WAV/FLAC/OGG örneğini temizler, kırpar ve Stereo OGG Vorbis/FLAC baytlarına dönüştürür."""
    data, sr = sf.read(src_path, dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        stereo = np.column_stack((data[:, 0], data[:, 0])).astype(np.float32)
    else:
        stereo = np.ascontiguousarray(data[:, :2], dtype=np.float32)

    # DC offset temizleme
    stereo -= np.mean(stereo, axis=0, keepdims=True)

    # Başlangıç sessizliğini -62 dBFS eşiğinden 3 ms önce kırp (çekiç atağını tam koru)
    mono_abs = np.max(np.abs(stereo), axis=1)
    peak = float(np.max(mono_abs)) if len(mono_abs) else 0.0
    if peak > 1e-6:
        thr = max(peak * 0.0008, 10.0 ** (-62.0 / 20.0))
        above = np.flatnonzero(mono_abs >= thr)
        if above.size > 0:
            start_idx = max(0, int(above[0]) - int(sr * 0.003))
            stereo = stereo[start_idx:]

    if sr != target_sr:
        stereo = resample_stereo_fft(stereo, sr, target_sr)

    max_samples = int(target_tail_seconds(midi_note, tail_scale) * target_sr)
    if len(stereo) > max_samples:
        stereo = stereo[:max_samples].copy()

    # Sondaki gereksiz tam sessizliği (-74 dBFS altı) kırp
    tail_thr = float(10.0 ** (-74.0 / 20.0))
    win = max(256, int(target_sr * 0.05))
    min_keep = min(len(stereo), int(target_sr * 0.6))
    end_idx = len(stereo)
    for pos in range(len(stereo), min_keep, -win):
        seg = stereo[max(0, pos - win):pos]
        if float(np.sqrt(np.mean(seg * seg))) >= tail_thr:
            end_idx = min(len(stereo), pos + win)
            break
    if end_idx < len(stereo):
        stereo = stereo[:end_idx].copy()

    # Yumuşak fade-in (0.8 ms) ve doğal kuyruk fade-out (450 ms)
    fade_in = min(len(stereo), max(8, int(target_sr * 0.0008)))
    if fade_in > 1:
        stereo[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)[:, None]

    fade_out = min(len(stereo) // 2, int(target_sr * 0.45))
    if fade_out > 1:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_out, dtype=np.float32)))
        stereo[-fade_out:] *= ramp[:, None]

    # SFZ volume kalibrasyonu (dB -> lineer kazanç) güvenli tavandan hemen önce uygulanır
    if abs(gain_db) > 1e-4:
        stereo *= float(10.0 ** (float(gain_db) / 20.0))

    # Güvenli tavan (klip önleme)
    max_val = float(np.max(np.abs(stereo))) if stereo.size else 0.0
    if max_val > 0.98:
        stereo *= 0.98 / max_val

    encoded, _ext = _encode_stereo_bytes(stereo, target_sr, codec=codec, vorbis_quality=vorbis_quality)
    return encoded


def find_bitklavier_mechanics(root_dir: str) -> dict[str, Any]:
    """bitKlavier Grand klasöründeki gerçek pedal (D/U) ve tuş bırakma (rel1..88) dosyalarını bulur."""
    pedal_down: list[str] = []
    pedal_up: list[str] = []
    key_release: dict[int, str] = {}
    root_abs = os.path.abspath(root_dir)
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames.sort()
        for fn in sorted(filenames):
            low = fn.lower()
            if not low.endswith(AUDIO_EXTS):
                continue
            stem = os.path.splitext(fn)[0]
            full = os.path.join(dirpath, fn)
            if PEDAL_DOWN_RE.match(stem):
                pedal_down.append(full)
            elif PEDAL_UP_RE.match(stem):
                pedal_up.append(full)
            elif m := REL_NOTE_RE.match(stem):
                idx = int(m.group(1))
                if 1 <= idx <= 88:
                    key_release[20 + idx] = full
    return {"pedal_down": pedal_down, "pedal_up": pedal_up, "key_release": key_release}


def process_mech_to_ogg_bytes(
    src_path: str,
    target_sr: int = 44100,
    max_sec: Optional[float] = None,
    codec: str = "vorbis",
    vorbis_quality: float = 0.9,
) -> bytes:
    """Mekanik kaydı (pedal / hammer release) doğal uzunluğunu bozmadan Stereo OGG Vorbis/FLAC'a kodlar."""
    data, sr = sf.read(src_path, dtype="float32", always_2d=True)
    stereo = (
        np.column_stack((data[:, 0], data[:, 0])).astype(np.float32)
        if data.shape[1] == 1
        else np.ascontiguousarray(data[:, :2], dtype=np.float32)
    )
    stereo -= np.mean(stereo, axis=0, keepdims=True)
    mono_abs = np.max(np.abs(stereo), axis=1)
    peak = float(np.max(mono_abs)) if len(mono_abs) else 0.0
    if peak > 1e-6:
        thr = max(peak * 0.001, 10.0 ** (-62.0 / 20.0))
        above = np.flatnonzero(mono_abs >= thr)
        if above.size > 0:
            stereo = stereo[max(0, int(above[0]) - int(sr * 0.003)):]
    if sr != target_sr:
        stereo = resample_stereo_fft(stereo, sr, target_sr)
    if max_sec is not None:
        max_samples = int(max_sec * target_sr)
        if len(stereo) > max_samples:
            stereo = stereo[:max_samples].copy()
    # Sadece sondaki tam sessizliği (-74 dBFS altı) temizle
    tail_thr = float(10.0 ** (-74.0 / 20.0))
    win = max(256, int(target_sr * 0.05))
    min_keep = min(len(stereo), int(target_sr * 0.35))
    end_idx = len(stereo)
    for pos in range(len(stereo), min_keep, -win):
        seg = stereo[max(0, pos - win):pos]
        if float(np.sqrt(np.mean(seg * seg))) >= tail_thr:
            end_idx = min(len(stereo), pos + win)
            break
    if end_idx < len(stereo):
        stereo = stereo[:end_idx].copy()
    fade_out = min(len(stereo) // 4, int(target_sr * 0.12))
    if fade_out > 1:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_out, dtype=np.float32)))
        stereo[-fade_out:] *= ramp[:, None]
    encoded, _ext = _encode_stereo_bytes(stereo, target_sr, codec=codec, vorbis_quality=vorbis_quality)
    return encoded


def build_sample_pack(
    source_dir: str,
    out_path: str = DEFAULT_OUT_PATH,
    name: str = "",
    license_name: str = "",
    attribution: str = "",
    num_layers: int = 4,
    semitone_step: int = 3,
    target_sr: int = 44100,
    tail_scale: float = 1.0,
    codec: str = "vorbis",
    vorbis_quality: float = 0.9,
    sfz_filter: str = "",
    gain_db: float = 0.0,
) -> dict[str, Any]:
    """SFZ veya bitKlavier Grand klasöründen `.pspk` çoklu-örnek paketi üretir."""
    if not os.path.isdir(source_dir):
        raise FileNotFoundError(f"Kaynak klasör bulunamadı: {source_dir}")

    t0 = time.time()
    codec_low = codec.strip().lower()
    ext = ".flac" if codec_low == "flac" else ".ogg"
    source_kind = "sfz"
    entries = parse_sfz_directory(source_dir, sfz_filter=sfz_filter)
    if not entries:
        source_kind = "bitklavier_wav"
        entries = parse_bitklavier_directory(source_dir)
    if not entries:
        raise RuntimeError(f"Klasörde desteklenen SFZ veya nota+velocity WAV örneği bulunamadı: {source_dir}")

    selected = select_target_notes_and_layers(entries, num_layers=num_layers, semitone_step=semitone_step)
    if not selected:
        raise RuntimeError("Seçilecek geçerli örnek bulunamadı.")

    folder_name = os.path.basename(os.path.abspath(source_dir))
    is_bitklavier = source_kind == "bitklavier_wav" or "bitklavier" in folder_name.lower()
    if name:
        pack_name = name
    elif is_bitklavier:
        low_fn = folder_name.lower()
        if "stagelidortf" in low_fn:
            persp = "StageLid ORTF"
        elif "stagelidomni" in low_fn:
            persp = "StageLid Omni"
        elif "pianobar" in low_fn:
            persp = "Piano Bar"
        elif "houseortf" in low_fn:
            persp = "House ORTF"
        else:
            persp = ""
        pack_name = f"The bitKlavier Grand — {persp} (Steinway D)" if persp else "The bitKlavier Grand (Steinway D)"
    else:
        pack_name = folder_name
    pack_license = license_name or ("CC BY 4.0" if is_bitklavier else "")
    pack_attrib = attribution or (
        "The bitKlavier Grand — Dan Trueman & Princeton University (CC BY 4.0)" if is_bitklavier else ""
    )

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    manifest_samples: list[dict[str, Any]] = []

    print(
        f"[PSPK] Kaynak: {source_dir} ({source_kind}, codec={codec_low}) -> {len(selected)} klip kodlanıyor..."
    )
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_STORED) as zf:
        for idx, item in enumerate(selected, start=1):
            note = int(item["note"])
            layer_idx = int(item["layer_idx"])
            arc_name = f"samples/n{note:03d}_v{layer_idx}{ext}"
            clip_bytes = process_clip_to_ogg_bytes(
                item["path"],
                midi_note=note,
                target_sr=target_sr,
                tail_scale=tail_scale,
                codec=codec_low,
                vorbis_quality=vorbis_quality,
                gain_db=float(item.get("gain_db", 0.0)) + float(gain_db),
            )
            zf.writestr(arc_name, clip_bytes)
            manifest_samples.append({
                "note": note,
                "name": midi_name(note),
                "vel_center": float(item["vel_center"]),
                "file": arc_name,
                "gain": 1.0,
            })
            if idx % 15 == 0 or idx == len(selected):
                print(f"  [{idx}/{len(selected)}] {midi_name(note)} v{layer_idx} tamamlandı")

        mech_found = find_bitklavier_mechanics(source_dir) if is_bitklavier else {"pedal_down": [], "pedal_up": [], "key_release": {}}
        mech_manifest: dict[str, Any] = {"pedal_down": [], "pedal_up": [], "key_release": {}}
        for idx, p_path in enumerate(mech_found["pedal_down"]):
            arc = f"mech/pedal_down_{idx}{ext}"
            zf.writestr(
                arc,
                process_mech_to_ogg_bytes(
                    p_path,
                    target_sr=target_sr,
                    max_sec=3.5,
                    codec=codec_low,
                    vorbis_quality=vorbis_quality,
                ),
            )
            mech_manifest["pedal_down"].append(arc)
        for idx, p_path in enumerate(mech_found["pedal_up"]):
            arc = f"mech/pedal_up_{idx}{ext}"
            zf.writestr(
                arc,
                process_mech_to_ogg_bytes(
                    p_path,
                    target_sr=target_sr,
                    max_sec=1.5,
                    codec=codec_low,
                    vorbis_quality=vorbis_quality,
                ),
            )
            mech_manifest["pedal_up"].append(arc)
        for note_num, r_path in sorted(mech_found["key_release"].items()):
            arc = f"mech/rel_{note_num:03d}{ext}"
            zf.writestr(
                arc,
                process_mech_to_ogg_bytes(
                    r_path,
                    target_sr=target_sr,
                    max_sec=0.85,
                    codec=codec_low,
                    vorbis_quality=vorbis_quality,
                ),
            )
            mech_manifest["key_release"][str(note_num)] = arc

        manifest = {
            "format": "pspk",
            "version": 1,
            "name": pack_name,
            "source_kind": source_kind,
            "license": pack_license,
            "attribution": pack_attrib,
            "sample_rate": int(target_sr),
            "codec": codec_low,
            "vorbis_quality": round(float(vorbis_quality), 3),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "samples": manifest_samples,
            "mechanics": mech_manifest,
        }
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"))

    size_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    elapsed = time.time() - t0
    print(f"[PSPK] Tamamlandı: {out_path} ({size_mb:.2f} MB, {elapsed:.1f} sn)")
    return {
        "out_path": out_path,
        "size_mb": round(size_mb, 2),
        "clips": len(manifest_samples),
        "root_notes": len({s["note"] for s in manifest_samples}),
        "source_kind": source_kind,
        "codec": codec_low,
        "vorbis_quality": round(float(vorbis_quality), 3),
    }


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="bitKlavier Grand / SFZ -> Piano Studio Pro (.pspk) derleyici")
    parser.add_argument("--source", required=True, help="Kaynak bitKlavier WAV veya SFZ klasörü")
    parser.add_argument("--out", default=DEFAULT_OUT_PATH, help=f"Çıktı .pspk yolu (varsayılan: {DEFAULT_OUT_PATH})")
    parser.add_argument("--name", default="", help="Paket görünen adı")
    parser.add_argument("--license", default="", help="Lisans bilgisi (ör. CC BY 4.0)")
    parser.add_argument("--attribution", default="", help="Atıf metni")
    parser.add_argument("--layers", type=int, default=8, help="Nota başına velocity katmanı (varsayılan: 8)")
    parser.add_argument("--semitone-step", type=int, default=3, help="SFZ için kök nota aralığı (varsayılan: 3)")
    parser.add_argument("--sr", type=int, default=44100, help="Hedef örneklem hızı Hz (varsayılan: 44100)")
    parser.add_argument("--tail-scale", type=float, default=1.0, help="Kuyruk süresi çarpanı (varsayılan: 1.0)")
    parser.add_argument("--codec", choices=["vorbis", "flac"], default="vorbis", help="Ses kodeği (varsayılan: vorbis)")
    parser.add_argument("--vorbis-quality", type=float, default=0.9, help="Vorbis kalite seviyesi 0.0..1.0 (varsayılan: 0.9)")
    parser.add_argument("--sfz-filter", default="", help="Çoklu SFZ klasöründe dosya adı alt dize filtresi (ör. 'Close')")
    parser.add_argument("--gain-db", type=float, default=0.0, help="Tüm paket için ortak kazanç kalibrasyonu dB (varsayılan: 0.0)")
    args = parser.parse_args(argv)
    build_sample_pack(
        source_dir=args.source,
        out_path=args.out,
        name=args.name,
        license_name=args.license,
        attribution=args.attribution,
        num_layers=max(1, args.layers),
        semitone_step=max(1, args.semitone_step),
        target_sr=args.sr,
        tail_scale=args.tail_scale,
        codec=args.codec,
        vorbis_quality=args.vorbis_quality,
        sfz_filter=args.sfz_filter,
        gain_db=args.gain_db,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Multi-Sample piyano paketi (.pspk) okuyucu, RAM bankası ve nota/velocity eşleyici."""

from __future__ import annotations

from dataclasses import dataclass
import io
import json
import os
import threading
from typing import Any, Optional
import zipfile

import numpy as np
import soundfile as sf

from src.utils.constants import BASE_DIR, CONFIG_DIR
from src.utils.logger import logger

DEFAULT_PACK_FILENAME: str = "piano_multisample_pack.pspk"
INT16_SCALE: float = 32767.0


@dataclass(slots=True)
class SampleClip:
    """RAM'de int16 stereo olarak tutulan tek bir nota/velocity örneği."""

    root_note: int
    vel_center: float
    sr: int
    left: np.ndarray
    right: np.ndarray
    gain: float = 1.0


def find_default_sample_pack() -> str:
    """Varsayılan `.pspk` paket konumlarını sırayla kontrol eder."""
    candidates = (
        os.path.join(BASE_DIR, "data", DEFAULT_PACK_FILENAME),
        os.path.join(CONFIG_DIR, DEFAULT_PACK_FILENAME),
        os.path.join(BASE_DIR, DEFAULT_PACK_FILENAME),
    )
    for cand in candidates:
        if os.path.isfile(cand):
            return cand
    return ""


def _extend_pedal_resonance_tail(
    left_i16: np.ndarray,
    right_i16: np.ndarray,
    sr: int,
    target_sec: float = 4.2,
) -> tuple[np.ndarray, np.ndarray]:
    """Kısa kesilmiş `pedal_down` klibini periyodik dalgalanma olmadan doğal spektral kuyrukla uzatır."""
    n = len(left_i16)
    target_n = int(sr * target_sec)
    if n >= int(sr * 2.5) or n < int(sr * 0.7):
        return left_i16, right_i16

    l_f = left_i16.astype(np.float32) / INT16_SCALE
    r_f = right_i16.astype(np.float32) / INT16_SCALE

    # Klibin 0.35s .. (son - 0.15s) arasındaki gerçek Steinway D açık-tel spektrumunu ölç
    ana_s = int(sr * 0.35)
    ana_e = max(ana_s + 2048, n - int(sr * 0.15))
    ana_l = l_f[ana_s:ana_e]
    ana_r = r_f[ana_s:ana_e]
    win = np.hanning(len(ana_l)).astype(np.float64)
    mag_l = np.abs(np.fft.rfft(ana_l.astype(np.float64) * win))
    mag_r = np.abs(np.fft.rfft(ana_r.astype(np.float64) * win))
    src_rms = float(np.sqrt(0.5 * (np.mean(ana_l ** 2) + np.mean(ana_r ** 2)))) + 1e-9

    # Hedef uzunlukta bağımsız rastgele fazlarla (sıfır periyodiklik, sıfır dalgalanma) stereo rezonans üret
    tail_len = target_n
    n_bins_out = tail_len // 2 + 1
    src_freqs = np.linspace(0.0, 1.0, len(mag_l))
    dst_freqs = np.linspace(0.0, 1.0, n_bins_out)
    interp_l = np.interp(dst_freqs, src_freqs, mag_l)
    interp_r = np.interp(dst_freqs, src_freqs, mag_r)
    # 20 Hz altı DC/sub-rumble temizle, 3.5 kHz üstünü hafifçe yumuşat (doğal açık tel sıcaklığı)
    freqs_hz = np.fft.rfftfreq(tail_len, d=1.0 / float(sr))
    hp_mask = np.clip((freqs_hz - 24.0) / 18.0, 0.0, 1.0)
    lp_mask = 1.0 / (1.0 + (freqs_hz / 2200.0) ** 2)
    shape = hp_mask * lp_mask

    rng = np.random.default_rng(16244100 + n)
    ph_l = rng.uniform(0.0, 2.0 * np.pi, n_bins_out)
    ph_r = rng.uniform(0.0, 2.0 * np.pi, n_bins_out)
    syn_l = np.fft.irfft(interp_l * shape * np.exp(1j * ph_l), n=tail_len).astype(np.float32)
    syn_r = np.fft.irfft(interp_r * shape * np.exp(1j * ph_r), n=tail_len).astype(np.float32)

    syn_rms = float(np.sqrt(0.5 * (np.mean(syn_l ** 2) + np.mean(syn_r ** 2)))) + 1e-9
    norm = src_rms / syn_rms
    syn_l *= norm
    syn_r *= norm

    # Orijinal atağın sonundan itibaren (0.45s .. 0.90s) 450 ms pürüzsüz çapraz geçişle birleştir
    xf_s = int(sr * 0.45)
    xf_e = min(n - int(sr * 0.12), int(sr * 0.90))
    xf_len = max(64, xf_e - xf_s)
    t_arr = np.arange(tail_len, dtype=np.float32) / float(sr)
    # xf_s anından itibaren doğal pürüzsüz üssel sönümleme (~3.0 sn T60)
    decay = np.exp(-np.maximum(0.0, t_arr - (xf_s / float(sr))) * 1.45).astype(np.float32)
    syn_l *= decay
    syn_r *= decay

    out_l = np.zeros(tail_len, dtype=np.float32)
    out_r = np.zeros(tail_len, dtype=np.float32)
    out_l[:xf_s] = l_f[:xf_s]
    out_r[:xf_s] = r_f[:xf_s]
    w_in = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xf_len, dtype=np.float32)))
    w_out = 1.0 - w_in
    out_l[xf_s:xf_e] = l_f[xf_s:xf_e] * w_out + syn_l[xf_s:xf_e] * w_in
    out_r[xf_s:xf_e] = r_f[xf_s:xf_e] * w_out + syn_r[xf_s:xf_e] * w_in
    out_l[xf_e:] = syn_l[xf_e:]
    out_r[xf_e:] = syn_r[xf_e:]

    # Son 400 ms'de tamamen sıfıra inen yumuşak fade-out
    f_end = min(tail_len // 4, int(sr * 0.40))
    if f_end > 1:
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, f_end, dtype=np.float32)))
        out_l[-f_end:] *= ramp
        out_r[-f_end:] *= ramp

    l_out = np.ascontiguousarray(np.clip(np.round(out_l * INT16_SCALE), -32768, 32767), dtype=np.int16)
    r_out = np.ascontiguousarray(np.clip(np.round(out_r * INT16_SCALE), -32768, 32767), dtype=np.int16)
    return l_out, r_out


def _compute_mech_rms_gain(left_i16: np.ndarray, right_i16: np.ndarray, sr: int, target_db: float = -24.0) -> float:
    """Mekanik klibin ilk 200 ms RMS seviyesini ölçerek hedef dBFS'e normalize eden kazancı döner."""
    n_head = min(len(left_i16), max(64, int(sr * 0.2)))
    if n_head == 0:
        return 1.0
    l_f = left_i16[:n_head].astype(np.float32) / INT16_SCALE
    r_f = right_i16[:n_head].astype(np.float32) / INT16_SCALE
    rms = float(np.sqrt(0.5 * (np.mean(l_f * l_f) + np.mean(r_f * r_f))))
    if rms < 1e-6:
        return 1.0
    target_lin = float(10.0 ** (target_db / 20.0))
    return float(np.clip(target_lin / rms, 0.1, 20.0))


def _decode_ogg_bytes_to_int16_stereo(raw_bytes: bytes) -> tuple[np.ndarray, np.ndarray, int]:
    """OGG/FLAC/WAV baytlarını bitişik (C-contiguous) int16 L/R dizilerine çözer."""
    data, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        left_f = data[:, 0]
        right_f = data[:, 0]
    else:
        left_f = data[:, 0]
        right_f = data[:, 1]
    left_i16 = np.ascontiguousarray(np.clip(np.round(left_f * INT16_SCALE), -32768, 32767), dtype=np.int16)
    right_i16 = np.ascontiguousarray(np.clip(np.round(right_f * INT16_SCALE), -32768, 32767), dtype=np.int16)
    return left_i16, right_i16, int(sr)


class MultiSampleBank:
    """`.pspk` arşivinden stereo örnekleri RAM'e yükler ve 88 tuşa eşler."""

    def __init__(self, pack_path: str, async_load: bool = True) -> None:
        self.pack_path: str = os.path.abspath(pack_path)
        self.manifest: dict[str, Any] = {}
        self.name: str = ""
        self.source_license: str = ""
        self.attribution: str = ""
        self.sample_rate: int = 44100
        self.entries_by_root: dict[int, list[dict[str, Any]]] = {}
        self.root_notes: list[int] = []
        self.clips_by_root: dict[int, list[SampleClip]] = {}
        self.note_to_root: dict[int, int] = {}
        self.mech_pedal_down: list[SampleClip] = []
        self.mech_pedal_up: list[SampleClip] = []
        self.mech_key_release: dict[int, SampleClip] = {}
        self._lock: threading.Lock = threading.Lock()
        self._cancel_event: threading.Event = threading.Event()
        self._loader_thread: Optional[threading.Thread] = None
        self.total_clips: int = 0
        self.loaded_clips: int = 0
        self.is_ready: bool = False
        self.load_error: str = ""

        self._read_manifest()
        if async_load:
            self._loader_thread = threading.Thread(target=self._load_worker, daemon=True)
            self._loader_thread.start()
        else:
            self.load_all_sync()

    def _read_manifest(self) -> None:
        with zipfile.ZipFile(self.pack_path, "r") as zf:
            raw = zf.read("manifest.json").decode("utf-8")
            self.manifest = json.loads(raw)

        self.name = str(self.manifest.get("name", os.path.basename(self.pack_path)))
        self.source_license = str(self.manifest.get("license", ""))
        self.attribution = str(self.manifest.get("attribution", ""))
        self.sample_rate = int(self.manifest.get("sample_rate", 44100))

        grouped: dict[int, list[dict[str, Any]]] = {}
        for item in self.manifest.get("samples", []):
            note = int(item["note"])
            grouped.setdefault(note, []).append(item)
        for note, items in grouped.items():
            items.sort(key=lambda x: float(x.get("vel_center", 0.5)))

        self.entries_by_root = grouped
        self.root_notes = sorted(grouped.keys())
        self.total_clips = sum(len(v) for v in grouped.values())
        self._rebuild_note_map()

    def _rebuild_note_map(self) -> None:
        if not self.root_notes:
            self.note_to_root = {}
            return
        mapping: dict[int, int] = {}
        for midi_note in range(21, 109):
            nearest = min(self.root_notes, key=lambda r: (abs(r - midi_note), r))
            mapping[midi_note] = nearest
        self.note_to_root = mapping

    def _priority_root_order(self) -> list[int]:
        """Önce orta oktav (C3-C6), sonra bas/tiz olacak şekilde yükleme sırası döner."""
        return sorted(self.root_notes, key=lambda n: abs(n - 64))

    def _load_worker(self) -> None:
        try:
            with zipfile.ZipFile(self.pack_path, "r") as zf:
                for root_note in self._priority_root_order():
                    if self._cancel_event.is_set():
                        return
                    loaded_for_note: list[SampleClip] = []
                    for item in self.entries_by_root.get(root_note, []):
                        if self._cancel_event.is_set():
                            return
                        raw = zf.read(str(item["file"]))
                        left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(raw)
                        loaded_for_note.append(
                            SampleClip(
                                root_note=root_note,
                                vel_center=float(item.get("vel_center", 0.5)),
                                sr=sr,
                                left=left_i16,
                                right=right_i16,
                                gain=float(item.get("gain", 1.0)),
                            )
                        )
                        self.loaded_clips += 1
                    loaded_for_note.sort(key=lambda c: c.vel_center)
                    with self._lock:
                        self.clips_by_root[root_note] = loaded_for_note
                self._load_mechanics(zf)
            self.is_ready = True
            logger.info(
                f"Multi-Sample paketi yüklendi: {self.name} "
                f"({len(self.root_notes)} kök nota, {self.loaded_clips} klip)"
            )
        except Exception as exc:
            self.load_error = str(exc)
            logger.error(f"Multi-Sample paketi yüklenirken hata ({self.pack_path}): {exc}")

    def _load_mechanics(self, zf: zipfile.ZipFile) -> None:
        """Paket içindeki gerçek pedal ve tuş bırakma (hammer release) örneklerini yükler."""
        mech_cfg = self.manifest.get("mechanics")
        if not isinstance(mech_cfg, dict):
            return
        ped_down: list[SampleClip] = []
        for arc in mech_cfg.get("pedal_down", []):
            if self._cancel_event.is_set():
                return
            left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(zf.read(str(arc)))
            left_i16, right_i16 = _extend_pedal_resonance_tail(left_i16, right_i16, sr)
            g = _compute_mech_rms_gain(left_i16, right_i16, sr)
            ped_down.append(SampleClip(root_note=0, vel_center=0.5, sr=sr, left=left_i16, right=right_i16, gain=g))

        ped_up: list[SampleClip] = []
        for arc in mech_cfg.get("pedal_up", []):
            if self._cancel_event.is_set():
                return
            left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(zf.read(str(arc)))
            g = _compute_mech_rms_gain(left_i16, right_i16, sr)
            ped_up.append(SampleClip(root_note=0, vel_center=0.5, sr=sr, left=left_i16, right=right_i16, gain=g))

        rel_map: dict[int, SampleClip] = {}
        for note_str, arc in (mech_cfg.get("key_release") or {}).items():
            if self._cancel_event.is_set():
                return
            note_num = int(note_str)
            left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(zf.read(str(arc)))
            g = _compute_mech_rms_gain(left_i16, right_i16, sr)
            rel_map[note_num] = SampleClip(
                root_note=note_num, vel_center=0.5, sr=sr, left=left_i16, right=right_i16, gain=g
            )

        with self._lock:
            self.mech_pedal_down = ped_down
            self.mech_pedal_up = ped_up
            self.mech_key_release = rel_map

    def get_key_release_clip(self, midi_note: int) -> Optional[SampleClip]:
        """Verilen nota için gerçek tuş bırakma (veya en yakın nota) klibini döner."""
        with self._lock:
            if not self.mech_key_release:
                return None
            clip = self.mech_key_release.get(midi_note)
            if clip is not None:
                return clip
            nearest = min(self.mech_key_release.keys(), key=lambda n: abs(n - midi_note))
            return self.mech_key_release.get(nearest)

    def get_pedal_clip(self, is_down: bool, round_robin: int = 0) -> Optional[SampleClip]:
        """Pedal basma/bırakma için gerçek kayıt klibi döner."""
        with self._lock:
            bank = self.mech_pedal_down if is_down else self.mech_pedal_up
            if not bank:
                return None
            return bank[round_robin % len(bank)]

    def load_all_sync(self) -> None:
        """Tüm örnekleri senkron olarak RAM'e yükler (test ve offline render için)."""
        self._load_worker()

    def close(self) -> None:
        """Arka plan yükleyicisini durdurur."""
        self._cancel_event.set()

    def resolve_note_layers(
        self,
        midi_note: int,
        vel_norm: float,
        target_sr: int,
    ) -> Optional[tuple[SampleClip, float, Optional[SampleClip], float, float]]:
        """Verilen nota ve hız için `(clip_a, w_a, clip_b, w_b, pitch_step)` döner."""
        if not self.note_to_root:
            return None
        clamped_note = int(np.clip(midi_note, 21, 108))
        root_note = self.note_to_root.get(clamped_note)
        if root_note is None:
            return None

        with self._lock:
            clips = self.clips_by_root.get(root_note)
            if not clips and self.clips_by_root:
                fallback_root = min(self.clips_by_root.keys(), key=lambda r: abs(r - clamped_note))
                root_note = fallback_root
                clips = self.clips_by_root.get(fallback_root)
        if not clips:
            return None

        v = float(np.clip(vel_norm, 0.01, 1.0))
        pitch_ratio = (2.0 ** ((clamped_note - root_note) / 12.0)) * (float(clips[0].sr) / float(max(1, target_sr)))

        if len(clips) == 1:
            dyn_w = float(0.18 + 0.82 * (v ** 1.15))
            return clips[0], dyn_w, None, 0.0, float(pitch_ratio)

        # Tek gerçek katman seçimi (sıfır faz iptali / comb-filtering yok) + katman içi mikro-dinamik kazanç
        best = min(clips, key=lambda c: abs(c.vel_center - v))
        micro_gain = float(np.clip((v / max(0.08, best.vel_center)) ** 0.50, 0.65, 1.35))
        return best, micro_gain, None, 0.0, float(pitch_ratio)

    def get_status_dict(self) -> dict[str, Any]:
        """Arayüz ve günlükler için paket durum özetini döner."""
        layer_counts = [len(v) for v in self.entries_by_root.values()]
        max_layers = max(layer_counts) if layer_counts else 0
        return {
            "loaded": bool(self.clips_by_root),
            "ready": self.is_ready,
            "name": self.name,
            "path": self.pack_path,
            "root_notes": len(self.root_notes),
            "velocity_layers": max_layers,
            "loaded_clips": self.loaded_clips,
            "total_clips": self.total_clips,
            "has_mechanics": bool(self.mech_pedal_down or self.mech_pedal_up or self.mech_key_release),
            "license": self.source_license,
            "attribution": self.attribution,
            "error": self.load_error,
        }

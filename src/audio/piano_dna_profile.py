"""Piano in 162 Close (Steinway Model B) akustik DNA profilini yükleyen ve sentezleyen modül."""

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.utils.constants import BASE_DIR

DEFAULT_DNA_PATH: str = os.path.join(BASE_DIR, "data", "piano_in_162_close_dna.json")


def _median_smooth(values: List[float], radius: int = 2) -> List[float]:
    """Tekil ölçüm sıçramalarını temizlemek için kayan medyan süzgeci uygular."""
    n = len(values)
    out: List[float] = []
    for i in range(n):
        lo = max(0, i - radius)
        hi = min(n, i + radius + 1)
        out.append(float(np.median(values[lo:hi])))
    return out


def _moving_avg(values: List[float], radius: int = 2) -> List[float]:
    """Değer dizisini komşu tuşlar arasında yumuşatır."""
    n = len(values)
    return [float(np.mean(values[max(0, i - radius) : min(n, i + radius + 1)])) for i in range(n)]


def _extend_array(arr: List[float], target_len: int, decay_ratio: float, floor: float) -> np.ndarray:
    """Ölçülen harmonik dizisini istenen kısmi sayısına pürüzsüz biçimde uzatır."""
    if not arr:
        return np.full(target_len, floor, dtype=np.float32)
    out = np.empty(target_len, dtype=np.float32)
    n_src = min(len(arr), target_len)
    out[:n_src] = np.asarray(arr[:n_src], dtype=np.float32)
    last = float(out[n_src - 1])
    for idx in range(n_src, target_len):
        last = max(floor, last * decay_ratio)
        out[idx] = last
    return out


class PianoDnaProfile:
    """88 tuşlu akustik DNA profilinden fiziksel sentez parametreleri üretir."""

    def __init__(self, source: str, keys: Dict[int, Dict[str, Any]]) -> None:
        self.source: str = source
        self.keys: Dict[int, Dict[str, Any]] = keys
        self._smooth_cents: Dict[int, float] = {}
        self._smooth_pan_db: Dict[int, float] = {}
        self._smooth_B: Dict[int, float] = {}
        self._build_smoothed_curves()

    def _build_smoothed_curves(self) -> None:
        """Akort, inharmonisite ve stereo pan eğrilerindeki tekil ölçüm sıçramalarını yumuşatır."""
        midis = list(range(21, 109))
        raw_cents = [float(self.keys[m]["cents"]) if m in self.keys else 0.0 for m in midis]
        raw_pan = [float(self.keys[m]["pan_lr_db"]) if m in self.keys else 0.0 for m in midis]
        raw_b = [float(self.keys[m]["B"]) if m in self.keys else 0.0002 for m in midis]

        med_cents = _moving_avg(_median_smooth(raw_cents, radius=2), radius=2)
        med_pan = _moving_avg(_median_smooth(raw_pan, radius=3), radius=3)
        med_b = _moving_avg(_median_smooth(raw_b, radius=2), radius=1)

        for m, c, p_db, b_v in zip(midis, med_cents, med_pan, med_b):
            self._smooth_cents[m] = float(np.clip(c, -28.0, 32.0))
            self._smooth_pan_db[m] = float(np.clip(p_db, -6.5, 6.5))
            self._smooth_B[m] = float(np.clip(b_v, 0.00004, 0.012))

    def has_note(self, midi_note: int) -> bool:
        """Verilen MIDI notası için DNA verisi olup olmadığını döndürür."""
        return int(midi_note) in self.keys

    def compute_pitch_and_inharmonicity(
        self, midi_note: int, inharm_raw: float
    ) -> Tuple[float, float]:
        """Gerçek Steinway B gerilmiş akort frekansını (f0) ve B inharmonisitesini hesaplar."""
        note = int(midi_note)
        f0_et = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
        stretch_scale = float(np.clip(0.55 + 0.90 * inharm_raw, 0.0, 2.2))
        cents = self._smooth_cents.get(note, 0.0) * stretch_scale
        f0 = float(f0_et * (2.0 ** (cents / 1200.0)))
        b_base = self._smooth_B.get(note, 0.0002)
        b_val = float(np.clip(b_base * max(0.0, 0.40 + 1.20 * inharm_raw), 0.0, 0.016))
        return f0, b_val

    def compute_stereo_pan_db(self, midi_note: int) -> float:
        """Yumuşatılmış yakın mikrofon R-L stereo farkını (dB) döndürür."""
        return self._smooth_pan_db.get(int(midi_note), 0.0)

    def build_partial_model(
        self,
        midi_note: int,
        k_arr: np.ndarray,
        acoustic_params: Dict[str, Any],
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Ölçülen pp/ff harmonik genlikleri ve iki aşamalı sönüm hızlarını (g1, g2) üretir."""
        rec = self.keys[int(midi_note)]
        num_k = len(k_arr)
        amp_pp = _extend_array(rec.get("amp_pp", []), num_k, decay_ratio=0.58, floor=1e-4)
        amp_ff = _extend_array(rec.get("amp_ff", []), num_k, decay_ratio=0.68, floor=1e-4)
        g_fast = _extend_array(rec.get("gamma_fast", []), num_k, decay_ratio=1.12, floor=0.10)
        g_slow = _extend_array(rec.get("gamma_slow", []), num_k, decay_ratio=1.10, floor=0.05)

        bright_delta = (float(acoustic_params.get("brightness", 72)) - 72.0) / 100.0
        tilt_delta = (float(acoustic_params.get("timbre_tilt", 50)) - 50.0) / 100.0
        warmth_delta = (float(acoustic_params.get("low_mid_warmth", 65)) - 65.0) / 100.0
        treble_delta = (float(acoustic_params.get("high_treble_boost", 65)) - 65.0) / 100.0
        even_delta = (float(acoustic_params.get("even_harmonics", 55)) - 55.0) / 100.0

        high_t = float(np.clip((midi_note - 60.0) / 48.0, 0.0, 1.0))
        slope = float(np.clip((bright_delta * 0.65 + tilt_delta * 0.55 + treble_delta * 0.35 * high_t), -1.2, 1.2))
        spectral_tilt = (k_arr.astype(np.float32) ** slope).astype(np.float32)
        warmth_eq = np.where(k_arr <= 2, float(np.exp(np.clip(warmth_delta * 0.45, -0.8, 0.8))), 1.0).astype(np.float32)
        even_eq = np.where((k_arr % 2) == 0, float(np.exp(np.clip(even_delta * 0.50, -0.8, 0.8))), 1.0).astype(np.float32)
        user_eq = spectral_tilt * warmth_eq * even_eq

        amp_body_k = np.maximum(1e-5, amp_pp * user_eq).astype(np.float32)
        amp_bright_k = np.maximum(1e-5, amp_ff * user_eq).astype(np.float32)

        damp_scale = float(np.clip(1.0 - bright_delta * 0.25, 0.55, 1.65))
        gamma_fast_k = np.clip(g_fast * damp_scale, 0.12, 32.0).astype(np.float32)
        gamma_slow_k = np.clip(np.minimum(gamma_fast_k * 0.85, g_slow * damp_scale), 0.05, 18.0).astype(np.float32)
        return amp_body_k, amp_bright_k, gamma_fast_k, gamma_slow_k


def load_piano_dna_profile(path: Optional[str] = None) -> Optional[PianoDnaProfile]:
    """Diskteki akustik DNA JSON dosyasını yükler; dosya yoksa None döndürür."""
    target = path or DEFAULT_DNA_PATH
    if not os.path.isfile(target):
        return None
    with open(target, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    raw_keys = raw.get("keys", {})
    parsed_keys: Dict[int, Dict[str, Any]] = {int(k): v for k, v in raw_keys.items()}
    if not parsed_keys:
        return None
    return PianoDnaProfile(source=str(raw.get("source", "Custom DNA")), keys=parsed_keys)

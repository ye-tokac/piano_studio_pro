"""Bank/Valimaki + SMS (Sinusoidal + Modal Reziduel) Piano in 162 Close DNA profil modulu."""

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.utils.constants import BASE_DIR

DEFAULT_DNA_PATH: str = os.path.join(BASE_DIR, "data", "piano_in_162_close_dna.json")


def _median_smooth(values: List[float], radius: int = 2) -> List[float]:
    """Tekil olcum sicramalarini temizlemek icin kayan medyan suzgeci uygular."""
    n = len(values)
    return [float(np.median(values[max(0, i - radius) : min(n, i + radius + 1)])) for i in range(n)]


def _moving_avg(values: List[float], radius: int = 2) -> List[float]:
    """Deger dizisini komsu tuslar arasinda yumusatir."""
    n = len(values)
    return [float(np.mean(values[max(0, i - radius) : min(n, i + radius + 1)])) for i in range(n)]


def _extend_array(arr: List[float], target_len: int, decay_ratio: float, floor: float) -> np.ndarray:
    """Olculen harmonik dizisini istenen kismi sayisina puruzsuz uzatir."""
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


def _bandpass_impulse_noise(
    n_samples: int,
    sample_rate: int,
    attack_s: float,
    decay_rate: float,
    center_hz: float,
    width_oct: float,
    rng: np.random.Generator,
    hp_hz: float = 0.0,
) -> np.ndarray:
    """Sonumlu log-Gauss bant geciren darbe gurultusu uretir (ahsap darbesi / kece tiki)."""
    tb = np.arange(n_samples, dtype=np.float32) / float(sample_rate)
    env = (1.0 - np.exp(-tb / attack_s)) * np.exp(-tb * decay_rate)
    noise = rng.standard_normal(n_samples).astype(np.float32) * env
    sp = np.fft.rfft(noise)
    fr = np.fft.rfftfreq(n_samples, 1.0 / sample_rate)
    bp = np.exp(-0.5 * ((np.log2(np.maximum(fr, 40.0) / center_hz)) / width_oct) ** 2).astype(np.float32)
    if hp_hz > 0.0:
        bp *= np.clip((fr - hp_hz) / max(20.0, hp_hz * 0.7), 0.0, 1.0).astype(np.float32)
    out = np.fft.irfft(sp * bp, n=n_samples).astype(np.float32)
    return out / (float(np.sqrt(np.mean(out * out))) + 1e-8)


class PianoDnaProfile:
    """88 tuslu Piano in 162 Close SMS DNA profilinden sentez parametreleri uretir."""

    def __init__(self, source: str, keys: Dict[int, Dict[str, Any]]) -> None:
        self.source: str = source
        self.keys: Dict[int, Dict[str, Any]] = keys
        self._smooth_cents: Dict[int, float] = {}
        self._smooth_b: Dict[int, float] = {}
        self._build_smoothed_curves()

    def _build_smoothed_curves(self) -> None:
        """Akort ve inharmonisite egrilerindeki tekil olcum sicramalarini yumusatir."""
        midis = list(range(21, 109))
        raw_c = [float(self.keys[m]["cents"]) if m in self.keys else 0.0 for m in midis]
        raw_b = [float(self.keys[m]["B"]) if m in self.keys else 0.0002 for m in midis]
        sm_c = _moving_avg(_median_smooth(raw_c, radius=2), radius=2)
        sm_b = _moving_avg(_median_smooth(raw_b, radius=2), radius=1)
        for m, c_val, b_val in zip(midis, sm_c, sm_b):
            self._smooth_cents[m] = float(np.clip(c_val, -28.0, 32.0))
            self._smooth_b[m] = float(np.clip(b_val, 0.00004, 0.014))

    def has_note(self, midi_note: int) -> bool:
        """Verilen MIDI notasi icin DNA verisi olup olmadigini dondurur."""
        return int(midi_note) in self.keys

    def compute_pitch_and_inharmonicity(
        self, midi_note: int, inharm_raw: float
    ) -> Tuple[float, float]:
        """Gercek Steinway B gerilmis akort frekansini (f0) ve B katsayisini hesaplar."""
        note = int(midi_note)
        f0_et = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
        stretch_scale = float(np.clip(0.55 + 0.90 * inharm_raw, 0.0, 2.2))
        cents = self._smooth_cents.get(note, 0.0) * stretch_scale
        f0 = float(f0_et * (2.0 ** (cents / 1200.0)))
        b_base = self._smooth_b.get(note, 0.0002)
        b_val = float(np.clip(b_base * max(0.0, 0.40 + 1.20 * inharm_raw), 0.0, 0.016))
        return f0, b_val

    def build_partial_model(
        self, midi_note: int, k_arr: np.ndarray, acoustic_params: Dict[str, Any]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Bant-entegre pp/ff genliklerini ve iki asamali sonum parametrelerini dondurur."""
        rec = self.keys[int(midi_note)]
        num_k = len(k_arr)
        amp_pp = _extend_array(rec.get("amp_pp", []), num_k, decay_ratio=0.58, floor=1e-4)
        amp_ff = _extend_array(rec.get("amp_ff", []), num_k, decay_ratio=0.68, floor=1e-4)
        g_fast = _extend_array(rec.get("gamma_fast", []), num_k, decay_ratio=1.10, floor=0.10)
        g_slow = _extend_array(rec.get("gamma_slow", []), num_k, decay_ratio=1.08, floor=0.05)
        w_slow = _extend_array(rec.get("slow_share", []), num_k, decay_ratio=0.92, floor=0.08)

        bright_d = (float(acoustic_params.get("brightness", 72)) - 72.0) / 100.0
        tilt_d = (float(acoustic_params.get("timbre_tilt", 50)) - 50.0) / 100.0
        warmth_d = (float(acoustic_params.get("low_mid_warmth", 65)) - 65.0) / 100.0
        treble_d = (float(acoustic_params.get("high_treble_boost", 65)) - 65.0) / 100.0
        even_d = (float(acoustic_params.get("even_harmonics", 55)) - 55.0) / 100.0

        high_t = float(np.clip((midi_note - 60.0) / 48.0, 0.0, 1.0))
        slope = float(np.clip(bright_d * 0.65 + tilt_d * 0.55 + treble_d * 0.35 * high_t, -1.2, 1.2))
        tilt_eq = (k_arr.astype(np.float32) ** slope).astype(np.float32)
        warmth_eq = np.where(k_arr <= 2, float(np.exp(np.clip(warmth_d * 0.45, -0.8, 0.8))), 1.0).astype(np.float32)
        even_eq = np.where((k_arr % 2) == 0, float(np.exp(np.clip(even_d * 0.50, -0.8, 0.8))), 1.0).astype(np.float32)
        user_eq = tilt_eq * warmth_eq * even_eq

        amp_body_k = np.maximum(1e-5, amp_pp * user_eq).astype(np.float32)
        amp_bright_k = np.maximum(1e-5, amp_ff * user_eq).astype(np.float32)
        damp_scale = float(np.clip(1.0 - bright_d * 0.25, 0.55, 1.65))
        gamma_fast_k = np.clip(g_fast * damp_scale, 0.10, 26.0).astype(np.float32)
        gamma_slow_k = np.clip(np.minimum(gamma_fast_k * 0.90, g_slow * damp_scale), 0.05, 16.0).astype(np.float32)
        slow_share_k = np.clip(w_slow, 0.08, 0.78).astype(np.float32)
        return amp_body_k, amp_bright_k, gamma_fast_k, gamma_slow_k, slow_share_k

    def synthesize_body_and_click(
        self,
        midi_note: int,
        sample_rate: int,
        h1_ref_body: float,
        h1_ref_bright: float,
        hammer_raw: float,
        rng: np.random.Generator,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Gercek Steinway B ahsap govde modlarini, genis bant ahsap darbesini ve HF kece tikini sentezler."""
        n_body = int(sample_rate * 0.18)
        tb = np.arange(n_body, dtype=np.float32) / float(sample_rate)
        res = self.keys[int(midi_note)].get("res_ff", {})
        modes = res.get("body_modes", [])
        hf_ratio = float(res.get("hf_ratio", 0.08))
        h_scale = float(np.clip(hammer_raw / 0.50, 0.0, 2.4))

        body_base = np.zeros(n_body, dtype=np.float32)
        mode_sq_sum = 0.0
        for f_m, dec_m, rel_a in modes:
            a_val = float(rel_a)
            mode_sq_sum += a_val * a_val
            ph = float(rng.uniform(0.0, 2.0 * np.pi))
            imp = (1.0 - np.exp(-tb / 0.0012)) * np.exp(-float(dec_m) * tb)
            body_base += (a_val * imp * np.sin(2.0 * np.pi * float(f_m) * tb + ph)).astype(np.float32)

        wood_energy = float(np.sqrt(max(mode_sq_sum, 1e-6)))
        n_wood = min(n_body, int(sample_rate * 0.085))
        wood_knock = _bandpass_impulse_noise(n_wood, sample_rate, 0.0010, 48.0, 520.0, 1.15, rng, hp_hz=65.0)
        body_base[:n_wood] += wood_knock * (wood_energy * 0.72)

        n_hf = min(n_body, int(sample_rate * 0.026))
        hf_click = _bandpass_impulse_noise(n_hf, sample_rate, 0.0005, 135.0, 4200.0, 0.90, rng)

        res_soft = (body_base * (h1_ref_body * 0.55 * h_scale)).astype(np.float32)
        res_hard = (body_base * (h1_ref_bright * 2.15 * h_scale)).astype(np.float32)
        res_soft[:n_hf] += hf_click * (h1_ref_body * hf_ratio * 0.35 * h_scale)
        res_hard[:n_hf] += hf_click * (h1_ref_bright * hf_ratio * 1.45 * h_scale)
        return res_soft, res_hard


def load_piano_dna_profile(path: Optional[str] = None) -> Optional[PianoDnaProfile]:
    """Diskteki SMS akustik DNA JSON dosyasini yukler; dosya yoksa None dondurur."""
    target = path or DEFAULT_DNA_PATH
    if not os.path.isfile(target):
        return None
    with open(target, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    raw_keys = raw.get("keys", {})
    parsed_keys: Dict[int, Dict[str, Any]] = {int(k): v for k, v in raw_keys.items()}
    if not parsed_keys:
        return None
    return PianoDnaProfile(source=str(raw.get("source", "Piano SMS DNA")), keys=parsed_keys)

"""UIowa Steinway akustik ölçüm profilini yükleyen ve 88 tuşa interpole eden modül."""

import json
import os
from typing import Dict, List, Optional, Tuple

import numpy as np

from src.utils.constants import BASE_DIR
from src.utils.logger import logger

DEFAULT_PROFILE_PATH: str = os.path.join(
    BASE_DIR, "data", "calibration_profiles", "steinway_uiowa_calibration.json"
)


class SteinwayCalibrationProfile:
    """Ölçülmüş Steinway referans notalarını 88 tuşa pürüzsüz interpole eder."""

    def __init__(self, profile_path: Optional[str] = None) -> None:
        self.path: str = profile_path or DEFAULT_PROFILE_PATH
        self.notes: Dict[int, dict] = {}
        self.sorted_keys: List[int] = []
        self._load()

    def _load(self) -> None:
        if not os.path.isfile(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
            notes_raw = raw.get("notes", {})
            for k_str, val in notes_raw.items():
                self.notes[int(k_str)] = val
            self.sorted_keys = sorted(self.notes.keys())
        except (OSError, ValueError, TypeError) as exc:
            logger.warn(f"Steinway kalibrasyon profili yüklenemedi: {exc}")
            self.notes = {}
            self.sorted_keys = []

    @property
    def is_loaded(self) -> bool:
        return len(self.sorted_keys) >= 2

    def _get_dyn_entry(self, midi_key: int, dyn: str) -> dict:
        entry = self.notes[midi_key]
        return entry.get(dyn) or entry.get("ff") or entry.get("pp") or {}

    def _bracket_keys(self, midi_note: int) -> Tuple[int, int, float]:
        if midi_note <= self.sorted_keys[0]:
            k0 = self.sorted_keys[0]
            return k0, k0, 0.0
        if midi_note >= self.sorted_keys[-1]:
            k1 = self.sorted_keys[-1]
            return k1, k1, 0.0
        for idx in range(len(self.sorted_keys) - 1):
            k0, k1 = self.sorted_keys[idx], self.sorted_keys[idx + 1]
            if k0 <= midi_note <= k1:
                alpha = (midi_note - k0) / float(max(1, k1 - k0))
                return k0, k1, alpha
        k_last = self.sorted_keys[-1]
        return k_last, k_last, 0.0

    def get_note_curves(
        self, midi_note: int, num_partials: int
    ) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """Verilen nota için (pp_amps, ff_amps, decays) eğrilerini döndürür."""
        if not self.is_loaded or num_partials <= 0:
            return None
        k0, k1, alpha = self._bracket_keys(midi_note)

        def interp_vec(dyn: str, field: str, fill_val: float) -> np.ndarray:
            v0 = self._get_dyn_entry(k0, dyn).get(field, [])
            v1 = self._get_dyn_entry(k1, dyn).get(field, [])
            out = np.full(num_partials, fill_val, dtype=np.float32)
            for i in range(num_partials):
                a0 = float(v0[i]) if i < len(v0) else (float(v0[-1]) if v0 else fill_val)
                a1 = float(v1[i]) if i < len(v1) else (float(v1[-1]) if v1 else fill_val)
                out[i] = (1.0 - alpha) * a0 + alpha * a1
            return out

        pp_amps = np.clip(interp_vec("pp", "amps", 0.01), 0.002, 1.0)
        ff_amps = np.clip(interp_vec("ff", "amps", 0.01), 0.002, 1.0)
        decays = np.clip(interp_vec("ff", "decays", 1.2), 0.08, 12.0)
        return pp_amps, ff_amps, decays

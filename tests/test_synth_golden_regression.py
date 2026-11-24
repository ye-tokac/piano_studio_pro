"""Ses motoru modülerleştirmesi sonrası sayısal Golden Output regresyon testleri."""

from __future__ import annotations

import os
import tempfile
import unittest

import numpy as np
import soundfile as sf

import physical_synth
from src.audio.synth.driver import CustomSynthAudioDriver

GOLDEN_EVENTS: list[dict] = [
    {"time": 0.00, "type": "cc", "cc": 64, "val": 127},
    {"time": 0.02, "type": "note_on", "note": 33, "vel": 100},
    {"time": 0.08, "type": "note_on", "note": 60, "vel": 55},
    {"time": 0.14, "type": "note_on", "note": 64, "vel": 90},
    {"time": 0.20, "type": "note_on", "note": 67, "vel": 115},
    {"time": 0.35, "type": "note_on", "note": 96, "vel": 105},
    {"time": 0.55, "type": "note_off", "note": 33},
    {"time": 0.60, "type": "note_off", "note": 60},
    {"time": 0.60, "type": "note_off", "note": 64},
    {"time": 0.60, "type": "note_off", "note": 67},
    {"time": 0.70, "type": "cc", "cc": 64, "val": 0},
    {"time": 0.75, "type": "note_off", "note": 96},
]

# Refactoring öncesi monolitik CustomSynthAudioDriver çıktılarından kilitlenen referans parmak izleri (48 kHz)
GOLDEN_FINGERPRINTS: dict[str, dict] = {
    "pure_dry": {
        "rms": 0.066072,
        "peak": 0.420715,
        "stereo_diff": 0.039018,
        "seg_rms": [0.083372, 0.107279, 0.100664, 0.08833, 0.066868, 0.048868, 0.015698, 0.00935, 0.006653, 0.004805],
    },
    "pure_fx": {
        "rms": 0.19756,
        "peak": 0.933472,
        "stereo_diff": 0.108548,
        "seg_rms": [0.251562, 0.293488, 0.282058, 0.268278, 0.231437, 0.174858, 0.058884, 0.032163, 0.02188, 0.015291],
    },
    "v2_dry": {
        "rms": 0.04672,
        "peak": 0.304047,
        "stereo_diff": 0.023376,
        "seg_rms": [0.035326, 0.067098, 0.092727, 0.070305, 0.041569, 0.027386, 0.006678, 0.002732, 0.002222, 0.001184],
    },
    "v2_fx": {
        "rms": 0.154159,
        "peak": 0.856537,
        "stereo_diff": 0.085825,
        "seg_rms": [0.117498, 0.229381, 0.281414, 0.237324, 0.156532, 0.099307, 0.031705, 0.014592, 0.010003, 0.005597],
    },
}


def _render_offline_case(driver_cls: type, hybrid_enabled: bool, bypass_fx: bool) -> np.ndarray:
    drv = driver_cls(prewarm=False)
    drv.sr = 48000
    drv._init_DSP_tables_and_reverb()
    drv.fx_rack.set_samplerate(48000)
    drv.set_hybrid_v2_enabled(hybrid_enabled, rebuild=False)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = tf.name
    try:
        ok = drv.render_events_offline_to_wav(
            GOLDEN_EVENTS, wav_path, bypass_fx=bypass_fx, max_duration_sec=1.25
        )
        assert ok
        data, sr = sf.read(wav_path, dtype="float32")
        assert sr == 48000
        return data
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


class TestSynthGoldenRegression(unittest.TestCase):
    def _assert_matches_fingerprint(self, key: str, arr: np.ndarray) -> None:
        exp = GOLDEN_FINGERPRINTS[key]
        self.assertEqual(arr.shape, (60000, 2))
        rms = float(np.sqrt(np.mean(arr * arr)))
        peak = float(np.max(np.abs(arr)))
        sdiff = float(np.sqrt(np.mean((arr[:, 0] - arr[:, 1]) ** 2)))
        segs = np.array_split(arr, 10, axis=0)
        seg_rms = np.array([float(np.sqrt(np.mean(s * s))) for s in segs], dtype=np.float64)

        self.assertTrue(np.isclose(rms, exp["rms"], atol=1e-4, rtol=1e-3), f"{key} rms={rms} != {exp['rms']}")
        self.assertTrue(np.isclose(peak, exp["peak"], atol=1e-4, rtol=1e-3), f"{key} peak={peak} != {exp['peak']}")
        self.assertTrue(
            np.isclose(sdiff, exp["stereo_diff"], atol=1e-4, rtol=1e-3),
            f"{key} stereo_diff={sdiff} != {exp['stereo_diff']}",
        )
        self.assertTrue(
            np.allclose(seg_rms, np.array(exp["seg_rms"], dtype=np.float64), atol=1e-4, rtol=1e-3),
            f"{key} seg_rms mismatch: {seg_rms}",
        )

    def test_pure_physical_dry_and_fx_match_golden(self) -> None:
        dry = _render_offline_case(CustomSynthAudioDriver, hybrid_enabled=False, bypass_fx=True)
        fx = _render_offline_case(CustomSynthAudioDriver, hybrid_enabled=False, bypass_fx=False)
        self._assert_matches_fingerprint("pure_dry", dry)
        self._assert_matches_fingerprint("pure_fx", fx)

        # physical_synth cephesi birebir aynı çıktıyı üretmeli
        facade_dry = _render_offline_case(physical_synth.CustomSynthAudioDriver, hybrid_enabled=False, bypass_fx=True)
        self.assertTrue(np.allclose(dry, facade_dry, atol=1e-6))

    def test_hybrid_v2_dry_and_fx_match_golden_when_model_present(self) -> None:
        probe = CustomSynthAudioDriver(prewarm=False)
        if probe.hybrid_v2_engine is None:
            self.skipTest("piano162_v2_model.npz mevcut değil")
        v2_dry = _render_offline_case(CustomSynthAudioDriver, hybrid_enabled=True, bypass_fx=True)
        v2_fx = _render_offline_case(CustomSynthAudioDriver, hybrid_enabled=True, bypass_fx=False)
        self._assert_matches_fingerprint("v2_dry", v2_dry)
        self._assert_matches_fingerprint("v2_fx", v2_fx)


if __name__ == "__main__":
    unittest.main()

"""Piano162HybridV2Engine çalışma zamanı modülü birim testleri."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import numpy as np

from src.audio.piano162.hybrid_engine import MAX_PARTIALS, RESIDUAL_SR, Piano162HybridV2Engine, resample_fft
from src.utils.constants import BASE_DIR, DEFAULT_ACOUSTIC_PARAMS


class TestPiano162HybridEngine(unittest.TestCase):
    def test_resample_fft_preserves_length_ratio(self) -> None:
        sig = np.sin(np.linspace(0.0, 20.0 * np.pi, 4410, dtype=np.float32))
        out = resample_fft(sig, 44100, 48000)
        self.assertEqual(len(out), 4800)
        self.assertEqual(out.dtype, np.float32)

    def test_load_invalid_path_returns_none(self) -> None:
        self.assertIsNone(Piano162HybridV2Engine.load("/nonexistent/model.npz"))

    def test_synthetic_npz_model_synthesizes_valid_string_pair(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            npz_path = os.path.join(tmp, "mini_v2.npz")
            env_times = np.linspace(0.005, 4.0, 12, dtype=np.float32)
            env_soft = np.zeros((88, MAX_PARTIALS, 12), dtype=np.float16)
            env_hard = np.zeros((88, MAX_PARTIALS, 12), dtype=np.float16)
            env_soft[:, 0, :] = np.linspace(0.8, 0.2, 12, dtype=np.float16)
            env_hard[:, 0, :] = np.linspace(1.0, 0.3, 12, dtype=np.float16)
            env_hard[:, 1, :] = np.linspace(0.5, 0.1, 12, dtype=np.float16)
            np.savez_compressed(
                npz_path,
                meta_json=np.array(json.dumps({"residual_sr": RESIDUAL_SR, "sympathetic_scale": 1.3})),
                env_times=env_times,
                cents=np.zeros(88, dtype=np.float32),
                B=np.full(88, 0.0003, dtype=np.float32),
                t60=np.full(88, 8.0, dtype=np.float32),
                gain_db=np.zeros(88, dtype=np.float32),
                env_soft=env_soft,
                env_hard=env_hard,
                res_soft=np.zeros((88, 512), dtype=np.float16),
                res_hard=np.zeros((88, 512), dtype=np.float16),
            )
            eng = Piano162HybridV2Engine.load(npz_path)
            self.assertIsNotNone(eng)
            assert eng is not None
            sr = 48000
            env_step = 16
            string_len = int(sr * 3.0) // env_step * env_step
            t_uint32 = np.arange(string_len, dtype=np.uint32)
            t_env = np.arange(0, string_len, env_step, dtype=np.float32) / float(sr)
            sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False)).astype(np.float32)

            result = eng.synthesize_string_pair(
                note=60, sr=sr, string_len=string_len, env_step=env_step,
                t_uint32=t_uint32, t_env=t_env, sin_table=sin_table,
                acoustic_params=DEFAULT_ACOUSTIC_PARAMS,
            )
            self.assertIsNotNone(result)
            assert result is not None
            body, bright, ls, le = result
            self.assertEqual(len(body), string_len)
            self.assertEqual(len(bright), string_len)
            self.assertGreater(le, ls)
            self.assertGreater(float(np.max(np.abs(body))), 0.1)

    def test_real_v2_model_if_present(self) -> None:
        model_path = os.path.join(BASE_DIR, "data", "piano162_v2_model.npz")
        if not os.path.isfile(model_path):
            self.skipTest("data/piano162_v2_model.npz mevcut değil")
        eng = Piano162HybridV2Engine.load(model_path)
        self.assertIsNotNone(eng)
        assert eng is not None
        self.assertGreater(eng.get_note_gain_mul(60), 0.1)
        w_s, w_h, lp_b, lp_i, lp_d = eng.compute_velocity_and_filter(60, 0.8, 48000, 0.72)
        self.assertGreater(w_h, w_s)
        self.assertTrue(0.0 < lp_b <= lp_i <= 1.0)
        self.assertTrue(0.0 < lp_d < 1.0)


if __name__ == "__main__":
    unittest.main()

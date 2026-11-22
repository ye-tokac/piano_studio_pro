"""PianoDnaProfile (Bank/Valimaki + SMS) birim testleri."""

import unittest

import numpy as np

from src.audio.piano_dna_profile import PianoDnaProfile, load_piano_dna_profile


class TestPianoDnaProfile(unittest.TestCase):
    """88 tuslu Piano in 162 Close SMS DNA profilini dogrular."""

    def test_loads_88_keys(self) -> None:
        profile = load_piano_dna_profile()
        self.assertIsNotNone(profile)
        assert profile is not None
        for note in range(21, 109):
            self.assertTrue(profile.has_note(note), f"Eksik nota: {note}")

    def test_missing_file_returns_none(self) -> None:
        self.assertIsNone(load_piano_dna_profile("/tmp/nonexistent_dna_file_999.json"))

    def test_pitch_and_inharmonicity_bounds(self) -> None:
        profile = load_piano_dna_profile()
        assert profile is not None
        f0_a4, b_a4 = profile.compute_pitch_and_inharmonicity(69, 0.5)
        self.assertAlmostEqual(f0_a4, 440.0, delta=6.0)
        self.assertGreater(b_a4, 0.00005)
        self.assertLess(b_a4, 0.016)

        f0_c7, b_c7 = profile.compute_pitch_and_inharmonicity(96, 0.5)
        self.assertGreater(b_c7, b_a4)
        self.assertGreater(f0_c7, 2000.0)

    def test_build_partial_model_shapes_and_ordering(self) -> None:
        profile = load_piano_dna_profile()
        assert profile is not None
        k_arr = np.arange(1, 25, dtype=np.float32)
        params = {
            "brightness": 72,
            "timbre_tilt": 50,
            "low_mid_warmth": 65,
            "high_treble_boost": 65,
            "even_harmonics": 55,
        }
        amp_pp, amp_ff, g_fast, g_slow, w_slow = profile.build_partial_model(60, k_arr, params)
        for arr in (amp_pp, amp_ff, g_fast, g_slow, w_slow):
            self.assertEqual(arr.shape, (24,))
            self.assertTrue(np.all(np.isfinite(arr)))
        self.assertTrue(np.all(g_slow <= g_fast))
        self.assertTrue(np.all((w_slow >= 0.08) & (w_slow <= 0.78)))

    def test_synthesize_body_and_click_outputs_finite_audio(self) -> None:
        profile = load_piano_dna_profile()
        assert profile is not None
        rng = np.random.default_rng(42)
        res_soft, res_hard = profile.synthesize_body_and_click(96, 44100, 0.5, 1.0, 0.7, rng)
        self.assertEqual(res_soft.shape, res_hard.shape)
        self.assertGreater(len(res_hard), 4000)
        self.assertTrue(np.all(np.isfinite(res_soft)))
        self.assertTrue(np.all(np.isfinite(res_hard)))
        self.assertGreater(float(np.max(np.abs(res_hard))), float(np.max(np.abs(res_soft))))


if __name__ == "__main__":
    unittest.main()

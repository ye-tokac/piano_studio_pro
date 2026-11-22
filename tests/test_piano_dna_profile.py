"""src.audio.piano_dna_profile modülü için birim testleri."""

import unittest

import numpy as np

from src.audio.piano_dna_profile import DEFAULT_DNA_PATH, load_piano_dna_profile


class TestPianoDnaProfile(unittest.TestCase):
    def test_load_default_88_key_dna(self) -> None:
        profile = load_piano_dna_profile(DEFAULT_DNA_PATH)
        self.assertIsNotNone(profile)
        assert profile is not None
        for midi in range(21, 109):
            self.assertTrue(profile.has_note(midi))

    def test_missing_file_returns_none(self) -> None:
        self.assertIsNone(load_piano_dna_profile("/tmp/nonexistent_dna_file_12345.json"))

    def test_pitch_inharmonicity_and_smooth_stretch(self) -> None:
        profile = load_piano_dna_profile(DEFAULT_DNA_PATH)
        assert profile is not None
        f0_a4, b_a4 = profile.compute_pitch_and_inharmonicity(69, 0.5)
        self.assertAlmostEqual(f0_a4, 440.0, delta=6.0)
        self.assertGreater(b_a4, 0.0001)

        f0_c8, b_c8 = profile.compute_pitch_and_inharmonicity(108, 0.5)
        self.assertGreater(f0_c8, 4186.0)
        self.assertGreater(b_c8, b_a4)

        # Komşu tuşlar arasında yumuşatılmış akort sıçraması olmamalı
        prev_c = None
        for midi in range(21, 109):
            f0, _ = profile.compute_pitch_and_inharmonicity(midi, 0.5)
            f0_et = 440.0 * (2.0 ** ((midi - 69) / 12.0))
            cents = 1200.0 * np.log2(f0 / f0_et)
            if prev_c is not None:
                self.assertLess(abs(cents - prev_c), 8.0)
            prev_c = cents

    def test_build_partial_model_shapes_and_bounds(self) -> None:
        profile = load_piano_dna_profile(DEFAULT_DNA_PATH)
        assert profile is not None
        k_arr = np.arange(1, 25, dtype=np.float32)
        amp_b, amp_br, g_fast, g_slow = profile.build_partial_model(
            72, k_arr, {"brightness": 72, "timbre_tilt": 50}
        )
        self.assertEqual(len(amp_b), 24)
        self.assertEqual(len(amp_br), 24)
        self.assertTrue(np.all(amp_b > 0.0))
        self.assertTrue(np.all(amp_br > 0.0))
        self.assertTrue(np.all(g_fast >= g_slow))


if __name__ == "__main__":
    unittest.main()

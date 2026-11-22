"""src.audio.steinway_calibration modülü için birim testleri."""

import unittest

from src.audio.steinway_calibration import SteinwayCalibrationProfile


class TestSteinwayCalibration(unittest.TestCase):
    def test_profile_loads_and_interpolates(self) -> None:
        prof = SteinwayCalibrationProfile()
        self.assertTrue(prof.is_loaded)
        curves = prof.get_note_curves(60, 16)
        self.assertIsNotNone(curves)
        pp_amps, ff_amps, decays = curves
        self.assertEqual(len(pp_amps), 16)
        self.assertEqual(len(ff_amps), 16)
        self.assertEqual(len(decays), 16)
        self.assertTrue((pp_amps > 0).all())
        self.assertTrue((decays > 0).all())


if __name__ == "__main__":
    unittest.main()

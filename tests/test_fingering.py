"""src.education.fingering modülü için birim testleri."""

import unittest

from src.education.fingering import (
    compute_chord_fingers,
    compute_smart_hand_fingerings_for_steps,
)


class TestFingering(unittest.TestCase):
    def test_chord_fingers_intervals(self) -> None:
        self.assertEqual(compute_chord_fingers([60, 62], is_right=True), [1, 2])
        self.assertEqual(compute_chord_fingers([60, 64], is_right=True), [1, 3])
        self.assertEqual(compute_chord_fingers([60, 67], is_right=True), [1, 4])
        self.assertEqual(compute_chord_fingers([60, 72], is_right=True), [1, 5])
        self.assertEqual(compute_chord_fingers([48, 60], is_right=False), [5, 1])

    def test_chord_fingers_inversions(self) -> None:
        # C major root: C-E-G (4, 3) -> 1-3-5
        self.assertEqual(compute_chord_fingers([60, 64, 67], is_right=True), [1, 3, 5])
        # C major 1st inv: E-G-C (3, 5) -> 1-2-5
        self.assertEqual(compute_chord_fingers([64, 67, 72], is_right=True), [1, 2, 5])

    def test_viterbi_avoids_thumb_on_black_key(self) -> None:
        steps = [
            {"time": 0.0, "rh": {61}, "lh": set()},  # C#4
            {"time": 0.5, "rh": {63}, "lh": set()},  # D#4
            {"time": 1.0, "rh": {65}, "lh": set()},  # F4
        ]
        compute_smart_hand_fingerings_for_steps(steps)
        self.assertNotEqual(steps[0]["fingers"][61], 1)
        self.assertNotEqual(steps[1]["fingers"][63], 1)

    def test_xml_finger_tolerance_match(self) -> None:
        steps = [{"time": 1.000, "rh": {60}, "lh": set()}]
        xml_map = {(1.020, 60): 4}
        compute_smart_hand_fingerings_for_steps(steps, xml_map)
        self.assertEqual(steps[0]["fingers"][60], 4)


if __name__ == "__main__":
    unittest.main()

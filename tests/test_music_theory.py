"""Unit tests for the src.utils.music_theory module."""

import unittest

from src.utils.music_theory import (
    ALL_88_NOTES_SPN,
    detect_live_chord,
    midi_to_spn,
    spn_to_midi,
)


class TestMusicTheory(unittest.TestCase):
    def test_midi_to_spn_bounds(self) -> None:
        self.assertEqual(midi_to_spn(60), "C4")
        self.assertEqual(midi_to_spn(21), "A0")
        self.assertEqual(midi_to_spn(108), "C8")
        self.assertEqual(midi_to_spn(-1), "---")
        self.assertEqual(midi_to_spn(128), "---")

    def test_spn_to_midi_sharp_and_flat(self) -> None:
        self.assertEqual(spn_to_midi("C4"), 60)
        self.assertEqual(spn_to_midi("c#4"), 61)
        self.assertEqual(spn_to_midi("Db4"), 61)
        self.assertEqual(spn_to_midi("Bb3"), 58)
        self.assertIsNone(spn_to_midi(""))
        self.assertIsNone(spn_to_midi("H4"))

    def test_all_88_notes_count(self) -> None:
        self.assertEqual(len(ALL_88_NOTES_SPN), 88)
        self.assertEqual(ALL_88_NOTES_SPN[0], "A0")
        self.assertEqual(ALL_88_NOTES_SPN[-1], "C8")

    def test_detect_live_chord(self) -> None:
        self.assertEqual(detect_live_chord([]), "---")
        self.assertEqual(detect_live_chord([60]), "C4 (Single Note)")
        self.assertEqual(detect_live_chord([60, 67]), "C4-G4 [Perfect 5th (P5)]")
        self.assertEqual(detect_live_chord([60, 64, 67]), "C")
        self.assertEqual(detect_live_chord([64, 67, 72]), "C/E")
        self.assertEqual(detect_live_chord([57, 60, 64]), "Am")
        self.assertEqual(detect_live_chord([60, 64, 67, 71]), "Cmaj7")


if __name__ == "__main__":
    unittest.main()

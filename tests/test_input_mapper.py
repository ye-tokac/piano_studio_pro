"""Unit tests for InputMapper (key resolution, PC velocity rules, and MIDI offsets)."""

from __future__ import annotations

import unittest

from src.midi.input_mapper import (
    apply_midi_velocity_offsets,
    calculate_pc_velocity,
    resolve_key_to_midi_notes,
)


class TestInputMapper(unittest.TestCase):
    def test_apply_midi_velocity_offsets_range_and_single_override(self) -> None:
        profile = {
            "midi_velocity_offsets": [
                {"start": "C4", "end": "C5", "offset": 15},
                {"start": "E4", "end": "", "offset": -20},
            ]
        }
        self.assertEqual(apply_midi_velocity_offsets(profile, 60, 80), 95)   # C4 within range
        self.assertEqual(apply_midi_velocity_offsets(profile, 64, 80), 60)   # E4 single-note rule takes priority
        self.assertEqual(apply_midi_velocity_offsets(profile, 48, 80), 80)   # C3 outside rules
        self.assertEqual(apply_midi_velocity_offsets(profile, 60, 125), 127) # upper bound 127

    def test_calculate_pc_velocity_rules(self) -> None:
        profile = {
            "default_velocity": 90,
            "humanize": 0,
            "pc_velocity_rules": [
                {"start": "A2", "end": "C4", "vel": 70},
                {"start": "C4", "end": "", "vel": 110},
            ],
        }
        self.assertEqual(calculate_pc_velocity(profile, 50), 70)
        self.assertEqual(calculate_pc_velocity(profile, 60), 110)
        self.assertEqual(calculate_pc_velocity(profile, 72), 90)

    def test_resolve_key_to_midi_notes_custom_and_base_with_shift_transpose(self) -> None:
        base_map = {"s": 48, "d": 50, "f": 52}  # C3, D3, E3 (relative to octave 4)
        profile = {
            "octave": 5,
            "transpose": 2,
            "custom_mapping": {"x": ["C4", "E4", "G4"]},
        }
        self.assertEqual(resolve_key_to_midi_notes("x", profile, base_map), [60, 64, 67])
        # s -> 48 + 12 (oct 5) + 2 (transpose) = 62
        self.assertEqual(resolve_key_to_midi_notes("s", profile, base_map, shift_active=False), [62])
        # s + shift -> 48+12 = 60 (C -> mod 12 == 0, shift +1 -> 61) + 2 = 63
        self.assertEqual(resolve_key_to_midi_notes("s", profile, base_map, shift_active=True), [63])
        # f -> 52+12 = 64 (E -> mod 12 == 4, shift does not add sharp!) + 2 = 66
        self.assertEqual(resolve_key_to_midi_notes("f", profile, base_map, shift_active=True), [66])


if __name__ == "__main__":
    unittest.main()

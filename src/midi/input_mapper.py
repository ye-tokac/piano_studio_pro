"""PC keyboard key mapping, velocity rule engine, and MIDI offset calculator."""

from __future__ import annotations

import random
from typing import Any

from src.utils.music_theory import spn_to_midi


def apply_midi_velocity_offsets(
    profile_data: dict[str, Any],
    midi_note: int,
    current_vel: int,
) -> int:
    """Applies range and single-note MIDI velocity offset rules."""
    offset_total = 0
    rules = profile_data.get("midi_velocity_offsets", [])
    for rule in rules:
        s_m = spn_to_midi(rule.get("start", ""))
        e_str = rule.get("end", "").strip()
        if s_m is not None and e_str:
            e_m = spn_to_midi(e_str)
            if e_m is not None and min(s_m, e_m) <= midi_note <= max(s_m, e_m):
                offset_total = int(rule.get("offset", 0))
    for rule in rules:
        s_m = spn_to_midi(rule.get("start", ""))
        e_str = rule.get("end", "").strip()
        if s_m is not None and not e_str and s_m == midi_note:
            offset_total = int(rule.get("offset", 0))
    return max(1, min(127, int(current_vel) + offset_total))


def calculate_pc_velocity(
    profile_data: dict[str, Any],
    midi_note: int,
) -> int:
    """Applies rule-based velocity and optional humanize for PC keyboard input."""
    base_vel = int(profile_data.get("default_velocity", 100))
    rules = profile_data.get("pc_velocity_rules", [])
    for rule in rules:
        s_m = spn_to_midi(rule.get("start", ""))
        e_str = rule.get("end", "").strip()
        if s_m is not None and e_str:
            e_m = spn_to_midi(e_str)
            if e_m is not None and min(s_m, e_m) <= midi_note <= max(s_m, e_m):
                base_vel = int(rule.get("vel", 100))
    for rule in rules:
        s_m = spn_to_midi(rule.get("start", ""))
        e_str = rule.get("end", "").strip()
        if s_m is not None and not e_str and s_m == midi_note:
            base_vel = int(rule.get("vel", 100))

    hum = int(profile_data.get("humanize", 0))
    if hum > 0:
        base_vel += random.randint(-hum, hum)
    return max(1, min(127, base_vel))


def resolve_key_to_midi_notes(
    key_name: str,
    profile_data: dict[str, Any],
    base_keymap: dict[str, int],
    shift_active: bool = False,
) -> list[int]:
    """Converts a PC keyboard key name into MIDI notes using a custom map or base keymap + octave/transpose."""
    custom = profile_data.get("custom_mapping", {})
    if key_name in custom:
        return [m for spn in custom[key_name] if (m := spn_to_midi(spn)) is not None]
    if key_name in base_keymap:
        note = int(base_keymap[key_name]) + (int(profile_data.get("octave", 4)) - 4) * 12
        if shift_active and (note % 12) not in (4, 11):
            note += 1
        note += int(profile_data.get("transpose", 0))
        if 0 <= note <= 127:
            return [note]
    return []

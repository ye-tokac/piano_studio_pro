"""Pure note-sequence, step, and label generators for scale and chord exercises."""

from typing import Dict, List, Tuple

from src.utils.music_theory import CHORDS_DICT, NOTE_NAMES, SCALES_DICT, midi_to_spn


def compute_scale_or_chord_notes(
    mode_txt: str,
    root_name: str,
    chosen_type: str,
    octave: int,
    dir_or_inv: str,
) -> Tuple[bool, List[int], str]:
    """Compute target MIDI note sequence for the selected mode, root, type, octave, and direction/inversion."""
    is_chord = "Akor" in mode_txt
    root_idx = NOTE_NAMES.index(root_name) if root_name in NOTE_NAMES else 0
    root_midi = (int(octave) + 1) * 12 + root_idx

    if is_chord:
        intervals = list(CHORDS_DICT.get(chosen_type, [0, 4, 7]))
        if "1. Çevrim" in dir_or_inv and len(intervals) >= 3:
            intervals = intervals[1:] + [intervals[0] + 12]
        elif "2. Çevrim" in dir_or_inv and len(intervals) >= 3:
            intervals = intervals[2:] + [intervals[0] + 12, intervals[1] + 12]
        seq = [root_midi + iv for iv in intervals if 21 <= root_midi + iv <= 108]
    else:
        intervals = list(SCALES_DICT.get(chosen_type, [0, 2, 4, 5, 7, 9, 11, 12]))
        asc_notes = [root_midi + iv for iv in intervals if 21 <= root_midi + iv <= 108]
        if "Yalnızca Çıkıcı" in dir_or_inv:
            seq = asc_notes
        elif "Yalnızca İnici" in dir_or_inv:
            seq = list(reversed(asc_notes))
        else:
            seq = asc_notes + list(reversed(asc_notes[:-1]))

    title = f"{root_name} {chosen_type} ({dir_or_inv.split(' (')[0]})"
    return is_chord, seq, title


def build_scale_chord_musicxml_steps(
    seq: List[int],
    is_chord: bool,
    include_arpeggio_preview: bool = False,
) -> List[Dict[str, set]]:
    """Build a step list for MusicXML preview from a scale or chord sequence."""
    if is_chord:
        steps: List[Dict[str, set]] = []
        if include_arpeggio_preview:
            steps.extend(
                {"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}}
                for n in seq
            )
        steps.append(
            {
                "rh": {n for n in seq if n >= 60},
                "lh": {n for n in seq if n < 60},
                "all": set(seq),
            }
        )
        return steps

    return [
        {"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}}
        for n in seq
    ]


def build_scale_progress_html(seq: List[int], current_idx: int) -> str:
    """Build rich HTML text showing scale progress."""
    parts: List[str] = []
    for idx, note in enumerate(seq):
        spn = midi_to_spn(note)
        if idx < current_idx:
            parts.append(f"<span style='color:#06d6a0;'>✓{spn}</span>")
        elif idx == current_idx:
            parts.append(f"<span style='color:#ffd166; font-weight:bold;'>[{spn}]</span>")
        else:
            parts.append(f"<span style='color:#a8f0d8;'>{spn}</span>")
    return " → ".join(parts)


def format_notes_with_fingers(notes: List[int], fingers_map: Dict[int, int]) -> str:
    """Format a note list with finger numbers into a readable SPN string."""
    return " + ".join(
        f"{midi_to_spn(n)}[P:{fingers_map[n]}]" if n in fingers_map else midi_to_spn(n)
        for n in notes
    )

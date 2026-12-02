"""Scientific pitch notation (SPN), scales, intervals, and live chord detection."""

from typing import Dict, Iterable, List, Optional, Set, Tuple

from src.utils.i18n import get_language

NOTE_NAMES: List[str] = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

_FLAT_TO_SHARP: Dict[str, str] = {
    "DB": "C#",
    "EB": "D#",
    "GB": "F#",
    "AB": "G#",
    "BB": "A#",
}

SCALES_DICT: Dict[str, List[int]] = {
    "Majör (Ionian)": [0, 2, 4, 5, 7, 9, 11, 12],
    "Doğal Minör (Aeolian)": [0, 2, 3, 5, 7, 8, 10, 12],
    "Harmonik Minör": [0, 2, 3, 5, 7, 8, 11, 12],
    "Melodik Minör": [0, 2, 3, 5, 7, 9, 11, 12],
    "Dorian": [0, 2, 3, 5, 7, 9, 10, 12],
    "Phrygian": [0, 1, 3, 5, 7, 8, 10, 12],
    "Lydian": [0, 2, 4, 6, 7, 9, 11, 12],
    "Mixolydian": [0, 2, 4, 5, 7, 9, 10, 12],
    "Majör Pentatonik": [0, 2, 4, 7, 9, 12],
    "Minör Pentatonik": [0, 3, 5, 7, 10, 12],
    "Blues Gamı": [0, 3, 5, 6, 7, 10, 12],
    "Kromatik (Yarım Ses)": list(range(13)),
}

CHORDS_DICT: Dict[str, List[int]] = {
    "Majör Üçlü (Maj)": [0, 4, 7],
    "Minör Üçlü (Min)": [0, 3, 7],
    "Eksik Üçlü (Dim)": [0, 3, 6],
    "Artmış Üçlü (Aug)": [0, 4, 8],
    "Askıda İkili (Sus2)": [0, 2, 7],
    "Askıda Dörtlü (Sus4)": [0, 5, 7],
    "Majör Yedili (Maj7)": [0, 4, 7, 11],
    "Minör Yedili (Min7)": [0, 3, 7, 10],
    "Dominant Yedili (Dom7)": [0, 4, 7, 10],
    "Yarı Eksik Yedili (m7b5)": [0, 3, 6, 10],
    "Tam Eksik Yedili (Dim7)": [0, 3, 6, 9],
}

INTERVAL_NAMES_TR: Dict[int, str] = {
    0: "Tam Birli (Unison)",
    1: "Küçük İkili (m2)",
    2: "Büyük İkili (M2)",
    3: "Küçük Üçlü (m3)",
    4: "Büyük Üçlü (M3)",
    5: "Tam Dörtlü (P4)",
    6: "Artmış Dörtlü / Triton (TT)",
    7: "Tam Beşli (P5)",
    8: "Küçük Altılı (m6)",
    9: "Büyük Altılı (M6)",
    10: "Küçük Yedili (m7)",
    11: "Büyük Yedili (M7)",
    12: "Tam Sekizli (Oktav)",
}

INTERVAL_NAMES_EN: Dict[int, str] = {
    0: "Unison",
    1: "Minor 2nd (m2)",
    2: "Major 2nd (M2)",
    3: "Minor 3rd (m3)",
    4: "Major 3rd (M3)",
    5: "Perfect 4th (P4)",
    6: "Tritone (TT)",
    7: "Perfect 5th (P5)",
    8: "Minor 6th (m6)",
    9: "Major 6th (M6)",
    10: "Minor 7th (m7)",
    11: "Major 7th (M7)",
    12: "Octave (P8)",
}

CHORD_RECOGNITION_TEMPLATES: List[Tuple[Set[int], str]] = [
    ({0, 4, 7}, ""),
    ({0, 3, 7}, "m"),
    ({0, 3, 6}, "dim"),
    ({0, 4, 8}, "aug"),
    ({0, 2, 7}, "sus2"),
    ({0, 5, 7}, "sus4"),
    ({0, 7}, "5"),
    ({0, 4, 7, 11}, "maj7"),
    ({0, 4, 11}, "maj7(no5)"),
    ({0, 3, 7, 10}, "m7"),
    ({0, 3, 10}, "m7(no5)"),
    ({0, 4, 7, 10}, "7"),
    ({0, 4, 10}, "7(no5)"),
    ({0, 3, 6, 10}, "m7b5"),
    ({0, 3, 6, 9}, "dim7"),
    ({0, 3, 7, 11}, "m(maj7)"),
    ({0, 4, 7, 9}, "6"),
    ({0, 3, 7, 9}, "m6"),
    ({0, 2, 4, 7}, "add9"),
    ({0, 2, 3, 7}, "m(add9)"),
    ({0, 2, 4, 7, 10}, "9"),
    ({0, 2, 4, 7, 11}, "maj9"),
    ({0, 2, 3, 7, 10}, "m9"),
    ({0, 5, 7, 10}, "7sus4"),
]

_EXTRA_EXTENSION_LABELS: Dict[int, str] = {
    1: "(b9)",
    2: "(add9)",
    5: "(11)",
    6: "(#11)",
    8: "(b13)",
    9: "(13)",
}


def midi_to_spn(midi_val: int) -> str:
    """Convert a MIDI note number (0-127) to SPN text."""
    if not (0 <= midi_val <= 127):
        return "---"
    return f"{NOTE_NAMES[midi_val % 12]}{(midi_val // 12) - 1}"


def spn_to_midi(spn_str: str) -> Optional[int]:
    """Convert SPN text (e.g., 'C4', 'Bb3') to a MIDI note number."""
    if not isinstance(spn_str, str):
        return None
    spn = spn_str.strip().upper()
    if not spn:
        return None
    if len(spn) >= 3 and spn[1] in ("#", "B"):
        note_part, oct_part = spn[:2], spn[2:]
        if note_part.endswith("B"):
            note_part = _FLAT_TO_SHARP.get(note_part, note_part)
    else:
        note_part, oct_part = spn[:1], spn[1:]
    try:
        if note_part in NOTE_NAMES:
            midi_val = (int(oct_part) + 1) * 12 + NOTE_NAMES.index(note_part)
            if 0 <= midi_val <= 127:
                return midi_val
    except ValueError:
        return None
    return None


ALL_88_NOTES_SPN: List[str] = [midi_to_spn(m) for m in range(21, 109)]


def _score_chord_match(
    pcs: Set[int], bass_pc: int
) -> Optional[Tuple[int, str]]:
    """Find the highest-scoring root and chord suffix for a set of pitch classes."""
    best_match: Optional[Tuple[int, str]] = None
    best_score = -999
    for root_pc in range(12):
        rel_pcs = {(pc - root_pc) % 12 for pc in pcs}
        if 0 not in rel_pcs:
            continue
        bass_bonus = 15 if root_pc == bass_pc else 0
        for tmpl_set, suffix in CHORD_RECOGNITION_TEMPLATES:
            if rel_pcs == tmpl_set:
                score = 100 + len(tmpl_set) * 5 + bass_bonus
                if score > best_score:
                    best_score = score
                    best_match = (root_pc, suffix)
            elif tmpl_set.issubset(rel_pcs) and len(rel_pcs) - len(tmpl_set) == 1:
                extra = next(iter(rel_pcs - tmpl_set))
                ext_lbl = _EXTRA_EXTENSION_LABELS.get(extra)
                if ext_lbl:
                    score = 75 + len(tmpl_set) * 4 + bass_bonus
                    if score > best_score:
                        best_score = score
                        best_match = (root_pc, f"{suffix}{ext_lbl}")
    return best_match


def detect_live_chord(midi_notes: Iterable[int]) -> str:
    """Detect a single note, interval, or chord name from currently pressed MIDI notes."""
    notes = sorted({int(n) for n in midi_notes if 0 <= int(n) <= 127})
    if not notes:
        return "---"
    is_tr = get_language() == "tr"
    if len(notes) == 1:
        single_lbl = "(Tek Nota)" if is_tr else "(Single Note)"
        return f"{midi_to_spn(notes[0])} {single_lbl}"
    if len(notes) == 2:
        semi = abs(notes[1] - notes[0])
        iv_key = semi if semi <= 12 else (semi % 12)
        if is_tr:
            iv_name = INTERVAL_NAMES_TR.get(iv_key, f"{semi} Yarım Ses")
        else:
            iv_name = INTERVAL_NAMES_EN.get(iv_key, f"{semi} Semitones")
        return f"{midi_to_spn(notes[0])}-{midi_to_spn(notes[1])} [{iv_name}]"

    bass_pc = notes[0] % 12
    pcs = {n % 12 for n in notes}
    best_match = _score_chord_match(pcs, bass_pc)
    if best_match is not None:
        root_pc, suffix = best_match
        root_name = NOTE_NAMES[root_pc]
        bass_name = NOTE_NAMES[bass_pc]
        if root_pc != bass_pc:
            return f"{root_name}{suffix}/{bass_name}"
        return f"{root_name}{suffix}"

    return " + ".join(NOTE_NAMES[n % 12] for n in notes[:4])

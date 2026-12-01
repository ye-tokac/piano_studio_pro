"""Anatomical piano fingering engine for scales, chords, and melodic lines."""

from typing import Dict, List, Optional, Tuple

BLACK_KEY_PCS = frozenset({1, 3, 6, 8, 10})

SCALE_RH_FINGERS: Dict[str, List[int]] = {
    "C": [1, 2, 3, 1, 2, 3, 4, 5],
    "G": [1, 2, 3, 1, 2, 3, 4, 5],
    "D": [1, 2, 3, 1, 2, 3, 4, 5],
    "A": [1, 2, 3, 1, 2, 3, 4, 5],
    "E": [1, 2, 3, 1, 2, 3, 4, 5],
    "B": [1, 2, 3, 1, 2, 3, 4, 5],
    "F": [1, 2, 3, 4, 1, 2, 3, 4],
    "C#": [2, 3, 1, 2, 3, 4, 1, 2],
    "D#": [3, 1, 2, 3, 4, 1, 2, 3],
    "F#": [2, 3, 4, 1, 2, 3, 1, 2],
    "G#": [3, 4, 1, 2, 3, 1, 2, 3],
    "A#": [2, 1, 2, 3, 1, 2, 3, 4],
}

SCALE_LH_FINGERS: Dict[str, List[int]] = {
    "C": [5, 4, 3, 2, 1, 3, 2, 1],
    "G": [5, 4, 3, 2, 1, 3, 2, 1],
    "D": [5, 4, 3, 2, 1, 3, 2, 1],
    "A": [5, 4, 3, 2, 1, 3, 2, 1],
    "E": [5, 4, 3, 2, 1, 3, 2, 1],
    "F": [5, 4, 3, 2, 1, 3, 2, 1],
    "B": [4, 3, 2, 1, 4, 3, 2, 1],
    "C#": [3, 2, 1, 4, 3, 2, 1, 3],
    "D#": [2, 1, 4, 3, 2, 1, 3, 2],
    "F#": [4, 3, 2, 1, 3, 2, 1, 4],
    "G#": [3, 2, 1, 4, 3, 2, 1, 3],
    "A#": [3, 2, 1, 4, 3, 2, 1, 2],
}


def compute_chord_fingers(notes: List[int], is_right: bool) -> List[int]:
    """Return an anatomical finger list based on semitone intervals between chord notes."""
    n_cnt = len(notes)
    if n_cnt == 0:
        return []
    if n_cnt == 1:
        is_black = (notes[0] % 12) in BLACK_KEY_PCS
        return [2 if is_black else (1 if is_right else 5)]
    if n_cnt == 2:
        span = notes[1] - notes[0]
        if span <= 2:
            return [1, 2] if is_right else [2, 1]
        if span <= 5:
            return [1, 3] if is_right else [3, 1]
        if span <= 8:
            return [1, 4] if is_right else [4, 1]
        return [1, 5] if is_right else [5, 1]
    if n_cnt == 3:
        low_iv = notes[1] - notes[0]
        high_iv = notes[2] - notes[1]
        if is_right:
            return [1, 2, 5] if (high_iv >= 5 and low_iv <= 4) else [1, 3, 5]
        return [5, 2, 1] if (low_iv >= 5 and high_iv <= 4) else [5, 3, 1]
    if n_cnt == 4:
        return [1, 2, 3, 5] if is_right else [5, 3, 2, 1]
    if is_right:
        return [1, 2, 3, 4, 5][:n_cnt] + [5] * max(0, n_cnt - 5)
    return [5, 4, 3, 2, 1][:n_cnt] + [1] * max(0, n_cnt - 5)


def compute_scale_or_chord_Traversal_fingers(
    seq: List[int], is_chord: bool, root_name: str = "C", dir_text: str = ""
) -> List[int]:
    """Generate a standard fingering sequence for scale or chord exercises."""
    if not seq:
        return []
    is_lh = (sum(seq) / len(seq)) < 60
    if is_chord:
        if len(seq) == 3 and not is_lh and "1. Çevrim" in dir_text:
            return [1, 2, 5]
        return compute_chord_fingers(sorted(seq), is_right=not is_lh)

    base_pat = (SCALE_LH_FINGERS if is_lh else SCALE_RH_FINGERS).get(
        root_name, [1, 2, 3, 1, 2, 3, 4, 5]
    )
    if "Yalnızca İnici" in dir_text:
        rev_pat = list(reversed(base_pat))
        return [rev_pat[i % len(rev_pat)] for i in range(len(seq))]
    if "Yalnızca Çıkıcı" in dir_text:
        return [base_pat[i % len(base_pat)] for i in range(len(seq))]
    asc_len = (len(seq) + 1) // 2
    asc_f = [base_pat[i % len(base_pat)] for i in range(asc_len)]
    return asc_f + list(reversed(asc_f[:-1]))[: max(0, len(seq) - asc_len)]


def _lookup_xml_finger(
    xml_finger_map: Dict[Tuple[float, int], int], t_sec: float, midi_val: int, tol: float = 0.05
) -> Optional[int]:
    """Find a matching finger in the MusicXML finger map within the given time tolerance."""
    exact = xml_finger_map.get((round(t_sec, 3), midi_val))
    if exact:
        return exact
    for (tk, mv), f_val in xml_finger_map.items():
        if mv == midi_val and abs(tk - t_sec) <= tol:
            return f_val
    return None


def _transition_cost(
    prev_note: int, prev_f: int, curr_note: int, curr_f: int, is_right: bool
) -> float:
    """Compute the anatomical cost of transitioning between two consecutive single notes."""
    diff = curr_note - prev_note
    if diff == 0:
        return 0.0 if curr_f == prev_f else 6.0

    # Finger number increases upward in the right hand and decreases upward in the left hand
    f_delta = (curr_f - prev_f) if is_right else (prev_f - curr_f)
    cost = 0.0

    # Penalty for thumb (1) and pinky (5) on black keys
    if (curr_note % 12) in BLACK_KEY_PCS:
        if curr_f == 1:
            cost += 8.0
        elif curr_f == 5:
            cost += 3.5

    # Direction alignment and thumb-under / cross-over transitions
    if (diff > 0 and f_delta > 0) or (diff < 0 and f_delta < 0):
        ideal_semitones = abs(f_delta) * 2.0
        cost += abs(abs(diff) - ideal_semitones) * 0.9
        if abs(diff) > 10:
            cost += 4.0
    elif (diff > 0 and f_delta < 0) or (diff < 0 and f_delta > 0):
        # Natural thumb-under / cross-over transition (1 <-> 3 or 1 <-> 4)
        if (prev_f == 1 and curr_f in (2, 3, 4)) or (curr_f == 1 and prev_f in (2, 3, 4)):
            cost += 2.0 + abs(abs(diff) - 2.0) * 0.6
        else:
            cost += 9.0 + abs(diff) * 0.5
    else:
        # Using the same finger on a different note (penalized unless a large leap)
        cost += 5.5 if abs(diff) <= 5 else 2.5

    return cost


def _solve_monophonic_fingerings(
    notes: List[int],
    explicit: List[Optional[int]],
    is_right: bool,
) -> List[int]:
    """Find the most ergonomic monophonic fingering sequence via Viterbi dynamic programming."""
    n = len(notes)
    if n == 0:
        return []
    dp: List[Dict[int, float]] = [{} for _ in range(n)]
    back: List[Dict[int, int]] = [{} for _ in range(n)]

    for f in range(1, 6):
        if explicit[0] and explicit[0] != f:
            continue
        is_black = (notes[0] % 12) in BLACK_KEY_PCS
        init_cost = (8.0 if f == 1 else (3.0 if f == 5 else 0.0)) if is_black else 0.0
        dp[0][f] = init_cost

    for i in range(1, n):
        candidates = [explicit[i]] if explicit[i] else [1, 2, 3, 4, 5]
        for cf in candidates:
            best_c = float("inf")
            best_pf = 1
            for pf, prev_cost in dp[i - 1].items():
                c = prev_cost + _transition_cost(notes[i - 1], pf, notes[i], cf, is_right)
                if c < best_c:
                    best_c = c
                    best_pf = pf
            dp[i][cf] = best_c
            back[i][cf] = best_pf

    last_f = min(dp[-1], key=dp[-1].get)
    result = [0] * n
    result[-1] = last_f
    for i in range(n - 1, 0, -1):
        result[i - 1] = back[i][result[i]]
    return result


def compute_smart_hand_fingerings_for_steps(
    steps: List[dict], xml_finger_map: Optional[Dict[Tuple[float, int], int]] = None
) -> None:
    """Compute fingering numbers for right- and left-hand notes across the step list."""
    f_map = xml_finger_map or {}

    def assign_hand_stream(hand_key: str, is_right: bool) -> None:
        mono_indices: List[int] = []
        mono_notes: List[int] = []
        mono_explicit: List[Optional[int]] = []

        for idx, st in enumerate(steps):
            fingers_dict = st.setdefault("fingers", {})
            h_notes = sorted(st.get(hand_key, set()))
            if not h_notes:
                continue
            t_sec = float(st.get("time", 0.0))
            if len(h_notes) >= 2:
                chord_f = compute_chord_fingers(h_notes, is_right)
                for idx_n, m_val in enumerate(h_notes):
                    exp_f = _lookup_xml_finger(f_map, t_sec, m_val)
                    fingers_dict[m_val] = exp_f if exp_f else chord_f[min(idx_n, len(chord_f) - 1)]
            else:
                m_val = h_notes[0]
                mono_indices.append(idx)
                mono_notes.append(m_val)
                mono_explicit.append(_lookup_xml_finger(f_map, t_sec, m_val))

        if mono_notes:
            solved = _solve_monophonic_fingerings(mono_notes, mono_explicit, is_right)
            for step_idx, m_val, f_val in zip(mono_indices, mono_notes, solved):
                steps[step_idx].setdefault("fingers", {})[m_val] = int(max(1, min(5, f_val)))

    assign_hand_stream("rh", True)
    assign_hand_stream("lh", False)

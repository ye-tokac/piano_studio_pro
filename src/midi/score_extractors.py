"""Low-level MusicXML (music21) and MIDI (mido) note, tempo, and track extractors."""

from typing import Any, Callable, Optional

import mido

from src.midi.musicxml_builder import DYN_VEL_MAP
from src.utils.logger import logger


def sanitize_overlapping_notes(raw_notes: list[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    """Cleans up and trims overlapping or simultaneous notes at the same pitch."""
    if not raw_notes:
        return []
    by_pitch: dict[int, list[list[Any]]] = {}
    for item in raw_notes:
        by_pitch.setdefault(int(item[2]), []).append(list(item))

    cleaned: list[tuple[Any, ...]] = []
    for n_list in by_pitch.values():
        n_list.sort(key=lambda x: float(x[0]))
        dedup: list[list[Any]] = []
        for curr in n_list:
            if dedup and abs(float(curr[0]) - float(dedup[-1][0])) < 0.006:
                dedup[-1][1] = max(float(curr[1]), float(dedup[-1][1]))
                dedup[-1][4] = max(int(curr[4]), int(dedup[-1][4]))
            else:
                dedup.append(curr)
        for i in range(len(dedup) - 1):
            onset_i, dur_i = float(dedup[i][0]), float(dedup[i][1])
            next_onset = float(dedup[i + 1][0])
            if onset_i + dur_i > next_onset - 0.004:
                dedup[i][1] = max(0.015, round(next_onset - onset_i - 0.004, 4))
        cleaned.extend(tuple(x) for x in dedup)

    cleaned.sort(key=lambda x: (float(x[0]), int(x[2])))
    return cleaned


def build_m21_tempo_converter(flat_score: Any) -> Callable[[float], float]:
    """Builds a quarterLength-to-seconds converter function from music21 flatten() output."""
    segments: list[tuple[float, float, float, float]] = []
    try:
        curr_sec = 0.0
        for st_ql, end_ql, mm in flat_score.metronomeMarkBoundaries():
            q_bpm: Optional[float] = None
            if mm is not None:
                q_bpm = getattr(mm, "getQuarterBPM", lambda: None)() or getattr(mm, "number", None)
            bpm_val = max(20.0, float(q_bpm)) if q_bpm else 120.0
            spq = 60.0 / bpm_val
            segments.append((float(st_ql), float(end_ql), curr_sec, spq))
            curr_sec += max(0.0, float(end_ql) - float(st_ql)) * spq
    except (AttributeError, TypeError, ValueError) as exc:
        logger.info(f"Could not read metronome boundary, defaulting to 120 BPM: {exc}")

    if not segments:
        segments.append((0.0, 999999.0, 0.0, 0.5))

    def ql_to_sec(ql_val: float) -> float:
        q = max(0.0, float(ql_val))
        for st_q, end_q, st_s, spq in segments:
            if st_q <= q <= end_q:
                return st_s + (q - st_q) * spq
        last_st_q, _, last_st_s, last_spq = segments[-1]
        return last_st_s + (q - last_st_q) * last_spq

    return ql_to_sec


def build_m21_dynamic_lookup(flat_score: Any, m21_mod: Any) -> Callable[[float], int]:
    """Returns dynamic velocity by quarterLength position from music21 flatten() output."""
    dyn_points: list[tuple[float, int]] = []
    for dyn in flat_score.getElementsByClass(m21_mod.dynamics.Dynamic):
        d_val = (dyn.value or "").strip().lower()
        if d_val in DYN_VEL_MAP:
            vel = DYN_VEL_MAP[d_val]
        elif dyn.volumeScalar is not None:
            vel = int(round(max(0.15, min(1.0, float(dyn.volumeScalar))) * 120))
        else:
            vel = 84
        dyn_points.append((float(dyn.offset), vel))
    dyn_points.sort(key=lambda x: x[0])

    def get_dyn_vel_at(ql_val: float) -> int:
        vel_curr = 84
        for d_ql, d_vel in dyn_points:
            if d_ql <= ql_val + 0.01:
                vel_curr = d_vel
            else:
                break
        return vel_curr

    return get_dyn_vel_at


def _apply_element_articulations(
    el: Any, base_vel: int, dur_sec: float, is_grace: bool,
    staff_id: int, onset_sec: float, xml_fingers: dict[tuple[float, int], int],
) -> tuple[int, float]:
    """Applies articulation and fingering markings of a note element."""
    if getattr(el, "volume", None) and el.volume.velocity is not None:
        return int(el.volume.velocity), dur_sec
    for art in getattr(el, "articulations", None) or []:
        aname = art.classes[0].lower() if art.classes else ""
        if "strongaccent" in aname:
            base_vel = min(127, base_vel + 16)
        elif "accent" in aname:
            base_vel = min(127, base_vel + 10)
        elif "staccato" in aname and not is_grace:
            dur_sec = max(0.025, dur_sec * 0.55)
        elif "fingering" in aname and getattr(art, "fingerNumber", None) and el.isNote:
            f_str = str(art.fingerNumber).strip()
            if f_str.isdigit() and 1 <= int(f_str) <= 5:
                xml_fingers[(round(onset_sec, 3), int(el.pitch.midi))] = int(f_str)
    if staff_id == 2:
        base_vel = max(20, base_vel - 4)
    return base_vel, dur_sec


def extract_m21_part_notes(
    part: Any, default_staff_id: int, ql_to_sec: Callable[[float], float],
    get_dyn_vel_at: Callable[[float], int], xml_fingers: dict[tuple[float, int], int],
) -> list[tuple[float, float, int, int, int, float]]:
    """Extracts all notes and chords within a single music21 Part/PartStaff."""
    try:
        p_stripped = part.stripTies(inPlace=False)
    except Exception as exc:
        logger.info(f"Skipped stripTies: {exc}")
        p_stripped = part
    notes_out: list[tuple[float, float, int, int, int, float]] = []
    grace_idx, last_grace_ql = 0, -1.0

    for el in p_stripped.flatten().notes:
        ql_start, ql_dur, is_grace = float(el.offset), float(el.duration.quarterLength), bool(el.duration.isGrace)
        if is_grace:
            grace_idx = (grace_idx + 1) if abs(ql_start - last_grace_ql) < 0.001 else 0
            last_grace_ql = ql_start
            onset_sec, dur_sec = max(0.0, ql_to_sec(ql_start) - 0.045 + (grace_idx * 0.022)), 0.045
        elif ql_dur <= 0.0:
            continue
        else:
            onset_sec = ql_to_sec(ql_start)
            dur_sec = max(0.025, ql_to_sec(ql_start + ql_dur) - onset_sec)

        el_staff = getattr(el, "staffNumber", None)
        staff_id = int(el_staff) if el_staff in (1, 2) else default_staff_id
        base_vel, dur_sec = _apply_element_articulations(
            el, get_dyn_vel_at(ql_start), dur_sec, is_grace, staff_id, onset_sec, xml_fingers
        )
        for n_obj in (el.notes if el.isChord else ([el] if el.isNote else [])):
            m_num = int(n_obj.pitch.midi)
            if 21 <= m_num <= 108:
                n_vel = getattr(getattr(n_obj, "volume", None), "velocity", None)
                v_final = max(1, min(127, int(n_vel) if n_vel is not None else base_vel))
                notes_out.append((round(onset_sec, 4), round(dur_sec, 4), m_num, staff_id, v_final, round(ql_start, 4)))
    return notes_out


def assign_midi_track_staves(mid: mido.MidiFile, active_tracks: list[int]) -> dict[int, int]:
    """Determines the right (1) or left (2) hand staff for each track in multi-track MIDI files."""
    track_staff_map: dict[int, int] = {}
    if len(active_tracks) < 2:
        return track_staff_map
    track_avgs: list[tuple[float, int]] = []
    for ti in active_tracks:
        tr = mid.tracks[ti]
        t_name = " ".join(str(getattr(m, "name", "") or "") for m in tr if m.type == "track_name").lower()
        pitches = [m.note for m in tr if m.type == "note_on" and m.velocity > 0]
        avg_p = (sum(pitches) / len(pitches)) if pitches else 60.0
        if any(k in t_name for k in ("left", "bass", "lh", "sol")):
            track_staff_map[ti] = 2
        elif any(k in t_name for k in ("right", "treble", "rh", "sağ", "sag")):
            track_staff_map[ti] = 1
        else:
            track_avgs.append((avg_p, ti))
    track_avgs.sort(key=lambda x: x[0], reverse=True)
    for rank_idx, (_avg_p, ti) in enumerate(track_avgs):
        track_staff_map[ti] = 1 if rank_idx == 0 else 2
    return track_staff_map


def ticks_to_sec_with_map(target_tick: int, tempo_map: list[tuple[int, int]], tpb: int) -> float:
    """Converts a MIDI tick position to seconds via the tempo map."""
    sec, last_tick, current_tempo = 0.0, 0, 500000
    for t_tick, t_val in tempo_map:
        if target_tick <= t_tick:
            break
        sec += mido.tick2second(t_tick - last_tick, tpb, current_tempo)
        last_tick, current_tempo = t_tick, t_val
    return sec + mido.tick2second(max(0, target_tick - last_tick), tpb, current_tempo)


def iter_track_with_abs_ticks(track: Any) -> list[tuple[int, Any]]:
    """Returns messages in a MIDI track paired with their absolute tick timestamps."""
    out: list[tuple[int, Any]] = []
    abs_tick = 0
    for msg in track:
        abs_tick += msg.time
        out.append((abs_tick, msg))
    return out


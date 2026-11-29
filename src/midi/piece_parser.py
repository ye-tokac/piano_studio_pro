"""MusicXML (.xml/.musicxml/.mxl) ve MIDI (.mid) adım kuyruğu ve notasyon çözümleyicisi."""

import hashlib
import os
import pickle
import xml.etree.ElementTree as ET
from typing import Any, Optional

import mido
from PyQt6.QtCore import QThread, pyqtSignal

from src.education.fingering import compute_smart_hand_fingerings_for_steps
from src.education.notation_cache import get_or_build_cached_notation_xml
from src.midi.musicxml_builder import (
    CC_TO_PEDAL, DYN_VEL_MAP, MIDI_PC_TO_STEP_ALTER, PEDAL_TO_CC, div_to_xml_type_and_dot,
    extract_pedal_spans_from_events, extract_xml_pedal_cc_with_m21_map,
    read_raw_musicxml_string, steps_to_musicxml, strip_xml_ns,
)
from src.midi.score_extractors import (
    assign_midi_track_staves, build_m21_dynamic_lookup, build_m21_tempo_converter,
    extract_m21_part_notes, iter_track_with_abs_ticks, sanitize_overlapping_notes, ticks_to_sec_with_map,
)
from src.utils.constants import CONFIG_DIR
from src.utils.logger import logger


class PieceStepParser:
    """music21 tabanlı MusicXML ve MIDI Adım Kuyruğu, Pedal ve Notasyon Çözümleyicisi."""

    CC_TO_PEDAL = CC_TO_PEDAL
    PEDAL_TO_CC = PEDAL_TO_CC
    MIDI_PC_TO_STEP_ALTER = MIDI_PC_TO_STEP_ALTER
    DYN_VEL_MAP = DYN_VEL_MAP
    MIDI_WARN_TEXT = (
        "⚠️ MIDI Recording Warning: MIDI files do not directly store right/left hand (staff) separation and "
        "may not distinguish chords with 100% accuracy due to millisecond timing differences in human playing "
        "(45 ms quantization window and Track / Channel / Middle C [C4] separation are applied). "
        "For exact hand separation and original sheet music engraving, MusicXML (.xml / .mxl) is recommended."
    )
    _strip_ns = staticmethod(strip_xml_ns)
    read_raw_musicxml_string = staticmethod(read_raw_musicxml_string)
    _div_to_xml_type_and_dot = staticmethod(div_to_xml_type_and_dot)
    steps_to_musicxml = staticmethod(steps_to_musicxml)
    extract_pedal_spans_from_events = staticmethod(extract_pedal_spans_from_events)
    _extract_xml_pedal_cc_with_m21_map = staticmethod(extract_xml_pedal_cc_with_m21_map)
    _sanitize_overlapping_notes = staticmethod(sanitize_overlapping_notes)
    _ticks_to_sec_with_map = staticmethod(ticks_to_sec_with_map)

    @classmethod
    def _get_cache_path(cls, filepath: str, quantize_ms: int = 45) -> Optional[str]:
        try:
            cache_dir = os.path.join(CONFIG_DIR, "cache", "parsed_pieces")
            os.makedirs(cache_dir, exist_ok=True)
            stat = os.stat(filepath)
            raw_key = f"{os.path.abspath(filepath)}:{stat.st_mtime}:{stat.st_size}:{quantize_ms}"
            return os.path.join(cache_dir, f"{hashlib.md5(raw_key.encode('utf-8')).hexdigest()}.pkl")
        except OSError:
            return None

    @classmethod
    def parse_file(cls, filepath: str, quantize_ms: int = 45) -> dict[str, Any]:
        if not filepath or not os.path.exists(filepath):
            raise FileNotFoundError(f"File not found: {filepath}")
        cache_path = cls._get_cache_path(filepath, quantize_ms)
        if cache_path and os.path.exists(cache_path):
            try:
                with open(cache_path, "rb") as f:
                    cached = pickle.load(f)
                if isinstance(cached, dict) and "steps" in cached and "events" in cached:
                    return cached
            except (OSError, pickle.PickleError, EOFError) as exc:
                logger.info(f"Failed to read piece cache, re-parsing: {exc}")

        ext = os.path.splitext(filepath)[1].lower()
        if ext in (".xml", ".musicxml", ".mxl"):
            res = cls.parse_musicxml(filepath)
        elif ext in (".mid", ".midi"):
            res = cls.parse_midi(filepath, quantize_sec=quantize_ms / 1000.0)
        else:
            raise ValueError(f"Unsupported file format: {ext}")

        if cache_path and res:
            try:
                with open(cache_path, "wb") as f:
                    pickle.dump(res, f, protocol=pickle.HIGHEST_PROTOCOL)
            except (OSError, pickle.PickleError) as exc:
                logger.info(f"Failed to write piece cache: {exc}")
        return res

    @classmethod
    def parse_musicxml(cls, filepath: str) -> dict[str, Any]:
        import music21

        raw_xml_str = read_raw_musicxml_string(filepath)
        score = music21.converter.parse(filepath)
        if hasattr(score, "toSoundingPitch"):
            try:
                score = score.toSoundingPitch()
            except Exception as exc:
                logger.info(f"Skipped toSoundingPitch: {exc}")

        flat_score = score.flatten()
        ql_to_sec = build_m21_tempo_converter(flat_score)
        get_dyn_vel_at = build_m21_dynamic_lookup(flat_score, music21)

        p_staves = list(score.getElementsByClass(music21.stream.PartStaff)) if hasattr(music21.stream, "PartStaff") else []
        parts = p_staves if len(p_staves) >= 2 else (list(score.parts) if getattr(score, "parts", None) else [score])
        parts = [p for p in parts if "ossia" not in str(getattr(p, "partName", "") or "").lower()] or parts

        measure_ql_map = {i: float(m.offset) for i, m in enumerate(parts[0].getElementsByClass(music21.stream.Measure))}
        xml_fingers: dict[tuple[float, int], int] = {}
        raw_notes: list[tuple[float, float, int, int, int, float]] = []
        for idx, part in enumerate(parts):
            pid = str(getattr(part, "id", "") or "")
            def_staff = 1 if pid.endswith("Staff1") else (2 if pid.endswith("Staff2") else (1 if idx == 0 else 2))
            raw_notes.extend(extract_m21_part_notes(part, def_staff, ql_to_sec, get_dyn_vel_at, xml_fingers))
        cls._temp_xml_fingers = xml_fingers

        cc_events: list[dict[str, Any]] = []
        try:
            cc_events = extract_xml_pedal_cc_with_m21_map(ET.fromstring(raw_xml_str.encode("utf-8")), measure_ql_map, ql_to_sec)
        except ET.ParseError as exc:
            logger.warn(f"Failed to parse XML pedal tree: {exc}")

        return cls._build_steps_and_events(os.path.basename(filepath), raw_notes, cc_events, False, 0.015, raw_xml_str)

    @classmethod
    def parse_midi(cls, filepath: str, quantize_sec: float = 0.045) -> dict[str, Any]:
        mid = mido.MidiFile(filepath)
        tpb = max(1, mid.ticks_per_beat)
        tempo_changes = sorted(
            (abs_t, msg.tempo) for tr in mid.tracks
            for abs_t, msg in iter_track_with_abs_ticks(tr) if msg.type == "set_tempo"
        )
        active_tracks = [i for i, tr in enumerate(mid.tracks) if any(m.type == "note_on" and m.velocity > 0 for m in tr)]
        track_staff_map = assign_midi_track_staves(mid, active_tracks)
        raw_notes: list[tuple[float, float, int, int, int, float]] = []
        cc_events: list[dict[str, Any]] = []

        for t_idx, tr in enumerate(mid.tracks):
            open_notes: dict[tuple[int, int], tuple[float, int, int, float]] = {}
            for abs_tick, msg in iter_track_with_abs_ticks(tr):
                if msg.is_meta:
                    continue
                curr_sec = ticks_to_sec_with_map(abs_tick, tempo_changes, tpb)
                curr_ql = abs_tick / float(tpb)
                ch = getattr(msg, "channel", 0)
                stf = track_staff_map.get(t_idx, 1) if len(active_tracks) >= 2 else (2 if (ch == 1 or getattr(msg, "note", 60) < 60) else 1)
                if msg.type == "note_on" and msg.velocity > 0:
                    open_notes[(msg.note, ch)] = (curr_sec, int(msg.velocity), stf, curr_ql)
                elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                    st, vel, stf_n, st_ql = open_notes.pop((msg.note, ch), (max(0.0, curr_sec - 0.25), 85, stf, max(0.0, curr_ql - 0.5)))
                    if 21 <= msg.note <= 108:
                        raw_notes.append((round(st, 4), max(0.03, round(curr_sec - st, 4)), msg.note, stf_n, vel, round(st_ql, 4)))
                elif msg.type == "control_change":
                    cc_events.append({"time": round(curr_sec, 4), "type": "cc", "cc": msg.control, "val": msg.value})

        return cls._build_steps_and_events(os.path.basename(filepath), raw_notes, cc_events, True, quantize_sec, None)

    @classmethod
    def _build_steps_and_events(
        cls, title: str, raw_notes: list[Any], cc_events: list[dict[str, Any]],
        is_midi: bool, quantize_sec: float, musicxml_str: Optional[str] = None,
    ) -> dict[str, Any]:
        if is_midi and len({item[3] for item in raw_notes}) <= 1 and raw_notes:
            min_n, max_n = min(item[2] for item in raw_notes), max(item[2] for item in raw_notes)
            split_pt = 60 if (min_n < 60 <= max_n) else int((min_n + max_n) // 2)
            raw_notes = [(o, d, n, (1 if n >= split_pt else 2), v, q) for (o, d, n, _, v, q) in raw_notes]

        raw_notes = sanitize_overlapping_notes(raw_notes)
        steps: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = list(cc_events)

        for onset, dur, note, staff, vel, ql in raw_notes:
            v_clamp = max(1, min(127, int(vel)))
            if not steps or abs(onset - steps[-1]["time"]) > quantize_sec:
                steps.append({"time": onset, "ql": ql, "rh": set(), "lh": set(), "all": set(), "durs": {}, "vels": {}, "pedals": {}, "pedal_vals": {}})
            step = steps[-1]
            events.append({"time": onset, "type": "note_on", "note": note, "vel": v_clamp, "staff": staff, "dur": dur, "ql": ql, "_step_idx": len(steps) - 1})
            events.append({"time": round(onset + dur, 4), "type": "note_off", "note": note, "vel": 0, "staff": staff, "dur": 0.0, "ql": ql})
            step["rh" if staff == 1 else "lh"].add(note)
            step["all"].add(note)
            step["durs"][note] = max(step["durs"].get(note, 0.0), float(dur))
            step["vels"][note] = v_clamp

        return cls._finalize_piece_dict(title, is_midi, steps, events, musicxml_str)

    @classmethod
    def _finalize_piece_dict(
        cls, title: str, is_midi: bool, steps: list[dict[str, Any]],
        events: list[dict[str, Any]], musicxml_str: Optional[str],
    ) -> dict[str, Any]:
        if not musicxml_str:
            musicxml_str = steps_to_musicxml(title, steps)
            step_ql_map = {st["time"]: st["ql"] for st in steps}
            for ev in events:
                if ev.get("type") in ("note_on", "note_off") and ev["time"] in step_ql_map:
                    ev["ql"] = step_ql_map[ev["time"]]

        compute_smart_hand_fingerings_for_steps(steps, getattr(cls, "_temp_xml_fingers", {}))
        cls._temp_xml_fingers = {}
        if musicxml_str:
            musicxml_str = get_or_build_cached_notation_xml(musicxml_str, steps)
        for ev in events:
            if ev.get("type") == "note_on":
                s_idx = ev.pop("_step_idx", None)
                ev["finger"] = steps[s_idx].get("fingers", {}).get(ev["note"], 0) if (s_idx is not None and 0 <= s_idx < len(steps)) else 0

        total_dur = max((float(e["time"]) for e in events), default=1.0)
        pedal_spans = extract_pedal_spans_from_events(events, total_dur=total_dur)
        for idx, step in enumerate(steps):
            st_t = float(step["time"])
            next_t = float(steps[idx + 1]["time"]) if (idx + 1 < len(steps)) else (st_t + max(step["durs"].values(), default=0.5))
            win = max(0.10, next_t - st_t)
            for sp in pedal_spans:
                if (sp["start"] - 0.08) <= st_t <= (sp["end"] - 0.04):
                    step["pedals"][sp["pedal"]] = min(max(0.08, sp["end"] - st_t), max(step["durs"].values(), default=win))
                    step["pedal_vals"][sp["pedal"]] = sp["val"]

        return {
            "title": title, "is_midi": is_midi, "warning": cls.MIDI_WARN_TEXT if is_midi else "",
            "steps": steps, "pedal_spans": pedal_spans, "musicxml_str": musicxml_str,
            "events": sorted(events, key=lambda x: (x["time"], 0 if x["type"] == "note_off" else (1 if x["type"] == "cc" else 2))),
        }


class PieceLoaderThread(QThread):
    """MusicXML, MXL ve MIDI dosyalarını arayüzü dondurmadan arka planda çözümleyen iş parçacığı."""

    piece_ready = pyqtSignal(dict)
    piece_error = pyqtSignal(str)

    def __init__(self, filepath: str, quantize_ms: int = 45) -> None:
        super().__init__()
        self.filepath: str = filepath
        self.quantize_ms: int = quantize_ms
        self._is_cancelled: bool = False

    def cancel(self) -> None:
        self._is_cancelled = True

    def run(self) -> None:
        try:
            parsed = PieceStepParser.parse_file(self.filepath, quantize_ms=self.quantize_ms)
            if not self._is_cancelled:
                parsed["filepath"] = self.filepath
                self.piece_ready.emit(parsed)
        except Exception as exc:
            if not self._is_cancelled:
                self.piece_error.emit(str(exc))

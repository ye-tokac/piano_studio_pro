"""MusicXML parmak numarası enjeksiyonu ve disk tabanlı notasyon önbelleği."""

import hashlib
import os
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

from src.utils.constants import CONFIG_DIR
from src.utils.logger import logger

NOTATION_CACHE_DIR: str = os.path.join(CONFIG_DIR, "notation_cache")
CACHE_VERSION: str = "v2_fingering"

_STEP_TO_SEMITONE: Dict[str, int] = {
    "C": 0,
    "D": 2,
    "E": 4,
    "F": 5,
    "G": 7,
    "A": 9,
    "B": 11,
}


def compute_xml_hash(xml_str: str) -> str:
    """Verilen MusicXML içeriği için deterministik SHA-256 özeti üretir."""
    payload = f"{CACHE_VERSION}:{xml_str}".encode("utf-8", errors="ignore")
    return hashlib.sha256(payload).hexdigest()[:24]


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _pitch_elem_to_midi(note_el: ET.Element) -> Optional[int]:
    """MusicXML <note> öğesinin MIDI nota numarasını hesaplar."""
    pitch_el = next((c for c in note_el if _strip_ns(c.tag) == "pitch"), None)
    if pitch_el is None:
        return None
    step = ""
    octave = 4
    alter = 0
    for child in pitch_el:
        ctag = _strip_ns(child.tag)
        if ctag == "step" and child.text:
            step = child.text.strip().upper()
        elif ctag == "octave" and child.text:
            try:
                octave = int(child.text.strip())
            except ValueError:
                return None
        elif ctag == "alter" and child.text:
            try:
                alter = int(round(float(child.text.strip())))
            except ValueError:
                alter = 0
    if step not in _STEP_TO_SEMITONE:
        return None
    midi_val = (octave + 1) * 12 + _STEP_TO_SEMITONE[step] + alter
    return midi_val if 0 <= midi_val <= 127 else None


def _note_has_fingering(note_el: ET.Element) -> bool:
    for elem in note_el.iter():
        if _strip_ns(elem.tag) == "fingering" and elem.text and elem.text.strip():
            return True
    return False


def _attach_fingering_tag(note_el: ET.Element, finger: int) -> None:
    notations = next((c for c in note_el if _strip_ns(c.tag) == "notations"), None)
    if notations is None:
        notations = ET.SubElement(note_el, "notations")
    technical = next((c for c in notations if _strip_ns(c.tag) == "technical"), None)
    if technical is None:
        technical = ET.SubElement(notations, "technical")
    fing_el = ET.SubElement(technical, "fingering")
    fing_el.text = str(finger)


def inject_fingerings_into_musicxml(xml_str: str, steps: List[dict]) -> str:
    """Hesaplanan parmak numaralarını eksik <note> öğelerine MusicXML olarak ekler."""
    if not xml_str or not steps:
        return xml_str

    pitch_queues: Dict[int, List[int]] = {}
    for st in steps:
        f_map = st.get("fingers", {})
        for midi_val, f_num in f_map.items():
            if 1 <= int(f_num) <= 5:
                pitch_queues.setdefault(int(midi_val), []).append(int(f_num))

    if not pitch_queues:
        return xml_str

    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError as exc:
        logger.warn(f"Skipped notation fingering injection (XML parse error): {exc}")
        return xml_str

    pitch_cursors: Dict[int, int] = {}
    for elem in root.iter():
        if _strip_ns(elem.tag) != "note":
            continue
        if any(_strip_ns(c.tag) == "rest" for c in elem):
            continue
        midi_val = _pitch_elem_to_midi(elem)
        if midi_val is None or midi_val not in pitch_queues:
            continue
        q = pitch_queues[midi_val]
        idx = pitch_cursors.get(midi_val, 0)
        if idx < len(q):
            pitch_cursors[midi_val] = idx + 1
            if not _note_has_fingering(elem):
                _attach_fingering_tag(elem, q[idx])

    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def get_or_build_cached_notation_xml(
    xml_str: str, steps: List[dict], cache_dir: Optional[str] = None
) -> str:
    """Parmak numaralı MusicXML içeriğini disk önbelleğinden okur veya üretip kaydeder."""
    if not xml_str:
        return xml_str
    target_dir = cache_dir or NOTATION_CACHE_DIR
    os.makedirs(target_dir, exist_ok=True)
    cache_key = compute_xml_hash(xml_str)
    cache_path = os.path.join(target_dir, f"{cache_key}.xml")

    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as handle:
                cached = handle.read()
            if cached:
                return cached
        except OSError as exc:
            logger.warn(f"Failed to read notation cache: {exc}")

    enriched = inject_fingerings_into_musicxml(xml_str, steps)
    try:
        with open(cache_path, "w", encoding="utf-8") as handle:
            handle.write(enriched)
    except OSError as exc:
        logger.warn(f"Failed to write notation cache: {exc}")
    return enriched

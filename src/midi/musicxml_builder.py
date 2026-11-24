"""MusicXML okuma, oluşturma ve pedal aralığı çıkarma yardımcıları."""

import html as html_lib
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Callable, Optional

from src.utils.logger import logger

CC_TO_PEDAL: dict[int, str] = {64: "sustain", 66: "sostenuto", 67: "soft"}
PEDAL_TO_CC: dict[str, int] = {"sustain": 64, "sostenuto": 66, "soft": 67}
MIDI_PC_TO_STEP_ALTER: dict[int, tuple[str, int]] = {
    0: ("C", 0), 1: ("C", 1), 2: ("D", 0), 3: ("D", 1),
    4: ("E", 0), 5: ("F", 0), 6: ("F", 1), 7: ("G", 0),
    8: ("G", 1), 9: ("A", 0), 10: ("A", 1), 11: ("B", 0),
}
DYN_VEL_MAP: dict[str, int] = {
    "pppp": 22, "ppp": 34, "pp": 48, "p": 62, "mp": 76,
    "mf": 88, "f": 102, "ff": 114, "fff": 123, "ffff": 127,
    "sf": 112, "sfz": 116, "sffz": 122, "fp": 96, "rfz": 110,
}
_DIV_XML_MAPPING: dict[int, tuple[str, bool]] = {
    1: ("16th", False), 2: ("eighth", False), 3: ("eighth", True), 4: ("quarter", False),
    6: ("quarter", True), 8: ("half", False), 12: ("half", True), 16: ("whole", False),
}


def strip_xml_ns(tag: str) -> str:
    """XML etiketinden ad alanı (namespace) önekini temizler."""
    return tag.split("}", 1)[1] if "}" in tag else tag


def read_raw_musicxml_string(filepath: str) -> str:
    """Düz (.xml/.musicxml) veya sıkıştırılmış (.mxl) MusicXML dosyasını metin olarak okur."""
    if filepath.lower().endswith(".mxl"):
        with zipfile.ZipFile(filepath, "r") as zf:
            xml_target: Optional[str] = None
            if "META-INF/container.xml" in zf.namelist():
                c_root = ET.fromstring(zf.read("META-INF/container.xml"))
                for elem in c_root.iter():
                    if strip_xml_ns(elem.tag) == "rootfile" and elem.attrib.get("full-path"):
                        xml_target = elem.attrib["full-path"]
                        break
            if not xml_target:
                candidates = [
                    n for n in zf.namelist()
                    if n.lower().endswith((".xml", ".musicxml")) and not n.startswith("META-INF")
                ]
                xml_target = candidates[0] if candidates else None
            if not xml_target:
                raise ValueError("MXL paketi içinde geçerli bir XML nota dosyası bulunamadı.")
            return zf.read(xml_target).decode("utf-8", errors="replace")
    with open(filepath, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def div_to_xml_type_and_dot(div_val: int) -> tuple[int, str, bool]:
    """Bölüm (division) süresini en yakın MusicXML nota tipine ve nokta durumuna eşler."""
    if div_val in _DIV_XML_MAPPING:
        return div_val, _DIV_XML_MAPPING[div_val][0], _DIV_XML_MAPPING[div_val][1]
    best_d = min(_DIV_XML_MAPPING.keys(), key=lambda k: abs(k - div_val))
    return best_d, _DIV_XML_MAPPING[best_d][0], _DIV_XML_MAPPING[best_d][1]


def _group_steps_into_measures(steps: list[dict[str, Any]]) -> list[tuple[list[Any], int]]:
    """Adım listesini 4/4 ölçü sınırlarına (16 division) göre gruplar."""
    has_real_ql = any(st.get("ql") is not None for st in steps) and len(steps) > 1
    measures: list[tuple[list[Any], int]] = []
    curr_m: list[Any] = []
    curr_m_divs, cum_divs = 0, 0

    for idx, st in enumerate(steps):
        if has_real_ql:
            curr_q = float(st.get("ql", idx))
            if idx + 1 < len(steps):
                raw_dql = max(0.25, min(4.0, float(steps[idx + 1].get("ql", curr_q + 1.0)) - curr_q))
            else:
                raw_dql = max(0.25, min(4.0, max(st.get("durs", {}).values(), default=0.5) * 2.0))
            raw_divs = int(round(raw_dql * 4.0))
        else:
            raw_divs = 4

        rem = 16 - curr_m_divs
        div_val, n_type, is_dotted = div_to_xml_type_and_dot(max(1, min(raw_divs, rem)))
        if div_val > rem:
            div_val, n_type, is_dotted = div_to_xml_type_and_dot(max(1, rem))

        st["ql"] = round(cum_divs / 4.0, 4)
        curr_m.append((st, div_val, n_type, is_dotted))
        curr_m_divs += div_val
        cum_divs += div_val
        if curr_m_divs >= 16:
            measures.append((curr_m, curr_m_divs))
            curr_m, curr_m_divs = [], 0
    if curr_m:
        measures.append((curr_m, curr_m_divs))
    return measures


def _render_staff_notes_xml(m_items: list[Any], staff_num: int, voice_num: int) -> list[str]:
    """Tek bir porte (sağ veya sol el) için ölçü içi nota/es XML satırlarını üretir."""
    out: list[str] = []
    hand_key = "rh" if staff_num == 1 else "lh"
    for st, div_val, n_type, is_dotted in m_items:
        dot_tag = "<dot/>" if is_dotted else ""
        def_notes = [n for n in st.get("all", []) if (n >= 60 if staff_num == 1 else n < 60)]
        notes = sorted(st.get(hand_key) or def_notes)
        if not notes:
            out.append(f"      <note><rest/><duration>{div_val}</duration><voice>{voice_num}</voice><type>{n_type}</type>{dot_tag}<staff>{staff_num}</staff></note>")
            continue
        for idx_n, m_val in enumerate(notes):
            step_c, alter_v = MIDI_PC_TO_STEP_ALTER[m_val % 12]
            oct_v = (m_val // 12) - 1
            chord_tag = "<chord/>" if idx_n > 0 else ""
            alter_tag = f"<alter>{alter_v}</alter>" if alter_v != 0 else ""
            out.append(
                f"      <note>{chord_tag}<pitch><step>{step_c}</step>{alter_tag}<octave>{oct_v}</octave></pitch>"
                f"<duration>{div_val}</duration><voice>{voice_num}</voice><type>{n_type}</type>{dot_tag}<staff>{staff_num}</staff></note>"
            )
    return out


def steps_to_musicxml(title: str, steps: list[dict[str, Any]]) -> str:
    """MIDI dosyaları ve egzersizler için çift porteli MusicXML dizgesi üretir."""
    esc_title = html_lib.escape(str(title or "Egzersiz"))
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">',
        '<score-partwise version="3.1">',
        f"  <work><work-title>{esc_title}</work-title></work>",
        '  <part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list>',
        '  <part id="P1">',
    ]
    attr_xml = (
        "      <attributes><divisions>4</divisions><key><fifths>0</fifths></key>"
        "<time><beats>4</beats><beat-unit>4</beat-unit></time><staves>2</staves>"
        '<clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
    )
    if not steps:
        lines.append(f'    <measure number="1">{attr_xml.strip()}<note><rest/><duration>16</duration><voice>1</voice><type>whole</type><staff>1</staff></note></measure>')
        lines.extend(["  </part>", "</score-partwise>"])
        return "\n".join(lines)

    for m_idx, (m_items, total_m_divs) in enumerate(_group_steps_into_measures(steps)):
        lines.append(f'    <measure number="{m_idx + 1}">')
        if m_idx == 0:
            lines.append(attr_xml)
        lines.extend(_render_staff_notes_xml(m_items, staff_num=1, voice_num=1))
        lines.append(f"      <backup><duration>{total_m_divs}</duration></backup>")
        lines.extend(_render_staff_notes_xml(m_items, staff_num=2, voice_num=2))
        lines.append("    </measure>")
    lines.extend(["  </part>", "</score-partwise>"])
    return "\n".join(lines)


def extract_pedal_spans_from_events(events: list[dict[str, Any]], total_dur: Optional[float] = None) -> list[dict[str, Any]]:
    """CC 64/66/67 olaylarından pedal basılı kalma zaman aralıklarını çıkarır."""
    if total_dur is None:
        total_dur = max((float(e["time"]) for e in events), default=1.0) + 0.5
    active_cc: dict[int, tuple[float, int]] = {}
    spans: list[dict[str, Any]] = []
    for ev in sorted(events, key=lambda x: float(x["time"])):
        if ev.get("type") != "cc" or ev.get("cc") not in CC_TO_PEDAL:
            continue
        cc, val, t_sec = int(ev["cc"]), int(ev.get("val", 0)), float(ev.get("time", 0.0))
        if val >= 10:
            active_cc.setdefault(cc, (t_sec, val))
        elif cc in active_cc:
            st_t, st_val = active_cc.pop(cc)
            dur = max(0.06, t_sec - st_t)
            spans.append({"pedal": CC_TO_PEDAL[cc], "cc": cc, "start": round(st_t, 4), "end": round(st_t + dur, 4), "dur": round(dur, 4), "val": st_val})
    for cc, (st_t, st_val) in active_cc.items():
        dur = max(0.15, float(total_dur) - st_t)
        spans.append({"pedal": CC_TO_PEDAL[cc], "cc": cc, "start": round(st_t, 4), "end": round(st_t + dur, 4), "dur": round(dur, 4), "val": st_val})
    spans.sort(key=lambda x: float(x["start"]))
    return spans


def _parse_direction_pedal_events(elem: ET.Element, dir_sec: float) -> list[dict[str, Any]]:
    """Tek bir XML <direction> elemanındaki pedal işaretlerini CC olaylarına çevirir."""
    events: list[dict[str, Any]] = []
    for sub in elem.iter():
        stag = strip_xml_ns(sub.tag)
        if stag == "pedal":
            ptype = sub.attrib.get("type", "start").strip().lower()
            if ptype == "start":
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 127})
            elif ptype == "sostenuto":
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 66, "val": 127})
            elif ptype in ("change", "continue"):
                events.append({"time": round(max(0.0, dir_sec - 0.008), 4), "type": "cc", "cc": 64, "val": 0})
                events.append({"time": round(dir_sec + 0.012, 4), "type": "cc", "cc": 64, "val": 127})
            elif ptype in ("stop", "discontinue"):
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 0})
        elif stag == "words" and sub.text:
            wtxt = sub.text.strip().lower()
            if wtxt in ("ped", "ped.", "con ped.", "sustain"):
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 127})
            elif wtxt in ("*", "senza ped.", "senza ped"):
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 0})
            elif "una corda" in wtxt:
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 67, "val": 100})
            elif "tre corde" in wtxt or "tutte le corde" in wtxt:
                events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 67, "val": 0})
    return events


def extract_xml_pedal_cc_with_m21_map(
    root_el: ET.Element, measure_ql_map: dict[int, float], ql_to_sec_fn: Callable[[float], float]
) -> list[dict[str, Any]]:
    """MusicXML kök elemanından ölçü haritası yardımıyla pedal CC olaylarını çıkarır."""
    cc_events: list[dict[str, Any]] = []
    try:
        parts = [el for el in root_el if strip_xml_ns(el.tag) == "part"] or [root_el]
        for part in parts:
            divisions, m_idx = 1.0, 0
            for measure in (m for m in part if strip_xml_ns(m.tag) == "measure"):
                m_start_ql, curr_div = measure_ql_map.get(m_idx, 0.0), 0.0
                for elem in measure:
                    etag = strip_xml_ns(elem.tag)
                    if etag == "attributes":
                        div_el = next((c for c in elem if strip_xml_ns(c.tag) == "divisions" and c.text), None)
                        divisions = max(1.0, float(div_el.text.strip())) if (div_el is not None and div_el.text) else divisions
                    elif etag in ("backup", "forward", "note"):
                        if etag == "note" and any(strip_xml_ns(c.tag) in ("grace", "chord") for c in elem):
                            continue
                        dur_el = next((c for c in elem if strip_xml_ns(c.tag) == "duration" and c.text), None)
                        delta = float(dur_el.text.strip()) if (dur_el is not None and dur_el.text) else 0.0
                        curr_div = max(0.0, curr_div - delta) if etag == "backup" else (curr_div + delta)
                    elif etag == "direction":
                        off_el = next((c for c in elem if strip_xml_ns(c.tag) == "offset" and c.text), None)
                        off_div = float(off_el.text.strip()) if (off_el is not None and off_el.text) else 0.0
                        cc_events.extend(_parse_direction_pedal_events(elem, ql_to_sec_fn(max(0.0, m_start_ql + ((curr_div + off_div) / divisions)))))
                m_idx += 1
    except (ValueError, TypeError) as exc:
        logger.warn(f"XML Pedal tarama uyarısı: {exc}")
    return cc_events

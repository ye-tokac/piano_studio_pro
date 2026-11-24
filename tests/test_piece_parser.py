"""PieceStepParser, musicxml_builder ve score_extractors birim testleri."""

import tempfile
import unittest
import xml.etree.ElementTree as ET

import mido

from src.midi.musicxml_builder import (
    div_to_xml_type_and_dot,
    extract_pedal_spans_from_events,
    extract_xml_pedal_cc_with_m21_map,
    steps_to_musicxml,
    strip_xml_ns,
)
from src.midi.piece_parser import PieceStepParser
from src.midi.score_extractors import sanitize_overlapping_notes, ticks_to_sec_with_map


class TestPieceParserAndXmlBuilder(unittest.TestCase):
    """Parça çözümleyici ve MusicXML oluşturucu yardımcılarını doğrular."""

    def test_strip_xml_ns_and_div_mapping(self) -> None:
        self.assertEqual(strip_xml_ns("{http://www.musicxml.org/ns}rootfile"), "rootfile")
        self.assertEqual(strip_xml_ns("measure"), "measure")
        self.assertEqual(div_to_xml_type_and_dot(4), (4, "quarter", False))
        self.assertEqual(div_to_xml_type_and_dot(6), (6, "quarter", True))

    def test_steps_to_musicxml_generates_valid_xml(self) -> None:
        empty_xml = steps_to_musicxml("Boş Test", [])
        self.assertIn("<rest/>", empty_xml)
        steps = [
            {"time": 0.0, "ql": 0.0, "rh": {60, 64}, "lh": {48}, "all": {48, 60, 64}, "durs": {60: 0.5}},
            {"time": 0.5, "ql": 1.0, "rh": {62}, "lh": set(), "all": {62}, "durs": {62: 0.5}},
        ]
        xml_str = PieceStepParser.steps_to_musicxml("Gam Test", steps)
        root = ET.fromstring(xml_str.encode("utf-8"))
        self.assertEqual(root.tag, "score-partwise")
        self.assertIn("<chord/>", xml_str)

    def test_extract_pedal_spans_from_events(self) -> None:
        events = [
            {"time": 0.1, "type": "cc", "cc": 64, "val": 127},
            {"time": 0.8, "type": "cc", "cc": 64, "val": 0},
            {"time": 1.2, "type": "cc", "cc": 67, "val": 100},
        ]
        spans = PieceStepParser.extract_pedal_spans_from_events(events, total_dur=2.0)
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0]["pedal"], "sustain")
        self.assertAlmostEqual(spans[0]["dur"], 0.7, places=3)
        self.assertEqual(spans[1]["pedal"], "soft")

    def test_sanitize_overlapping_notes(self) -> None:
        raw = [
            (0.0, 1.0, 60, 1, 80, 0.0),
            (0.002, 1.2, 60, 1, 95, 0.0),
            (0.5, 0.5, 60, 1, 90, 1.0),
        ]
        cleaned = sanitize_overlapping_notes(raw)
        self.assertEqual(len(cleaned), 2)
        self.assertLessEqual(cleaned[0][0] + cleaned[0][1], cleaned[1][0])
        self.assertEqual(cleaned[0][4], 95)

    def test_extract_xml_pedal_cc_with_m21_map(self) -> None:
        sample_xml = """<score-partwise><part id="P1"><measure number="1">
        <attributes><divisions>4</divisions></attributes>
        <direction><direction-type><pedal type="start"/></direction-type></direction>
        <note><duration>4</duration></note>
        <direction><direction-type><pedal type="stop"/></direction-type></direction>
        </measure></part></score-partwise>"""
        root_el = ET.fromstring(sample_xml)
        cc_evs = extract_xml_pedal_cc_with_m21_map(root_el, {0: 0.0}, lambda q: q * 0.5)
        self.assertEqual(len(cc_evs), 2)
        self.assertEqual(cc_evs[0]["val"], 127)
        self.assertEqual(cc_evs[1]["val"], 0)
        self.assertAlmostEqual(cc_evs[1]["time"], 0.5, places=3)

    def test_parse_midi_roundtrip(self) -> None:
        mid = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        track.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
        track.append(mido.Message("note_on", note=60, velocity=90, time=0))
        track.append(mido.Message("note_off", note=60, velocity=0, time=480))
        track.append(mido.Message("note_on", note=48, velocity=80, time=0))
        track.append(mido.Message("note_off", note=48, velocity=0, time=480))

        with tempfile.NamedTemporaryFile(suffix=".mid", delete=True) as tmp:
            mid.save(tmp.name)
            parsed = PieceStepParser.parse_file(tmp.name)
            self.assertTrue(parsed["is_midi"])
            self.assertEqual(len(parsed["steps"]), 2)
            self.assertIn(60, parsed["steps"][0]["rh"])
            self.assertIn(48, parsed["steps"][1]["lh"])
            self.assertAlmostEqual(ticks_to_sec_with_map(480, [(0, 500000)], 480), 0.5, places=3)


if __name__ == "__main__":
    unittest.main()

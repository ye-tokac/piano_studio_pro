"""src.education.notation_cache modülü için birim testleri."""

import tempfile
import unittest

from src.education.notation_cache import (
    get_or_build_cached_notation_xml,
    inject_fingerings_into_musicxml,
)

SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
  <part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <note>
        <pitch><step>C</step><octave>4</octave></pitch>
        <duration>4</duration>
      </note>
      <note>
        <pitch><step>E</step><octave>4</octave></pitch>
        <duration>4</duration>
      </note>
    </measure>
  </part>
</score-partwise>
"""


class TestNotationCache(unittest.TestCase):
    def test_inject_fingerings_adds_technical_tags(self) -> None:
        steps = [{"fingers": {60: 1, 64: 3}}]
        enriched = inject_fingerings_into_musicxml(SAMPLE_XML, steps)
        self.assertIn("<fingering>1</fingering>", enriched)
        self.assertIn("<fingering>3</fingering>", enriched)

    def test_cached_notation_persists_on_disk(self) -> None:
        steps = [{"fingers": {60: 2, 64: 4}}]
        with tempfile.TemporaryDirectory() as tmpdir:
            first = get_or_build_cached_notation_xml(SAMPLE_XML, steps, cache_dir=tmpdir)
            second = get_or_build_cached_notation_xml(SAMPLE_XML, [], cache_dir=tmpdir)
            self.assertEqual(first, second)
            self.assertIn("<fingering>2</fingering>", second)


if __name__ == "__main__":
    unittest.main()

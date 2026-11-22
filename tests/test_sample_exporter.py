"""src.audio.sample_exporter modülü için birim testleri."""

import os
import tempfile
import unittest

from src.audio.sample_exporter import (
    VELOCITY_LAYERS_SINGLE,
    build_single_note_events,
    export_all_synth_notes,
    format_sample_filename,
)


class TestSampleExporter(unittest.TestCase):
    def test_build_single_note_events(self) -> None:
        evs = build_single_note_events(60, 95, hold_sec=2.0)
        self.assertEqual(len(evs), 2)
        self.assertEqual(evs[0]["type"], "note_on")
        self.assertEqual(evs[0]["note"], 60)
        self.assertEqual(evs[1]["time"], 2.0)

    def test_format_sample_filename(self) -> None:
        self.assertEqual(format_sample_filename(21, "mf"), "021_A0_mf.wav")
        self.assertEqual(format_sample_filename(61, "ff"), "061_Cs4_ff.wav")

    def test_export_all_88_notes_and_cancel(self) -> None:
        created = []

        def fake_render(events: list, out_path: str) -> bool:
            created.append(os.path.basename(out_path))
            return True

        with tempfile.TemporaryDirectory() as tmpdir:
            res = export_all_synth_notes(
                fake_render, tmpdir, layers=VELOCITY_LAYERS_SINGLE
            )
            self.assertEqual(res["exported"], 88)
            self.assertEqual(len(created), 88)
            self.assertEqual(created[0], "021_A0_mf.wav")
            self.assertEqual(created[-1], "108_C8_mf.wav")


if __name__ == "__main__":
    unittest.main()

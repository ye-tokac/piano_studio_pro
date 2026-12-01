"""Unit tests for the SMF writer and recording library file operations."""

from __future__ import annotations

import os
import tempfile
import unittest

import mido

from src.midi.recorder import (
    delete_recording_file,
    list_library_files,
    rename_recording_file,
    write_smf_to_disk,
)


class TestRecorder(unittest.TestCase):
    def test_write_smf_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mid_path = os.path.join(tmp, "sample.mid")
            events = [
                {"time": 0.0, "type": "cc", "cc": 64, "val": 127},
                {"time": 0.1, "type": "note_on", "note": 60, "vel": 96},
                {"time": 0.5, "type": "note_off", "note": 60},
                {"time": 0.6, "type": "cc", "cc": 64, "val": 0},
            ]
            write_smf_to_disk(events, mid_path)
            self.assertTrue(os.path.isfile(mid_path))

            parsed = mido.MidiFile(mid_path)
            msgs = [m for m in parsed.tracks[0] if not m.is_meta]
            self.assertEqual(len(msgs), 4)
            self.assertEqual(msgs[1].type, "note_on")
            self.assertEqual(msgs[1].note, 60)
            self.assertEqual(msgs[1].velocity, 96)

    def test_list_rename_and_delete_library_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rec_dir = os.path.join(tmp, "rec")
            pcs_dir = os.path.join(tmp, "pcs")
            os.makedirs(rec_dir)
            os.makedirs(pcs_dir)
            p1 = os.path.join(rec_dir, "recording1.mid")
            p2 = os.path.join(pcs_dir, "piece1.musicxml")
            open(p1, "wb").close()
            open(p2, "wb").close()

            items = list_library_files(rec_dir, pcs_dir)
            self.assertEqual(len(items), 2)
            self.assertEqual(items[0][1], "recording1.mid")
            self.assertEqual(items[1][1], "piece1.musicxml")

            new_name = rename_recording_file(p1, "New Recording")
            self.assertEqual(new_name, "New Recording.mid")
            renamed_path = os.path.join(rec_dir, new_name)
            self.assertTrue(os.path.isfile(renamed_path))
            self.assertTrue(delete_recording_file(renamed_path))
            self.assertFalse(os.path.exists(renamed_path))


if __name__ == "__main__":
    unittest.main()

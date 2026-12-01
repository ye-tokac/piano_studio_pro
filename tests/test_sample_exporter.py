"""Unit tests for the src.audio.sample_exporter module."""

import os
import tempfile
import unittest

import numpy as np

from src.audio.sample_exporter import (
    DEFAULT_SILENCE_THRESHOLD_DB,
    EXPORT_MODES,
    EXPORT_MODE_COMBINED,
    EXPORT_MODE_MECHANICAL,
    EXPORT_MODE_PIANO,
    MECHANICAL_PARAM_KEYS,
    VELOCITY_LAYERS_SINGLE,
    VELOCITY_LAYERS_TRIPLE,
    build_export_plan,
    build_mechanical_export_tasks,
    build_mode_mech_overrides,
    build_single_note_events,
    db_to_linear,
    export_synth_dataset,
    format_sample_filename,
    trim_audio_at_threshold,
)


class TestSampleExporter(unittest.TestCase):
    def test_build_single_note_events_natural_and_timed(self) -> None:
        nat = build_single_note_events(60, 95)
        self.assertEqual(len(nat), 1)
        self.assertEqual(nat[0]["type"], "note_on")
        timed = build_single_note_events(60, 95, hold_sec=2.0)
        self.assertEqual(len(timed), 2)
        self.assertEqual(timed[1]["type"], "note_off")
        self.assertEqual(timed[1]["time"], 2.0)

    def test_format_sample_filename(self) -> None:
        self.assertEqual(format_sample_filename(21, "mf"), "021_A0_mf.wav")
        self.assertEqual(format_sample_filename(61, "ff"), "061_Cs4_ff.wav")

    def test_mode_mechanical_overrides(self) -> None:
        piano_ov = build_mode_mech_overrides(EXPORT_MODE_PIANO, {"mech_key_down": 50})
        self.assertTrue(all(v == 0.0 for v in piano_ov.values()))

        mech_ov = build_mode_mech_overrides(
            EXPORT_MODE_MECHANICAL, {"mech_key_down": 0}, active_mech_key="mech_key_down"
        )
        self.assertGreater(mech_ov["mech_key_down"], 0.0)
        for key in MECHANICAL_PARAM_KEYS:
            if key != "mech_key_down":
                self.assertEqual(mech_ov[key], 0.0)

        comb_ov = build_mode_mech_overrides(EXPORT_MODE_COMBINED, {"mech_pedal": 60})
        self.assertEqual(comb_ov["mech_pedal"], 60.0)
        self.assertTrue(all(v > 0.0 for v in comb_ov.values()))

    def test_trim_audio_at_threshold_minus_72db(self) -> None:
        sr = 44100
        t = np.linspace(0.0, 2.0, sr * 2, endpoint=False, dtype=np.float32)
        # Exponentially decaying stereo signal dropping below -72 dBFS within 0.5s
        env = np.exp(-t * 18.0).astype(np.float32)
        sig = np.stack([env * np.sin(2.0 * np.pi * 440.0 * t), env * np.sin(2.0 * np.pi * 440.0 * t)], axis=1)
        trimmed = trim_audio_at_threshold(sig, sr, threshold_db=-72.0, min_duration_sec=0.1)
        self.assertLess(len(trimmed), int(sr * 0.85))
        self.assertGreater(len(trimmed), int(sr * 0.35))
        self.assertLess(float(np.max(np.abs(trimmed[-8:]))), db_to_linear(-72.0))

    def test_trim_leading_silence(self) -> None:
        sr = 44100
        lead = np.zeros((int(sr * 0.05), 2), dtype=np.float32)
        burst = np.full((int(sr * 0.15), 2), 0.25, dtype=np.float32)
        tail = np.zeros((int(sr * 0.25), 2), dtype=np.float32)
        trimmed = trim_audio_at_threshold(
            np.concatenate([lead, burst, tail], axis=0),
            sr,
            threshold_db=-72.0,
            min_duration_sec=0.05,
            trim_leading=True,
        )
        self.assertGreater(float(np.max(np.abs(trimmed[: int(sr * 0.01)]))), 0.1)
        self.assertLess(len(trimmed), int(sr * 0.30))

    def test_mechanical_tasks_have_velocity_layers(self) -> None:
        tasks = build_mechanical_export_tasks(VELOCITY_LAYERS_TRIPLE)
        names = [t["filename"] for t in tasks]
        self.assertIn("mech_key_down_bass_pp.wav", names)
        self.assertIn("mech_key_down_mid_ff.wav", names)
        self.assertIn("mech_key_up_damper_bass_mf.wav", names)
        self.assertIn("mech_pedal_up_ff.wav", names)
        self.assertEqual(len(tasks), 12 * 3)

    def test_export_synth_dataset_modes_and_fx_bypass(self) -> None:
        calls = []

        def fake_render(events: list, out_path: str, **kwargs: object) -> bool:
            calls.append((os.path.relpath(out_path, tmpdir), kwargs))
            return True

        with tempfile.TemporaryDirectory() as tmpdir:
            res = export_synth_dataset(
                fake_render,
                tmpdir,
                modes=EXPORT_MODES,
                layers=VELOCITY_LAYERS_SINGLE,
            )
            expected_total = 88 + 12 + 88
            self.assertEqual(res["total"], expected_total)
            self.assertEqual(res["exported"], expected_total)
            self.assertTrue(all(kw["bypass_fx"] is True for _, kw in calls))
            self.assertTrue(all(kw["stop_threshold_db"] == DEFAULT_SILENCE_THRESHOLD_DB for _, kw in calls))
            mech_calls = [kw for rel, kw in calls if rel.startswith("mechanical" + os.sep)]
            piano_calls = [kw for rel, kw in calls if rel.startswith("piano" + os.sep)]
            self.assertTrue(all(kw["mute_strings"] is True for kw in mech_calls))
            self.assertTrue(all(kw["mute_strings"] is False for kw in piano_calls))
            self.assertEqual(len(build_export_plan([EXPORT_MODE_PIANO], VELOCITY_LAYERS_TRIPLE)), 264)


if __name__ == "__main__":
    unittest.main()

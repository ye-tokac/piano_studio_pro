"""Multi-Sample piyano motoru, .pspk paket derleyici ve Archive.org filtre testleri."""

from __future__ import annotations

import os
import tempfile
import unittest

import numpy as np
import soundfile as sf

from src.audio.sampler import MultiSampleBank, MultiSamplePianoDriver
from tools.build_sample_pack import build_sample_pack
from tools.fetch_bitklavier import extract_archive_identifier, filter_archive_files


def _write_synth_wav(path: str, freq_hz: float, amp: float, sr: int = 44100, dur_s: float = 0.45) -> None:
    t = np.linspace(0.0, dur_s, int(sr * dur_s), endpoint=False, dtype=np.float32)
    env = np.exp(-t * 4.5).astype(np.float32)
    left = amp * env * np.sin(2.0 * np.pi * freq_hz * t)
    right = amp * env * np.sin(2.0 * np.pi * freq_hz * t + 0.35)
    sf.write(path, np.column_stack((left, right)), sr, subtype="PCM_16")


def _create_mock_bitklavier_dir(base_dir: str) -> str:
    os.makedirs(base_dir, exist_ok=True)
    roots = [("C3", 48, 130.81), ("C4", 60, 261.63), ("C5", 72, 523.25)]
    for name, _midi, freq in roots:
        for vel_idx in (1, 5, 10, 16):
            amp = 0.15 + 0.65 * (vel_idx / 16.0)
            _write_synth_wav(os.path.join(base_dir, f"{name}v{vel_idx}.wav"), freq, amp)
    # Mekanik dosyalar ana nota havuzuna karışmamalı
    _write_synth_wav(os.path.join(base_dir, "pedalD1.wav"), 80.0, 0.3, dur_s=0.15)
    _write_synth_wav(os.path.join(base_dir, "harmC4v8.wav"), 261.63, 0.2, dur_s=0.15)
    return base_dir


def _create_mock_sfz_dir(base_dir: str) -> str:
    os.makedirs(base_dir, exist_ok=True)
    _write_synth_wav(os.path.join(base_dir, "c4_soft.wav"), 261.63, 0.25)
    _write_synth_wav(os.path.join(base_dir, "c4_hard.wav"), 261.63, 0.80)
    sfz_text = (
        "<group>\n"
        "<region> pitch_keycenter=60 lokey=58 hikey=62 lovel=0 hivel=64 sample=c4_soft.wav\n"
        "<region> pitch_keycenter=60 lokey=58 hikey=62 lovel=65 hivel=127 sample=c4_hard.wav\n"
    )
    with open(os.path.join(base_dir, "test_piano.sfz"), "w", encoding="utf-8") as handle:
        handle.write(sfz_text)
    return base_dir


class TestMultiSampleEngine(unittest.TestCase):
    def test_build_pspk_from_bitklavier_and_sfz(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bk_dir = _create_mock_bitklavier_dir(os.path.join(tmp, "bitKlavier_Grand_Test"))
            bk_pspk = os.path.join(tmp, "bk.pspk")
            res = build_sample_pack(bk_dir, out_path=bk_pspk, num_layers=3)
            self.assertEqual(res["source_kind"], "bitklavier_wav")
            self.assertEqual(res["root_notes"], 3)
            self.assertEqual(res["clips"], 9)

            bank = MultiSampleBank(bk_pspk, async_load=False)
            self.assertTrue(bank.is_ready)
            self.assertEqual(bank.source_license, "CC BY 4.0")
            self.assertEqual(len(bank.note_to_root), 88)
            resolved = bank.resolve_note_layers(62, 0.55, target_sr=48000)
            self.assertIsNotNone(resolved)
            clip_a, w_a, clip_b, w_b, pitch_step = resolved
            self.assertEqual(clip_a.root_note, 60)
            self.assertGreater(w_a, 0.0)
            self.assertIsNotNone(clip_b)
            self.assertGreater(w_b, 0.0)
            expected_pitch = (2.0 ** (2.0 / 12.0)) * (44100.0 / 48000.0)
            self.assertAlmostEqual(pitch_step, expected_pitch, places=4)

            sfz_dir = _create_mock_sfz_dir(os.path.join(tmp, "sfz_test"))
            sfz_pspk = os.path.join(tmp, "sfz.pspk")
            res_sfz = build_sample_pack(sfz_dir, out_path=sfz_pspk, num_layers=2)
            self.assertEqual(res_sfz["source_kind"], "sfz")
            self.assertEqual(res_sfz["clips"], 2)

    def test_driver_cpp_and_numpy_render_pedals_and_offline_wav(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bk_dir = _create_mock_bitklavier_dir(os.path.join(tmp, "bitKlavier_Grand"))
            pspk = os.path.join(tmp, "piano.pspk")
            build_sample_pack(bk_dir, out_path=pspk, num_layers=4)

            drv = MultiSamplePianoDriver(pack_path=pspk, auto_load=True, async_load=False)
            drv.sr = 48000
            drv.bypass_fx = True
            self.assertTrue(drv.has_pack)

            # C++ (varsa) ile render
            drv.note_on(60, 100)
            drv.note_on(64, 80)
            out_cpp = np.zeros((512, 2), dtype=np.float32)
            drv._audio_callback(out_cpp, 512, None, None)
            self.assertTrue(np.all(np.isfinite(out_cpp)))
            self.assertGreater(float(np.max(np.abs(out_cpp))), 0.02)

            # Sustain & Sostenuto & Una Corda komutları
            drv.set_cc(64, 127)
            drv.set_cc(66, 127)
            drv.set_cc(67, 100)
            drv.note_off(60)
            out_ped = np.zeros((512, 2), dtype=np.float32)
            drv._audio_callback(out_ped, 512, None, None)
            self.assertTrue(drv.sustain_on)
            self.assertGreater(len(drv.voices), 0)

            # NumPy yedek yolu da aynı şekilde stereo çıktı üretmeli
            drv_np = MultiSamplePianoDriver(pack_path=pspk, auto_load=True, async_load=False)
            drv_np.sr = 48000
            drv_np.cpp_lib = None
            drv_np.bypass_fx = True
            drv_np.note_on(60, 100)
            out_np = np.zeros((512, 2), dtype=np.float32)
            drv_np._audio_callback(out_np, 512, None, None)
            self.assertTrue(np.all(np.isfinite(out_np)))
            self.assertGreater(float(np.max(np.abs(out_np))), 0.02)

            # Offline WAV dışa aktarım
            out_wav = os.path.join(tmp, "offline.wav")
            events = [
                {"time": 0.0, "type": "note_on", "note": 60, "vel": 100},
                {"time": 0.2, "type": "note_off", "note": 60, "vel": 0},
            ]
            ok = drv.render_events_offline_to_wav(events, out_wav, bypass_fx=True, stop_threshold_db=-60.0)
            self.assertTrue(ok)
            self.assertTrue(os.path.isfile(out_wav))
            audio, sr = sf.read(out_wav, dtype="float32", always_2d=True)
            self.assertEqual(sr, 48000)
            self.assertEqual(audio.shape[1], 2)
            self.assertGreater(float(np.max(np.abs(audio))), 0.01)

    def test_fetch_bitklavier_selective_filter_and_identifier(self) -> None:
        self.assertEqual(
            extract_archive_identifier("https://archive.org/details/bitKlavier_Grand_PianoBar_44.1k"),
            "bitKlavier_Grand_PianoBar_44.1k",
        )
        fake_files = [
            {"name": f"samples/C4v{i}.wav", "size": 500_000} for i in range(1, 17)
        ] + [
            {"name": "samples/pedalD1.wav", "size": 100_000},
            {"name": "samples/harmC4v5.wav", "size": 150_000},
        ]
        sel_no_mech, mode = filter_archive_files(fake_files, num_layers=4, include_mech=False)
        self.assertTrue(mode.startswith("selective_audio"))
        self.assertEqual(len(sel_no_mech), 4)

        sel_with_mech, _ = filter_archive_files(fake_files, num_layers=4, include_mech=True)
        self.assertEqual(len(sel_with_mech), 6)

        zip_only = [{"name": "PianoBar_44.1k_16bit.zip", "size": 900_000_000}]
        sel_zip, mode_zip = filter_archive_files(zip_only, num_layers=4)
        self.assertEqual(mode_zip, "archive_bundle")
        self.assertEqual(len(sel_zip), 1)


if __name__ == "__main__":
    unittest.main()

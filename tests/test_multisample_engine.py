"""Unit tests for the Multi-Sample piano engine, .pspk pack builder, and Archive.org filter."""

from __future__ import annotations

import os
import tempfile
import types
import unittest
import zipfile

import numpy as np
import soundfile as sf

from src.audio.sampler import MultiSampleBank, MultiSamplePianoDriver
from src.audio.sampler.voice_engine import MAX_MECH_VOICES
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
    # Mechanical files must not leak into the main note pool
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


def _write_rich_wav(
    path: str,
    freq_hz: float,
    amp: float,
    sr: int = 44100,
    dur_s: float = 0.85,
    seed: int = 42,
) -> None:
    """Writes a deterministic stereo WAV with broadband noise and harmonics (for Vorbis quality testing)."""
    n = int(sr * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False, dtype=np.float32)
    env = np.exp(-t * 2.2).astype(np.float32)
    rng = np.random.default_rng(seed)
    noise_l = rng.normal(0.0, 0.08, size=n).astype(np.float32)
    noise_r = rng.normal(0.0, 0.08, size=n).astype(np.float32)
    harm_l = np.zeros(n, dtype=np.float32)
    harm_r = np.zeros(n, dtype=np.float32)
    for k in range(1, 9):
        w = np.float32(1.0 / (k ** 0.8))
        harm_l += w * np.sin(2.0 * np.pi * (freq_hz * k) * t)
        harm_r += w * np.sin(2.0 * np.pi * (freq_hz * k) * t + 0.3 * k)
    raw_l = (harm_l + noise_l) * env
    raw_r = (harm_r + noise_r) * env
    peak = max(float(np.max(np.abs(raw_l))), float(np.max(np.abs(raw_r))), 1e-6)
    scale = np.float32(amp / peak)
    sf.write(path, np.column_stack((raw_l * scale, raw_r * scale)), sr, subtype="PCM_16")


def _create_mock_multi_sfz_dir(base_dir: str) -> str:
    """Test directory containing Close + Ambient SFZ, round-robin (lorand/hirand), and volume dB."""
    os.makedirs(base_dir, exist_ok=True)
    _write_rich_wav(os.path.join(base_dir, "c4_soft_rr1.wav"), 261.63, 0.15, seed=101)
    _write_rich_wav(os.path.join(base_dir, "c4_soft_rr2.wav"), 261.63, 0.15, seed=102)
    _write_rich_wav(os.path.join(base_dir, "c4_hard_rr1.wav"), 261.63, 0.50, seed=103)
    _write_rich_wav(os.path.join(base_dir, "c4_hard_rr2.wav"), 261.63, 0.50, seed=104)
    _write_rich_wav(os.path.join(base_dir, "ambient_c5.wav"), 523.25, 0.40, seed=105)

    close_sfz = (
        "<group>\n"
        "<region> pitch_keycenter=60 lokey=58 hikey=62 lovel=0 hivel=64 "
        "lorand=0.0 hirand=0.5 volume=6 sample=c4_soft_rr1.wav\n"
        "<region> pitch_keycenter=60 lokey=58 hikey=62 lovel=0 hivel=64 "
        "lorand=0.5 hirand=1.0 volume=6 sample=c4_soft_rr2.wav\n"
        "<region> pitch_keycenter=60 lokey=58 hikey=62 lovel=65 hivel=127 "
        "lorand=0.0 hirand=0.5 sample=c4_hard_rr1.wav\n"
        "<region> pitch_keycenter=60 lokey=58 hikey=62 lovel=65 hivel=127 "
        "lorand=0.5 hirand=1.0 sample=c4_hard_rr2.wav\n"
    )
    ambient_sfz = (
        "<group>\n"
        "<region> pitch_keycenter=72 lokey=70 hikey=74 lovel=0 hivel=127 sample=ambient_c5.wav\n"
    )
    with open(os.path.join(base_dir, "Piano-Close.sfz"), "w", encoding="utf-8") as handle:
        handle.write(close_sfz)
    with open(os.path.join(base_dir, "Piano-Ambient.sfz"), "w", encoding="utf-8") as handle:
        handle.write(ambient_sfz)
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
            self.assertIsNone(clip_b)
            self.assertEqual(w_b, 0.0)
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

            # Render with C++ (if available)
            drv.note_on(60, 100)
            drv.note_on(64, 80)
            out_cpp = np.zeros((512, 2), dtype=np.float32)
            drv._audio_callback(out_cpp, 512, None, None)
            self.assertTrue(np.all(np.isfinite(out_cpp)))
            self.assertGreater(float(np.max(np.abs(out_cpp))), 0.02)

            # Sustain & Sostenuto & Una Corda commands
            drv.set_cc(64, 127)
            drv.set_cc(66, 127)
            drv.set_cc(67, 100)
            drv.note_off(60)
            out_ped = np.zeros((512, 2), dtype=np.float32)
            drv._audio_callback(out_ped, 512, None, None)
            self.assertTrue(drv.sustain_on)
            self.assertGreater(len(drv.voices), 0)

            # NumPy fallback path should produce stereo output in the same way
            drv_np = MultiSamplePianoDriver(pack_path=pspk, auto_load=True, async_load=False)
            drv_np.sr = 48000
            drv_np.cpp_lib = None
            drv_np.bypass_fx = True
            drv_np.note_on(60, 100)
            out_np = np.zeros((512, 2), dtype=np.float32)
            drv_np._audio_callback(out_np, 512, None, None)
            self.assertTrue(np.all(np.isfinite(out_np)))
            self.assertGreater(float(np.max(np.abs(out_np))), 0.02)

            # Offline WAV export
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

    def test_driver_blocksize_xrun_and_buffer_reuse(self) -> None:
        drv = MultiSamplePianoDriver(auto_load=False)
        drv.bypass_fx = True
        self.assertEqual(drv.blocksize, 512)
        self.assertEqual(drv.xrun_count, 0)

        mix_l_id = id(drv._mix_l)
        mix_r_id = id(drv._mix_r)
        out = np.zeros((512, 2), dtype=np.float32)

        drv._audio_callback(out, 512, None, None)
        self.assertEqual(id(drv._mix_l), mix_l_id)
        self.assertEqual(id(drv._mix_r), mix_r_id)
        self.assertEqual(drv.xrun_count, 0)

        drv._audio_callback(out, 512, None, None)
        self.assertEqual(id(drv._mix_l), mix_l_id)
        self.assertEqual(id(drv._mix_r), mix_r_id)
        self.assertEqual(drv.xrun_count, 0)

        underflow_status = types.SimpleNamespace(output_underflow=True)
        drv._audio_callback(out, 512, None, underflow_status)
        self.assertEqual(drv.xrun_count, 1)

        drv._audio_callback(out, 512, None, underflow_status)
        self.assertEqual(drv.xrun_count, 2)

    def test_mech_release_suppressed_by_sustain_and_sostenuto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bk_dir = os.path.join(tmp, "bitKlavier_Mech_Test")
            os.makedirs(bk_dir, exist_ok=True)
            _write_synth_wav(os.path.join(bk_dir, "C4v8.wav"), 261.63, 0.70, dur_s=0.45)
            _write_synth_wav(os.path.join(bk_dir, "rel60.wav"), 120.0, 0.40, dur_s=0.25)
            _write_synth_wav(os.path.join(bk_dir, "pedalD1.wav"), 80.0, 0.35, dur_s=0.25)

            pspk = os.path.join(tmp, "mech.pspk")
            build_sample_pack(bk_dir, out_path=pspk, num_layers=1)

            drv = MultiSamplePianoDriver(pack_path=pspk, auto_load=True, async_load=False)
            drv.sr = 48000
            drv.bypass_fx = True
            self.assertIsNotNone(drv.bank)
            assert drv.bank is not None
            self.assertIsNotNone(drv.bank.get_key_release_clip(60))
            self.assertIsNotNone(drv.bank.get_pedal_clip(True))

            out = np.zeros((512, 2), dtype=np.float32)

            # 1) While Sustain (CC64) is held, the key-release mechanical clip must not play
            drv.note_on(60, 100)
            drv.set_cc(64, 127)
            drv._audio_callback(out, 512, None, None)
            self.assertTrue(drv.sustain_on)
            drv.mech_voices.clear()

            drv.note_off(60)
            drv._audio_callback(out, 512, None, None)
            self.assertEqual(len(drv.mech_voices), 0)

            # 2) On a Sostenuto (CC66) captured note, the key-release mechanical clip must be suppressed
            drv.set_cc(64, 0)
            drv._audio_callback(out, 512, None, None)
            self.assertFalse(drv.sustain_on)
            drv.mech_voices.clear()

            drv.note_on(60, 100)
            drv._audio_callback(out, 512, None, None)
            drv.set_cc(66, 127)
            drv._audio_callback(out, 512, None, None)
            self.assertTrue(drv.sostenuto_on)
            drv.mech_voices.clear()

            drv.note_off(60)
            drv._audio_callback(out, 512, None, None)
            self.assertEqual(len(drv.mech_voices), 0)

            # 3) With pedals off, the damper drops so the key-release clip must play
            drv.set_cc(66, 0)
            drv._audio_callback(out, 512, None, None)
            self.assertFalse(drv.sostenuto_on)
            drv.mech_voices.clear()

            drv.note_on(60, 100)
            drv._audio_callback(out, 512, None, None)
            drv.note_off(60)
            drv._audio_callback(out, 512, None, None)
            self.assertEqual(len(drv.mech_voices), 1)

            # 4) Rapid CC64 pedaling must not exceed the MAX_MECH_VOICES limit
            drv.mech_voices.clear()
            for _ in range(MAX_MECH_VOICES * 2):
                drv.set_cc(64, 127)
                drv.set_cc(64, 0)
            drv._audio_callback(out, 512, None, None)
            self.assertGreater(len(drv.mech_voices), 0)
            self.assertLessEqual(len(drv.mech_voices), MAX_MECH_VOICES)

    def test_pack_codec_quality_flac_and_sfz_features(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sfz_dir = _create_mock_multi_sfz_dir(os.path.join(tmp, "multi_sfz"))

            pspk_q9 = os.path.join(tmp, "vorbis_q9.pspk")
            pspk_q3 = os.path.join(tmp, "vorbis_q3.pspk")
            build_sample_pack(
                sfz_dir,
                out_path=pspk_q9,
                num_layers=4,
                codec="vorbis",
                vorbis_quality=0.9,
                sfz_filter="close",
            )
            build_sample_pack(
                sfz_dir,
                out_path=pspk_q3,
                num_layers=4,
                codec="vorbis",
                vorbis_quality=0.3,
                sfz_filter="close",
            )
            size_q9 = os.path.getsize(pspk_q9)
            size_q3 = os.path.getsize(pspk_q3)
            self.assertGreater(size_q9, int(size_q3 * 1.25))

            pspk_flac = os.path.join(tmp, "close_flac.pspk")
            res_flac = build_sample_pack(
                sfz_dir,
                out_path=pspk_flac,
                num_layers=4,
                codec="flac",
                sfz_filter="close",
                gain_db=3.0,
            )
            self.assertEqual(res_flac["codec"], "flac")
            self.assertEqual(res_flac["clips"], 2)

            bank = MultiSampleBank(pspk_flac, async_load=False)
            self.assertTrue(bank.is_ready)
            self.assertEqual(bank.manifest["codec"], "flac")
            self.assertEqual(bank.root_notes, [60])
            self.assertEqual(len(bank.clips_by_root[60]), 2)

            with zipfile.ZipFile(pspk_flac, "r") as zf:
                audio_members = [m for m in zf.namelist() if m != "manifest.json"]
            self.assertEqual(len(audio_members), 2)
            self.assertTrue(all(m.endswith(".flac") for m in audio_members))

            # SFZ volume=6 dB + pack gain_db=3.0 dB (+9 dB) should be reflected in the soft layer
            soft_clip = bank.clips_by_root[60][0]
            soft_peak = float(np.max(np.abs(soft_clip.left))) / 32767.0
            self.assertGreater(soft_peak, 0.30)


if __name__ == "__main__":
    unittest.main()

"""Unit tests for PedalboardMasterRack, C++ Multi-Sample DSP bridge, and SfizzPedalboardBridge."""

import unittest
from collections import deque
from unittest.mock import patch

import numpy as np

from src.audio.pedalboard_rack import PedalboardMasterRack
from src.audio.sampler.cpp_sampler_kernel import (
    _SamplerVoiceState,
    get_native_samplerate,
    get_or_compile_sampler_cpp,
)
from src.audio.sfizz_bridge import SfizzPedalboardBridge


class TestAudioDspAndPedalboardRack(unittest.TestCase):
    """Verifies core behavior of audio and effect chain modules."""

    def test_native_samplerate_valid(self) -> None:
        sr = get_native_samplerate("default")
        self.assertIn(sr, (44100, 48000, 88200, 96000))

    def test_cpp_sampler_voice_state_struct_and_lib(self) -> None:
        state = _SamplerVoiceState()
        state.note = 60
        state.alive = 1
        self.assertEqual(state.note, 60)
        self.assertEqual(state.alive, 1)
        lib = get_or_compile_sampler_cpp()
        if lib is not None:
            self.assertTrue(hasattr(lib, "render_sampler_voices_cpp"))

    def test_pedalboard_rack_bypass_and_process(self) -> None:
        rack = PedalboardMasterRack(sr=48000)
        mix_l = np.sin(np.linspace(0, 20, 512)).astype(np.float32) * 0.2
        mix_r = mix_l.copy()
        orig_l = mix_l.copy()

        rack.update_params({"fx_master_enable": 0})
        rack.process_stereo_inplace(mix_l, mix_r)
        np.testing.assert_allclose(mix_l, orig_l)

        rack.update_params({
            "fx_master_enable": 1,
            "drive_enable": 1,
            "chorus_enable": 1,
            "phaser_enable": 1,
            "delay_enable": 1,
            "reverb_enable": 1,
        })
        rack.set_samplerate(44100)
        self.assertEqual(rack.sr, 44100)
        rack.process_stereo_inplace(mix_l, mix_r, reset=True)
        self.assertEqual(mix_l.shape, (512,))
        self.assertTrue(np.all(np.isfinite(mix_l)))

    def test_sfizz_bridge_init_and_sd_callback(self) -> None:
        rack = PedalboardMasterRack(sr=48000)
        bridge = SfizzPedalboardBridge(rack)
        self.assertIsInstance(bridge._recorded_queue, deque)
        bridge.recording_audio = True
        indata = np.ones((256, 2), dtype=np.float32) * 0.1
        outdata = np.zeros((256, 2), dtype=np.float32)
        bridge._sd_callback(indata, outdata, 256, None, None)
        self.assertEqual(len(bridge.recorded_chunks), 1)
        self.assertTrue(np.all(np.abs(outdata) <= 0.98))
        bridge._sd_callback(indata, outdata, 256, None, None)
        drained = bridge.stop_recording()
        self.assertFalse(bridge.recording_audio)
        self.assertEqual(len(drained), 2)
        bridge.stop()
        self.assertFalse(bridge.active)

    def test_pedalboard_rack_process_is_lock_free_and_io_free(self) -> None:
        rack = PedalboardMasterRack(sr=48000)
        mix_l = np.sin(np.linspace(0, 10, 128)).astype(np.float32) * 0.2
        mix_r = mix_l.copy()

        # Non-reentrant lock held on same thread: process_stereo_inplace would deadlock if it acquired _lock
        with rack._lock:
            rack.process_stereo_inplace(mix_l, mix_r)
        self.assertTrue(np.all(np.isfinite(mix_l)))

        def _failing_board(*_args, **_kwargs):
            raise RuntimeError("dsp boom")

        rack.board = _failing_board
        rack.drive_board = None
        rack.drive_mix = 0.0
        with patch("src.utils.logger.logger.warn") as mock_warn:
            rack.process_stereo_inplace(mix_l, mix_r)
        mock_warn.assert_not_called()
        self.assertEqual(rack.last_process_error, "dsp boom")
        self.assertEqual(rack.process_error_count, 1)

    def test_unity_gain_limiter_and_clean_default_fx_headroom(self) -> None:
        rack = PedalboardMasterRack(sr=48000)
        t = np.arange(48000, dtype=np.float32) / 48000.0
        # When only the limiter is active, no hidden makeup gain should be added to a -12 dBFS (0.25) signal
        rack.update_params({
            "fx_master_enable": 1,
            "eq_enable": 0,
            "comp_enable": 0,
            "reverb_enable": 0,
            "clip_enable": 0,
            "limiter_enable": 1,
            "limiter_threshold_db": -10,
        })
        mix_l = (0.25 * np.sin(2.0 * np.pi * 440.0 * t)).astype(np.float32)
        mix_r = mix_l.copy()
        rack.process_stereo_inplace(mix_l, mix_r, reset=True)
        steady_peak = float(np.max(np.abs(mix_l[24000:])))
        self.assertAlmostEqual(steady_peak, 0.25, delta=0.01)

        # Default FX profile (Abbey Road filtered reverb + EQ + unity limiter) must stay at reasonable gain
        rack_def = PedalboardMasterRack(sr=48000)
        l_def = (0.25 * np.sin(2.0 * np.pi * 440.0 * t)).astype(np.float32)
        r_def = l_def.copy()
        rack_def.process_stereo_inplace(l_def, r_def, reset=True)
        self.assertLess(float(np.max(np.abs(l_def))), 0.45)


if __name__ == "__main__":
    unittest.main()

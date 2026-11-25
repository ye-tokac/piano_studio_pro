"""PedalboardMasterRack, C++ Multi-Sample DSP köprüsü ve SfizzPedalboardBridge birim testleri."""

import unittest

import numpy as np

from src.audio.pedalboard_rack import PedalboardMasterRack
from src.audio.sampler.cpp_sampler_kernel import (
    _SamplerVoiceState,
    get_native_samplerate,
    get_or_compile_sampler_cpp,
)
from src.audio.sfizz_bridge import SfizzPedalboardBridge


class TestAudioDspAndPedalboardRack(unittest.TestCase):
    """Ses ve efekt zinciri modüllerinin temel davranışlarını doğrular."""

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
            self.assertTrue(hasattr(lib, "process_master_limiter_cpp"))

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
        bridge.recording_audio = True
        indata = np.ones((256, 2), dtype=np.float32) * 0.1
        outdata = np.zeros((256, 2), dtype=np.float32)
        bridge._sd_callback(indata, outdata, 256, None, None)
        self.assertEqual(len(bridge.recorded_chunks), 1)
        self.assertTrue(np.all(np.abs(outdata) <= 0.98))
        bridge.stop()
        self.assertFalse(bridge.active)


if __name__ == "__main__":
    unittest.main()

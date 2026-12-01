"""Basic interface tests for the audio router (engine_router) and Multi-Sample driver."""

from __future__ import annotations

import unittest

from src.audio.engine_router import DEFAULT_AUDIO_LABEL, SfizzProcessManager, scan_unified_audio_outputs
from src.audio.sampler import MultiSamplePianoDriver, get_native_samplerate


class TestAudioRoutingAndDriver(unittest.TestCase):
    def test_sampler_driver_graceful_without_pack(self) -> None:
        drv = MultiSamplePianoDriver(pack_path="", auto_load=False)
        self.assertFalse(drv.has_pack)
        status = drv.get_pack_status()
        self.assertFalse(status["loaded"])
        # note_on/note_off/cc/panic should not raise errors when no pack is loaded
        drv.note_on(60, 100)
        drv.note_off(60)
        drv.set_cc(64, 127)
        drv.panic_all_notes_off()
        self.assertIn(get_native_samplerate("default"), (44100, 48000, 88200, 96000))

    def test_engine_router_scan_and_sfizz_manager(self) -> None:
        outputs = scan_unified_audio_outputs()
        self.assertIn(DEFAULT_AUDIO_LABEL, outputs)
        mgr = SfizzProcessManager(fx_bridge=None)
        self.assertFalse(mgr.is_running())
        mgr.stop_cleanly()


if __name__ == "__main__":
    unittest.main()

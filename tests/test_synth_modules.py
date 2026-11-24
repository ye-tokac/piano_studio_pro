"""Modüler ses motoru alt bileşenleri, engine_router ve physical_synth cephe testleri."""

from __future__ import annotations

import unittest

import numpy as np

import physical_synth
from src.audio.engine_router import DEFAULT_AUDIO_LABEL, SfizzProcessManager, scan_unified_audio_outputs
from src.audio.synth.dsp_tables import build_dsp_tables, convolve_with_soundboard, modal_wood_resonator
from src.audio.synth.fdn_reverb import apply_fdn_reverb
from src.audio.synth.stereo_field import (
    compute_note_stereo_pan,
    compute_pedal_stereo_pan,
    get_signed_stereo_width,
)
from src.utils.constants import DEFAULT_ACOUSTIC_PARAMS


class TestSynthModules(unittest.TestCase):
    def test_physical_synth_facade_exports(self) -> None:
        for sym in (
            "CustomSynthAudioDriver",
            "PedalboardMasterRack",
            "DEFAULT_ACOUSTIC_PARAMS",
            "DEFAULT_PEDALBOARD_FX_PARAMS",
            "get_native_samplerate",
        ):
            self.assertIn(sym, physical_synth.__all__)
            self.assertTrue(hasattr(physical_synth, sym))

    def test_stereo_field_player_vs_audience_perspective(self) -> None:
        player_p = {**DEFAULT_ACOUSTIC_PARAMS, "stereo_perspective": 0, "stereo_width": 100}
        audience_p = {**DEFAULT_ACOUSTIC_PARAMS, "stereo_perspective": 1, "stereo_width": 100}
        self.assertGreater(get_signed_stereo_width(player_p), 0.0)
        self.assertLess(get_signed_stereo_width(audience_p), 0.0)

        l_bass, r_bass = compute_note_stereo_pan(player_p, 24)
        l_treb, r_treb = compute_note_stereo_pan(player_p, 100)
        self.assertGreater(l_bass, r_bass)
        self.assertGreater(r_treb, l_treb)

        l_aud, r_aud = compute_note_stereo_pan(audience_p, 24)
        self.assertGreater(r_aud, l_aud)

        l_uc, r_uc = compute_pedal_stereo_pan(player_p, 67)
        l_sus, r_sus = compute_pedal_stereo_pan(player_p, 64)
        self.assertGreater(l_uc, r_uc)
        self.assertGreater(r_sus, l_sus)

    def test_dsp_tables_and_fdn_reverb(self) -> None:
        tables = build_dsp_tables(sr=48000, blocksize=1024, look_len=64)
        self.assertEqual(len(tables["mech_key_down_bank"]), 4)
        self.assertEqual(len(tables["rev_buffers"]), 4)
        self.assertEqual(len(tables["symp_buffers"]), 6)

        imp = np.zeros(256, dtype=np.float32)
        imp[0] = 1.0
        res = modal_wood_resonator(imp, 48000, [(120.0, 100.0, 0.8)])
        conv = convolve_with_soundboard(res, tables["sb_ir_short"], wet=0.5)
        self.assertEqual(len(conv), 256)
        self.assertGreater(float(np.max(np.abs(conv))), 0.0)

        mix_l = np.zeros(1024, dtype=np.float32)
        mix_r = np.zeros(1024, dtype=np.float32)
        mix_l[0] = 0.5
        out_l, out_r = apply_fdn_reverb(
            mix_l, mix_r, 1024, 0.35, 0.5,
            tables["rev_buffers"], tables["rev_delays"], tables["rev_ptrs"], tables["rev_lp_hist"],
        )
        self.assertEqual(len(out_l), 1024)
        self.assertEqual(len(out_r), 1024)

    def test_engine_router_scan_and_sfizz_manager(self) -> None:
        outputs = scan_unified_audio_outputs()
        self.assertIn(DEFAULT_AUDIO_LABEL, outputs)
        mgr = SfizzProcessManager(fx_bridge=None)
        self.assertFalse(mgr.is_running())
        mgr.stop_cleanly()


if __name__ == "__main__":
    unittest.main()

"""Spotify Pedalboard Stüdyo Efekt Zinciri (Fiziksel Piyano Motoru ve SFZ Ortak DSP)."""

import threading
from typing import Any, Optional

import numpy as np

from src.utils.constants import DEFAULT_PEDALBOARD_FX_PARAMS

try:
    import pedalboard as pb
    HAS_PEDALBOARD: bool = True
except ImportError:
    pb = None
    HAS_PEDALBOARD = False


class PedalboardMasterRack:
    """
    Hem Fiziksel Piyano Motoru hem de SFZ (sfizz) ses akışı için gerçek zamanlı ve
    çevrimdışı (WAV dışa aktarım) Spotify Pedalboard Stüdyo Efekt Zinciri.
    """

    def __init__(self, sr: int = 48000) -> None:
        self.sr: int = int(sr)
        self.params: dict[str, Any] = DEFAULT_PEDALBOARD_FX_PARAMS.copy()
        self._lock: threading.Lock = threading.Lock()
        self.board: Optional[Any] = None
        self.drive_board: Optional[Any] = None
        self.drive_mix: float = 0.0
        self.reverb_board: Optional[Any] = None
        self.reverb_wet_level: float = 0.0
        self.reverb_dry_level: float = 1.0
        self.post_board: Optional[Any] = None
        self.last_process_error: Optional[str] = None
        self.process_error_count: int = 0
        self._rebuild_board()

    def set_samplerate(self, sr: int) -> None:
        """Örneklem hızı değiştiğinde filtre sınırlarını yeniden hesaplar."""
        with self._lock:
            new_sr = int(sr)
            if new_sr != self.sr:
                self.sr = new_sr
                self._rebuild_board_locked()

    def update_params(self, new_params: dict[str, Any]) -> None:
        """Efekt parametrelerini günceller ve Pedalboard zincirini yeniden kurar."""
        with self._lock:
            self.params.update(new_params)
            self._rebuild_board_locked()

    def _build_eq_plugins(self, p: dict[str, Any]) -> list[Any]:
        """6-Bant parametrik stüdyo EQ ve HPF/LPF filtrelerini oluşturur."""
        if not int(p.get("eq_enable", 1)):
            return []
        plugins: list[Any] = []
        hpf_hz = float(np.clip(p.get("eq_hpf_hz", 28), 15.0, 600.0))
        if hpf_hz > 16.0:
            plugins.append(pb.HighpassFilter(cutoff_frequency_hz=hpf_hz))

        bands = [
            ("eq_low_shelf_db", 15, "eq_low_shelf_hz", 95, (35.0, 450.0), pb.LowShelfFilter, 0.707),
            ("eq_low_mid_db", 10, "eq_low_mid_hz", 320, (120.0, 1200.0), pb.PeakFilter, 0.85),
            ("eq_high_mid_db", 5, "eq_high_mid_hz", 2400, (800.0, 6500.0), pb.PeakFilter, 0.90),
            ("eq_high_shelf_db", 15, "eq_high_shelf_hz", 6500, (2500.0, 16000.0), pb.HighShelfFilter, 0.707),
        ]
        for db_k, db_def, hz_k, hz_def, (f_min, f_max), cls_fn, q_val in bands:
            gain_db = float(np.clip(p.get(db_k, db_def) / 10.0, -24.0, 24.0))
            freq_hz = float(np.clip(p.get(hz_k, hz_def), f_min, f_max))
            if abs(gain_db) > 0.05:
                plugins.append(cls_fn(cutoff_frequency_hz=freq_hz, gain_db=gain_db, q=q_val))

        lpf_hz = float(np.clip(p.get("eq_lpf_hz", 18500), 2000.0, min(20000.0, self.sr * 0.47)))
        if lpf_hz < min(19800.0, self.sr * 0.46):
            plugins.append(pb.LowpassFilter(cutoff_frequency_hz=lpf_hz))
        return plugins

    def _build_dynamics_and_drive(self, p: dict[str, Any], plugins: list[Any]) -> tuple[Optional[Any], float]:
        """Kompresör ve paralel harmonik sıcaklık (tube saturation) zincirini kurar."""
        if int(p.get("comp_enable", 1)):
            c_ratio = float(np.clip(p.get("comp_ratio", 25) / 10.0, 1.0, 20.0))
            if c_ratio > 1.05:
                plugins.append(pb.Compressor(
                    threshold_db=float(np.clip(p.get("comp_threshold_db", -18), -60.0, 0.0)),
                    ratio=c_ratio,
                    attack_ms=float(np.clip(p.get("comp_attack_ms", 15), 0.5, 250.0)),
                    release_ms=float(np.clip(p.get("comp_release_ms", 140), 10.0, 1500.0)),
                ))
        if int(p.get("drive_enable", 0)):
            drv_db = float(np.clip(p.get("drive_db", 40) / 10.0, 0.0, 36.0))
            drv_mix = float(np.clip(p.get("drive_mix", 25) / 100.0, 0.0, 1.0))
            if drv_db > 0.1 and drv_mix > 0.01:
                drv_board = pb.Pedalboard([
                    pb.Distortion(drive_db=drv_db),
                    pb.LowpassFilter(cutoff_frequency_hz=min(9500.0, self.sr * 0.44)),
                    pb.Gain(gain_db=-drv_db * 0.55),
                ])
                return drv_board, drv_mix
        return None, 0.0

    @staticmethod
    def _build_modulation_and_delay(p: dict[str, Any]) -> list[Any]:
        """Chorus, Phaser ve Delay efektlerini oluşturur."""
        plugins: list[Any] = []
        if int(p.get("chorus_enable", 0)) and (ch_mix := float(np.clip(p.get("chorus_mix", 18) / 100.0, 0.0, 1.0))) > 0.005:
            plugins.append(pb.Chorus(
                rate_hz=float(np.clip(p.get("chorus_rate_hz", 85) / 100.0, 0.05, 10.0)),
                depth=float(np.clip(p.get("chorus_depth", 22) / 100.0, 0.0, 1.0)),
                centre_delay_ms=float(np.clip(p.get("chorus_centre_delay_ms", 7), 1.0, 30.0)),
                feedback=float(np.clip(p.get("chorus_feedback", 10) / 100.0, -0.95, 0.95)),
                mix=ch_mix,
            ))
        if int(p.get("phaser_enable", 0)) and (ph_mix := float(np.clip(p.get("phaser_mix", 20) / 100.0, 0.0, 1.0))) > 0.005:
            plugins.append(pb.Phaser(
                rate_hz=float(np.clip(p.get("phaser_rate_hz", 60) / 100.0, 0.05, 10.0)),
                depth=float(np.clip(p.get("phaser_depth", 35) / 100.0, 0.0, 1.0)),
                centre_frequency_hz=float(np.clip(p.get("phaser_centre_hz", 1100), 150.0, 8000.0)),
                feedback=float(np.clip(p.get("phaser_feedback", 15) / 100.0, -0.95, 0.95)),
                mix=ph_mix,
            ))
        if int(p.get("delay_enable", 0)) and (dl_mix := float(np.clip(p.get("delay_mix", 15) / 100.0, 0.0, 1.0))) > 0.005:
            plugins.append(pb.Delay(
                delay_seconds=float(np.clip(p.get("delay_seconds_ms", 280) / 1000.0, 0.01, 2.5)),
                feedback=float(np.clip(p.get("delay_feedback", 22) / 100.0, 0.0, 0.95)),
                mix=dl_mix,
            ))
        return plugins

    def _build_reverb_send(self, p: dict[str, Any]) -> tuple[Optional[Any], float, float]:
        """Abbey Road tekniğiyle bant-filtreli (180 Hz–4.2 kHz) paralel Reverb send'i kurar."""
        if not int(p.get("reverb_enable", 1)):
            return None, 0.0, 1.0
        wet_lvl = float(np.clip(p.get("reverb_wet_level", 16) / 100.0, 0.0, 1.0))
        dry_lvl = float(np.clip(p.get("reverb_dry_level", 100) / 100.0, 0.0, 1.0))
        if wet_lvl <= 0.002 and dry_lvl >= 0.999:
            return None, 0.0, 1.0
        # Kuru sinyale dokunmadan yalnızca ıslak yankı yolundaki alt çamuru ve üst metalik comb-filter çınlamasını kes
        rev_board = pb.Pedalboard([
            pb.HighpassFilter(cutoff_frequency_hz=180.0),
            pb.Reverb(
                room_size=float(np.clip(p.get("reverb_room_size", 56) / 100.0, 0.0, 1.0)),
                damping=float(np.clip(p.get("reverb_damping", 82) / 100.0, 0.0, 1.0)),
                wet_level=1.0,
                dry_level=0.0,
                width=float(np.clip(p.get("reverb_width", 72) / 100.0, 0.0, 1.0)),
                freeze_mode=1.0 if int(p.get("reverb_freeze", 0)) else 0.0,
            ),
            pb.LowpassFilter(cutoff_frequency_hz=min(4200.0, self.sr * 0.42)),
        ])
        return rev_board, wet_lvl, dry_lvl

    @staticmethod
    def _build_master_output_stage(p: dict[str, Any]) -> list[Any]:
        """Çıkış kazancı, isteğe bağlı kırpıcı ve şeffaf (unity-gain) Master Limiter ekler."""
        plugins: list[Any] = []
        out_gain_db = float(np.clip(p.get("fx_output_gain_db", 0) / 10.0, -30.0, 24.0))
        if abs(out_gain_db) > 0.05:
            plugins.append(pb.Gain(gain_db=out_gain_db))
        if int(p.get("clip_enable", 0)):
            clip_db = float(np.clip(p.get("clip_threshold_db", -10) / 10.0, -18.0, 0.0))
            plugins.append(pb.Clipping(threshold_db=clip_db))
        if int(p.get("limiter_enable", 1)):
            lim_db = float(np.clip(p.get("limiter_threshold_db", -10) / 10.0, -24.0, 0.0))
            lim_rel = float(np.clip(p.get("limiter_release_ms", 60), 10.0, 1000.0))
            # pb.Limiter sabit +3.75 dB + |threshold| gizli makeup gain eklediği için unity-gain peak limiter kullanılır
            plugins.append(pb.Compressor(
                threshold_db=lim_db,
                ratio=20.0,
                attack_ms=0.5,
                release_ms=lim_rel,
            ))
        return plugins

    def _rebuild_board(self) -> None:
        with self._lock:
            self._rebuild_board_locked()

    def _rebuild_board_locked(self) -> None:
        if not HAS_PEDALBOARD:
            return
        p = self.params
        if not int(p.get("fx_master_enable", 1)):
            self.drive_mix = 0.0
            self.drive_board = None
            self.board = None
            self.reverb_board = None
            self.reverb_wet_level = 0.0
            self.reverb_dry_level = 1.0
            self.post_board = None
            return

        pre_plugins = self._build_eq_plugins(p)
        drv_board, drv_mix = self._build_dynamics_and_drive(p, pre_plugins)
        pre_plugins.extend(self._build_modulation_and_delay(p))
        rev_board, rev_wet, rev_dry = self._build_reverb_send(p)
        post_plugins = self._build_master_output_stage(p)

        self.drive_board = drv_board
        self.drive_mix = drv_mix if drv_board is not None else 0.0
        self.board = pb.Pedalboard(pre_plugins) if pre_plugins else None
        self.reverb_board = rev_board
        self.reverb_wet_level = rev_wet
        self.reverb_dry_level = rev_dry
        self.post_board = pb.Pedalboard(post_plugins) if post_plugins else None

    def process_stereo_inplace(self, mix_l: np.ndarray, mix_r: np.ndarray, reset: bool = False) -> None:
        """Sol ve sağ ses kanallarını efekt zincirinden geçirerek yerinde (in-place) günceller."""
        # perf-hotpath: gerçek zamanlı ses iş parçacığı için kilit ve dosya I/O içermez
        if not HAS_PEDALBOARD:
            return
        board = self.board
        drv_board = self.drive_board
        drv_mix = self.drive_mix
        rev_board = self.reverb_board
        rev_wet = self.reverb_wet_level
        rev_dry = self.reverb_dry_level
        post_board = self.post_board

        if board is None and drv_board is None and rev_board is None and post_board is None:
            return

        stereo = np.vstack((mix_l, mix_r)).astype(np.float32, copy=False)
        try:
            if drv_board is not None and drv_mix > 0.01:
                wet_drv = drv_board(stereo, self.sr, reset=reset)
                stereo = (1.0 - drv_mix) * stereo + drv_mix * wet_drv
            if board is not None:
                stereo = board(stereo, self.sr, reset=reset)
            if rev_board is not None:
                wet_rev = rev_board(stereo, self.sr, reset=reset)
                stereo = rev_dry * stereo + rev_wet * wet_rev
            if post_board is not None:
                stereo = post_board(stereo, self.sr, reset=reset)
            mix_l[:] = stereo[0]
            mix_r[:] = stereo[1]
        except Exception as exc:
            self.last_process_error = str(exc)
            self.process_error_count += 1

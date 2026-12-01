"""MultiSamplePianoDriver: C++ 4-point Hermite stereo multi-sample piano audio driver."""

from __future__ import annotations

from collections import deque
import ctypes
import os
from typing import Any, Iterable, Optional

import numpy as np
import sounddevice as sd

from src.audio.pedalboard_rack import PedalboardMasterRack
from src.audio.sampler.cpp_sampler_kernel import (
    _SamplerVoiceState,
    get_native_samplerate,
    get_or_compile_sampler_cpp,
)
from src.audio.sampler.offline_renderer import render_events_offline_to_wav
from src.audio.sampler.sample_pack import MultiSampleBank, find_default_sample_pack
from src.audio.sampler.voice_engine import MAX_POLYPHONY, process_sampler_commands, sampler_audio_callback
from src.utils.constants import DEFAULT_SAMPLER_PARAMS
from src.utils.logger import logger


class MultiSamplePianoDriver:
    """Piano audio driver with C++ stereo multi-sample and Pedalboard FX support."""

    def __init__(
        self,
        pack_path: str = "",
        auto_load: bool = True,
        async_load: bool = True,
    ) -> None:
        self.sr: int = get_native_samplerate(None)
        self.blocksize: int = 512
        self.stream: Any = None
        self.active: bool = False
        self.output_device: Any = None
        self.bypass_fx: bool = False
        self.xrun_count: int = 0
        self.sampler_params: dict[str, Any] = DEFAULT_SAMPLER_PARAMS.copy()
        self.fx_rack: PedalboardMasterRack = PedalboardMasterRack(self.sr)

        self._mix_l: np.ndarray = np.zeros(self.blocksize, dtype=np.float32)
        self._mix_r: np.ndarray = np.zeros(self.blocksize, dtype=np.float32)
        self._t_idx: np.ndarray = np.arange(self.blocksize, dtype=np.float64)
        self._mech_rel_vec: np.ndarray = np.empty(self.blocksize, dtype=np.float32)
        self._mech_rel_sr: int = 0
        self._mix_l_ptr: Any = self._mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        self._mix_r_ptr: Any = self._mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float))

        self.cmd_queue: deque = deque()
        self.voices: list[dict[str, Any]] = []
        self.mech_voices: list[dict[str, Any]] = []
        self._mech_rr: int = 0
        self._smooth_poly_scale: Optional[float] = None
        self.sustain_on: bool = False
        self.sostenuto_on: bool = False
        self.soft_on: bool = False
        self.sustain_level: float = 0.0
        self.sostenuto_level: float = 0.0
        self.soft_level: float = 0.0
        self.recording_audio: bool = False
        self.recorded_chunks: list[np.ndarray] = []

        self.cpp_lib: Any = get_or_compile_sampler_cpp()
        self._cpp_voice_array: Any = (_SamplerVoiceState * MAX_POLYPHONY)()

        self.bank: Optional[MultiSampleBank] = None
        self.pack_path: str = ""
        if auto_load:
            resolved = pack_path if (pack_path and os.path.isfile(pack_path)) else find_default_sample_pack()
            if resolved:
                self.load_sample_pack(resolved, async_load=async_load)

    @property
    def has_pack(self) -> bool:
        return self.bank is not None

    def load_sample_pack(self, pack_path: str, async_load: bool = True) -> bool:
        """Loads the specified `.pspk` sound pack; returns False if invalid."""
        if not pack_path or not os.path.isfile(pack_path):
            logger.info(f"Multi-Sample pack not found: {pack_path}")
            return False
        prev_bank = self.bank
        try:
            new_bank = MultiSampleBank(pack_path, async_load=async_load)
            self.panic_all_notes_off()
            self.bank = new_bank
            self.pack_path = os.path.abspath(pack_path)
            if prev_bank is not None:
                prev_bank.close()
            return True
        except Exception as exc:
            logger.error(f"Failed to open Multi-Sample pack ({pack_path}): {exc}")
            return False

    def reload_default_pack(self, preferred_path: str = "", async_load: bool = True) -> bool:
        """Loads the preferred path first, or falls back to the `.pspk` pack in default directories."""
        cand = preferred_path if (preferred_path and os.path.isfile(preferred_path)) else find_default_sample_pack()
        if not cand:
            return False
        return self.load_sample_pack(cand, async_load=async_load)

    def get_pack_status(self) -> dict[str, Any]:
        """Returns loaded pack information for the UI status label."""
        if self.bank is None:
            return {
                "loaded": False,
                "ready": False,
                "name": "",
                "path": self.pack_path,
                "root_notes": 0,
                "velocity_layers": 0,
                "loaded_clips": 0,
                "total_clips": 0,
                "license": "",
                "attribution": "",
                "error": "",
            }
        return self.bank.get_status_dict()

    def update_params(self, params: dict[str, Any]) -> None:
        """Updates real-time multi-sample parameters."""
        self.sampler_params.update(params)

    def update_fx_params(self, fx_p: dict[str, Any]) -> None:
        if self.fx_rack is not None:
            self.fx_rack.update_params(fx_p)

    def prewarm_notes(self, notes_iterable: Iterable[int]) -> None:
        """No-op for interface compatibility: samples are read directly from RAM."""
        _ = notes_iterable

    def start(self, device: Any = None) -> bool:
        if device is not None:
            self.output_device = device
        if self.stream is not None:
            self.stop()
        new_sr = get_native_samplerate(self.output_device)
        if new_sr != self.sr:
            self.sr = new_sr
            if self.fx_rack is not None:
                self.fx_rack.set_samplerate(self.sr)
        try:
            self.xrun_count = 0
            self.stream = sd.OutputStream(
                samplerate=self.sr,
                device=None if self.output_device in ("default", "", None) else self.output_device,
                channels=2, dtype="float32", blocksize=self.blocksize, latency=0.024,
                callback=self._audio_callback,
            )
            self.stream.start()
            self.active = True
            engine_tag = "C++ Hermite" if self.cpp_lib is not None else "NumPy"
            pack_tag = self.bank.name if self.bank is not None else "Waiting for Pack"
            logger.info(
                f"Multi-Sample Piano Engine [{engine_tag} | {pack_tag}] started "
                f"({self.sr} Hz, Block: {self.blocksize})."
            )
            return True
        except Exception as exc:
            logger.error(f"Failed to start Multi-Sample driver: {exc}")
            self.stream = None
            self.active = False
            return False

    def stop(self) -> None:
        self.active = False
        if self.xrun_count > 0:
            logger.warn(
                f"Detected {self.xrun_count} buffer underrun(s) (XRUN) in Multi-Sample audio stream."
            )
            self.xrun_count = 0
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception as exc:
                logger.info(f"Warning while closing audio stream: {exc}")
            self.stream = None
        self.cmd_queue.clear()
        self.voices.clear()
        self.mech_voices.clear()

    def panic_all_notes_off(self) -> None:
        self.cmd_queue.append(("panic",))

    def note_on(self, note: int, vel: int) -> None:
        if self.bank is None:
            return
        vel_norm = float(np.clip(vel / 127.0, 0.01, 1.0))
        resolved = self.bank.resolve_note_layers(int(note), vel_norm, self.sr)
        if resolved is None:
            return
        clip_a, w_a, clip_b, w_b, pitch_step = resolved
        self.cmd_queue.append(("note_on", int(note), int(vel), clip_a, w_a, clip_b, w_b, pitch_step))

    def note_off(self, note: int) -> None:
        rel_clip = self.bank.get_key_release_clip(int(note)) if self.bank is not None else None
        self.cmd_queue.append(("note_off", int(note), rel_clip))

    def set_cc(self, cc: int, val: int) -> None:
        ped_down = None
        ped_up = None
        if int(cc) == 64 and self.bank is not None:
            self._mech_rr += 1
            ped_down = self.bank.get_pedal_clip(True, self._mech_rr)
            ped_up = self.bank.get_pedal_clip(False, self._mech_rr)
        self.cmd_queue.append(("cc", int(cc), int(val), ped_down, ped_up))

    def _process_commands(self) -> None:
        process_sampler_commands(self)

    def _audio_callback(self, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
        sampler_audio_callback(self, outdata, frames, time_info, status)

    def render_events_offline_to_wav(
        self,
        events: list[dict[str, Any]],
        out_wav: str,
        bypass_fx: bool = False,
        stop_threshold_db: Optional[float] = None,
        max_duration_sec: Optional[float] = None,
        min_duration_sec: float = 0.25,
        trim_leading: bool = False,
        **kwargs: Any,
    ) -> bool:
        return render_events_offline_to_wav(
            self,
            events,
            out_wav,
            bypass_fx=bypass_fx,
            stop_threshold_db=stop_threshold_db,
            max_duration_sec=max_duration_sec,
            min_duration_sec=min_duration_sec,
            trim_leading=trim_leading,
            **kwargs,
        )

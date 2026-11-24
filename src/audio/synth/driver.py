"""CustomSynthAudioDriver cephesi: fiziksel + hibrit V2 piyano sentezleyici sürücüsü."""

from __future__ import annotations

from collections import deque
import ctypes
import os
import threading
import time
from typing import Any, Iterable, Optional

import numpy as np
import sounddevice as sd

from src.audio.cpp_dsp import _CppVoiceState, _get_or_compile_cpp_dsp, get_native_samplerate
from src.audio.pedalboard_rack import PedalboardMasterRack
from src.audio.piano162.hybrid_engine import Piano162HybridV2Engine
from src.audio.synth.dsp_tables import build_dsp_tables, convolve_with_soundboard, modal_wood_resonator
from src.audio.synth.fdn_reverb import apply_fdn_reverb
from src.audio.synth.offline_renderer import (
    create_offline_driver,
    dispatch_offline_event,
    render_events_offline_to_wav,
)
from src.audio.synth.stereo_field import (
    compute_note_stereo_pan,
    compute_pedal_stereo_pan,
    get_signed_stereo_width,
)
from src.audio.synth.string_synthesizer import synthesize_physical_string_pair
from src.audio.synth.command_processor import process_commands
from src.audio.synth.voice_engine import audio_callback
from src.utils.constants import BASE_DIR, CONFIG_DIR, DEFAULT_ACOUSTIC_PARAMS
from src.utils.logger import logger


class CustomSynthAudioDriver:
    """C++/Faust DSP, Pedalboard Master Rack ve Piano162 V2 destekli piyano ses sürücüsü."""

    REALTIME_ONLY_PARAMS: set[str] = {
        "stereo_width", "stereo_perspective", "bass_mono_focus",
        "pan_curve_tilt", "mech_stereo_link", "master_gain",
        "sustain_decay", "release_ms",
        "mech_key_down", "mech_key_up", "mech_damper",
        "mech_pedal", "mech_unacorda", "mech_sostenuto",
    }

    def __init__(self, prewarm: bool = True) -> None:
        self.sr: int = get_native_samplerate(None)
        self.blocksize: int = 1024
        self.stream: Any = None
        self.active: bool = False
        self.output_device: Any = None
        self.mute_strings: bool = False
        self.bypass_fx: bool = False
        self.acoustic_params: dict[str, Any] = DEFAULT_ACOUSTIC_PARAMS.copy()
        self.fx_rack: PedalboardMasterRack = PedalboardMasterRack(self.sr)
        self.cmd_queue: deque = deque()
        self.voices: list[dict[str, Any]] = []
        self.mech_voices: list[dict[str, Any]] = []
        self._smooth_poly_scale: Optional[float] = None
        self.sustain_on: bool = False
        self.sostenuto_on: bool = False
        self.soft_on: bool = False
        self.sustain_level: float = 0.0
        self.sostenuto_level: float = 0.0
        self.soft_level: float = 0.0
        self.recording_audio: bool = False
        self.recorded_chunks: list[np.ndarray] = []
        self.sin_table: np.ndarray = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
        self._cache_lock: threading.Lock = threading.Lock()
        self.active_note_table: dict[int, tuple[np.ndarray, np.ndarray, int, int]] = {}
        self._retired_buffers: deque = deque(maxlen=4)
        self.string_cache: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}
        self.loop_points_cache: dict[tuple[int, int], tuple[int, int]] = {}
        self.cache_version: int = 0
        self.cpp_lib: Any = _get_or_compile_cpp_dsp()
        self._cpp_voice_array: Any = (_CppVoiceState * 64)()
        self._lim_env_c: ctypes.c_float = ctypes.c_float(0.0)
        self._lim_gain_smooth_c: ctypes.c_float = ctypes.c_float(1.0)
        self._look_len: int = 64
        self._look_l: np.ndarray = np.zeros(self._look_len, dtype=np.float32)
        self._look_r: np.ndarray = np.zeros(self._look_len, dtype=np.float32)
        self._look_ptr_c: ctypes.c_int32 = ctypes.c_int32(0)
        self.hybrid_v2_engine: Optional[Piano162HybridV2Engine] = None
        self.hybrid_v2_path: str = ""
        self.hybrid_v2_enabled: bool = False
        self._auto_load_piano162_v2()
        self._init_DSP_tables_and_reverb()
        if prewarm:
            threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _auto_load_piano162_v2(self) -> None:
        candidates = [
            os.path.join(BASE_DIR, "data", "piano162_v2_model.npz"),
            os.path.join(CONFIG_DIR, "piano162_v2_model.npz"),
            os.path.join(BASE_DIR, "piano162_v2_model.npz"),
        ]
        for cand in candidates:
            if os.path.isfile(cand):
                eng = Piano162HybridV2Engine.load(cand)
                if eng is not None:
                    self.hybrid_v2_engine = eng
                    self.hybrid_v2_path = cand
                    self.hybrid_v2_enabled = True
                    logger.info(f"Piano in 162 V2 Hibrit Motor yüklendi: {cand}")
                    return

    def set_hybrid_v2_enabled(self, enabled: bool, rebuild: bool = True) -> None:
        new_state = bool(enabled) and (self.hybrid_v2_engine is not None)
        if new_state == self.hybrid_v2_enabled:
            return
        self.hybrid_v2_enabled = new_state
        if rebuild:
            self.cache_version += 1
            threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _convolve_with_soundboard(self, sig: np.ndarray, wet: float = 0.55) -> np.ndarray:
        return convolve_with_soundboard(sig, self.sb_ir_short, wet=wet)

    @staticmethod
    def _modal_wood_resonator(exc: np.ndarray, sr: int, modes: list[tuple[float, float, float]]) -> np.ndarray:
        return modal_wood_resonator(exc, sr, modes)

    def _init_DSP_tables_and_reverb(self) -> None:
        tables = build_dsp_tables(self.sr, self.blocksize, self._look_len, sin_table=self.sin_table)
        for attr, val in tables.items():
            setattr(self, attr, val)

    def _spawn_mech_voice(self, buf: np.ndarray, gain_l: float, gain_r: float, stop_on_pedal_up: bool = False) -> None:
        if abs(gain_l) <= 0.0001 and abs(gain_r) <= 0.0001:
            return
        if len(self.mech_voices) >= 24:
            self.mech_voices.pop(0)
        self.mech_voices.append({
            "buf": buf, "pos": 0, "gain_l": float(gain_l), "gain_r": float(gain_r),
            "env": 1.0, "releasing": False, "stop_on_pedal_up": stop_on_pedal_up,
        })

    def update_fx_params(self, fx_p: dict[str, Any]) -> None:
        if self.fx_rack is not None:
            self.fx_rack.update_params(fx_p)

    def _get_signed_stereo_width(self) -> float:
        return get_signed_stereo_width(self.acoustic_params)

    def _compute_note_stereo_pan(self, note: int, is_mech: bool = False) -> tuple[float, float]:
        return compute_note_stereo_pan(self.acoustic_params, note, is_mech=is_mech)

    def _compute_pedal_stereo_pan(self, cc: int) -> tuple[float, float]:
        return compute_pedal_stereo_pan(self.acoustic_params, cc)

    def refresh_active_voices_stereo_pan(self) -> None:
        for v in list(self.voices):
            l_p, r_p = self._compute_note_stereo_pan(int(v.get("note", 60)), is_mech=False)
            v["l_pan"] = l_p
            v["r_pan"] = r_p

    def update_params(self, acoustic_p: dict[str, Any]) -> None:
        changed_keys = {k for k, val in acoustic_p.items() if self.acoustic_params.get(k) != val}
        self.acoustic_params.update(acoustic_p)
        self.refresh_active_voices_stereo_pan()
        if "reverb_room" in acoustic_p and self.fx_rack is not None:
            rv = int(acoustic_p.get("reverb_room", 42))
            self.fx_rack.params["reverb_room_size"] = int(np.clip(rv, 0, 100))
            self.fx_rack.params["reverb_wet_level"] = int(np.clip(rv * 0.55, 0, 100))
            self.fx_rack._rebuild_board()
        if changed_keys and changed_keys.issubset(self.REALTIME_ONLY_PARAMS):
            return
        self.cache_version += 1
        threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _prewarm_cache_worker(self, target_ver: int) -> None:
        order = (
            list(range(55, 75))
            + list(range(48, 55))
            + list(range(75, 85))
            + list(range(47, 20, -1))
            + list(range(85, 109))
        )
        for n in order:
            if self.cache_version != target_ver:
                return
            pair = self.get_or_synthesize_string(n, target_ver=target_ver)
            lp = self.loop_points_cache.get((target_ver, n), (int(self.sr * 2.15), len(pair[0])))
            self.active_note_table[n] = (pair[0], pair[1], lp[0], lp[1])
            time.sleep(0.012)

        if self.cache_version == target_ver:
            old_keys = [k for k in list(self.string_cache.keys()) if k[0] < target_ver]
            retired_batch = []
            for k in old_keys:
                old_pair = self.string_cache.pop(k, None)
                self.loop_points_cache.pop(k, None)
                if old_pair is not None:
                    retired_batch.append(old_pair)
            if retired_batch:
                self._retired_buffers.append(retired_batch)

    def prewarm_notes(self, notes_iterable: Iterable[int]) -> None:
        ver = self.cache_version
        missing = [n for n in sorted(set(notes_iterable)) if 21 <= n <= 108 and n not in self.active_note_table]
        if missing:
            threading.Thread(
                target=lambda: [self.get_or_synthesize_string(n, target_ver=ver) for n in missing],
                daemon=True,
            ).start()

    def get_or_synthesize_string(self, note: int, target_ver: Optional[int] = None) -> tuple[np.ndarray, np.ndarray]:
        ver = self.cache_version if target_ver is None else target_ver
        key = (ver, note)
        cached = self.string_cache.get(key)
        if cached is not None:
            return cached
        if self.hybrid_v2_engine is not None and self.hybrid_v2_enabled:
            res_v2 = self.hybrid_v2_engine.synthesize_string_pair(
                note=note, sr=self.sr, string_len=self.string_len, env_step=self.env_step,
                t_uint32=self.t_uint32, t_env=self.t_env, sin_table=self.sin_table,
                acoustic_params=self.acoustic_params,
            )
            if res_v2 is not None:
                body_wave, bright_wave, loop_start, loop_end = res_v2
                pair = (body_wave, bright_wave)
                self.loop_points_cache[key] = (loop_start, loop_end)
                self.string_cache[key] = pair
                self.active_note_table[note] = (body_wave, bright_wave, loop_start, loop_end)
                return pair

        body_wave, bright_wave, loop_start, loop_end = synthesize_physical_string_pair(self, note)
        pair = (body_wave, bright_wave)
        self.loop_points_cache[key] = (loop_start, loop_end)
        self.string_cache[key] = pair
        self.active_note_table[note] = (body_wave, bright_wave, loop_start, loop_end)
        return pair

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
            self.active_note_table.clear()
            self.string_cache.clear()
            self.loop_points_cache.clear()
            self._init_DSP_tables_and_reverb()
            threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()
        try:
            self.stream = sd.OutputStream(
                samplerate=self.sr,
                device=None if self.output_device in ("default", "", None) else self.output_device,
                channels=2, dtype="float32", blocksize=self.blocksize, latency="low",
                callback=self._audio_callback,
            )
            self.stream.start()
            self.active = True
            engine_tag = "Faust/C++ v5 True-Lookahead" if self.cpp_lib is not None else "NumPy Vector"
            logger.info(f"Fiziksel Piyano Motoru [{engine_tag}] başlatıldı ({self.sr} Hz, Block: {self.blocksize}).")
            return True
        except Exception as exc:
            logger.error(f"Sürücü başlatılamadı: {exc}")
            self.stream = None
            self.active = False
            return False

    def stop(self) -> None:
        self.active = False
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception as exc:
                logger.info(f"Ses akışı kapatılırken uyarı: {exc}")
            self.stream = None
        self.cmd_queue.clear()
        self.voices.clear()
        self.mech_voices.clear()

    def panic_all_notes_off(self) -> None:
        self.cmd_queue.append(("panic",))

    def note_on(self, note: int, vel: int) -> None:
        entry = self.active_note_table.get(note)
        if entry is not None:
            body_arr, bright_arr, loop_start, loop_end = entry
            self.cmd_queue.append(("note_on", note, vel, body_arr, bright_arr, loop_start, loop_end))
            return
        nearest_n = min(self.active_note_table.keys(), key=lambda k: abs(k - note), default=None)
        if nearest_n is not None and abs(nearest_n - note) <= 2:
            body_arr, bright_arr, loop_start, loop_end = self.active_note_table[nearest_n]
            self.cmd_queue.append(("note_on", note, vel, body_arr, bright_arr, loop_start, loop_end))
        threading.Thread(target=self.get_or_synthesize_string, args=(note, self.cache_version), daemon=True).start()

    def note_off(self, note: int) -> None:
        self.cmd_queue.append(("note_off", note))

    def set_cc(self, cc: int, val: int) -> None:
        self.cmd_queue.append(("cc", cc, val))

    def _process_commands(self) -> None:
        process_commands(self)

    def _apply_fdn_reverb(self, mix_l: np.ndarray, mix_r: np.ndarray, frames: int, rev_amount: float) -> tuple[np.ndarray, np.ndarray]:
        return apply_fdn_reverb(
            mix_l, mix_r, frames, rev_amount, self.sustain_level,
            self.rev_buffers, self.rev_delays, self.rev_ptrs, self.rev_lp_hist,
        )

    def _audio_callback(self, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
        audio_callback(self, outdata, frames, time_info, status)

    def _create_offline_driver(
        self,
        events: list[dict[str, Any]],
        bypass_fx: bool = False,
        mute_strings: bool = False,
        mech_overrides: Optional[dict[str, Any]] = None,
    ) -> "CustomSynthAudioDriver":
        return create_offline_driver(self, events, bypass_fx=bypass_fx, mute_strings=mute_strings, mech_overrides=mech_overrides)

    @staticmethod
    def _dispatch_offline_event(driver: "CustomSynthAudioDriver", ev: dict[str, Any]) -> None:
        dispatch_offline_event(driver, ev)

    def render_events_offline_to_wav(
        self,
        events: list[dict[str, Any]],
        out_wav: str,
        bypass_fx: bool = False,
        mute_strings: bool = False,
        mech_overrides: Optional[dict[str, Any]] = None,
        stop_threshold_db: Optional[float] = None,
        max_duration_sec: Optional[float] = None,
        min_duration_sec: float = 0.25,
        trim_leading: bool = False,
    ) -> bool:
        return render_events_offline_to_wav(
            self, events, out_wav,
            bypass_fx=bypass_fx, mute_strings=mute_strings, mech_overrides=mech_overrides,
            stop_threshold_db=stop_threshold_db, max_duration_sec=max_duration_sec,
            min_duration_sec=min_duration_sec, trim_leading=trim_leading,
        )

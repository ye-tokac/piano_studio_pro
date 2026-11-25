"""C++ multi-sample DSP köprüsü, ctypes yapıları, örneklem hızı sorgusu ve NumPy yedeği."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
from typing import Any, Optional

import numpy as np
import sounddevice as sd

from src.audio.sampler.cpp_kernel_source import SAMPLER_CPP_KERNEL_SOURCE
from src.utils.constants import BASE_DIR, CONFIG_DIR, IS_LINUX, IS_WINDOWS
from src.utils.logger import logger


def get_native_samplerate(device: Any = None) -> int:
    """Seçili ses çıkış aygıtının doğal örneklem hızını (44.1/48/88.2/96 kHz) sorgular."""
    try:
        dev_arg = None if device in ("default", "", None) else device
        info = sd.query_devices(dev_arg, "output")
        sr = int(info.get("default_samplerate", 48000))
        if sr in (44100, 48000, 88200, 96000):
            return sr
    except Exception as exc:
        logger.info(f"Ses aygıtı örneklem hızı okunamadı, varsayılan kullanılacak: {exc}")
    return 48000 if IS_LINUX else 44100


class _SamplerVoiceState(ctypes.Structure):
    """C++ `render_sampler_voices_cpp` işlevine aktarılan polifonik sample sesi yapısı."""

    _fields_ = [
        ("l_a", ctypes.POINTER(ctypes.c_int16)),
        ("r_a", ctypes.POINTER(ctypes.c_int16)),
        ("len_a", ctypes.c_int32),
        ("l_b", ctypes.POINTER(ctypes.c_int16)),
        ("r_b", ctypes.POINTER(ctypes.c_int16)),
        ("len_b", ctypes.c_int32),
        ("pos", ctypes.c_double),
        ("pitch_step", ctypes.c_double),
        ("w_a", ctypes.c_float),
        ("w_b", ctypes.c_float),
        ("gain", ctypes.c_float),
        ("rel_env", ctypes.c_float),
        ("sustain_env", ctypes.c_float),
        ("blk_decay_mul", ctypes.c_float),
        ("lp_l", ctypes.c_float),
        ("lp_r", ctypes.c_float),
        ("lp_coeff", ctypes.c_float),
        ("note", ctypes.c_int32),
        ("key_down", ctypes.c_int32),
        ("retriggered", ctypes.c_int32),
        ("sostenuto_captured", ctypes.c_int32),
        ("alive", ctypes.c_int32),
    ]


_GLOBAL_SAMPLER_LIB: Optional[ctypes.CDLL] = None
_GLOBAL_SAMPLER_COMPILE_TRIED: bool = False


def _bind_sampler_signatures(lib: ctypes.CDLL) -> None:
    c_flt_p = ctypes.POINTER(ctypes.c_float)
    c_int_p = ctypes.POINTER(ctypes.c_int32)
    lib.render_sampler_voices_cpp.argtypes = [
        ctypes.POINTER(_SamplerVoiceState), ctypes.c_int32,
        c_flt_p, c_flt_p, ctypes.c_int32,
        ctypes.c_float, ctypes.c_float,
        ctypes.c_float, ctypes.c_float,
        ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int32,
    ]
    lib.render_sampler_voices_cpp.restype = None

    lib.process_master_limiter_cpp.argtypes = [
        c_flt_p, c_flt_p, ctypes.c_int32,
        c_flt_p, c_flt_p,
        c_flt_p, c_flt_p, c_int_p, ctypes.c_int32,
    ]
    lib.process_master_limiter_cpp.restype = None


def get_or_compile_sampler_cpp() -> Optional[ctypes.CDLL]:
    """C++ multi-sample DSP çekirdeğini gerektiğinde derler ve ctypes üzerinden yükler."""
    global _GLOBAL_SAMPLER_LIB, _GLOBAL_SAMPLER_COMPILE_TRIED
    if _GLOBAL_SAMPLER_COMPILE_TRIED:
        return _GLOBAL_SAMPLER_LIB
    _GLOBAL_SAMPLER_COMPILE_TRIED = True

    os.makedirs(CONFIG_DIR, exist_ok=True)
    ext = ".dll" if IS_WINDOWS else ".so"
    cpp_path = os.path.join(CONFIG_DIR, "piano_sampler_dsp_v1.cpp")
    so_path = os.path.join(CONFIG_DIR, f"libpiano_sampler_dsp_v1{ext}")
    bundled_so = os.path.join(BASE_DIR, f"libpiano_sampler_dsp_v1{ext}")
    if not os.path.exists(so_path) and os.path.exists(bundled_so):
        try:
            shutil.copy2(bundled_so, so_path)
        except OSError:
            so_path = bundled_so

    try:
        need_build = not os.path.exists(so_path) or not os.path.exists(cpp_path)
        if not need_build:
            with open(cpp_path, "r", encoding="utf-8") as handle:
                need_build = handle.read() != SAMPLER_CPP_KERNEL_SOURCE
        if need_build:
            with open(cpp_path, "w", encoding="utf-8") as handle:
                handle.write(SAMPLER_CPP_KERNEL_SOURCE)
            if compiler := (shutil.which("g++") or shutil.which("clang++")):
                flags = ["-O3", "-ffast-math", "-shared"] + ([] if IS_WINDOWS else ["-fPIC"])
                subprocess.run(
                    [compiler, *flags, cpp_path, "-o", so_path],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
        if os.path.exists(so_path):
            _GLOBAL_SAMPLER_LIB = ctypes.CDLL(so_path)
            _bind_sampler_signatures(_GLOBAL_SAMPLER_LIB)
            logger.info("C++ Stereo Multi-Sample DSP v1 (4-nokta Hermite + 64-Sample Limiter) yüklendi.")
    except Exception as exc:
        logger.warn(f"C++ Multi-Sample DSP derlenemedi, NumPy yedeği kullanılacak: {exc}")
        _GLOBAL_SAMPLER_LIB = None
    return _GLOBAL_SAMPLER_LIB


def _sample_channel_numpy(buf: np.ndarray, pos_arr: np.ndarray) -> np.ndarray:
    """NumPy yedeği: vektörel lineer interpolasyonla int16 kanal okur."""
    n = len(buf)
    valid = pos_arr < (n - 1)
    safe_pos = np.clip(pos_arr, 0.0, max(0.0, float(n - 2)))
    idx = safe_pos.astype(np.int32)
    frac = (safe_pos - idx).astype(np.float32)
    out = buf[idx].astype(np.float32) * (1.0 - frac) + buf[idx + 1].astype(np.float32) * frac
    out *= valid.astype(np.float32) * (1.0 / 32768.0)
    return out


def render_sampler_voices_numpy(
    voices: list[dict[str, Any]],
    mix_l: np.ndarray,
    mix_r: np.ndarray,
    frames: int,
    poly_start: float,
    poly_end: float,
    sustain_level: float,
    sostenuto_level: float,
    rel_mul: float,
    retrig_mul: float,
    half_mul: float,
    use_half: bool,
) -> list[dict[str, Any]]:
    """C++ kütüphanesi mevcut değilse NumPy ile polifonik stereo sample render eder."""
    alive: list[dict[str, Any]] = []
    t_idx = np.arange(frames, dtype=np.float64)
    t_f32 = t_idx.astype(np.float32)
    rel_vec = (rel_mul ** t_f32).astype(np.float32)
    retrig_vec = (retrig_mul ** t_f32).astype(np.float32)
    half_vec = (half_mul ** t_f32).astype(np.float32) if use_half else None
    poly_vec = (
        np.linspace(poly_start, poly_end, frames, dtype=np.float32)
        if abs(poly_end - poly_start) > 1e-6
        else poly_end
    )

    for v in voices:
        v["sustain_env"] *= v["blk_decay_mul"]
        if v["sustain_env"] < 0.0004:
            continue
        clip_a = v["clip_a"]
        clip_b = v["clip_b"]
        max_len = max(len(clip_a.left), len(clip_b.left) if clip_b is not None else 0)
        if v["pos"] >= max_len - 1:
            continue

        pos_arr = v["pos"] + t_idx * v["pitch_step"]
        sl = _sample_channel_numpy(clip_a.left, pos_arr) * v["w_a"]
        sr = _sample_channel_numpy(clip_a.right, pos_arr) * v["w_a"]
        if clip_b is not None and v["w_b"] > 0.0001:
            sl += _sample_channel_numpy(clip_b.left, pos_arr) * v["w_b"]
            sr += _sample_channel_numpy(clip_b.right, pos_arr) * v["w_b"]

        v["pos"] = float(v["pos"] + frames * v["pitch_step"])
        undamped = 0.95 if v["note"] >= 90 else (0.35 if v["note"] >= 86 else 0.0)
        ped_hold = max(sustain_level, sostenuto_level if v["sostenuto_captured"] else 0.0, undamped)

        if v["retriggered"]:
            env_c = v["rel_env"] * retrig_vec
            v["rel_env"] = float(env_c[-1])
        elif v["key_down"] or ped_hold >= 0.92:
            env_c = v["rel_env"]
        elif ped_hold > 0.03 and half_vec is not None:
            env_c = v["rel_env"] * half_vec
            v["rel_env"] = float(env_c[-1])
        else:
            env_c = v["rel_env"] * rel_vec
            v["rel_env"] = float(env_c[-1])

        scale = (v["gain"] * v["sustain_env"]) * env_c * poly_vec
        mix_l += sl * scale
        mix_r += sr * scale

        if v["pos"] < max_len - 1 and (v["key_down"] or ped_hold >= 0.92 or v["rel_env"] >= 0.0006):
            alive.append(v)
    return alive

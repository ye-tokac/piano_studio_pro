"""Faust/C++ Native DSP Köprüsü, 64-Sample Lookahead Limiter ve Örneklem Hızı Yardımcıları."""

import ctypes
import os
import shutil
import subprocess
from typing import Any, Optional

import sounddevice as sd

from src.audio.faust_kernel_source import FAUST_CPP_VOICE_AND_HARP_SOURCE
from src.utils.constants import BASE_DIR, CONFIG_DIR, IS_LINUX, IS_WINDOWS
from src.utils.logger import logger

_FAUST_CPP_FDN_LIMITER_SOURCE: str = r"""
void process_master_fdn_and_limiter_cpp(
    float* mix_l, float* mix_r, int32_t frames, float rev_amount, float sustain_level,
    float* b0, float* b1, float* b2, float* b3,
    int32_t d0_len, int32_t d1_len, int32_t d2_len, int32_t d3_len,
    int32_t* ptrs, float* lp_hist, float* lim_env_ptr, float* lim_gain_smooth_ptr,
    float* look_l, float* look_r, int32_t* look_ptr, int32_t look_len
) {
    if (rev_amount > 0.005f) {
        float* bufs[4] = {b0, b1, b2, b3};
        int32_t lens[4] = {d0_len, d1_len, d2_len, d3_len};
        const float wet_scale = (rev_amount <= 1.0f) ? (rev_amount * 0.25f) : (0.25f + (rev_amount - 1.0f) * 0.15f);
        const float rev_clamped = (rev_amount > 1.2f) ? 1.2f : rev_amount;
        float fb = (0.65f + (0.038f * sustain_level)) * (0.48f + 0.36f * rev_clamped);
        if (fb > 0.83f) fb = 0.83f;

        for (int32_t i = 0; i < frames; ++i) {
            const float mono_in = (mix_l[i] + mix_r[i]) * 0.16f;
            float d[4];
            for (int k = 0; k < 4; ++k) {
                int32_t p = ptrs[k];
                const float out_val = bufs[k][p];
                const float h0 = lp_hist[k * 2 + 0];
                const float h1 = lp_hist[k * 2 + 1];
                d[k] = 0.56f * out_val + 0.31f * h1 + 0.13f * h0;
                lp_hist[k * 2 + 0] = h1;
                lp_hist[k * 2 + 1] = out_val;
            }
            const float s_sum = (d[0] + d[1] + d[2] + d[3]) * 0.5f;
            const float in_sigs[4] = {
                mono_in + (s_sum - d[0]) * fb, -mono_in + (s_sum - d[1]) * fb,
                mono_in * 0.85f + (s_sum - d[2]) * fb, -mono_in * 0.85f + (s_sum - d[3]) * fb
            };
            for (int k = 0; k < 4; ++k) {
                int32_t p = ptrs[k];
                float sv = in_sigs[k];
                if (!std::isfinite(sv)) sv = 0.0f;
                else if (sv > 2.5f) sv = 2.5f;
                else if (sv < -2.5f) sv = -2.5f;
                bufs[k][p] = sv;
                ++p;
                if (p >= lens[k]) p = 0;
                ptrs[k] = p;
            }
            mix_l[i] += (d[0] + d[2]) * wet_scale;
            mix_r[i] += (d[1] + d[3]) * wet_scale;
        }
    }

    float env = *lim_env_ptr;
    float g_smooth = *lim_gain_smooth_ptr;
    int32_t l_ptr = *look_ptr;
    const float ceiling = 0.88f;
    const float rel_mul = 0.9993f;
    const float g_atk_c = 1.0f / (float)(look_len > 4 ? look_len : 32);
    const float g_rel_c = 0.0015f;

    for (int32_t i = 0; i < frames; ++i) {
        float in_l = std::isfinite(mix_l[i]) ? mix_l[i] : 0.0f;
        float in_r = std::isfinite(mix_r[i]) ? mix_r[i] : 0.0f;
        const float al = std::fabs(in_l);
        const float ar = std::fabs(in_r);
        const float pk = (al > ar) ? al : ar;

        env = (pk > env) ? pk : (pk + (env - pk) * rel_mul);
        const float target_g = (env > ceiling) ? (ceiling / (env + 1e-6f)) : 1.0f;
        g_smooth += ((target_g < g_smooth) ? g_atk_c : g_rel_c) * (target_g - g_smooth);

        const float delayed_l = look_l[l_ptr];
        const float delayed_r = look_r[l_ptr];
        look_l[l_ptr] = in_l;
        look_r[l_ptr] = in_r;
        if (++l_ptr >= look_len) l_ptr = 0;

        float ol = delayed_l * g_smooth;
        float or_val = delayed_r * g_smooth;
        if (ol > 0.92f) ol = 0.92f + 0.06f * std::tanh((ol - 0.92f) / 0.06f);
        else if (ol < -0.92f) ol = -0.92f - 0.06f * std::tanh((-ol - 0.92f) / 0.06f);
        if (or_val > 0.92f) or_val = 0.92f + 0.06f * std::tanh((or_val - 0.92f) / 0.06f);
        else if (or_val < -0.92f) or_val = -0.92f - 0.06f * std::tanh((-or_val - 0.92f) / 0.06f);

        mix_l[i] = ol;
        mix_r[i] = or_val;
    }
    *lim_env_ptr = env;
    *lim_gain_smooth_ptr = g_smooth;
    *look_ptr = l_ptr;
}
} // extern "C"
"""

FAUST_CPP_KERNEL_SOURCE: str = FAUST_CPP_VOICE_AND_HARP_SOURCE + _FAUST_CPP_FDN_LIMITER_SOURCE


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


class _CppVoiceState(ctypes.Structure):
    """C++ render_voices_cpp fonksiyonuna aktarılan polifonik ses durumu yapısı."""

    _fields_ = [
        ("body", ctypes.POINTER(ctypes.c_float)),
        ("bright", ctypes.POINTER(ctypes.c_float)),
        ("string_len", ctypes.c_int32),
        ("loop_start", ctypes.c_int32),
        ("loop_end", ctypes.c_int32),
        ("pos", ctypes.c_int32),
        ("amp_body", ctypes.c_float),
        ("amp_bright", ctypes.c_float),
        ("rel_env", ctypes.c_float),
        ("sustain_env", ctypes.c_float),
        ("bright_env", ctypes.c_float),
        ("blk_rate_body", ctypes.c_float),
        ("blk_rate_bright", ctypes.c_float),
        ("l_pan", ctypes.c_float),
        ("r_pan", ctypes.c_float),
        ("lp_state", ctypes.c_float),
        ("lp_coeff_base", ctypes.c_float),
        ("lp_coeff_Current", ctypes.c_float),
        ("lp_decay_mul", ctypes.c_float),
        ("note", ctypes.c_int32),
        ("key_down", ctypes.c_int32),
        ("retriggered", ctypes.c_int32),
        ("sostenuto_captured", ctypes.c_int32),
        ("alive", ctypes.c_int32),
    ]


_GLOBAL_CPP_DSP_LIB: Optional[ctypes.CDLL] = None
_GLOBAL_CPP_COMPILE_TRIED: bool = False


def _bind_cpp_dsp_signatures(lib: ctypes.CDLL) -> None:
    """C++ paylaşımlı kütüphanesinin ctypes argüman ve dönüş tiplerini tanımlar."""
    c_flt_p = ctypes.POINTER(ctypes.c_float)
    c_int_p = ctypes.POINTER(ctypes.c_int32)
    lib.render_voices_cpp.argtypes = [
        ctypes.POINTER(_CppVoiceState), ctypes.c_int32, c_flt_p, c_flt_p, c_flt_p,
        ctypes.c_int32, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
        ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int32,
    ]
    lib.render_voices_cpp.restype = None

    lib.process_sympathetic_harp_cpp.argtypes = [
        c_flt_p, c_flt_p, c_flt_p, ctypes.c_int32,
        ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
        c_flt_p, c_flt_p, c_flt_p, c_flt_p, c_flt_p, c_flt_p,
        c_int_p, c_int_p, c_flt_p, c_flt_p, c_flt_p,
    ]
    lib.process_sympathetic_harp_cpp.restype = None

    lib.process_master_fdn_and_limiter_cpp.argtypes = [
        c_flt_p, c_flt_p, ctypes.c_int32, ctypes.c_float, ctypes.c_float,
        c_flt_p, c_flt_p, c_flt_p, c_flt_p,
        ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
        c_int_p, c_flt_p, c_flt_p, c_flt_p, c_flt_p, c_flt_p, c_int_p, ctypes.c_int32,
    ]
    lib.process_master_fdn_and_limiter_cpp.restype = None


def _get_or_compile_cpp_dsp() -> Optional[ctypes.CDLL]:
    """C++ DSP çekirdeğini gerektiğinde derler ve ctypes üzerinden yükler."""
    global _GLOBAL_CPP_DSP_LIB, _GLOBAL_CPP_COMPILE_TRIED
    if _GLOBAL_CPP_COMPILE_TRIED:
        return _GLOBAL_CPP_DSP_LIB
    _GLOBAL_CPP_COMPILE_TRIED = True

    os.makedirs(CONFIG_DIR, exist_ok=True)
    ext = ".dll" if IS_WINDOWS else ".so"
    cpp_path = os.path.join(CONFIG_DIR, "piano_faust_dsp_v6.cpp")
    so_path = os.path.join(CONFIG_DIR, f"libpiano_faust_dsp_v6{ext}")
    bundled_so = os.path.join(BASE_DIR, f"libpiano_faust_dsp_v6{ext}")
    if not os.path.exists(so_path) and os.path.exists(bundled_so):
        try:
            shutil.copy2(bundled_so, so_path)
        except OSError:
            so_path = bundled_so

    try:
        need_build = not os.path.exists(so_path) or not os.path.exists(cpp_path)
        if not need_build:
            with open(cpp_path, "r", encoding="utf-8") as handle:
                need_build = handle.read() != FAUST_CPP_KERNEL_SOURCE
        if need_build:
            with open(cpp_path, "w", encoding="utf-8") as handle:
                handle.write(FAUST_CPP_KERNEL_SOURCE)
            if compiler := (shutil.which("g++") or shutil.which("clang++")):
                flags = ["-O3", "-ffast-math", "-shared"] + ([] if IS_WINDOWS else ["-fPIC"])
                subprocess.run([compiler, *flags, cpp_path, "-o", so_path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(so_path):
            _GLOBAL_CPP_DSP_LIB = ctypes.CDLL(so_path)
            _bind_cpp_dsp_signatures(_GLOBAL_CPP_DSP_LIB)
            logger.info("Faust/C++ Native DSP v5 (True 64-Sample Lookahead Limiter) yüklendi.")
    except Exception as exc:
        logger.warn(f"C++ DSP v5 derlenemedi, NumPy yedek motoru kullanılacak: {exc}")
        _GLOBAL_CPP_DSP_LIB = None
    return _GLOBAL_CPP_DSP_LIB

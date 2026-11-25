"""YEDEK: Eski Fiziksel Piyano Sentezleyicisi, Piano in 162 V2 Hibrit Motoru ve Sentetik Mekanik Sesler.

Bu dosya, Multi-Sample Piyano Motoruna gecis oncesinde projeden kaldirilan tum
fiziksel sentezleyici modullerinin (faust_kernel_source, cpp_dsp, piano162,
synth/* ve eski mekanik ses bankalari) tek dosyada birlestirilmis bagimsiz
yedegidir. Calisma zamaninda uygulama tarafindan yuklenmez.
"""

from __future__ import annotations

from collections import deque
import ctypes
import json
import os
import shutil
import subprocess
import threading
import time
from typing import Any, Iterable, Optional

import numpy as np
import sounddevice as sd
import soundfile as sf

from src.audio.pedalboard_rack import HAS_PEDALBOARD, PedalboardMasterRack
from src.audio.sample_exporter import db_to_linear, trim_audio_at_threshold
from src.utils.constants import BASE_DIR, CONFIG_DIR, IS_LINUX, IS_WINDOWS
from src.utils.logger import logger

DEFAULT_ACOUSTIC_PARAMS: dict[str, int] = {
    "sub_bass_boost": 88,
    "low_mid_warmth": 65,
    "brightness": 72,
    "high_treble_boost": 65,
    "timbre_tilt": 50,
    "strike_position": 50,
    "even_harmonics": 55,
    "treble_bell_body": 70,
    "hammer_click": 70,
    "detune_width": 50,
    "attack_ms": 3,
    "sustain_decay": 82,
    "release_ms": 230,
    "master_gain": 85,
    "stereo_width": 75,
    "stereo_perspective": 0,
    "bass_mono_focus": 30,
    "pan_curve_tilt": 0,
    "mech_stereo_link": 85,
    "mech_key_down": 35,
    "mech_key_up": 25,
    "mech_damper": 30,
    "mech_pedal": 35,
    "mech_unacorda": 30,
    "mech_sostenuto": 25,
}


# ============================================================================
# [C++ Faust DSP Cekirdegi (Voice + Harp)] — kaynak: src/audio/faust_kernel_source.py
# ============================================================================

FAUST_CPP_VOICE_AND_HARP_SOURCE: str = r"""
#include <cmath>
#include <cstdint>
#include <cstring>

extern "C" {

struct VoiceState {
    const float* body;
    const float* bright;
    int32_t string_len;
    int32_t loop_start;
    int32_t loop_end;
    int32_t pos;
    float amp_body;
    float amp_bright;
    float rel_env;
    float sustain_env;
    float bright_env;
    float blk_rate_body;
    float blk_rate_bright;
    float l_pan;
    float r_pan;
    float lp_state;
    float lp_coeff_base;
    float lp_coeff_Current;
    float lp_decay_mul;
    int32_t note;
    int32_t key_down;
    int32_t retriggered;
    int32_t sostenuto_captured;
    int32_t alive;
};

void render_voices_cpp(
    VoiceState* voices, int32_t num_voices, float* mix_l, float* mix_r, float* bridge_bus,
    int32_t frames, float poly_scale_start, float poly_scale_end, float sustain_level,
    float sostenuto_level, float rel_mul, float retrig_mul, float half_mul, int32_t use_half_mul
) {
    if (num_voices <= 0 || frames <= 0) return;
    const float poly_step = (frames > 1) ? ((poly_scale_end - poly_scale_start) / (float)frames) : 0.0f;

    for (int32_t v_idx = 0; v_idx < num_voices; ++v_idx) {
        VoiceState& v = voices[v_idx];
        if (!v.alive || !v.body || !v.bright) continue;

        int32_t pos = v.pos;
        const int32_t loop_start = v.loop_start;
        const int32_t loop_end = v.loop_end;
        const int32_t loop_len = (loop_end > loop_start) ? (loop_end - loop_start) : 1;

        if (pos >= loop_start) {
            v.sustain_env *= v.blk_rate_body;
            v.bright_env *= v.blk_rate_bright;
        }

        const float undamped_tail = (v.note >= 90) ? 0.95f : ((v.note >= 86) ? 0.35f : 0.0f);
        const float sos_hold = v.sostenuto_captured ? sostenuto_level : 0.0f;
        float ped_hold_lvl = sustain_level;
        if (sos_hold > ped_hold_lvl) ped_hold_lvl = sos_hold;
        if (undamped_tail > ped_hold_lvl) ped_hold_lvl = undamped_tail;

        int32_t mode = 0;
        float env_step_mul = 1.0f;

        if (v.retriggered) {
            mode = 1;
            env_step_mul = retrig_mul;
        } else if (v.key_down || ped_hold_lvl >= 0.92f) {
            mode = 0;
            if (v.sustain_env < 0.0005f) {
                v.alive = 0;
                continue;
            }
        } else if (ped_hold_lvl > 0.03f && use_half_mul) {
            mode = 2;
            env_step_mul = half_mul;
        } else {
            mode = 3;
            env_step_mul = rel_mul;
        }

        float rel_env = v.rel_env;
        const float gain_b = v.amp_body * v.sustain_env;
        const float gain_br = v.amp_bright * v.bright_env;
        const float l_pan = v.l_pan;
        const float r_pan = v.r_pan;
        float lp_state = v.lp_state;
        const float lp_base = v.lp_coeff_base;
        float lp_curr = v.lp_coeff_Current;
        const float lp_dec = v.lp_decay_mul;
        float curr_poly = poly_scale_start;
        const float bridge_send = (v.key_down || ped_hold_lvl > 0.15f) ? 0.05f : 0.01f;

        for (int32_t i = 0; i < frames; ++i) {
            if (pos >= loop_end) {
                pos = loop_start + ((pos - loop_start) % loop_len);
            }
            const float raw_b = v.body[pos] * gain_b;
            const float raw_br = v.bright[pos] * gain_br;

            lp_curr = lp_base + (lp_curr - lp_base) * lp_dec;
            lp_state += lp_curr * (raw_br - lp_state);
            float sig = raw_b + lp_state;

            if (mode != 0) {
                rel_env *= env_step_mul;
            }
            sig *= rel_env;

            const float sc = curr_poly;
            mix_l[i] += sig * (l_pan * sc);
            mix_r[i] += sig * (r_pan * sc);
            bridge_bus[i] += sig * (sc * bridge_send);

            curr_poly += poly_step;
            ++pos;
        }

        v.pos = pos;
        v.rel_env = rel_env;
        v.lp_state = lp_state;
        v.lp_coeff_Current = lp_curr;

        if (mode != 0 && (rel_env < 0.0008f || v.sustain_env < 0.0005f)) {
            v.alive = 0;
        }
    }
}

void process_sympathetic_harp_cpp(
    const float* bridge_bus, float* mix_l, float* mix_r, int32_t frames,
    float symp_gain, float feedback_gain, float damp_coeff, float signed_stereo_width,
    float* s0, float* s1, float* s2, float* s3, float* s4, float* s5,
    const int32_t* lens, int32_t* ptrs, float* lp_states, float* dc_prev_in, float* dc_prev_out
) {
    if (symp_gain <= 0.0002f) return;

    float* bufs[6] = {s0, s1, s2, s3, s4, s5};
    const float base_pos[6] = {-0.75f, -0.45f, -0.15f, 0.15f, 0.45f, 0.75f};
    const float sw = (signed_stereo_width > 1.5f) ? 1.5f : ((signed_stereo_width < -1.5f) ? -1.5f : signed_stereo_width);
    float pan_l[6];
    float pan_r[6];
    for (int k = 0; k < 6; ++k) {
        float p_pos = base_pos[k] * sw;
        if (p_pos > 0.95f) p_pos = 0.95f;
        else if (p_pos < -0.95f) p_pos = -0.95f;
        pan_l[k] = 0.5f * (1.0f - p_pos);
        pan_r[k] = 0.5f * (1.0f + p_pos);
    }
    const float hh_scale = 2.0f / 6.0f;
    const float fb_safe = (feedback_gain > 0.86f) ? 0.86f : ((feedback_gain < 0.1f) ? 0.1f : feedback_gain);

    for (int32_t i = 0; i < frames; ++i) {
        const float exc = bridge_bus[i] * 0.08f;
        float outs[6];
        float sum_all = 0.0f;

        for (int k = 0; k < 6; ++k) {
            const int32_t p = ptrs[k];
            const float raw = bufs[k][p];
            float lp = lp_states[k] + damp_coeff * (raw - lp_states[k]);
            lp_states[k] = lp;
            const float dc_out = lp - dc_prev_in[k] + 0.995f * dc_prev_out[k];
            dc_prev_in[k] = lp;
            dc_prev_out[k] = dc_out;
            outs[k] = dc_out;
            sum_all += dc_out;
        }

        const float coupling = sum_all * hh_scale;
        float out_l = 0.0f;
        float out_r = 0.0f;

        for (int k = 0; k < 6; ++k) {
            int32_t p = ptrs[k];
            float next_val = exc + (outs[k] - coupling) * fb_safe;
            if (!std::isfinite(next_val)) next_val = 0.0f;
            else if (next_val > 1.2f) next_val = 1.2f;
            else if (next_val < -1.2f) next_val = -1.2f;
            bufs[k][p] = next_val;
            ++p;
            if (p >= lens[k]) p = 0;
            ptrs[k] = p;

            out_l += outs[k] * pan_l[k];
            out_r += outs[k] * pan_r[k];
        }

        mix_l[i] += out_l * symp_gain;
        mix_r[i] += out_r * symp_gain;
    }
}
"""

# ============================================================================
# [C++ Native DSP Koprusu + FDN & 64-Sample Limiter] — kaynak: src/audio/cpp_dsp.py
# ============================================================================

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

# ============================================================================
# [Piano in 162 V2 Hibrit Motor] — kaynak: src/audio/piano162/hybrid_engine.py
# ============================================================================

MAX_PARTIALS: int = 48
RESIDUAL_SR: int = 44100


def resample_fft(sig: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    """FFT tabanlı bant-sınırlı yeniden örnekleme."""
    if src_sr == dst_sr or len(sig) == 0:
        return np.asarray(sig, dtype=np.float32)
    n_src = len(sig)
    n_dst = max(1, int(round(n_src * (float(dst_sr) / float(src_sr)))))
    spec = np.fft.rfft(sig.astype(np.float64))
    out_spec = np.zeros(n_dst // 2 + 1, dtype=np.complex128)
    m = min(len(spec), len(out_spec))
    out_spec[:m] = spec[:m]
    out = np.fft.irfft(out_spec, n=n_dst) * (float(n_dst) / float(n_src))
    return out.astype(np.float32)


class Piano162HybridV2Engine:
    """`piano162_v2_model.npz` dosyasından 48-harmonikli + 120ms atak artıklı dalga tablosu üretir."""

    def __init__(self, npz_path: str) -> None:
        self.npz_path: str = os.path.abspath(npz_path)
        with np.load(self.npz_path, allow_pickle=False) as data:
            self.meta: dict[str, Any] = json.loads(str(data["meta_json"]))
            self.env_times: np.ndarray = data["env_times"].astype(np.float32)
            self.cents: np.ndarray = data["cents"].astype(np.float32)
            self.B: np.ndarray = data["B"].astype(np.float32)
            self.t60: np.ndarray = data["t60"].astype(np.float32)
            self.gain_db: np.ndarray = data["gain_db"].astype(np.float32)
            self.env_soft: np.ndarray = data["env_soft"].astype(np.float32)
            self.env_hard: np.ndarray = data["env_hard"].astype(np.float32)
            self.res_soft_44k: np.ndarray = data["res_soft"].astype(np.float32)
            self.res_hard_44k: np.ndarray = data["res_hard"].astype(np.float32)

        self.residual_sr: int = int(self.meta.get("residual_sr", RESIDUAL_SR))
        self.sympathetic_scale: float = float(self.meta.get("sympathetic_scale", 1.35))
        self.presets: dict[str, Any] = dict(self.meta.get("presets") or {})
        self._resampled_cache: dict[int, tuple[np.ndarray, np.ndarray]] = {}

    @classmethod
    def load(cls, npz_path: str) -> Optional["Piano162HybridV2Engine"]:
        """Verilen `.npz` model dosyasını güvenli şekilde yükler."""
        if not npz_path or not os.path.isfile(npz_path):
            return None
        try:
            return cls(npz_path)
        except Exception as exc:
            logger.warn(f"Piano162 V2 model dosyası yüklenemedi ({npz_path}): {exc}")
            return None

    def _get_residuals_for_sr(self, sr: int) -> tuple[np.ndarray, np.ndarray]:
        if sr == self.residual_sr:
            return self.res_soft_44k, self.res_hard_44k
        cached = self._resampled_cache.get(sr)
        if cached is not None:
            return cached
        n_dst = max(1, int(round(self.res_soft_44k.shape[1] * (float(sr) / float(self.residual_sr)))))
        rs = np.empty((88, n_dst), dtype=np.float32)
        rh = np.empty((88, n_dst), dtype=np.float32)
        for i in range(88):
            rs[i] = resample_fft(self.res_soft_44k[i], self.residual_sr, sr)
            rh[i] = resample_fft(self.res_hard_44k[i], self.residual_sr, sr)
        self._resampled_cache[sr] = (rs, rh)
        return rs, rh

    def _idx(self, note: int) -> int:
        return int(np.clip(note - 21, 0, 87))

    def get_note_gain_mul(self, note: int) -> float:
        db = float(self.gain_db[self._idx(note)])
        return float(10.0 ** (db / 20.0))

    def get_t60_sec(self, note: int, default_t60: float, sustain_setting_norm: float) -> float:
        _ = default_t60
        base_t60 = float(self.t60[self._idx(note)])
        scale = float(np.clip(max(0.15, sustain_setting_norm) / 0.82, 0.25, 2.2))
        return float(np.clip(base_t60 * scale, 0.35, 38.0))

    def compute_velocity_and_filter(
        self,
        note: int,
        vel_norm: float,
        sr: int,
        bright_param: float,
    ) -> tuple[float, float, float, float, float]:
        """Gerçek Piano in 162 dinamik tepkisine göre soft/hard harmanlama ve filtre katsayıları."""
        v = float(np.clip(vel_norm, 0.01, 1.0))
        w_soft = float(max(0.04, (1.0 - (v ** 1.35)) * 1.05))
        w_hard = float(min(1.45, 1.38 * (v ** 1.85)))

        f0_est = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
        t_boost = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))
        br_fac = float(np.clip(0.55 + 0.70 * bright_param, 0.15, 2.8))

        fc_steady = float(np.clip(
            f0_est * (1.8 + (16.0 - 4.0 * t_boost) * (v ** 1.75) * br_fac) + 450.0 + 3800.0 * (v ** 1.85),
            380.0,
            sr * 0.45,
        ))
        fc_strike = float(np.clip(fc_steady * (1.35 + 1.65 * (v ** 1.2)), 520.0, sr * 0.46))
        lp_base = float(1.0 - np.exp(-2.0 * np.pi * fc_steady / float(sr)))
        lp_init = float(1.0 - np.exp(-2.0 * np.pi * fc_strike / float(sr)))
        decay_s = max(0.075, 0.19 * (1.0 - 0.40 * t_boost))
        lp_dec = float(np.exp(-1.0 / (decay_s * sr)))
        return w_soft, w_hard, lp_base, lp_init, lp_dec

    @staticmethod
    def _compute_tone_shaping(
        note: int,
        k_arr: np.ndarray,
        p: dict[str, Any],
    ) -> np.ndarray:
        bright_raw = float(p.get("brightness", 72)) / 100.0
        sub_raw = float(p.get("sub_bass_boost", 88)) / 100.0
        warmth_raw = float(p.get("low_mid_warmth", 65)) / 100.0
        treble_raw = float(p.get("high_treble_boost", 65)) / 100.0
        timbre_tilt = float(p.get("timbre_tilt", 50)) / 100.0

        d_br = bright_raw - 0.72
        d_tl = timbre_tilt - 0.50
        d_sub = (sub_raw - 0.82) * float(1.0 / (1.0 + np.exp((note - 45.0) / 5.0)))
        d_warm = (warmth_raw - 0.68) * float(np.exp(-0.5 * ((note - 56.0) / 14.0) ** 2))
        d_treb = (treble_raw - 0.64) * float(1.0 / (1.0 + np.exp((64.0 - note) / 7.0)))

        slope_exp = float(np.clip(-(d_br * 0.45 + d_tl * 0.55), -0.85, 1.15))
        tone_mul = (k_arr ** (-slope_exp)).astype(np.float32)
        if abs(d_sub) > 0.01:
            tone_mul *= np.exp(np.clip(d_sub * 0.45 * np.exp(-((k_arr - 2.5) / 2.2) ** 2), -0.8, 0.8)).astype(np.float32)
        if abs(d_warm) > 0.01:
            tone_mul *= np.exp(np.clip(d_warm * 0.35 * np.exp(-((k_arr - 2.0) / 2.0) ** 2), -0.8, 0.8)).astype(np.float32)
        if abs(d_treb) > 0.01:
            tone_mul *= np.exp(np.clip(d_treb * 0.35, -0.6, 0.6)).astype(np.float32)
        return tone_mul

    @staticmethod
    def _compute_loop_bounds(
        note: int,
        sr: int,
        f0: float,
        string_len: int,
        env_step: int,
    ) -> tuple[bool, int, int]:
        is_unlooped = note >= 88
        if is_unlooped:
            return True, string_len - env_step * 4, string_len
        loop_start = (int(sr * 2.35) // env_step) * env_step
        loop_len = max(env_step * 16, int(round(max(1, int(round(1.90 * f0))) * (sr / f0))))
        if loop_len > string_len - loop_start - int(sr * 0.18):
            loop_len = max(env_step * 8, ((string_len - loop_start - int(sr * 0.18)) // env_step) * env_step)
        return False, loop_start, loop_start + loop_len

    def _apply_loop_or_tail_fade(
        self,
        body_wave: np.ndarray,
        bright_wave: np.ndarray,
        sr: int,
        is_unlooped: bool,
        loop_start: int,
        loop_end: int,
    ) -> None:
        if not is_unlooped:
            loop_len = loop_end - loop_start
            xf = min(int(sr * 0.12), loop_len // 4)
            if xf > 16:
                wf = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xf, dtype=np.float32)))).astype(np.float32)
                body_wave[loop_end - xf:loop_end] = (
                    body_wave[loop_end - xf:loop_end] * (1.0 - wf)
                    + body_wave[loop_start - xf:loop_start] * wf
                )
                bright_wave[loop_end - xf:loop_end] = (
                    bright_wave[loop_end - xf:loop_end] * (1.0 - wf)
                    + bright_wave[loop_start - xf:loop_start] * wf
                )
            return
        fo = int(sr * 0.08)
        fade = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        body_wave[-fo:] *= fade
        bright_wave[-fo:] *= fade

    def synthesize_string_pair(
        self,
        note: int,
        sr: int,
        string_len: int,
        env_step: int,
        t_uint32: np.ndarray,
        t_env: np.ndarray,
        sin_table: np.ndarray,
        acoustic_params: dict[str, Any],
    ) -> Optional[tuple[np.ndarray, np.ndarray, int, int]]:
        """Tek bir nota için tam V2 Hibrit `(body_wave, bright_wave, loop_start, loop_end)` üretir."""
        # perf-hotpath: 48 harmonikli dalga tablosu sentezi
        idx = self._idx(note)
        p = acoustic_params
        inharm_raw = float(p.get("detune_width", 50)) / 100.0
        hammer_raw = float(p.get("hammer_click", 70)) / 100.0
        atk_ms = float(p.get("attack_ms", 2))

        detune_scale = float(np.clip(0.40 + 1.20 * max(0.0, inharm_raw), 0.15, 2.2))
        stretch_cents = float(self.cents[idx]) * detune_scale
        b_coeff = float(np.clip(float(self.B[idx]) * detune_scale, 0.0, 0.025))
        f0 = 440.0 * (2.0 ** ((note - 69.0) / 12.0)) * (2.0 ** (stretch_cents / 1200.0))

        ks_full = np.arange(1, MAX_PARTIALS + 1, dtype=np.float32)
        fks_full = ks_full * f0 * np.sqrt(1.0 + b_coeff * (ks_full * ks_full - 1.0))
        valid = fks_full < (sr * 0.45)
        k_arr, fk_arr = ks_full[valid], fks_full[valid]
        num_p = len(k_arr)
        if num_p == 0:
            zeros = np.zeros(string_len, dtype=np.float32)
            return zeros, zeros, string_len - env_step * 4, string_len

        is_unlooped, loop_start, loop_end = self._compute_loop_bounds(note, sr, f0, string_len, env_step)
        if is_unlooped:
            t_query = t_env
        else:
            t_loop_s = loop_start / float(sr)
            t_query = np.where(
                t_env < t_loop_s,
                t_env,
                t_loop_s + 0.15 * np.tanh((t_env - t_loop_s) / 0.15),
            ).astype(np.float32)

        tone_mul = self._compute_tone_shaping(note, k_arr, p)
        t_grid = np.concatenate([[0.0], self.env_times]).astype(np.float32)
        e_soft_raw = self.env_soft[idx, :num_p]
        e_hard_raw = self.env_hard[idx, :num_p]

        env_len = len(t_env)
        body_wave = np.zeros(string_len, dtype=np.float32)
        bright_wave = np.zeros(string_len, dtype=np.float32)
        body_2d = body_wave.reshape(env_len, env_step)
        bright_2d = bright_wave.reshape(env_len, env_step)

        fp_scale = (65536.0 * 65536.0) / float(sr)
        glide_u32 = (
            (0.0014 * np.exp(-(65.0 - min(65, note)) / 22.0) * fp_scale * f0)
            * (1.0 - np.exp(-np.arange(string_len, dtype=np.float32) / (sr * 0.020)))
        ).astype(np.uint32)

        t_tail_u32 = np.arange(string_len - loop_start, dtype=np.uint32) if not is_unlooped else None
        loop_len = loop_end - loop_start
        extra_beat = max(0.0, (inharm_raw - 0.50) * 0.22)
        rng_n = np.random.default_rng(2026 + note * 53)

        for k_i in range(num_p):
            es_k, eh_k = e_soft_raw[k_i], e_hard_raw[k_i]
            if float(np.max(es_k)) < 1e-6 and float(np.max(eh_k)) < 1e-6:
                continue

            env_s = np.interp(t_query, t_grid, np.concatenate([[0.0], es_k])).astype(np.float32) * (tone_mul[k_i] ** 0.65)
            env_h = np.interp(t_query, t_grid, np.concatenate([[0.0], eh_k])).astype(np.float32) * tone_mul[k_i]
            if extra_beat > 0.005:
                bf = float(rng_n.uniform(0.35, 1.25))
                bmod = (1.0 - extra_beat * (1.0 - np.cos(2.0 * np.pi * bf * t_query))).astype(np.float32)
                env_s *= bmod
                env_h *= bmod

            k_val = int(k_arr[k_i])
            fk_val = float(fk_arr[k_i])
            phase_init = np.uint32(int((k_val * 0.618033988749895 * 65536.0) * 65536.0) & 0xFFFFFFFF)
            phase_acc = t_uint32 * np.uint32(int(round(fk_val * fp_scale)) & 0xFFFFFFFF) + phase_init + glide_u32 * np.uint32(k_val)
            if not is_unlooped and t_tail_u32 is not None:
                cyc = max(1, int(round(fk_val * (loop_len / float(sr)))))
                step_u32 = np.uint32(int(round((cyc * 65536.0 * 65536.0) / float(loop_len))) & 0xFFFFFFFF)
                phase_acc[loop_start:] = phase_acc[loop_start] + t_tail_u32 * step_u32

            carrier_2d = sin_table[(phase_acc >> np.uint32(16)) & np.uint32(0xFFFF)].reshape(env_len, env_step)
            body_2d += carrier_2d * env_s[:, None]
            bright_2d += carrier_2d * env_h[:, None]

        self._apply_loop_or_tail_fade(body_wave, bright_wave, sr, is_unlooped, loop_start, loop_end)

        hammer_scale = float(np.clip(hammer_raw / 0.70, 0.0, 2.5))
        if hammer_scale > 0.01:
            rs_bank, rh_bank = self._get_residuals_for_sr(sr)
            rs_vec, rh_vec = rs_bank[idx], rh_bank[idx]
            n_r = min(string_len, len(rs_vec))
            body_wave[:n_r] += rs_vec[:n_r] * (hammer_scale * 0.92)
            bright_wave[:n_r] += rh_vec[:n_r] * (hammer_scale * 1.00)

        if atk_ms > 4.0:
            atk_n = min(string_len // 4, int(sr * ((atk_ms - 2.0) / 1000.0)))
            if atk_n > 8:
                ramp = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_n, dtype=np.float32)))).astype(np.float32)
                body_wave[:atk_n] *= ramp
                bright_wave[:atk_n] *= ramp

        s0, s1 = int(sr * 0.012), min(string_len, int(sr * 0.25))
        rms_b = float(np.sqrt(np.mean(body_wave[s0:s1] ** 2))) + 1e-6
        rms_br = float(np.sqrt(np.mean(bright_wave[s0:s1] ** 2))) + 1e-6
        pk_b = float(np.max(np.abs(body_wave))) + 1e-6
        pk_br = float(np.max(np.abs(bright_wave))) + 1e-6

        target_rms = 0.28
        g_b = min(1.02 / pk_b, target_rms / rms_b)
        g_br = min(1.05 / pk_br, target_rms / rms_br)
        return (
            np.ascontiguousarray(body_wave * g_b, dtype=np.float32),
            np.ascontiguousarray(bright_wave * g_br, dtype=np.float32),
            loop_start,
            loop_end,
        )

# ============================================================================
# [Stereo Sahne & Perspektif] — kaynak: src/audio/synth/stereo_field.py
# ============================================================================

def get_signed_stereo_width(acoustic_params: dict[str, Any]) -> float:
    """Perspektif işaretli stereo genişlik katsayısını döner."""
    width = float(np.clip(acoustic_params.get("stereo_width", 75) / 100.0, 0.0, 1.5))
    dir_sign = -1.0 if int(acoustic_params.get("stereo_perspective", 0)) == 1 else 1.0
    return float(width * dir_sign)


def compute_note_stereo_pan(
    acoustic_params: dict[str, Any],
    note: int,
    is_mech: bool = False,
) -> tuple[float, float]:
    """Nota veya tuş mekaniği için sabit-güçlü `(left_gain, right_gain)` pan değerlerini hesaplar."""
    width = float(np.clip(acoustic_params.get("stereo_width", 75) / 100.0, 0.0, 1.5))
    dir_sign = -1.0 if int(acoustic_params.get("stereo_perspective", 0)) == 1 else 1.0

    key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
    bipolar = 2.0 * key_pos - 1.0
    bridge_pos = 0.72 * bipolar + 0.28 * float(np.tanh(1.65 * bipolar))

    if is_mech:
        mech_link = float(np.clip(acoustic_params.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
        effective_width = width * mech_link
    else:
        bass_focus = float(np.clip(acoustic_params.get("bass_mono_focus", 30) / 100.0, 0.0, 1.0))
        low_bass_weight = float(np.clip((45.0 - note) / 24.0, 0.0, 1.0)) ** 1.3
        effective_width = width * (1.0 - 0.55 * bass_focus * low_bass_weight)

    tilt_shift = float(np.clip(acoustic_params.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.45
    pan_pos = float(np.clip(bridge_pos * (effective_width * 0.68) * dir_sign + tilt_shift, -0.88, 0.88))

    angle = (pan_pos + 1.0) * (np.pi * 0.25)
    norm_energy = 0.820243866
    return float(norm_energy * np.cos(angle)), float(norm_energy * np.sin(angle))


def compute_pedal_stereo_pan(acoustic_params: dict[str, Any], cc: int) -> tuple[float, float]:
    """Pedal mekanik sesi (67: Sol, 66: Orta, 64: Sağ) için stereo pan hesaplar."""
    width = float(np.clip(acoustic_params.get("stereo_width", 75) / 100.0, 0.0, 1.5))
    mech_link = float(np.clip(acoustic_params.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
    dir_sign = -1.0 if int(acoustic_params.get("stereo_perspective", 0)) == 1 else 1.0
    tilt_shift = float(np.clip(acoustic_params.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.35

    base_pedal_pos = -0.32 if cc == 67 else (0.32 if cc == 64 else 0.0)
    pan_pos = float(np.clip(base_pedal_pos * width * mech_link * dir_sign + tilt_shift, -0.90, 0.90))
    angle = (pan_pos + 1.0) * (np.pi * 0.25)
    return float(0.88 * np.cos(angle)), float(0.88 * np.sin(angle))

# ============================================================================
# [NumPy FDN Reverb Yedegi] — kaynak: src/audio/synth/fdn_reverb.py
# ============================================================================

def apply_fdn_reverb(
    mix_l: np.ndarray,
    mix_r: np.ndarray,
    frames: int,
    rev_amount: float,
    sustain_level: float,
    rev_buffers: list[np.ndarray],
    rev_delays: list[int],
    rev_ptrs: list[int],
    rev_lp_hist: list[np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """4-kanallı Hadamard FDN reverb uygular."""
    if rev_amount <= 0.005:
        return mix_l, mix_r
    mono_in = (mix_l + mix_r) * 0.16
    delayed: list[np.ndarray] = []
    for i in range(4):
        buf, d_len, ptr = rev_buffers[i], rev_delays[i], rev_ptrs[i]
        if ptr + frames <= d_len:
            out_blk = buf[ptr:ptr + frames].copy()
        else:
            out_blk = np.concatenate((buf[ptr:], buf[:frames - (d_len - ptr)]))
        hist = rev_lp_hist[i]
        x_z1, x_z2 = np.empty_like(out_blk), np.empty_like(out_blk)
        x_z1[0], x_z1[1:] = hist[1], out_blk[:-1]
        x_z2[0] = hist[0]
        if frames > 1:
            x_z2[1], x_z2[2:] = hist[1], out_blk[:-2]
        hist[0], hist[1] = out_blk[-2] if frames >= 2 else hist[1], out_blk[-1]
        delayed.append(0.56 * out_blk + 0.31 * x_z1 + 0.13 * x_z2)

    d0, d1, d2, d3 = delayed
    s_sum = (d0 + d1 + d2 + d3) * 0.5
    fb = min(0.83, (0.65 + (0.038 * sustain_level)) * (0.48 + 0.36 * min(1.2, rev_amount)))
    inputs = [
        mono_in + (s_sum - d0) * fb,
        -mono_in + (s_sum - d1) * fb,
        mono_in * 0.85 + (s_sum - d2) * fb,
        -mono_in * 0.85 + (s_sum - d3) * fb,
    ]
    for i, sig in enumerate(inputs):
        buf, d_len, ptr = rev_buffers[i], rev_delays[i], rev_ptrs[i]
        if ptr + frames <= d_len:
            buf[ptr:ptr + frames] = sig
        else:
            p1 = d_len - ptr
            buf[ptr:], buf[:frames - p1] = sig[:p1], sig[p1:]
        rev_ptrs[i] = (ptr + frames) % d_len
    return mix_l + (d0 + d2) * (rev_amount * 0.25), mix_r + (d1 + d3) * (rev_amount * 0.25)

# ============================================================================
# [Ses Tahtasi IR & Sentetik Mekanik Ses Bankalari] — kaynak: src/audio/synth/dsp_tables.py
# ============================================================================

def convolve_with_soundboard(sig: np.ndarray, sb_ir_short: np.ndarray, wet: float = 0.55) -> np.ndarray:
    """Kısa sinyali ses tahtası dürtü tepkisiyle RMS-dengelemeli konvolüsyondan geçirir."""
    n = len(sig)
    if n == 0:
        return sig
    n_fft = int(2 ** np.ceil(np.log2(n + len(sb_ir_short))))
    s_fft = np.fft.rfft(sig, n=n_fft)
    h_fft = np.fft.rfft(sb_ir_short, n=n_fft)
    conv = np.fft.irfft(s_fft * h_fft, n=n_fft)[:n].astype(np.float32)
    rms_in = np.sqrt(np.mean(sig ** 2)) + 1e-8
    rms_conv = np.sqrt(np.mean(conv ** 2)) + 1e-8
    conv *= rms_in / rms_conv
    return ((1.0 - wet) * sig + wet * conv).astype(np.float32)


def modal_wood_resonator(exc: np.ndarray, sr: int, modes: list[tuple[float, float, float]]) -> np.ndarray:
    """Uyarma sinyalini mod frekans/bant-genişliği/kazanç üçlüleriyle ahşap rezonatörden geçirir."""
    n = len(exc)
    t = np.arange(n, dtype=np.float32) / float(sr)
    out = np.zeros(n, dtype=np.float32)
    n_fft = int(2 ** np.ceil(np.log2(n * 2)))
    e_fft = np.fft.rfft(exc, n=n_fft)
    for freq, bw, gain in modes:
        kern = (gain * np.sin(2.0 * np.pi * freq * t) * np.exp(-bw * t)).astype(np.float32)
        k_fft = np.fft.rfft(kern, n=n_fft)
        out += np.fft.irfft(e_fft * k_fft, n=n_fft)[:n].astype(np.float32)
    return out


def _build_soundboard_ir(
    sr: int,
    string_len: int,
    rng: np.random.Generator,
) -> tuple[int, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    ir_dur = 0.18
    ir_len = int(sr * ir_dur)
    t_ir = np.linspace(0.0, ir_dur, ir_len, endpoint=False, dtype=np.float32)
    sb_ir = np.zeros(ir_len, dtype=np.float32)
    lx, ly, c_x, c_y, c_xy = 1.48, 1.12, 142.0, 48.0, 74.0
    mode_freqs = []
    for m in range(1, 13):
        for n in range(1, 10):
            geom_warp = 1.0 + 0.045 * np.sin(m * 1.3 + n * 0.7)
            f_mn = (
                0.5
                * np.sqrt(
                    (c_x * (m / lx) ** 2) ** 2
                    + 2.0 * (c_xy * (m / lx) * (n / ly)) ** 2
                    + (c_y * (n / ly) ** 2) ** 2
                )
                * geom_warp
            )
            if 52.0 <= f_mn <= 4200.0:
                mode_freqs.append((f_mn, m, n))

    for f_mn, m, n in mode_freqs:
        decay_mn = 28.0 + 0.018 * (f_mn ** 1.15) + rng.uniform(-3.0, 5.0)
        bridge_coupling = (0.85 if (m % 2 == 1) else 0.42) / ((m * n) ** 0.55)
        phase_mn = rng.uniform(0.0, 2.0 * np.pi)
        sb_ir += (bridge_coupling * np.sin(2.0 * np.pi * f_mn * t_ir + phase_mn) * np.exp(-decay_mn * t_ir)).astype(
            np.float32
        )

    sb_ir /= np.max(np.abs(sb_ir)) + 1e-8
    direct_tap = np.zeros(ir_len, dtype=np.float32)
    direct_tap[0] = 1.0
    for tap_ms, tap_gain in ((0.42, -0.28), (1.15, 0.22), (2.10, -0.15), (3.35, 0.11)):
        direct_tap[min(ir_len - 1, int(sr * (tap_ms * 0.001)))] += tap_gain

    fft_len = int(2 ** np.ceil(np.log2(string_len + ir_len)))
    composite_ir = (direct_tap * 0.74 + sb_ir * 0.26).astype(np.float32)
    sb_h = np.fft.rfft(composite_ir, n=fft_len)
    sb_h /= np.sqrt(np.mean(np.abs(sb_h) ** 2)) + 1e-8
    soundboard_ir_fft = sb_h.astype(np.complex64)
    bridge_freqs_grid = np.fft.rfftfreq(fft_len, d=1.0 / sr).astype(np.float32)
    bridge_admittance_curve = (np.abs(sb_h) ** 1.35).astype(np.float32)
    return fft_len, composite_ir, soundboard_ir_fft, bridge_freqs_grid, bridge_admittance_curve


def _build_mechanical_samples(
    sr: int,
    sb_ir_short: np.ndarray,
    rng: np.random.Generator,
) -> dict[str, Any]:
    knock_len = int(sr * 0.038)
    tk = np.linspace(0.0, 0.038, knock_len, endpoint=False, dtype=np.float32)
    exc_knock = rng.standard_normal(knock_len).astype(np.float32) * np.exp(-tk * 520.0)
    exc_knock[0] += 1.6
    wood_knock = modal_wood_resonator(
        exc_knock,
        sr,
        [(78.0, 115.0, 0.65), (146.0, 160.0, 0.75), (275.0, 210.0, 0.55), (510.0, 310.0, 0.35), (860.0, 450.0, 0.18)],
    )
    wood_knock /= np.max(np.abs(wood_knock)) + 1e-8
    soundboard_knock = (wood_knock * 0.72).astype(np.float32)

    mech_key_down_bank: list[np.ndarray] = []
    kd_len = int(sr * 0.032)
    t_kd = np.linspace(0.0, 0.032, kd_len, endpoint=False, dtype=np.float32)
    lp_kernel = np.hanning(45).astype(np.float32)
    lp_kernel /= np.sum(lp_kernel)

    for v_idx in range(4):
        sub_thud = (t_kd / 0.0016) * np.exp(1.0 - t_kd / 0.0016) * np.exp(-t_kd * (340.0 + v_idx * 18.0))
        velvet_tex = np.convolve(rng.standard_normal(kd_len).astype(np.float32), lp_kernel, mode="same")
        felt_imp = sub_thud * (0.88 + 0.12 * velvet_tex)
        t_esc = np.maximum(0.0, t_kd - (0.0022 + v_idx * 0.00025))
        esc_imp = (t_esc / 0.0004) * np.exp(1.0 - t_esc / 0.0004) * np.exp(-t_esc * 1100.0) * (t_kd >= 0.0022)
        modes_kd = [
            (48.0 + v_idx * 1.5, 135.0, 0.85),
            (96.0 + v_idx * 3.0, 190.0, 0.55),
            (185.0 + v_idx * 6.0, 280.0, 0.22),
        ]
        kd_wave = modal_wood_resonator((felt_imp + esc_imp * 0.24).astype(np.float32), sr, modes_kd)
        kd_wave = convolve_with_soundboard(kd_wave, sb_ir_short, wet=0.35)
        kd_wave /= np.max(np.abs(kd_wave)) + 1e-8
        kd_wave *= np.linspace(1.0, 0.0, kd_len, dtype=np.float32) ** 0.5
        mech_key_down_bank.append((kd_wave * 0.19).astype(np.float32))

    def _make_mech(dur: float, tau: float, dec: float, modes: list[tuple[float, float, float]], wet: float, scale: float) -> np.ndarray:
        length = int(sr * dur)
        t_v = np.linspace(0.0, dur, length, endpoint=False, dtype=np.float32)
        env = (t_v / tau) * np.exp(1.0 - t_v / tau) * np.exp(-t_v * dec)
        wave = convolve_with_soundboard(modal_wood_resonator(env.astype(np.float32), sr, modes), sb_ir_short, wet=wet)
        wave /= np.max(np.abs(wave)) + 1e-8
        wave *= scale
        return wave

    return {
        "soundboard_knock": soundboard_knock,
        "mech_key_down_bank": mech_key_down_bank,
        "mech_key_up_backrail": _make_mech(0.045, 0.0028, 240.0, [(46.0, 130.0, 0.80), (92.0, 210.0, 0.40)], 0.32, 0.14),
        "mech_key_up_damper": _make_mech(0.045, 0.0032, 180.0, [(68.0, 140.0, 0.70), (136.0, 210.0, 0.32)], 0.42, 0.16),
        "mech_pedal_down_thud": _make_mech(0.14, 0.0040, 85.0, [(42.0, 80.0, 0.90), (84.0, 125.0, 0.45)], 0.45, 0.22),
        "mech_pedal_harp_wash": _make_mech(0.26, 0.012, 28.0, [(65.0, 55.0, 0.55), (130.0, 75.0, 0.35)], 0.55, 0.090),
        "mech_pedal_up_thud": _make_mech(0.12, 0.0035, 105.0, [(48.0, 90.0, 0.80), (96.0, 140.0, 0.40)], 0.42, 0.19),
        "mech_unacorda_shift": _make_mech(0.080, 0.0038, 145.0, [(58.0, 115.0, 0.70), (124.0, 185.0, 0.30)], 0.38, 0.16),
        "mech_sostenuto_click": _make_mech(0.055, 0.0018, 230.0, [(78.0, 155.0, 0.65), (165.0, 240.0, 0.25)], 0.38, 0.15),
    }


def build_dsp_tables(
    sr: int,
    blocksize: int,
    look_len: int,
    sin_table: Optional[np.ndarray] = None,
) -> dict[str, Any]:
    """Verilen örnekleme hızı için tüm sentez, mekanik, sempatik arp ve FDN reverb tablolarını üretir."""
    env_step = 32
    raw_len = int(sr * 4.5)
    string_len = (raw_len // env_step) * env_step
    t_uint32 = np.arange(string_len, dtype=np.uint32)
    dur_sec = string_len / float(sr)
    t_sec = np.linspace(0.0, dur_sec, string_len, endpoint=False, dtype=np.float32)
    if sin_table is None:
        sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
    t_env = t_sec[::env_step].copy()

    rng = np.random.default_rng(104729)
    fft_len, sb_ir_short, soundboard_ir_fft, bridge_freqs_grid, bridge_admittance_curve = _build_soundboard_ir(
        sr, string_len, rng
    )
    mech = _build_mechanical_samples(sr, sb_ir_short, rng)

    symp_freqs = [65.41, 98.00, 146.83, 220.00, 329.63, 493.88]
    symp_delays = [max(32, int(round(sr / f))) for f in symp_freqs]
    scale = sr / 48000.0
    rev_delays = [max(blocksize + 128, int(d * scale)) for d in [1499, 2111, 2897, 3761]]

    return {
        "env_step": env_step,
        "string_len": string_len,
        "t_uint32": t_uint32,
        "sin_table": sin_table,
        "t_env": t_env,
        "env_len": len(t_env),
        "fft_len": fft_len,
        "sb_ir_short": sb_ir_short,
        "soundboard_ir_fft": soundboard_ir_fft,
        "bridge_freqs_grid": bridge_freqs_grid,
        "bridge_admittance_curve": bridge_admittance_curve,
        **mech,
        "_mech_round_robin": 0,
        "symp_delays": symp_delays,
        "symp_buffers": [np.zeros(d, dtype=np.float32) for d in symp_delays],
        "_symp_lens_c": (ctypes.c_int32 * 6)(*symp_delays),
        "_symp_ptrs_c": (ctypes.c_int32 * 6)(0, 0, 0, 0, 0, 0),
        "_symp_lp_c": np.zeros(6, dtype=np.float32),
        "_symp_dc_in_c": np.zeros(6, dtype=np.float32),
        "_symp_dc_out_c": np.zeros(6, dtype=np.float32),
        "rev_delays": rev_delays,
        "rev_buffers": [np.zeros(d, dtype=np.float32) for d in rev_delays],
        "rev_ptrs": [0, 0, 0, 0],
        "_rev_ptrs_c": (ctypes.c_int32 * 4)(0, 0, 0, 0),
        "rev_lp_hist": [np.zeros(2, dtype=np.float32) for _ in range(4)],
        "_rev_lp_flat": np.zeros(8, dtype=np.float32),
        "_look_l": np.zeros(look_len, dtype=np.float32),
        "_look_r": np.zeros(look_len, dtype=np.float32),
        "_look_ptr_c": ctypes.c_int32(0),
        "_lim_env_c": ctypes.c_float(0.0),
        "_lim_gain_smooth_c": ctypes.c_float(1.0),
    }

# ============================================================================
# [Stulov Cekic & Kopru Rezonans Modeli] — kaynak: src/audio/synth/hammer_model.py
# ============================================================================

def synthesize_hammer_thump(
    driver: Any,
    note: int,
    f0: float,
    key_pos: float,
    high_t_ness: float,
    nyquist_limit: float,
    hammer_raw: float,
    treble_bell: float,
    warmth_raw: float,
    body_wave: np.ndarray,
    bright_wave: np.ndarray,
) -> None:
    """Stulov keçe darbesi + köprü/dubleks ahşap rezonansını dalga tablolarına ekler."""
    w_dur = 0.028
    w_len = min(driver.string_len, int(driver.sr * w_dur))
    tw = np.linspace(0.0, w_dur, w_len, endpoint=False, dtype=np.float32)

    tau_imp = max(0.00045, 0.0016 - 0.00090 * key_pos)
    tau_soft = tau_imp * 1.65
    tau_hard = max(0.00028, tau_imp * 0.68)

    felt_pulse_soft = ((tw / tau_soft) ** 1.3) * np.exp(1.3 * (1.0 - tw / tau_soft)) * np.exp(-tw * (180.0 + 160.0 * key_pos))
    felt_pulse_hard = ((tw / tau_hard) ** 1.5) * np.exp(1.5 * (1.0 - tw / tau_hard)) * np.exp(-tw * (320.0 + 300.0 * key_pos))

    bell_factor = float(np.clip(0.4 + 0.6 * treble_bell, 0.1, 2.2))
    low_thump_w = max(0.22, 1.0 - 0.72 * high_t_ness)
    bridge_modes_soft = [
        (88.0 + 115.0 * key_pos, 85.0, 0.85 * low_thump_w),
        (185.0 + 210.0 * key_pos, 110.0, 0.50 * low_thump_w),
    ]
    bridge_modes_hard = [
        (88.0 + 115.0 * key_pos, 95.0, 0.75 * low_thump_w),
        (185.0 + 210.0 * key_pos, 130.0, 0.80 * low_thump_w),
        (360.0 + 340.0 * key_pos, 185.0, 0.55 * (0.45 + 0.55 * low_thump_w)),
        (min(nyquist_limit * 0.75, max(160.0, f0 * 0.50)), 160.0 + 110.0 * key_pos, 0.35 * bell_factor),
    ]
    if high_t_ness > 0.15:
        duplex_g = 0.14 * high_t_ness * bell_factor
        f_dup1 = min(nyquist_limit * 0.78, max(1200.0, f0 * 1.50))
        f_dup2 = min(nyquist_limit * 0.82, max(2400.0, f0 * 2.02))
        bridge_modes_hard.append((f_dup1, 420.0 + 180.0 * high_t_ness, duplex_g))
        if f_dup2 < nyquist_limit * 0.80:
            bridge_modes_hard.append((f_dup2, 540.0 + 220.0 * high_t_ness, duplex_g * 0.45))

    wood_thump_soft = modal_wood_resonator(felt_pulse_soft.astype(np.float32), driver.sr, bridge_modes_soft)
    wood_thump_soft = convolve_with_soundboard(wood_thump_soft, driver.sb_ir_short, wet=0.55)
    wood_thump_soft /= np.max(np.abs(wood_thump_soft)) + 1e-8

    wood_thump_hard = modal_wood_resonator(felt_pulse_hard.astype(np.float32), driver.sr, bridge_modes_hard)
    wood_thump_hard = convolve_with_soundboard(
        wood_thump_hard, driver.sb_ir_short, wet=max(0.38, 0.50 - 0.10 * high_t_ness)
    )
    wood_thump_hard /= np.max(np.abs(wood_thump_hard)) + 1e-8

    ramp_in = min(24, w_len // 4)
    r_in = np.linspace(0.0, 1.0, ramp_in, dtype=np.float32)
    wood_thump_soft[:ramp_in] *= r_in
    wood_thump_soft *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.8
    wood_thump_hard[:ramp_in] *= r_in
    wood_thump_hard *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.6

    h_eff = 1.8 * np.tanh(hammer_raw / 1.8)
    thump_gain_base = (
        h_eff
        * (0.16 + 0.14 * (1.0 - 0.4 * high_t_ness))
        * float(np.clip(0.80 + 0.20 * warmth_raw, 0.35, 1.4))
    )
    bass_attack_boost = 1.0 + 0.40 * max(0.0, (48.0 - note) / 27.0)
    body_wave[:w_len] += wood_thump_soft * (thump_gain_base * 0.20)
    bright_wave[:w_len] += wood_thump_hard * (thump_gain_base * 1.15 * bass_attack_boost)

# ============================================================================
# [Fiziksel Tel Dalga Tablosu Sentezleyici] — kaynak: src/audio/synth/string_synthesizer.py
# ============================================================================

def synthesize_physical_string_pair(
    driver: Any,
    note: int,
) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Saf fiziksel modelleme ile tek nota için `(body_wave, bright_wave, loop_start, loop_end)` üretir."""
    # perf-hotpath: 72 harmonikli vektörel fiziksel tel sentezi
    p = driver.acoustic_params
    bright_raw = p.get("brightness", 72) / 100.0
    sub_raw = p.get("sub_bass_boost", 88) / 100.0
    warmth_raw = p.get("low_mid_warmth", 65) / 100.0
    treble_raw = p.get("high_treble_boost", 65) / 100.0
    timbre_tilt = p.get("timbre_tilt", 50) / 100.0
    strike_pos_param = p.get("strike_position", 50) / 100.0
    even_harm_param = p.get("even_harmonics", 55) / 100.0
    treble_bell = p.get("treble_bell_body", 70) / 100.0
    inharm_raw = p.get("detune_width", 50) / 100.0
    hammer_raw = p.get("hammer_click", 70) / 100.0
    atk_ms = p.get("attack_ms", 3)

    bright_pos = max(0.02, 1.0 + bright_raw) if bright_raw < 0 else (0.05 + bright_raw)
    inharm_pos = max(0.0, inharm_raw)

    key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
    bass_ness = float(1.0 / (1.0 + np.exp((note - 43.0) / 5.5)))
    mid_ness = float(np.exp(-0.5 * ((note - 55.0) / 15.0) ** 2))
    t_ness = float(1.0 / (1.0 + np.exp((58.0 - note) / 7.5)))
    high_t_ness = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))

    norm_key = (note - 60.0) / 44.0
    treble_stretch_tame = max(0.20, 1.0 - 0.55 * (high_t_ness ** 1.3))
    stretch_cents = (
        (1.4 * norm_key + 9.0 * (norm_key ** 3))
        * (0.40 + 0.65 * float(np.clip(inharm_raw, -3.0, 4.0)))
        * treble_stretch_tame
    )
    stretch = 2.0 ** (float(np.clip(stretch_cents, -120.0, 150.0)) / 1200.0)

    b_raw = (
        0.000055 * np.exp((note - 60.0) / 18.5)
        + 0.000160 * np.exp((38.0 - note) / 11.5)
    ) * (1.0 + 0.12 * np.tanh((note - 40.5) * 1.2))
    treble_b_boost = 1.0 + 1.15 * (high_t_ness ** 1.80)
    b_coeff = float(np.clip(b_raw * max(0.0, 0.30 + 0.85 * inharm_raw) * treble_b_boost, 0.0, 0.0085))
    f0 = 440.0 * (2.0 ** ((note - 69.0) / 12.0)) * stretch

    nyquist_limit = driver.sr * 0.45
    max_partials = int(max(10, round(72 * ((1.0 - 0.52 * high_t_ness) ** 1.15))))
    k_arr = np.arange(1, min(max_partials, int(nyquist_limit / f0)) + 1, dtype=np.float32)
    fk_arr = k_arr * f0 * np.sqrt(1.0 + b_coeff * (k_arr * k_arr - 1.0))
    valid_mask = fk_arr < nyquist_limit
    k_arr, fk_arr = k_arr[valid_mask], fk_arr[valid_mask]
    num_partials = len(k_arr)
    if num_partials == 0:
        z = np.zeros(driver.string_len, dtype=np.float32)
        return z, z, driver.string_len - driver.env_step * 4, driver.string_len

    strike_ratio = float(np.clip((0.06 + 0.18 * strike_pos_param) * (1.0 - 0.25 * key_pos), 0.01, 0.45))
    contact_width = (0.014 + 0.022 * (high_t_ness ** 1.15)) / max(0.25, 0.55 + 0.45 * bright_pos)
    contact_width_soft = contact_width * 1.65
    contact_width_hard = contact_width * 0.42
    strike_filter_soft = (np.abs(np.sin(k_arr * np.pi * strike_ratio)) + 0.08 * high_t_ness) * (
        np.clip(np.sinc(k_arr * contact_width_soft), 0.01, 1.0) ** (1.20 + 0.55 * high_t_ness)
    )
    strike_filter_hard = (np.abs(np.sin(k_arr * np.pi * strike_ratio)) + 0.14 * high_t_ness) * (
        np.clip(np.sinc(k_arr * contact_width_hard), 0.03, 1.0) ** (0.58 + 0.20 * high_t_ness)
    )

    is_even = (k_arr % 2 == 0).astype(np.float32)
    is_odd_overtone = ((k_arr > 1) & (k_arr % 2 == 1)).astype(np.float32)
    even_odd_weight = np.exp(
        np.clip(
            (even_harm_param - 0.55) * (1.10 * is_even - 0.65 * is_odd_overtone)
            - 0.18 * high_t_ness * is_odd_overtone,
            -2.5,
            2.0,
        )
    )

    fc_base = f0 * (2.2 + 10.5 * np.exp(-(note - 21.0) / 32.0) + 0.85 * high_t_ness)
    warmth_scale = float(np.exp(np.clip(warmth_raw * 0.45, -1.5, 1.8)))
    spec_soft = 1.0 / (
        (1.0 + (fk_arr / (fc_base * 0.62 * warmth_scale)) ** 2.0)
        ** float(np.clip(1.25 + 0.45 * high_t_ness - 0.30 * timbre_tilt, 0.35, 4.0))
    )
    spec_hard = 1.0 / (
        (1.0 + (fk_arr / (fc_base * max(0.25, 1.85 + 2.35 * bright_pos) * (1.0 - 0.12 * high_t_ness))) ** 2.0)
        ** float(np.clip(0.78 + 0.14 * high_t_ness - 0.25 * timbre_tilt, 0.25, 3.5))
    )

    sub_shape = 1.45 * np.exp(-((k_arr - 2.6) / 1.8) ** 2) - 0.28 * (k_arr == 1)
    mid_shape = 0.65 * np.exp(-((k_arr - 2.0) / 1.6) ** 2)
    treb_shape = (
        0.55 * (1.25 * treble_bell + 0.65 * treble_raw) * np.exp(-((k_arr - 1.0) / 2.2) ** 2)
        + 0.25 * warmth_raw * (k_arr <= 2)
    )
    exponent_boost = bass_ness * sub_raw * sub_shape + mid_ness * warmth_raw * mid_shape + t_ness * treb_shape
    modal_boost = np.exp(np.clip(exponent_boost * 0.65, -2.8, 2.6)) * even_odd_weight

    tilt_shift = float(np.clip((0.50 - timbre_tilt) * 0.65, -1.2, 1.8))
    rolloff_body = max(0.18, 0.52 + 0.44 * (high_t_ness ** 1.15) + tilt_shift)
    rolloff_bright = max(0.12, 0.34 + 0.18 * (high_t_ness ** 1.15) + tilt_shift * 0.85)

    amp_body_k = strike_filter_soft * spec_soft * modal_boost / (k_arr ** rolloff_body)
    amp_bright_k = (
        strike_filter_hard * spec_hard * max(0.35, 0.70 + 0.60 * bright_raw) * modal_boost / (k_arr ** rolloff_bright)
    )

    is_unlooped_treble = note >= 88
    if is_unlooped_treble:
        loop_start = driver.string_len - driver.env_step * 4
        loop_end = driver.string_len
    else:
        loop_start = (int(driver.sr * 2.35) // driver.env_step) * driver.env_step
        loop_len = max(driver.env_step * 16, int(round(max(1, int(round(1.90 * f0))) * (driver.sr / f0))))
        if loop_len > driver.string_len - loop_start - int(driver.sr * 0.18):
            loop_len = max(
                driver.env_step * 8,
                ((driver.string_len - loop_start - int(driver.sr * 0.18)) // driver.env_step) * driver.env_step,
            )
        loop_end = loop_start + loop_len

    if is_unlooped_treble:
        t_decay = driver.t_env[None, :]
    else:
        t_decay = np.where(
            driver.t_env < 2.15,
            driver.t_env,
            2.15 + 0.45 * np.tanh((driver.t_env - 2.15) / 0.45),
        ).astype(np.float32)[None, :]

    treble_harm_damping = 1.0 + high_t_ness * float(np.clip(0.38 - 0.12 * timbre_tilt, 0.12, 1.6)) * ((k_arr - 1.0) ** 1.30)
    gamma_vertical = (
        (0.055 + 0.55 * np.exp(min(note - 60.0, 26.0) / 23.0))
        + (0.00028 + 0.00022 * float(np.clip(1.0 - bright_raw, 0.0, 2.5))) * fk_arr * treble_harm_damping
        + (2.4e-8 + 2.2e-8 * min(1.0, b_coeff * 400.0)) * (fk_arr ** 2)
        + (0.35 - 0.10 * high_t_ness)
        * np.interp(fk_arr, driver.bridge_freqs_grid, driver.bridge_admittance_curve)
        * ((f0 / 260.0) ** 0.48)
    )

    rng_note = np.random.default_rng(1000 + note * 37)
    ds_scale = max(0.28, 1.0 - 0.45 * high_t_ness)
    ds = max(0.0, 0.16 + 0.40 * inharm_raw) * (f0 ** 0.56) * 0.0080 * ds_scale
    mds = (max(0.22, 1.0 - 0.32 * high_t_ness) / (1.0 + 0.18 * ((k_arr - 1.0) ** 1.35)))[:, None]

    if note < 29:
        beating_matrix = 1.0 - mds * 0.14 * (
            1.0 - np.cos(2.0 * np.pi * np.minimum(1.5, (0.03 + 0.045 * inharm_pos) * k_arr)[:, None] * t_decay)
        )
    elif note < 40:
        fk_diff = 1.35 * np.tanh(
            (
                k_arr
                * (f0 + ds * rng_note.uniform(0.75, 1.20))
                * np.sqrt(1.0 + (b_coeff + b_coeff * rng_note.uniform(-0.015, 0.015) * inharm_pos) * (k_arr ** 2 - 1.0))
                - fk_arr
            )
            / 1.35
        )
        beating_matrix = 1.0 - mds * 0.18 * (
            1.0 - np.cos(2.0 * np.pi * fk_diff[:, None] * t_decay + rng_note.uniform(-0.20, 0.20, size=(num_partials, 1)).astype(np.float32))
        )
    else:
        max_beat_hz = max(0.45, (1.65 + 0.35 * min(3.0, inharm_pos)) * (1.0 - 0.35 * high_t_ness))
        fk_diff1 = max_beat_hz * np.tanh(
            (
                k_arr
                * (f0 + ds * rng_note.uniform(0.65, 1.15))
                * np.sqrt(1.0 + (b_coeff + b_coeff * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0))
                - fk_arr
            )
            / max_beat_hz
        )
        fk_diff2 = max_beat_hz * np.tanh(
            (
                k_arr
                * (f0 - ds * rng_note.uniform(0.70, 1.20))
                * np.sqrt(1.0 + (b_coeff + b_coeff * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0))
                - fk_arr
            )
            / max_beat_hz
        )
        beating_matrix = 1.0 - mds * (
            0.14 * (1.0 - np.cos(2.0 * np.pi * fk_diff1[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
            + 0.12 * (1.0 - np.cos(2.0 * np.pi * fk_diff2[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
        )

    horiz_share = np.clip(
        (0.32 + 0.18 * high_t_ness + 0.50 / (1.0 + np.exp((note - 48.0) / 8.5)))
        * np.exp(-((k_arr - 1.0) / 6.5) ** 1.45),
        0.04,
        0.78,
    )[:, None]
    two_stage_decay = (
        (1.0 - horiz_share) * np.exp(-gamma_vertical[:, None] * t_decay) * beating_matrix
        + horiz_share
        * np.exp(
            -(gamma_vertical[:, None] * 0.16 + 0.028 + 0.00055 * fk_arr[:, None] + 1.1e-7 * (fk_arr[:, None] ** 2))
            * t_decay
        )
    ).astype(np.float32)

    body_wave = np.zeros(driver.string_len, dtype=np.float32)
    bright_wave = np.zeros(driver.string_len, dtype=np.float32)
    body_2d = body_wave.reshape(driver.env_len, driver.env_step)
    bright_2d = bright_wave.reshape(driver.env_len, driver.env_step)

    fp_scale = (65536.0 * 65536.0) / driver.sr
    glide_phase_offset = (
        (0.0018 * np.exp(-(65.0 - min(65, note)) / 22.0) * fp_scale * f0)
        * (1.0 - np.exp(-np.arange(driver.string_len, dtype=np.float32) / (driver.sr * 0.022)))
    ).astype(np.uint32)

    t_tail_u32 = np.arange(driver.string_len - loop_start, dtype=np.uint32) if not is_unlooped_treble else None
    loop_len = loop_end - loop_start

    for idx_k in range(num_partials):
        k_val = int(k_arr[idx_k])
        phase_acc = (
            driver.t_uint32 * np.uint32(int(round(float(fk_arr[idx_k]) * fp_scale)) & 0xFFFFFFFF)
            + np.uint32(int((k_val * 0.618033988749895 * 65536.0) * 65536.0) & 0xFFFFFFFF)
            + glide_phase_offset * np.uint32(k_val)
        )
        if not is_unlooped_treble and t_tail_u32 is not None:
            cyc = max(1, int(round(float(fk_arr[idx_k]) * (loop_len / float(driver.sr)))))
            phase_acc[loop_start:] = phase_acc[loop_start] + t_tail_u32 * np.uint32(
                int(round((cyc * 65536.0 * 65536.0) / float(loop_len))) & 0xFFFFFFFF
            )
        carrier_2d = driver.sin_table[(phase_acc >> np.uint32(16)) & np.uint32(0xFFFF)].reshape(
            driver.env_len, driver.env_step
        )
        body_2d += carrier_2d * (two_stage_decay[idx_k] * amp_body_k[idx_k])[:, None]
        bright_2d += carrier_2d * (two_stage_decay[idx_k] * amp_bright_k[idx_k])[:, None]

    if note < 66:
        f_long_0 = f0 * (4.35 + 1.85 * np.exp(-(note - 21.0) / 28.0))
        long_strength = (0.040 + 0.055 * float(np.clip(bright_pos, 0.0, 2.5))) * np.clip((66.0 - note) / 40.0, 0.0, 1.0)
        for m_long in range(1, 5):
            f_lm = m_long * f_long_0 * np.sqrt(1.0 + 0.00012 * (m_long ** 2 - 1.0))
            if f_lm >= nyquist_limit:
                break
            lut_l = (
                (driver.t_uint32 * np.uint32(int(round(f_lm * fp_scale)) & 0xFFFFFFFF) + np.uint32((m_long * 987654321) & 0xFFFFFFFF))
                >> np.uint32(16)
            ) & np.uint32(0xFFFF)
            long_2d = (
                driver.sin_table[lut_l].reshape(driver.env_len, driver.env_step)
                * (np.exp(-(14.5 + 0.0085 * f_lm) * driver.t_env) * (long_strength / (m_long ** 0.90))).astype(np.float32)[:, None]
            )
            bright_2d += long_2d * 1.15
            body_2d += long_2d * 0.04

    conv_b = np.fft.irfft(np.fft.rfft(body_wave, n=driver.fft_len) * driver.soundboard_ir_fft, n=driver.fft_len)[
        :driver.string_len
    ].astype(np.float32)
    conv_br = np.fft.irfft(np.fft.rfft(bright_wave, n=driver.fft_len) * driver.soundboard_ir_fft, n=driver.fft_len)[
        :driver.string_len
    ].astype(np.float32)
    direct_mix = float(np.clip(0.10 * high_t_ness + 0.08 * (high_t_ness ** 1.4), 0.0, 0.20))
    body_wave = ((1.0 - direct_mix) * conv_b + direct_mix * body_wave).astype(np.float32)
    bright_wave = ((1.0 - direct_mix) * conv_br + direct_mix * bright_wave).astype(np.float32)

    if atk_ms >= 0:
        atk_samples_soft = max(12, int(driver.sr * (max(0.8, atk_ms * 1.10 * (1.0 - 0.45 * high_t_ness)) / 1000.0)))
        body_wave[:atk_samples_soft] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_soft, dtype=np.float32)))).astype(np.float32)
        atk_samples_hard = max(6, int(driver.sr * (max(0.3, atk_ms * 0.45 * (1.0 - 0.55 * high_t_ness)) / 1000.0)))
        bright_wave[:atk_samples_hard] *= (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_hard, dtype=np.float32)))).astype(np.float32)
    else:
        micro_s = max(8, int(driver.sr * 0.0005))
        micro_r = np.linspace(0.0, 1.0, micro_s, dtype=np.float32)
        body_wave[:micro_s] *= micro_r
        bright_wave[:micro_s] *= micro_r
        punch_len = min(driver.string_len, int(driver.sr * 0.015))
        bright_wave[:punch_len] *= 1.0 + min(2.2, abs(atk_ms) / 40.0) * np.exp(-np.linspace(0.0, 4.0, punch_len, dtype=np.float32))

    if not is_unlooped_treble:
        xfade_len = min(int(driver.sr * 0.10), loop_len // 4)
        if xfade_len > 16:
            w_fade = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xfade_len, dtype=np.float32)))).astype(np.float32)
            body_wave[loop_end - xfade_len:loop_end] = (
                body_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + body_wave[loop_start - xfade_len:loop_start] * w_fade
            )
            bright_wave[loop_end - xfade_len:loop_end] = (
                bright_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + bright_wave[loop_start - xfade_len:loop_start] * w_fade
            )
    else:
        fade_out_len = int(driver.sr * 0.08)
        fade_out = np.linspace(1.0, 0.0, fade_out_len, dtype=np.float32)
        body_wave[-fade_out_len:] *= fade_out
        bright_wave[-fade_out_len:] *= fade_out

    if abs(hammer_raw) > 0.005:
        synthesize_hammer_thump(
            driver, note, f0, key_pos, high_t_ness, nyquist_limit,
            hammer_raw, treble_bell, warmth_raw, body_wave, bright_wave,
        )

    if high_t_ness > 0.0:
        s0, s1 = int(driver.sr * 0.015), min(driver.string_len, int(driver.sr * 0.18))
        rms_b = float(np.sqrt(np.mean(body_wave[s0:s1] ** 2))) + 1e-6
        rms_br = float(np.sqrt(np.mean(bright_wave[s0:s1] ** 2))) + 1e-6
        pk_b = float(np.max(np.abs(body_wave))) + 1e-6
        pk_br = float(np.max(np.abs(bright_wave))) + 1e-6
        target_rms = 0.32
        body_wave *= min(1.05 / pk_b, (1.0 - high_t_ness) * (1.0 / pk_b) + high_t_ness * (target_rms / rms_b))
        bright_wave *= min(1.10 / pk_br, (1.0 - high_t_ness) * (1.0 / pk_br) + high_t_ness * (target_rms / rms_br))
    else:
        body_wave /= max(0.05, float(np.max(np.abs(body_wave))))
        bright_wave /= max(0.05, float(np.max(np.abs(bright_wave))))

    pk_all = float(max(np.max(np.abs(body_wave)), np.max(np.abs(bright_wave))))
    if pk_all > 1.2:
        body_wave /= pk_all
        bright_wave /= pk_all

    return (
        np.ascontiguousarray(body_wave, dtype=np.float32),
        np.ascontiguousarray(bright_wave, dtype=np.float32),
        loop_start,
        loop_end,
    )

# ============================================================================
# [Gercek Zamanli Komut Kuyrugu] — kaynak: src/audio/synth/command_processor.py
# ============================================================================

def process_commands(driver: Any) -> None:
    """Kilit-serbest komut kuyruğunu gerçek zamanlı olarak işler."""
    # perf-hotpath: gerçek zamanlı ses iş parçacığı komut döngüsü
    p = driver.acoustic_params
    sub_boost = p.get("sub_bass_boost", 88) / 100.0
    warmth = p.get("low_mid_warmth", 65) / 100.0
    sus_setting = p.get("sustain_decay", 82) / 100.0
    treble_boost = p.get("high_treble_boost", 65) / 100.0
    bright_param = p.get("brightness", 72) / 100.0

    m_kd_amt = p.get("mech_key_down", 35) / 100.0
    m_ku_amt = p.get("mech_key_up", 25) / 100.0
    m_dmp_amt = p.get("mech_damper", 30) / 100.0
    m_ped_amt = p.get("mech_pedal", 35) / 100.0
    m_uc_amt = p.get("mech_unacorda", 30) / 100.0
    m_so_amt = p.get("mech_sostenuto", 25) / 100.0

    while driver.cmd_queue:
        try:
            cmd = driver.cmd_queue.popleft()
        except IndexError:
            break
        if cmd[0] == "note_on":
            _, note, vel, body_arr, bright_arr, loop_start, loop_end = cmd
            vel_norm = float(np.clip(vel / 127.0, 0.01, 1.0))
            amp = vel_norm ** 1.32
            if note <= 36:
                amp *= float(np.clip(1.0 + ((37 - note) / 16.0) * (0.75 * sub_boost), 0.10, 3.0))
            elif note <= 52:
                amp *= float(np.clip(1.0 + ((53 - note) / 16.0) * (0.35 * warmth) + 0.18, 0.15, 2.8))
            elif note <= 64:
                amp *= float(np.clip(1.26 + 0.14 * warmth, 0.20, 2.8))
            else:
                t_ness = (note - 64.0) / 44.0
                amp *= float(np.clip(1.20 + t_ness * (0.28 + 0.38 * treble_boost), 0.10, 3.0))
            if driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled:
                amp *= driver.hybrid_v2_engine.get_note_gain_mul(note)

            pan = (note - 21) / 87.0
            l_pan, r_pan = compute_note_stereo_pan(p, note, is_mech=False)
            if abs(m_kd_amt) > 0.005 and len(driver.voices) < 32:
                driver._mech_round_robin += 1
                kd_l, kd_r = compute_note_stereo_pan(p, note, is_mech=True)
                kd_gain = m_kd_amt * (vel_norm ** 1.85) * (1.05 - 0.30 * pan)
                driver._spawn_mech_voice(
                    driver.mech_key_down_bank[driver._mech_round_robin & 3],
                    kd_gain * kd_l,
                    kd_gain * kd_r,
                )

            if driver.soft_level > 0.01:
                amp *= 1.0 - 0.38 * driver.soft_level
                vel_norm *= 1.0 - 0.55 * driver.soft_level

            w_soft = float(max(0.05, 1.0 - 0.95 * (vel_norm ** 1.40)))
            w_hard = float(min(1.55, 1.50 * (vel_norm ** 2.20)))

            existing_energy = 0.0
            inherited_lp_state = 0.0
            for v in driver.voices:
                if v["note"] == note:
                    e_rem = v["rel_env"] * v["sustain_env"]
                    if e_rem > existing_energy:
                        existing_energy = e_rem
                        inherited_lp_state = v.get("lp_state", 0.0) * 0.25
                    v["key_down"] = False
                    v["retriggered"] = True

            if len(driver.voices) >= 64:
                driver.voices.sort(
                    key=lambda x: (not x["retriggered"], x["key_down"], x["rel_env"] * x["sustain_env"]),
                    reverse=True,
                )
                driver.voices = driver.voices[:58]

            sus_pos = max(0.05, 1.0 + sus_setting) if sus_setting < 0 else max(0.05, sus_setting)
            if note >= 88:
                blk_rate_body = 1.0
                blk_rate_bright = 1.0
            else:
                t60_sec = max(
                    0.35,
                    float((44.0 * ((0.20) ** np.clip((note - 21.0) / 87.0, 0.0, 1.0))) * (0.25 + 1.15 * (sus_pos ** 1.2))),
                )
                if driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled:
                    t60_sec = driver.hybrid_v2_engine.get_t60_sec(note, t60_sec, sus_pos)
                blk_rate_body = float(np.exp(-6.907755 * driver.blocksize / (t60_sec * driver.sr)))
                blk_rate_bright = float(np.exp(-6.907755 * driver.blocksize / (max(0.20, t60_sec * 0.55) * driver.sr)))

            t_boost = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))
            if driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled:
                w_soft, w_hard, lp_coeff_base, lp_coeff_init, lp_decay_mul = driver.hybrid_v2_engine.compute_velocity_and_filter(
                    note, vel_norm, driver.sr, bright_param
                )
            else:
                f0_est = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
                br_factor = float(np.clip(0.6 + 0.65 * bright_param, 0.05, 3.2))
                fc_steady = float(np.clip(
                    f0_est * (0.95 + (10.5 - 2.5 * t_boost) * (vel_norm ** 2.10) * br_factor) + 90.0 + 950.0 * (vel_norm ** 2.20),
                    160.0, driver.sr * 0.43,
                ))
                fc_strike = float(np.clip(fc_steady * (1.10 + 1.85 * (vel_norm ** 1.40)), 220.0, driver.sr * 0.45))
                lp_coeff_base = float(1.0 - np.exp(-2.0 * np.pi * fc_steady / float(driver.sr)))
                lp_coeff_init = float(1.0 - np.exp(-2.0 * np.pi * fc_strike / float(driver.sr)))
                decay_time_s = max(0.085, 0.22 * (1.0 - 0.45 * t_boost))
                lp_decay_mul = float(np.exp(-1.0 / (decay_time_s * driver.sr)))

            driver.voices.append({
                "note": note, "body": body_arr, "bright": bright_arr,
                "loop_start": loop_start, "loop_end": loop_end, "pos": 0,
                "amp_body": float(amp * w_soft * (1.0 + 0.25 * t_boost)),
                "amp_bright": float(amp * w_hard * (1.0 + 0.15 * t_boost)),
                "rel_env": 1.0, "sustain_env": 1.0, "bright_env": 1.0,
                "blk_rate_body": blk_rate_body, "blk_rate_bright": blk_rate_bright,
                "lp_state": float(inherited_lp_state),
                "lp_coeff_base": lp_coeff_base, "lp_coeff_Current": lp_coeff_init,
                "lp_decay_mul": lp_decay_mul,
                "l_pan": l_pan, "r_pan": r_pan,
                "key_down": True, "retriggered": False, "sostenuto_captured": False,
            })
        elif cmd[0] == "note_off":
            _, note = cmd
            released_energy, was_down, sostenuto_held = 0.0, False, False
            for v in driver.voices:
                if v["note"] == note and v["key_down"]:
                    v["key_down"] = False
                    was_down = True
                    sostenuto_held = v["sostenuto_captured"]
                    if (e := v["rel_env"] * v["sustain_env"] * min(1.2, v["amp_body"])) > released_energy:
                        released_energy = e
            if was_down and len(driver.voices) < 28 and released_energy > 0.015:
                pan = (note - 21) / 87.0
                l_pan, r_pan = compute_note_stereo_pan(p, note, is_mech=True)
                e_scale = min(1.0, released_energy * 1.2)
                if abs(m_ku_amt) > 0.005:
                    rail_gain = m_ku_amt * (0.30 + 0.70 * e_scale) * (1.05 - 0.30 * pan)
                    driver._spawn_mech_voice(driver.mech_key_up_backrail, rail_gain * l_pan, rail_gain * r_pan)
                if (
                    abs(m_dmp_amt) > 0.005
                    and driver.sustain_level < 0.15
                    and not (driver.sostenuto_level >= 0.15 and sostenuto_held)
                    and note <= 89
                ):
                    dmp_gain = m_dmp_amt * (1.0 - driver.sustain_level) * (1.10 - 0.55 * ((note - 21.0) / 68.0)) * e_scale
                    driver._spawn_mech_voice(driver.mech_key_up_damper, dmp_gain * l_pan, dmp_gain * r_pan)
        elif cmd[0] == "cc":
            _, cc, val = cmd
            lvl = float(np.clip(val / 127.0, 0.0, 1.0))
            is_on = lvl >= 0.05
            if cc == 64:
                prev_lvl = driver.sustain_level
                driver.sustain_level = lvl
                if is_on != driver.sustain_on or abs(lvl - prev_lvl) > 0.35:
                    was_on = driver.sustain_on
                    driver.sustain_on = is_on
                    if abs(m_ped_amt) > 0.005:
                        delta_g = max(0.25, abs(lvl - prev_lvl))
                        ped_l, ped_r = compute_pedal_stereo_pan(p, 64)
                        if is_on and not was_on:
                            driver._spawn_mech_voice(driver.mech_pedal_down_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
                            driver._spawn_mech_voice(driver.mech_pedal_harp_wash, m_ped_amt * 0.55 * lvl, m_ped_amt * 0.55 * lvl, stop_on_pedal_up=True)
                        elif not is_on and was_on:
                            for mv in driver.mech_voices:
                                if mv["stop_on_pedal_up"]:
                                    mv["releasing"] = True
                            driver._spawn_mech_voice(driver.mech_pedal_up_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
            elif cc == 66:
                driver.sostenuto_level = lvl
                if is_on != driver.sostenuto_on:
                    driver.sostenuto_on = is_on
                    for v in driver.voices:
                        if v["key_down"]:
                            v["sostenuto_captured"] = is_on
                    if not is_on:
                        for v in driver.voices:
                            v["sostenuto_captured"] = False
                    if abs(m_so_amt) > 0.005:
                        so_l, so_r = compute_pedal_stereo_pan(p, 66)
                        driver._spawn_mech_voice(driver.mech_sostenuto_click, m_so_amt * so_l * max(0.35, lvl), m_so_amt * so_r * max(0.35, lvl))
            elif cc == 67:
                driver.soft_level = lvl
                if is_on != driver.soft_on:
                    driver.soft_on = is_on
                    if abs(m_uc_amt) > 0.005:
                        uc_l, uc_r = compute_pedal_stereo_pan(p, 67)
                        driver._spawn_mech_voice(driver.mech_unacorda_shift, m_uc_amt * uc_l * max(0.35, lvl), m_uc_amt * uc_r * max(0.35, lvl))
        elif cmd[0] == "panic":
            for v in driver.voices:
                v["key_down"] = False
                v["retriggered"] = True
            driver.mech_voices.clear()
            driver.sustain_on = False
            driver.sostenuto_on = False
            driver.sustain_level = 0.0
            driver.sostenuto_level = 0.0
            for b in driver.symp_buffers:
                b.fill(0.0)

# ============================================================================
# [Gercek Zamanli Ses Callback Cekirdegi] — kaynak: src/audio/synth/voice_engine.py
# ============================================================================

def audio_callback(driver: Any, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
    """Gerçek zamanlı ses geri-çağırımı (sıfır I/O, sıfır GUI, sıfır bloklayıcı kilit)."""
    # perf-hotpath: gerçek zamanlı ses bloğu işleme
    _ = (time_info, status)
    outdata.fill(0)
    process_commands(driver)
    p = driver.acoustic_params
    fx_p = driver.fx_rack.params if (hasattr(driver, "fx_rack") and driver.fx_rack is not None) else {}
    rev_amount = max(0.0, fx_p.get("reverb_wet_level", 24) / 100.0) if int(fx_p.get("reverb_enable", 1)) else 0.0
    master_gain = max(0.0, p.get("master_gain", 85) / 100.0) * 0.34
    mix_l = np.zeros(frames, dtype=np.float32)
    mix_r = np.zeros(frames, dtype=np.float32)
    bridge_bus = np.zeros(frames, dtype=np.float32)
    held_keys_count = 0

    if driver.voices:
        base_rel_s = max(8, p.get("release_ms", 230)) / 1000.0
        rel_mul = float(np.exp(-4.6 / (base_rel_s * driver.sr)))
        retrig_mul = float(np.exp(-4.6 / (0.007 * driver.sr)))
        use_half = 0.03 < driver.sustain_level < 0.92
        half_mul = float(np.exp(-4.6 / (base_rel_s * (16.0 ** (driver.sustain_level ** 0.85)) * driver.sr))) if use_half else rel_mul

        effective_poly = sum(v["rel_env"] * v["sustain_env"] for v in driver.voices if not v["retriggered"])
        target_poly_scale = master_gain / np.sqrt(1.0 + max(0.0, effective_poly - 1.0) * 0.12)
        if driver._smooth_poly_scale is None:
            driver._smooth_poly_scale = target_poly_scale
        poly_start = float(driver._smooth_poly_scale)
        poly_end = float(target_poly_scale)
        driver._smooth_poly_scale = poly_end

        if driver.cpp_lib is not None:
            n_v = min(64, len(driver.voices))
            c_arr = driver._cpp_voice_array
            for idx in range(n_v):
                v = driver.voices[idx]
                if v["key_down"]:
                    held_keys_count += 1
                st = c_arr[idx]
                st.body = v["body"].ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                st.bright = v["bright"].ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                st.string_len = len(v["body"])
                st.loop_start = int(v["loop_start"])
                st.loop_end = int(v["loop_end"])
                st.pos = int(v["pos"])
                st.amp_body = float(v["amp_body"])
                st.amp_bright = float(v["amp_bright"])
                st.rel_env = float(v["rel_env"])
                st.sustain_env = float(v["sustain_env"])
                st.bright_env = float(v["bright_env"])
                st.blk_rate_body = float(v["blk_rate_body"])
                st.blk_rate_bright = float(v["blk_rate_bright"])
                st.l_pan = float(v["l_pan"])
                st.r_pan = float(v["r_pan"])
                st.lp_state = float(v.get("lp_state", 0.0))
                st.lp_coeff_base = float(v.get("lp_coeff_base", 0.75))
                st.lp_coeff_Current = float(v.get("lp_coeff_Current", 0.90))
                st.lp_decay_mul = float(v.get("lp_decay_mul", 0.9998))
                st.note = int(v["note"])
                st.key_down = 1 if v["key_down"] else 0
                st.retriggered = 1 if v["retriggered"] else 0
                st.sostenuto_captured = 1 if v["sostenuto_captured"] else 0
                st.alive = 1

            driver.cpp_lib.render_voices_cpp(
                c_arr, n_v,
                mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                frames, poly_start, poly_end,
                float(driver.sustain_level), float(driver.sostenuto_level),
                rel_mul, retrig_mul, half_mul, 1 if use_half else 0,
            )

            alive_voices = []
            for idx in range(n_v):
                st = c_arr[idx]
                if st.alive:
                    v = driver.voices[idx]
                    v["pos"] = int(st.pos)
                    v["rel_env"] = float(st.rel_env)
                    v["sustain_env"] = float(st.sustain_env)
                    v["bright_env"] = float(st.bright_env)
                    v["lp_state"] = float(st.lp_state)
                    v["lp_coeff_Current"] = float(st.lp_coeff_Current)
                    alive_voices.append(v)
            driver.voices = alive_voices
        else:
            alive_voices = []
            t_idx = np.arange(frames, dtype=np.float32)
            rel_vec = (rel_mul ** t_idx).astype(np.float32)
            retrig_vec = (retrig_mul ** t_idx).astype(np.float32)
            half_vec = (half_mul ** t_idx).astype(np.float32) if use_half else None
            poly_scale = np.linspace(poly_start, poly_end, frames, dtype=np.float32) if abs(poly_end - poly_start) > 1e-6 else poly_end
            for v in driver.voices:
                if v["key_down"]:
                    held_keys_count += 1
                pos, loop_start, loop_end = v["pos"], v["loop_start"], v["loop_end"]
                loop_len = loop_end - loop_start
                if pos + frames <= loop_end:
                    b_slice, br_slice = v["body"][pos:pos + frames], v["bright"][pos:pos + frames]
                    new_pos = pos + frames
                    if new_pos >= loop_end:
                        new_pos = loop_start + (new_pos - loop_start) % loop_len
                else:
                    b_slice, br_slice = np.empty(frames, dtype=np.float32), np.empty(frames, dtype=np.float32)
                    rem_to_fill, write_idx, curr_p = frames, 0, pos
                    while rem_to_fill > 0:
                        if curr_p >= loop_end:
                            curr_p = loop_start + (curr_p - loop_start) % loop_len
                        chunk = min(rem_to_fill, loop_end - curr_p)
                        b_slice[write_idx:write_idx + chunk] = v["body"][curr_p:curr_p + chunk]
                        br_slice[write_idx:write_idx + chunk] = v["bright"][curr_p:curr_p + chunk]
                        write_idx += chunk
                        rem_to_fill -= chunk
                        curr_p += chunk
                    if curr_p >= loop_end:
                        curr_p = loop_start + (curr_p - loop_start) % loop_len
                    new_pos = curr_p
                v["pos"] = new_pos
                if pos >= loop_start:
                    v["sustain_env"] *= v["blk_rate_body"]
                    v["bright_env"] *= v["blk_rate_bright"]
                sig = b_slice * (v["amp_body"] * v["sustain_env"]) + br_slice * (v["amp_bright"] * v["bright_env"])
                undamped_tail = 0.95 if v["note"] >= 90 else (0.35 if v["note"] >= 86 else 0.0)
                ped_hold_lvl = max(driver.sustain_level, driver.sostenuto_level if v["sostenuto_captured"] else 0.0, undamped_tail)
                if v["retriggered"]:
                    env_c = v["rel_env"] * retrig_vec
                    v["rel_env"] = float(env_c[-1])
                    if v["rel_env"] < 0.0008:
                        continue
                    sig = sig * env_c
                elif v["key_down"] or ped_hold_lvl >= 0.92:
                    if v["sustain_env"] < 0.0005:
                        continue
                    sig = sig * v["rel_env"]
                elif ped_hold_lvl > 0.03 and half_vec is not None:
                    env_c = v["rel_env"] * half_vec
                    v["rel_env"] = float(env_c[-1])
                    if v["rel_env"] < 0.0008 or v["sustain_env"] < 0.0005:
                        continue
                    sig = sig * env_c
                else:
                    env_c = v["rel_env"] * rel_vec
                    v["rel_env"] = float(env_c[-1])
                    if v["rel_env"] < 0.0008:
                        continue
                    sig = sig * env_c
                mix_l += sig * (v["l_pan"] * poly_scale)
                mix_r += sig * (v["r_pan"] * poly_scale)
                alive_voices.append(v)
            driver.voices = alive_voices

    if driver.cpp_lib is not None:
        symp_activity = max(driver.sustain_level, min(0.55, max(0, held_keys_count - 1) * 0.14))
        symp_mul = float(driver.hybrid_v2_engine.sympathetic_scale) if (driver.hybrid_v2_engine is not None and driver.hybrid_v2_enabled) else 1.0
        symp_gain = float(symp_activity * (0.015 + 0.020 * min(1.5, rev_amount)) * symp_mul)
        if symp_gain > 0.0004 or driver.sustain_level > 0.05:
            fb_symp = float(0.74 + 0.10 * symp_activity)
            damp_symp = float(np.clip(0.25 + 0.15 * (p.get("brightness", 72) / 100.0), 0.08, 0.65))
            driver.cpp_lib.process_sympathetic_harp_cpp(
                bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                frames, symp_gain, fb_symp, damp_symp, float(get_signed_stereo_width(p)),
                driver.symp_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[4].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver.symp_buffers[5].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver._symp_lens_c, driver._symp_ptrs_c,
                driver._symp_lp_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver._symp_dc_in_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                driver._symp_dc_out_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            )

    if driver.mute_strings:
        mix_l.fill(0.0)
        mix_r.fill(0.0)

    if driver.mech_voices:
        alive_mech = []
        t_idx = np.arange(frames, dtype=np.float32)
        mech_rel_vec = (float(np.exp(-4.6 / (0.075 * driver.sr))) ** t_idx).astype(np.float32)
        for mv in driver.mech_voices:
            rem = len(mv["buf"]) - mv["pos"]
            if rem <= 0:
                continue
            n_copy = min(frames, rem)
            m_slice = mv["buf"][mv["pos"]:mv["pos"] + n_copy]
            mv["pos"] += n_copy
            if mv["releasing"]:
                env_m = mv["env"] * mech_rel_vec[:n_copy]
                mv["env"] = float(env_m[-1])
                if mv["env"] < 0.001:
                    continue
                m_slice = m_slice * env_m
            mix_l[:n_copy] += m_slice * (mv["gain_l"] * master_gain * 1.35)
            mix_r[:n_copy] += m_slice * (mv["gain_r"] * master_gain * 1.35)
            if mv["pos"] < len(mv["buf"]):
                alive_mech.append(mv)
        driver.mech_voices = alive_mech

    decorr_delay = max(16, int(driver.sr * 0.0016))
    if not hasattr(driver, "_decorr_buf_l") or len(driver._decorr_buf_l) != decorr_delay:
        driver._decorr_buf_l = np.zeros(decorr_delay, dtype=np.float32)
        driver._decorr_buf_r = np.zeros(decorr_delay, dtype=np.float32)
    delayed_l = np.concatenate((driver._decorr_buf_l, mix_l))[:frames]
    delayed_r = np.concatenate((driver._decorr_buf_r, mix_r))[:frames]
    driver._decorr_buf_l = np.concatenate((driver._decorr_buf_l, mix_l))[-decorr_delay:]
    driver._decorr_buf_r = np.concatenate((driver._decorr_buf_r, mix_r))[-decorr_delay:]
    mix_l = mix_l + 0.16 * delayed_r
    mix_r = mix_r - 0.16 * delayed_l

    if driver.bypass_fx:
        np.clip(mix_l, -1.0, 1.0, out=outdata[:, 0])
        np.clip(mix_r, -1.0, 1.0, out=outdata[:, 1])
        if driver.recording_audio:
            driver.recorded_chunks.append(outdata.copy())
        return

    pb_active = (
        HAS_PEDALBOARD
        and hasattr(driver, "fx_rack")
        and driver.fx_rack is not None
        and int(driver.fx_rack.params.get("fx_master_enable", 1)) == 1
    )
    if pb_active:
        driver.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
        if driver.cpp_lib is not None:
            _call_cpp_master_fdn_limiter(driver, mix_l, mix_r, frames, 0.0)
        else:
            np.clip(mix_l, -0.95, 0.95, out=mix_l)
            np.clip(mix_r, -0.95, 0.95, out=mix_r)
        outdata[:, 0] = mix_l
        outdata[:, 1] = mix_r
    elif driver.cpp_lib is not None:
        _call_cpp_master_fdn_limiter(driver, mix_l, mix_r, frames, float(rev_amount))
        outdata[:, 0] = mix_l
        outdata[:, 1] = mix_r
    else:
        mix_l, mix_r = apply_fdn_reverb(
            mix_l, mix_r, frames, rev_amount, driver.sustain_level,
            driver.rev_buffers, driver.rev_delays, driver.rev_ptrs, driver.rev_lp_hist,
        )
        np.clip(mix_l, -0.92, 0.92, out=outdata[:, 0])
        np.clip(mix_r, -0.92, 0.92, out=outdata[:, 1])

    if driver.recording_audio:
        driver.recorded_chunks.append(outdata.copy())


def _call_cpp_master_fdn_limiter(
    driver: Any,
    mix_l: np.ndarray,
    mix_r: np.ndarray,
    frames: int,
    rev_amount: float,
) -> None:
    driver.cpp_lib.process_master_fdn_and_limiter_cpp(
        mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        frames, rev_amount, float(driver.sustain_level),
        driver.rev_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver.rev_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver.rev_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver.rev_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        int(driver.rev_delays[0]), int(driver.rev_delays[1]),
        int(driver.rev_delays[2]), int(driver.rev_delays[3]),
        driver._rev_ptrs_c,
        driver._rev_lp_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        ctypes.byref(driver._lim_env_c),
        ctypes.byref(driver._lim_gain_smooth_c),
        driver._look_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        driver._look_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        ctypes.byref(driver._look_ptr_c),
        int(driver._look_len),
    )

# ============================================================================
# [Cevrimdisi Offline WAV Isleyici] — kaynak: src/audio/synth/offline_renderer.py
# ============================================================================

def create_offline_driver(
    source_driver: Any,
    events: list[dict[str, Any]],
    bypass_fx: bool = False,
    mute_strings: bool = False,
    mech_overrides: Optional[dict[str, Any]] = None,
) -> Any:
    """Çevrimdışı WAV render için yalıtılmış geçici sentezleyici sürücüsü hazırlar."""
    driver_cls = type(source_driver)
    temp = driver_cls(prewarm=False)
    temp.sr = source_driver.sr
    temp._init_DSP_tables_and_reverb()
    temp.acoustic_params = source_driver.acoustic_params.copy()
    if mech_overrides:
        temp.acoustic_params.update(mech_overrides)
    temp.mute_strings = bool(mute_strings)
    temp.bypass_fx = bool(bypass_fx)
    if hasattr(source_driver, "fx_rack") and source_driver.fx_rack is not None:
        temp.fx_rack.set_samplerate(source_driver.sr)
        fx_params = source_driver.fx_rack.params.copy()
        if bypass_fx:
            fx_params["fx_master_enable"] = 0
            fx_params["reverb_enable"] = 0
            fx_params["reverb_wet_level"] = 0
        temp.fx_rack.update_params(fx_params)
    temp.hybrid_v2_engine = source_driver.hybrid_v2_engine
    temp.hybrid_v2_enabled = source_driver.hybrid_v2_enabled
    temp.string_cache = source_driver.string_cache
    temp.loop_points_cache = source_driver.loop_points_cache
    temp.cache_version = source_driver.cache_version
    temp.active_note_table = source_driver.active_note_table.copy()
    for ev in events:
        if ev.get("type") == "note_on" and ev["note"] not in temp.active_note_table:
            p_b, p_br = temp.get_or_synthesize_string(ev["note"], target_ver=temp.cache_version)
            lp_s, lp_e = temp.loop_points_cache.get((temp.cache_version, ev["note"]), (int(temp.sr * 2.15), len(p_b)))
            temp.active_note_table[ev["note"]] = (p_b, p_br, lp_s, lp_e)
    return temp


def dispatch_offline_event(driver: Any, ev: dict[str, Any]) -> None:
    """Çevrimdışı render sırasında tek bir MIDI/parametre olayını sürücüye uygular."""
    ev_type = ev.get("type")
    if ev_type == "note_on":
        driver.note_on(ev["note"], ev["vel"])
    elif ev_type == "note_off":
        driver.note_off(ev["note"])
    elif ev_type == "cc":
        driver.set_cc(ev["cc"], ev["val"])
    elif ev_type == "set_param":
        driver.acoustic_params[ev["key"]] = ev["val"]


def render_events_offline_to_wav(
    source_driver: Any,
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
    """MIDI olay dizisini gerçek zaman dışı bloklarla WAV dosyasına işler."""
    if not events:
        return False
    sorted_ev = sorted(events, key=lambda x: x["time"])
    temp = create_offline_driver(
        source_driver,
        sorted_ev,
        bypass_fx=bypass_fx,
        mute_strings=mute_strings,
        mech_overrides=mech_overrides,
    )
    duration = float(max_duration_sec) if max_duration_sec is not None else float(sorted_ev[-1]["time"] + 3.5)
    max_frames = max(source_driver.blocksize, int(duration * source_driver.sr))
    thr_lin = db_to_linear(stop_threshold_db) if stop_threshold_db is not None else None
    min_stop_time = max(float(sorted_ev[-1]["time"]) + 0.06, float(min_duration_sec))

    chunks: list[np.ndarray] = []
    ev_idx, quiet_blocks = 0, 0
    for frame_start in range(0, max_frames, source_driver.blocksize):
        curr_time = frame_start / float(source_driver.sr)
        while ev_idx < len(sorted_ev) and sorted_ev[ev_idx]["time"] <= curr_time:
            dispatch_offline_event(temp, sorted_ev[ev_idx])
            ev_idx += 1
        n_f = min(source_driver.blocksize, max_frames - frame_start)
        buf = np.zeros((n_f, 2), dtype=np.float32)
        temp._audio_callback(buf, n_f, None, None)
        chunks.append(buf)
        if thr_lin is not None and ev_idx >= len(sorted_ev) and curr_time >= min_stop_time:
            blk_rms = float(np.sqrt(np.mean(buf * buf)))
            quiet_blocks = (quiet_blocks + 1) if blk_rms < thr_lin else 0
            if quiet_blocks >= 4:
                break

    output = np.concatenate(chunks, axis=0) if chunks else np.zeros((0, 2), dtype=np.float32)
    if stop_threshold_db is not None and output.size > 0:
        output = trim_audio_at_threshold(
            output,
            source_driver.sr,
            threshold_db=stop_threshold_db,
            min_duration_sec=min_duration_sec,
            trim_leading=trim_leading,
        )
    sf.write(out_wav, output, source_driver.sr)
    return True

# ============================================================================
# [CustomSynthAudioDriver Ana Surucu] — kaynak: src/audio/synth/driver.py
# ============================================================================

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

"""
İzole Fiziksel Piyano Sentezleyici (Standalone Tek Dosya Sürümü).

Bu dosya, Piano Studio Pro içindeki fiziksel modelleme piyano sentezleyicisinin
(C++/Faust DSP çekirdeği, ctypes köprüsü, Pedalboard master FX zinciri ve
CustomSynthAudioDriver motoru) hiçbir dış proje modülüne bağımlılığı olmadan
tek dosyada izole edilmiş kopyasıdır.
"""

from collections import deque
import ctypes
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from typing import Any, Optional

import numpy as np
import sounddevice as sd
import soundfile as sf


# =============================================================================
# 1. PLATFORM SABİTLERİ, VARSAYILAN PARAMETRELER VE LOGLAYICI
# =============================================================================

IS_WINDOWS: bool = sys.platform == "win32"
IS_LINUX: bool = sys.platform.startswith("linux")
BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))


def _resolve_config_dir(base_dir: str) -> str:
    """Derlenen C++ DSP kütüphanesi için yazılabilir dizini belirler."""
    if IS_WINDOWS:
        appdata = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
        candidate = os.path.join(appdata, "PianoStudioPro")
    elif sys.platform == "darwin":
        candidate = os.path.expanduser("~/Library/Application Support/PianoStudioPro")
    else:
        xdg_config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        candidate = os.path.join(xdg_config, "PianoStudioPro")
    try:
        os.makedirs(candidate, exist_ok=True)
        probe_file = os.path.join(candidate, ".write_check")
        with open(probe_file, "w", encoding="utf-8") as handle:
            handle.write("1")
        os.remove(probe_file)
        return candidate
    except OSError:
        fallback = os.path.join(base_dir, "data")
        os.makedirs(fallback, exist_ok=True)
        return fallback


CONFIG_DIR: str = _resolve_config_dir(BASE_DIR)


class _SynthLogger:
    """Proje içi logger arayüzüyle uyumlu hafif standart logging sarmalayıcısı."""

    def __init__(self) -> None:
        self._log = logging.getLogger("physical_synth")
        if not self._log.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
            self._log.addHandler(handler)
            self._log.setLevel(logging.INFO)

    def info(self, msg: str) -> None:
        self._log.info(msg)

    def warn(self, msg: str) -> None:
        self._log.warning(msg)

    def warning(self, msg: str) -> None:
        self._log.warning(msg)

    def error(self, msg: str) -> None:
        self._log.error(msg)


logger = _SynthLogger()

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

DEFAULT_PEDALBOARD_FX_PARAMS: dict[str, int] = {
    "fx_master_enable": 1,
    "eq_enable": 1,
    "eq_hpf_hz": 28,
    "eq_low_shelf_db": 15,
    "eq_low_shelf_hz": 95,
    "eq_low_mid_db": 10,
    "eq_low_mid_hz": 320,
    "eq_high_mid_db": 5,
    "eq_high_mid_hz": 2400,
    "eq_high_shelf_db": 15,
    "eq_high_shelf_hz": 6500,
    "eq_lpf_hz": 18500,
    "comp_enable": 1,
    "comp_threshold_db": -18,
    "comp_ratio": 25,
    "comp_attack_ms": 15,
    "comp_release_ms": 140,
    "reverb_enable": 1,
    "reverb_room_size": 42,
    "reverb_damping": 48,
    "reverb_wet_level": 24,
    "reverb_dry_level": 92,
    "reverb_width": 100,
    "reverb_freeze": 0,
    "delay_enable": 0,
    "delay_seconds_ms": 280,
    "delay_feedback": 22,
    "delay_mix": 15,
    "chorus_enable": 0,
    "chorus_rate_hz": 85,
    "chorus_depth": 22,
    "chorus_centre_delay_ms": 7,
    "chorus_feedback": 10,
    "chorus_mix": 18,
    "phaser_enable": 0,
    "phaser_rate_hz": 60,
    "phaser_depth": 35,
    "phaser_centre_hz": 1100,
    "phaser_feedback": 15,
    "phaser_mix": 20,
    "drive_enable": 0,
    "drive_db": 40,
    "drive_mix": 25,
    "clip_enable": 1,
    "clip_threshold_db": -10,
    "limiter_enable": 1,
    "limiter_threshold_db": -10,
    "limiter_release_ms": 60,
    "fx_output_gain_db": 0,
}

DEFAULT_SILENCE_THRESHOLD_DB: float = -72.0


def db_to_linear(db_value: float) -> float:
    """Desibel değerini doğrusal genliğe dönüştürür."""
    return float(10.0 ** (float(db_value) / 20.0))


def trim_audio_at_threshold(
    audio: np.ndarray,
    sample_rate: int,
    threshold_db: float = DEFAULT_SILENCE_THRESHOLD_DB,
    min_duration_sec: float = 0.08,
    fade_out_ms: float = 8.0,
    trim_leading: bool = False,
) -> np.ndarray:
    """Sesi belirtilen dBFS eşiğinin altına indiğinde kırpar ve yumuşak fade-out uygular."""
    if audio.size == 0:
        return audio
    arr = np.asarray(audio, dtype=np.float32)
    mono_abs = np.max(np.abs(arr), axis=1) if arr.ndim == 2 else np.abs(arr)
    thr_lin = db_to_linear(threshold_db)

    if trim_leading:
        above = np.flatnonzero(mono_abs >= thr_lin)
        if above.size > 0:
            start_idx = max(0, int(above[0]) - int(sample_rate * 0.002))
            arr = arr[start_idx:]
            mono_abs = mono_abs[start_idx:]

    n_samples = len(mono_abs)
    if n_samples == 0:
        return arr

    win = max(64, int(sample_rate * 0.05))
    hop = max(32, win // 2)
    min_samples = min(n_samples, max(win, int(sample_rate * min_duration_sec)))
    end_idx, quiet_streak = n_samples, 0
    for pos in range(min_samples, n_samples, hop):
        seg = mono_abs[pos:min(n_samples, pos + win)]
        if float(np.sqrt(np.mean(seg * seg))) < thr_lin:
            quiet_streak += 1
            if quiet_streak >= 3:
                end_idx = min(n_samples, pos + hop)
                break
        else:
            quiet_streak = 0

    trimmed = arr[:end_idx].copy()
    fade_n = min(len(trimmed), max(0, int(sample_rate * (fade_out_ms / 1000.0))))
    if fade_n > 1:
        fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32)))
        trimmed[-fade_n:] *= fade[:, None] if trimmed.ndim == 2 else fade
    return trimmed


# =============================================================================
# 2. C++ / FAUST FİZİKSEL MODELLEME DSP ÇEKİRDEĞİ VE CTYPES KÖPRÜSÜ
# =============================================================================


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


# =============================================================================
# 3. PEDALBOARD MASTER FX ZİNCİRİ
# =============================================================================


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
        self._rebuild_board()

    def set_samplerate(self, sr: int) -> None:
        """Örneklem hızı değiştiğinde filtre sınırlarını yeniden hesaplar."""
        new_sr = int(sr)
        if new_sr != self.sr:
            self.sr = new_sr
            self._rebuild_board()

    def update_params(self, new_params: dict[str, Any]) -> None:
        """Efekt parametrelerini günceller ve Pedalboard zincirini yeniden kurar."""
        self.params.update(new_params)
        self._rebuild_board()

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
    def _build_modulation_and_space(p: dict[str, Any]) -> list[Any]:
        """Chorus, Phaser, Delay ve Reverb efektlerini oluşturur."""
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
        if int(p.get("reverb_enable", 1)):
            wet_lvl = float(np.clip(p.get("reverb_wet_level", 24) / 100.0, 0.0, 1.0))
            dry_lvl = float(np.clip(p.get("reverb_dry_level", 92) / 100.0, 0.0, 1.0))
            if wet_lvl > 0.002 or dry_lvl < 0.999:
                plugins.append(pb.Reverb(
                    room_size=float(np.clip(p.get("reverb_room_size", 42) / 100.0, 0.0, 1.0)),
                    damping=float(np.clip(p.get("reverb_damping", 48) / 100.0, 0.0, 1.0)),
                    wet_level=wet_lvl, dry_level=dry_lvl,
                    width=float(np.clip(p.get("reverb_width", 100) / 100.0, 0.0, 1.0)),
                    freeze_mode=1.0 if int(p.get("reverb_freeze", 0)) else 0.0,
                ))
        return plugins

    @staticmethod
    def _build_master_output_stage(p: dict[str, Any]) -> list[Any]:
        """Çıkış kazancı, yumuşak kırpıcı (Soft Clipper) ve Master Limiter ekler."""
        plugins: list[Any] = []
        out_gain_db = float(np.clip(p.get("fx_output_gain_db", 0) / 10.0, -30.0, 24.0))
        if abs(out_gain_db) > 0.05:
            plugins.append(pb.Gain(gain_db=out_gain_db))
        if int(p.get("clip_enable", 1)):
            clip_db = float(np.clip(p.get("clip_threshold_db", -10) / 10.0, -18.0, 0.0))
            plugins.append(pb.Clipping(threshold_db=clip_db))
        if int(p.get("limiter_enable", 1)):
            lim_db = float(np.clip(p.get("limiter_threshold_db", -10) / 10.0, -24.0, 0.0))
            lim_rel = float(np.clip(p.get("limiter_release_ms", 60), 10.0, 1000.0))
            plugins.append(pb.Limiter(threshold_db=lim_db, release_ms=lim_rel))
        return plugins

    def _rebuild_board(self) -> None:
        if not HAS_PEDALBOARD:
            return
        p = self.params
        if not int(p.get("fx_master_enable", 1)):
            with self._lock:
                self.board = None
                self.drive_board = None
                self.drive_mix = 0.0
            return

        plugins = self._build_eq_plugins(p)
        drv_board, drv_mix = self._build_dynamics_and_drive(p, plugins)
        plugins.extend(self._build_modulation_and_space(p))
        plugins.extend(self._build_master_output_stage(p))

        new_board = pb.Pedalboard(plugins) if plugins else None
        with self._lock:
            self.board = new_board
            self.drive_board = drv_board
            self.drive_mix = drv_mix

    def process_stereo_inplace(self, mix_l: np.ndarray, mix_r: np.ndarray, reset: bool = False) -> None:
        """Sol ve sağ ses kanallarını efekt zincirinden geçirerek yerinde (in-place) günceller."""
        if not HAS_PEDALBOARD:
            return
        with self._lock:
            board = self.board
            drv_board = self.drive_board
            drv_mix = self.drive_mix

        if board is None and drv_board is None:
            return

        stereo = np.vstack((mix_l, mix_r)).astype(np.float32, copy=False)
        try:
            if drv_board is not None and drv_mix > 0.01:
                wet_drv = drv_board(stereo, self.sr, reset=reset)
                stereo = (1.0 - drv_mix) * stereo + drv_mix * wet_drv
            if board is not None:
                stereo = board(stereo, self.sr, reset=reset)
            mix_l[:] = stereo[0]
            mix_r[:] = stereo[1]
        except Exception as exc:
            logger.warn(f"Pedalboard DSP işleme hatası: {exc}")


# =============================================================================
# 4. FİZİKSEL PİYANO SENTEZLEYİCİ MOTORU (CustomSynthAudioDriver)
# =============================================================================


class CustomSynthAudioDriver:
    def __init__(self, prewarm: bool = True):
        self.sr = get_native_samplerate(None)
        self.blocksize = 1024
        self.stream = None
        self.active = False
        self.output_device = None
        self.mute_strings = False
        self.bypass_fx = False
        self.acoustic_params = DEFAULT_ACOUSTIC_PARAMS.copy()
        self.fx_rack = PedalboardMasterRack(self.sr)
        self.cmd_queue = deque()
        self.voices = []
        self.mech_voices = []
        self._smooth_poly_scale = None
        self.sustain_on = False
        self.sostenuto_on = False
        self.soft_on = False
        self.sustain_level = 0.0
        self.sostenuto_level = 0.0
        self.soft_level = 0.0
        self.recording_audio = False
        self.recorded_chunks = []
        self.sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
        self._cache_lock = threading.Lock()
        self.active_note_table = {}
        self._retired_buffers = deque(maxlen=4)
        self.string_cache = {}
        self.loop_points_cache = {}
        self.cache_version = 0
        self.cpp_lib = _get_or_compile_cpp_dsp()
        self._cpp_voice_array = (_CppVoiceState * 64)()
        self._lim_env_c = ctypes.c_float(0.0)
        self._lim_gain_smooth_c = ctypes.c_float(1.0)
        self._look_len = 64
        self._look_l = np.zeros(self._look_len, dtype=np.float32)
        self._look_r = np.zeros(self._look_len, dtype=np.float32)
        self._look_ptr_c = ctypes.c_int32(0)
        self._init_DSP_tables_and_reverb()
        if prewarm:
            threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _convolve_with_soundboard(self, sig: np.ndarray, wet: float = 0.55) -> np.ndarray:
        n = len(sig)
        if n == 0:
            return sig
        n_fft = int(2 ** np.ceil(np.log2(n + len(self.sb_ir_short))))
        S = np.fft.rfft(sig, n=n_fft)
        H = np.fft.rfft(self.sb_ir_short, n=n_fft)
        conv = np.fft.irfft(S * H, n=n_fft)[:n].astype(np.float32)
        rms_in = np.sqrt(np.mean(sig ** 2)) + 1e-8
        rms_conv = np.sqrt(np.mean(conv ** 2)) + 1e-8
        conv *= (rms_in / rms_conv)
        return ((1.0 - wet) * sig + wet * conv).astype(np.float32)

    @staticmethod
    def _modal_wood_resonator(exc: np.ndarray, sr: int, modes: list) -> np.ndarray:
        n = len(exc)
        t = np.arange(n, dtype=np.float32) / float(sr)
        out = np.zeros(n, dtype=np.float32)
        n_fft = int(2 ** np.ceil(np.log2(n * 2)))
        E = np.fft.rfft(exc, n=n_fft)
        for freq, bw, gain in modes:
            kern = (gain * np.sin(2.0 * np.pi * freq * t) * np.exp(-bw * t)).astype(np.float32)
            K = np.fft.rfft(kern, n=n_fft)
            out += np.fft.irfft(E * K, n=n_fft)[:n].astype(np.float32)
        return out

    def _init_DSP_tables_and_reverb(self):
        self.env_step = 32
        raw_len = int(self.sr * 4.5)
        self.string_len = (raw_len // self.env_step) * self.env_step
        self.t_uint32 = np.arange(self.string_len, dtype=np.uint32)
        dur_sec = self.string_len / float(self.sr)
        t_sec = np.linspace(0.0, dur_sec, self.string_len, endpoint=False, dtype=np.float32)
        if not hasattr(self, "sin_table") or self.sin_table is None:
            self.sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
        self.t_env = t_sec[::self.env_step].copy()
        self.env_len = len(self.t_env)

        rng = np.random.default_rng(104729)
        ir_dur = 0.18
        ir_len = int(self.sr * ir_dur)
        t_ir = np.linspace(0.0, ir_dur, ir_len, endpoint=False, dtype=np.float32)
        sb_ir = np.zeros(ir_len, dtype=np.float32)
        Lx, Ly, c_x, c_y, c_xy = 1.48, 1.12, 142.0, 48.0, 74.0
        mode_freqs = []
        for m in range(1, 13):
            for n in range(1, 10):
                geom_warp = 1.0 + 0.045 * np.sin(m * 1.3 + n * 0.7)
                f_mn = 0.5 * np.sqrt((c_x * (m / Lx) ** 2) ** 2 + 2.0 * (c_xy * (m / Lx) * (n / Ly)) ** 2 + (c_y * (n / Ly) ** 2) ** 2) * geom_warp
                if 52.0 <= f_mn <= 4200.0:
                    mode_freqs.append((f_mn, m, n))

        for f_mn, m, n in mode_freqs:
            decay_mn = 28.0 + 0.018 * (f_mn ** 1.15) + rng.uniform(-3.0, 5.0)
            bridge_coupling = (0.85 if (m % 2 == 1) else 0.42) / ((m * n) ** 0.55)
            phase_mn = rng.uniform(0.0, 2.0 * np.pi)
            sb_ir += (bridge_coupling * np.sin(2.0 * np.pi * f_mn * t_ir + phase_mn) * np.exp(-decay_mn * t_ir)).astype(np.float32)

        sb_ir /= (np.max(np.abs(sb_ir)) + 1e-8)
        direct_tap = np.zeros(ir_len, dtype=np.float32)
        direct_tap[0] = 1.0
        for tap_ms, tap_gain in ((0.42, -0.28), (1.15, 0.22), (2.10, -0.15), (3.35, 0.11)):
            direct_tap[min(ir_len - 1, int(self.sr * (tap_ms * 0.001)))] += tap_gain

        self.fft_len = int(2 ** np.ceil(np.log2(self.string_len + ir_len)))
        composite_ir = (direct_tap * 0.74 + sb_ir * 0.26).astype(np.float32)
        self.sb_ir_short = composite_ir
        sb_H = np.fft.rfft(composite_ir, n=self.fft_len)
        sb_H /= (np.sqrt(np.mean(np.abs(sb_H) ** 2)) + 1e-8)
        self.soundboard_ir_fft = sb_H.astype(np.complex64)
        self.bridge_freqs_grid = np.fft.rfftfreq(self.fft_len, d=1.0 / self.sr).astype(np.float32)
        self.bridge_admittance_curve = (np.abs(sb_H) ** 1.35).astype(np.float32)

        knock_len = int(self.sr * 0.038)
        tk = np.linspace(0.0, 0.038, knock_len, endpoint=False, dtype=np.float32)
        exc_knock = rng.standard_normal(knock_len).astype(np.float32) * np.exp(-tk * 520.0)
        exc_knock[0] += 1.6
        wood_knock = self._modal_wood_resonator(
            exc_knock, self.sr,
            [(78.0, 115.0, 0.65), (146.0, 160.0, 0.75), (275.0, 210.0, 0.55), (510.0, 310.0, 0.35), (860.0, 450.0, 0.18)]
        )
        wood_knock /= (np.max(np.abs(wood_knock)) + 1e-8)
        self.soundboard_knock = (wood_knock * 0.72).astype(np.float32)

        self.mech_key_down_bank = []
        kd_len = int(self.sr * 0.032)
        t_kd = np.linspace(0.0, 0.032, kd_len, endpoint=False, dtype=np.float32)
        lp_kernel = np.hanning(45).astype(np.float32)
        lp_kernel /= np.sum(lp_kernel)

        for v_idx in range(4):
            # Beyaz gurultu cizirtisi yerine puruzsuz kece yatak (keybed) darbesi + hafif escapement tiklamasi
            sub_thud = (t_kd / 0.0016) * np.exp(1.0 - t_kd / 0.0016) * np.exp(-t_kd * (340.0 + v_idx * 18.0))
            velvet_tex = np.convolve(rng.standard_normal(kd_len).astype(np.float32), lp_kernel, mode="same")
            felt_imp = sub_thud * (0.88 + 0.12 * velvet_tex)
            t_esc = np.maximum(0.0, t_kd - (0.0022 + v_idx * 0.00025))
            esc_imp = (t_esc / 0.0004) * np.exp(1.0 - t_esc / 0.0004) * np.exp(-t_esc * 1100.0) * (t_kd >= 0.0022)
            modes_kd = [
                (48.0 + v_idx * 1.5, 135.0, 0.85),
                (96.0 + v_idx * 3.0, 190.0, 0.55),
                (185.0 + v_idx * 6.0, 280.0, 0.22)
            ]
            kd_wave = self._modal_wood_resonator((felt_imp + esc_imp * 0.24).astype(np.float32), self.sr, modes_kd)
            kd_wave = self._convolve_with_soundboard(kd_wave, wet=0.35)
            kd_wave /= (np.max(np.abs(kd_wave)) + 1e-8)
            kd_wave *= np.linspace(1.0, 0.0, kd_len, dtype=np.float32) ** 0.5
            self.mech_key_down_bank.append((kd_wave * 0.19).astype(np.float32))

        ku_len = int(self.sr * 0.045)
        t_ku = np.linspace(0.0, 0.045, ku_len, endpoint=False, dtype=np.float32)
        rail_env = (t_ku / 0.0028) * np.exp(1.0 - t_ku / 0.0028) * np.exp(-t_ku * 240.0)
        backrail_wave = self._modal_wood_resonator(rail_env.astype(np.float32), self.sr, [(46.0, 130.0, 0.80), (92.0, 210.0, 0.40)])
        self.mech_key_up_backrail = self._convolve_with_soundboard(backrail_wave, wet=0.32)
        self.mech_key_up_backrail /= (np.max(np.abs(self.mech_key_up_backrail)) + 1e-8)
        self.mech_key_up_backrail *= 0.14

        dmp_env = (t_ku / 0.0032) * np.exp(1.0 - t_ku / 0.0032) * np.exp(-t_ku * 180.0)
        damper_wave = self._modal_wood_resonator(dmp_env.astype(np.float32), self.sr, [(68.0, 140.0, 0.70), (136.0, 210.0, 0.32)])
        self.mech_key_up_damper = self._convolve_with_soundboard(damper_wave, wet=0.42)
        self.mech_key_up_damper /= (np.max(np.abs(self.mech_key_up_damper)) + 1e-8)
        self.mech_key_up_damper *= 0.16

        pd_len = int(self.sr * 0.14)
        t_pd = np.linspace(0.0, 0.14, pd_len, endpoint=False, dtype=np.float32)
        pd_env = (t_pd / 0.0040) * np.exp(1.0 - t_pd / 0.0040) * np.exp(-t_pd * 85.0)
        pd_wave = self._modal_wood_resonator(pd_env.astype(np.float32), self.sr, [(42.0, 80.0, 0.90), (84.0, 125.0, 0.45)])
        self.mech_pedal_down_thud = self._convolve_with_soundboard(pd_wave, wet=0.45)
        self.mech_pedal_down_thud /= (np.max(np.abs(self.mech_pedal_down_thud)) + 1e-8)
        self.mech_pedal_down_thud *= 0.22

        hw_len = int(self.sr * 0.26)
        t_hw = np.linspace(0.0, 0.26, hw_len, endpoint=False, dtype=np.float32)
        felt_lift = (t_hw / 0.012) * np.exp(1.0 - t_hw / 0.012) * np.exp(-t_hw * 28.0)
        self.mech_pedal_harp_wash = self._convolve_with_soundboard(
            self._modal_wood_resonator(felt_lift.astype(np.float32), self.sr, [(65.0, 55.0, 0.55), (130.0, 75.0, 0.35)]),
            wet=0.55
        )
        self.mech_pedal_harp_wash /= (np.max(np.abs(self.mech_pedal_harp_wash)) + 1e-8)
        self.mech_pedal_harp_wash *= 0.090

        pu_len = int(self.sr * 0.12)
        t_pu = np.linspace(0.0, 0.12, pu_len, endpoint=False, dtype=np.float32)
        pu_env = (t_pu / 0.0035) * np.exp(1.0 - t_pu / 0.0035) * np.exp(-t_pu * 105.0)
        pu_wave = self._modal_wood_resonator(pu_env.astype(np.float32), self.sr, [(48.0, 90.0, 0.80), (96.0, 140.0, 0.40)])
        self.mech_pedal_up_thud = self._convolve_with_soundboard(pu_wave, wet=0.42)
        self.mech_pedal_up_thud /= (np.max(np.abs(self.mech_pedal_up_thud)) + 1e-8)
        self.mech_pedal_up_thud *= 0.19

        uc_len = int(self.sr * 0.080)
        t_uc = np.linspace(0.0, 0.080, uc_len, endpoint=False, dtype=np.float32)
        uc_env = (t_uc / 0.0038) * np.exp(1.0 - t_uc / 0.0038) * np.exp(-t_uc * 145.0)
        self.mech_unacorda_shift = self._convolve_with_soundboard(
            self._modal_wood_resonator(uc_env.astype(np.float32), self.sr, [(58.0, 115.0, 0.70), (124.0, 185.0, 0.30)]), wet=0.38
        )
        self.mech_unacorda_shift /= (np.max(np.abs(self.mech_unacorda_shift)) + 1e-8)
        self.mech_unacorda_shift *= 0.16

        so_len = int(self.sr * 0.055)
        t_so = np.linspace(0.0, 0.055, so_len, endpoint=False, dtype=np.float32)
        so_env = (t_so / 0.0018) * np.exp(1.0 - t_so / 0.0018) * np.exp(-t_so * 230.0)
        self.mech_sostenuto_click = self._convolve_with_soundboard(
            self._modal_wood_resonator(so_env.astype(np.float32), self.sr, [(78.0, 155.0, 0.65), (165.0, 240.0, 0.25)]), wet=0.38
        )
        self.mech_sostenuto_click /= (np.max(np.abs(self.mech_sostenuto_click)) + 1e-8)
        self.mech_sostenuto_click *= 0.15

        self._mech_round_robin = 0

        symp_freqs = [65.41, 98.00, 146.83, 220.00, 329.63, 493.88]
        self.symp_delays = [max(32, int(round(self.sr / f))) for f in symp_freqs]
        self.symp_buffers = [np.zeros(d, dtype=np.float32) for d in self.symp_delays]
        self._symp_lens_c = (ctypes.c_int32 * 6)(*self.symp_delays)
        self._symp_ptrs_c = (ctypes.c_int32 * 6)(0, 0, 0, 0, 0, 0)
        self._symp_lp_c = np.zeros(6, dtype=np.float32)
        self._symp_dc_in_c = np.zeros(6, dtype=np.float32)
        self._symp_dc_out_c = np.zeros(6, dtype=np.float32)

        scale = self.sr / 48000.0
        self.rev_delays = [max(self.blocksize + 128, int(d * scale)) for d in [1499, 2111, 2897, 3761]]
        self.rev_buffers = [np.zeros(d, dtype=np.float32) for d in self.rev_delays]
        self.rev_ptrs = [0, 0, 0, 0]
        self._rev_ptrs_c = (ctypes.c_int32 * 4)(0, 0, 0, 0)
        self.rev_lp_hist = [np.zeros(2, dtype=np.float32) for _ in range(4)]
        self._rev_lp_flat = np.zeros(8, dtype=np.float32)
        self._look_l = np.zeros(self._look_len, dtype=np.float32)
        self._look_r = np.zeros(self._look_len, dtype=np.float32)
        self._look_ptr_c = ctypes.c_int32(0)
        self._lim_env_c = ctypes.c_float(0.0)
        self._lim_gain_smooth_c = ctypes.c_float(1.0)

    def _spawn_mech_voice(self, buf: np.ndarray, gain_l: float, gain_r: float, stop_on_pedal_up: bool = False):
        if abs(gain_l) <= 0.0001 and abs(gain_r) <= 0.0001:
            return
        if len(self.mech_voices) >= 24:
            self.mech_voices.pop(0)
        self.mech_voices.append({
            "buf": buf, "pos": 0, "gain_l": float(gain_l), "gain_r": float(gain_r),
            "env": 1.0, "releasing": False, "stop_on_pedal_up": stop_on_pedal_up
        })

    def update_fx_params(self, fx_p: dict):
        if hasattr(self, "fx_rack") and self.fx_rack is not None:
            self.fx_rack.update_params(fx_p)

    REALTIME_ONLY_PARAMS = {
        "stereo_width", "stereo_perspective", "bass_mono_focus",
        "pan_curve_tilt", "mech_stereo_link", "master_gain",
        "sustain_decay", "release_ms",
        "mech_key_down", "mech_key_up", "mech_damper",
        "mech_pedal", "mech_unacorda", "mech_sostenuto"
    }

    def _get_signed_stereo_width(self) -> float:
        p = self.acoustic_params
        width = float(np.clip(p.get("stereo_width", 75) / 100.0, 0.0, 1.5))
        dir_sign = -1.0 if int(p.get("stereo_perspective", 0)) == 1 else 1.0
        return float(width * dir_sign)

    def _compute_note_stereo_pan(self, note: int, is_mech: bool = False) -> tuple:
        p = self.acoustic_params
        width = float(np.clip(p.get("stereo_width", 75) / 100.0, 0.0, 1.5))
        dir_sign = -1.0 if int(p.get("stereo_perspective", 0)) == 1 else 1.0

        key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
        bipolar = 2.0 * key_pos - 1.0  # A0 -> -1.0 (Bas), C8 -> +1.0 (Tiz)
        bridge_pos = 0.72 * bipolar + 0.28 * float(np.tanh(1.65 * bipolar))

        if is_mech:
            mech_link = float(np.clip(p.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
            effective_width = width * mech_link
        else:
            bass_focus = float(np.clip(p.get("bass_mono_focus", 30) / 100.0, 0.0, 1.0))
            low_bass_weight = float(np.clip((45.0 - note) / 24.0, 0.0, 1.0)) ** 1.3
            effective_width = width * (1.0 - 0.55 * bass_focus * low_bass_weight)

        tilt_shift = float(np.clip(p.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.45
        pan_pos = float(np.clip(bridge_pos * (effective_width * 0.68) * dir_sign + tilt_shift, -0.88, 0.88))

        # Sabit Güç (Constant-Power Sin/Cos) Pan Yasası (Merkezde L=R=0.58, L^2+R^2=0.6728)
        angle = (pan_pos + 1.0) * (np.pi * 0.25)
        norm_energy = 0.820243866
        return float(norm_energy * np.cos(angle)), float(norm_energy * np.sin(angle))

    def _compute_pedal_stereo_pan(self, cc: int) -> tuple:
        p = self.acoustic_params
        width = float(np.clip(p.get("stereo_width", 75) / 100.0, 0.0, 1.5))
        mech_link = float(np.clip(p.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
        dir_sign = -1.0 if int(p.get("stereo_perspective", 0)) == 1 else 1.0
        tilt_shift = float(np.clip(p.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.35

        # 67: Sol (Una Corda), 66: Orta (Sostenuto), 64: Sağ (Sustain)
        base_pedal_pos = -0.32 if cc == 67 else (0.32 if cc == 64 else 0.0)
        pan_pos = float(np.clip(base_pedal_pos * width * mech_link * dir_sign + tilt_shift, -0.90, 0.90))
        angle = (pan_pos + 1.0) * (np.pi * 0.25)
        return float(0.88 * np.cos(angle)), float(0.88 * np.sin(angle))

    def refresh_active_voices_stereo_pan(self):
        for v in list(self.voices):
            l_p, r_p = self._compute_note_stereo_pan(int(v.get("note", 60)), is_mech=False)
            v["l_pan"] = l_p
            v["r_pan"] = r_p

    def update_params(self, acoustic_p: dict):
        changed_keys = {
            k for k, val in acoustic_p.items()
            if self.acoustic_params.get(k) != val
        }
        self.acoustic_params.update(acoustic_p)
        self.refresh_active_voices_stereo_pan()
        if "reverb_room" in acoustic_p and hasattr(self, "fx_rack") and self.fx_rack is not None:
            rv = int(acoustic_p.get("reverb_room", 42))
            self.fx_rack.params["reverb_room_size"] = int(np.clip(rv, 0, 100))
            self.fx_rack.params["reverb_wet_level"] = int(np.clip(rv * 0.55, 0, 100))
            self.fx_rack._rebuild_board()
        if changed_keys and changed_keys.issubset(self.REALTIME_ONLY_PARAMS):
            return
        self.cache_version += 1
        threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _prewarm_cache_worker(self, target_ver: int):
        # UI donmasını önlemek için öncelikle en sık kullanılan orta oktavları (C3 - C6) önbelleğe al,
        # aralarda zaman bırakarak Qt olay döngüsünün nefes almasını sağla.
        order = list(range(55, 75)) + list(range(48, 55)) + list(range(75, 85))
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

    def prewarm_notes(self, notes_iterable):
        ver = self.cache_version
        missing = [n for n in sorted(set(notes_iterable)) if 21 <= n <= 108 and n not in self.active_note_table]
        if missing:
            threading.Thread(
                target=lambda: [self.get_or_synthesize_string(n, target_ver=ver) for n in missing],
                daemon=True
            ).start()

    def get_or_synthesize_string(self, note: int, target_ver: int = None):
        ver = self.cache_version if target_ver is None else target_ver
        key = (ver, note)
        cached = self.string_cache.get(key)
        if cached is not None:
            return cached

        p = self.acoustic_params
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
        stretch_cents = (1.4 * norm_key + 9.0 * (norm_key ** 3)) * (0.40 + 0.65 * float(np.clip(inharm_raw, -3.0, 4.0))) * treble_stretch_tame
        stretch = 2.0 ** (float(np.clip(stretch_cents, -120.0, 150.0)) / 1200.0)

        B_raw = (0.000055 * np.exp((note - 60.0) / 18.5) + 0.000160 * np.exp((38.0 - note) / 11.5)) * (1.0 + 0.12 * np.tanh((note - 40.5) * 1.2))
        treble_B_boost = 1.0 + 1.15 * (high_t_ness ** 1.80)
        B = float(np.clip(B_raw * max(0.0, 0.30 + 0.85 * inharm_raw) * treble_B_boost, 0.0, 0.0085))
        f0 = 440.0 * (2.0 ** ((note - 69.0) / 12.0)) * stretch

        nyquist_limit = self.sr * 0.45
        max_partials = int(max(10, round(72 * ((1.0 - 0.52 * high_t_ness) ** 1.15))))
        k_arr = np.arange(1, min(max_partials, int(nyquist_limit / f0)) + 1, dtype=np.float32)
        fk_arr = k_arr * f0 * np.sqrt(1.0 + B * (k_arr * k_arr - 1.0))
        valid_mask = fk_arr < nyquist_limit
        k_arr, fk_arr = k_arr[valid_mask], fk_arr[valid_mask]
        num_partials = len(k_arr)
        if num_partials == 0:
            z = np.zeros(self.string_len, dtype=np.float32)
            return z, z

        strike_ratio = float(np.clip((0.06 + 0.18 * strike_pos_param) * (1.0 - 0.25 * key_pos), 0.01, 0.45))
        contact_width = (0.014 + 0.022 * (high_t_ness ** 1.15)) / max(0.25, 0.55 + 0.45 * bright_pos)

        # ÇİFT HIZLI SPEKTRAL UYARMA (SOFT/HARD EXCITATION):
        # 1. Yumuşak tuşe (pp): Tokmak keçesi serbesttir; geniş temas alanı, sinc süzgeci yüksek harmonikleri doğal biçimde yutar.
        # 2. Sert darbe (ff): Keçe aşırı sıkışır; dar temas alanı, sinc süzgeci tepe harmoniklere kadar açıktır.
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
        even_odd_weight = np.exp(np.clip((even_harm_param - 0.55) * (1.10 * is_even - 0.65 * is_odd_overtone) - 0.18 * high_t_ness * is_odd_overtone, -2.5, 2.0))

        fc_base = f0 * (2.2 + 10.5 * np.exp(-(note - 21.0) / 32.0) + 0.85 * high_t_ness)
        warmth_scale = float(np.exp(np.clip(warmth_raw * 0.45, -1.5, 1.8)))
        spec_soft = 1.0 / ((1.0 + (fk_arr / (fc_base * 0.62 * warmth_scale)) ** 2.0) ** float(np.clip(1.25 + 0.45 * high_t_ness - 0.30 * timbre_tilt, 0.35, 4.0)))
        spec_hard = 1.0 / ((1.0 + (fk_arr / (fc_base * max(0.25, 1.85 + 2.35 * bright_pos) * (1.0 - 0.12 * high_t_ness))) ** 2.0) ** float(np.clip(0.78 + 0.14 * high_t_ness - 0.25 * timbre_tilt, 0.25, 3.5)))

        sub_shape = 1.45 * np.exp(-((k_arr - 2.6) / 1.8) ** 2) - 0.28 * (k_arr == 1)
        mid_shape = 0.65 * np.exp(-((k_arr - 2.0) / 1.6) ** 2)
        treb_shape = 0.55 * (1.25 * treble_bell + 0.65 * treble_raw) * np.exp(-((k_arr - 1.0) / 2.2) ** 2) + 0.25 * warmth_raw * (k_arr <= 2)

        exponent_boost = (
            bass_ness * sub_raw * sub_shape
            + mid_ness * warmth_raw * mid_shape
            + t_ness * treb_shape
        )
        modal_boost = np.exp(np.clip(exponent_boost * 0.65, -2.8, 2.6)) * even_odd_weight

        tilt_shift = float(np.clip((0.50 - timbre_tilt) * 0.65, -1.2, 1.8))
        rolloff_body = max(0.18, 0.52 + 0.44 * (high_t_ness ** 1.15) + tilt_shift)
        rolloff_bright = max(0.12, 0.34 + 0.18 * (high_t_ness ** 1.15) + tilt_shift * 0.85)

        # 1. Temel Darbe Tablosu (pp - Yumuşak Tuşe): Kadife, yuvarlak gövde, hızlı üst harmonik düşüşü
        amp_body_k = strike_filter_soft * spec_soft * modal_boost / (k_arr ** rolloff_body)
        # 2. Temel Darbe Tablosu (ff - Sert Darbe): Zengin yüksek harmonikler, güçlü akustik ışıltı ve vuruş
        amp_bright_k = strike_filter_hard * spec_hard * max(0.35, 0.70 + 0.60 * bright_raw) * modal_boost / (k_arr ** rolloff_bright)

        is_unlooped_treble = (note >= 88)
        if is_unlooped_treble:
            loop_start = self.string_len - self.env_step * 4
            loop_end = self.string_len
        else:
            loop_start = (int(self.sr * 2.35) // self.env_step) * self.env_step
            loop_len = max(self.env_step * 16, int(round(max(1, int(round(1.90 * f0))) * (self.sr / f0))))
            if loop_len > self.string_len - loop_start - int(self.sr * 0.18):
                loop_len = max(self.env_step * 8, ((self.string_len - loop_start - int(self.sr * 0.18)) // self.env_step) * self.env_step)
            loop_end = loop_start + loop_len
        self.loop_points_cache[key] = (loop_start, loop_end)

        if is_unlooped_treble:
            t_decay = self.t_env[None, :]
        else:
            t_decay = np.where(self.t_env < 2.15, self.t_env, 2.15 + 0.45 * np.tanh((self.t_env - 2.15) / 0.45)).astype(np.float32)[None, :]

        treble_harm_damping = 1.0 + high_t_ness * float(np.clip(0.38 - 0.12 * timbre_tilt, 0.12, 1.6)) * ((k_arr - 1.0) ** 1.30)
        gamma_vertical = (
            (0.055 + 0.55 * np.exp(min(note - 60.0, 26.0) / 23.0))
            + (0.00028 + 0.00022 * float(np.clip(1.0 - bright_raw, 0.0, 2.5))) * fk_arr * treble_harm_damping
            + (2.4e-8 + 2.2e-8 * min(1.0, B * 400.0)) * (fk_arr ** 2)
            + (0.35 - 0.10 * high_t_ness) * np.interp(fk_arr, self.bridge_freqs_grid, self.bridge_admittance_curve) * ((f0 / 260.0) ** 0.48)
        )

        rng_note = np.random.default_rng(1000 + note * 37)
        ds_scale = max(0.28, 1.0 - 0.45 * high_t_ness)
        ds = max(0.0, 0.16 + 0.40 * inharm_raw) * (f0 ** 0.56) * 0.0080 * ds_scale
        mds = (max(0.22, 1.0 - 0.32 * high_t_ness) / (1.0 + 0.18 * ((k_arr - 1.0) ** 1.35)))[:, None]

        if note < 29:
            beating_matrix = 1.0 - mds * 0.14 * (1.0 - np.cos(2.0 * np.pi * np.minimum(1.5, (0.03 + 0.045 * inharm_pos) * k_arr)[:, None] * t_decay))
        elif note < 40:
            fk_diff = 1.35 * np.tanh((k_arr * (f0 + ds * rng_note.uniform(0.75, 1.20)) * np.sqrt(1.0 + (B + B * rng_note.uniform(-0.015, 0.015) * inharm_pos) * (k_arr ** 2 - 1.0)) - fk_arr) / 1.35)
            beating_matrix = 1.0 - mds * 0.18 * (1.0 - np.cos(2.0 * np.pi * fk_diff[:, None] * t_decay + rng_note.uniform(-0.20, 0.20, size=(num_partials, 1)).astype(np.float32)))
        else:
            max_beat_hz = max(0.45, (1.65 + 0.35 * min(3.0, inharm_pos)) * (1.0 - 0.35 * high_t_ness))
            fk_diff1 = max_beat_hz * np.tanh((k_arr * (f0 + ds * rng_note.uniform(0.65, 1.15)) * np.sqrt(1.0 + (B + B * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0)) - fk_arr) / max_beat_hz)
            fk_diff2 = max_beat_hz * np.tanh((k_arr * (f0 - ds * rng_note.uniform(0.70, 1.20)) * np.sqrt(1.0 + (B + B * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0)) - fk_arr) / max_beat_hz)
            beating_matrix = 1.0 - mds * (
                0.14 * (1.0 - np.cos(2.0 * np.pi * fk_diff1[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
                + 0.12 * (1.0 - np.cos(2.0 * np.pi * fk_diff2[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
            )

        horiz_share = np.clip((0.32 + 0.18 * high_t_ness + 0.50 / (1.0 + np.exp((note - 48.0) / 8.5))) * np.exp(-((k_arr - 1.0) / 6.5) ** 1.45), 0.04, 0.78)[:, None]
        two_stage_decay = (
            (1.0 - horiz_share) * np.exp(-gamma_vertical[:, None] * t_decay) * beating_matrix
            + horiz_share * np.exp(-(gamma_vertical[:, None] * 0.16 + 0.028 + 0.00055 * fk_arr[:, None] + 1.1e-7 * (fk_arr[:, None] ** 2)) * t_decay)
        ).astype(np.float32)

        body_wave = np.zeros(self.string_len, dtype=np.float32)
        bright_wave = np.zeros(self.string_len, dtype=np.float32)
        body_2d = body_wave.reshape(self.env_len, self.env_step)
        bright_2d = bright_wave.reshape(self.env_len, self.env_step)

        fp_scale = (65536.0 * 65536.0) / self.sr
        glide_phase_offset = ((0.0018 * np.exp(-(65.0 - min(65, note)) / 22.0) * fp_scale * f0) * (1.0 - np.exp(-np.arange(self.string_len, dtype=np.float32) / (self.sr * 0.022)))).astype(np.uint32)

        if not is_unlooped_treble:
            t_tail_u32 = np.arange(self.string_len - loop_start, dtype=np.uint32)
            loop_len = loop_end - loop_start

        for idx_k in range(num_partials):
            k_val = int(k_arr[idx_k])
            phase_acc = self.t_uint32 * np.uint32(int(round(float(fk_arr[idx_k]) * fp_scale)) & 0xFFFFFFFF) + np.uint32(int((k_val * 0.618033988749895 * 65536.0) * 65536.0) & 0xFFFFFFFF) + glide_phase_offset * np.uint32(k_val)
            if not is_unlooped_treble:
                phase_acc[loop_start:] = phase_acc[loop_start] + t_tail_u32 * np.uint32(int(round((max(1, int(round(float(fk_arr[idx_k]) * (loop_len / float(self.sr))))) * 65536.0 * 65536.0) / float(loop_len))) & 0xFFFFFFFF)
            carrier_2d = self.sin_table[(phase_acc >> np.uint32(16)) & np.uint32(0xFFFF)].reshape(self.env_len, self.env_step)
            body_2d += carrier_2d * (two_stage_decay[idx_k] * amp_body_k[idx_k])[:, None]
            bright_2d += carrier_2d * (two_stage_decay[idx_k] * amp_bright_k[idx_k])[:, None]

        if note < 66:
            f_long_0 = f0 * (4.35 + 1.85 * np.exp(-(note - 21.0) / 28.0))
            long_strength = (0.040 + 0.055 * float(np.clip(bright_pos, 0.0, 2.5))) * np.clip((66.0 - note) / 40.0, 0.0, 1.0)
            for m_long in range(1, 5):
                f_lm = m_long * f_long_0 * np.sqrt(1.0 + 0.00012 * (m_long ** 2 - 1.0))
                if f_lm >= nyquist_limit:
                    break
                lut_l = ((self.t_uint32 * np.uint32(int(round(f_lm * fp_scale)) & 0xFFFFFFFF) + np.uint32((m_long * 987654321) & 0xFFFFFFFF)) >> np.uint32(16)) & np.uint32(0xFFFF)
                long_2d = self.sin_table[lut_l].reshape(self.env_len, self.env_step) * (np.exp(-(14.5 + 0.0085 * f_lm) * self.t_env) * (long_strength / (m_long ** 0.90))).astype(np.float32)[:, None]
                bright_2d += long_2d * 1.15
                body_2d += long_2d * 0.04

        conv_b = np.fft.irfft(np.fft.rfft(body_wave, n=self.fft_len) * self.soundboard_ir_fft, n=self.fft_len)[:self.string_len].astype(np.float32)
        conv_br = np.fft.irfft(np.fft.rfft(bright_wave, n=self.fft_len) * self.soundboard_ir_fft, n=self.fft_len)[:self.string_len].astype(np.float32)
        direct_mix = float(np.clip(0.10 * high_t_ness + 0.08 * (high_t_ness ** 1.4), 0.0, 0.20))
        body_wave = ((1.0 - direct_mix) * conv_b + direct_mix * body_wave).astype(np.float32)
        bright_wave = ((1.0 - direct_mix) * conv_br + direct_mix * bright_wave).astype(np.float32)

        if atk_ms >= 0:
            atk_samples_soft = max(12, int(self.sr * (max(0.8, atk_ms * 1.10 * (1.0 - 0.45 * high_t_ness)) / 1000.0)))
            atk_ramp_soft = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_soft, dtype=np.float32)))).astype(np.float32)
            body_wave[:atk_samples_soft] *= atk_ramp_soft

            atk_samples_hard = max(6, int(self.sr * (max(0.3, atk_ms * 0.45 * (1.0 - 0.55 * high_t_ness)) / 1000.0)))
            atk_ramp_hard = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_hard, dtype=np.float32)))).astype(np.float32)
            bright_wave[:atk_samples_hard] *= atk_ramp_hard
        else:
            micro_s = max(8, int(self.sr * 0.0005))
            micro_r = np.linspace(0.0, 1.0, micro_s, dtype=np.float32)
            body_wave[:micro_s] *= micro_r
            bright_wave[:micro_s] *= micro_r
            punch_len = min(self.string_len, int(self.sr * 0.015))
            punch_env = 1.0 + min(2.2, abs(atk_ms) / 40.0) * np.exp(-np.linspace(0.0, 4.0, punch_len, dtype=np.float32))
            bright_wave[:punch_len] *= punch_env

        if not is_unlooped_treble:
            loop_len = loop_end - loop_start
            xfade_len = min(int(self.sr * 0.10), loop_len // 4)
            if xfade_len > 16:
                w_fade = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xfade_len, dtype=np.float32)))).astype(np.float32)
                body_wave[loop_end - xfade_len:loop_end] = (body_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + body_wave[loop_start - xfade_len:loop_start] * w_fade)
                bright_wave[loop_end - xfade_len:loop_end] = (bright_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + bright_wave[loop_start - xfade_len:loop_start] * w_fade)
        else:
            fade_out_len = int(self.sr * 0.08)
            fade_out = np.linspace(1.0, 0.0, fade_out_len, dtype=np.float32)
            body_wave[-fade_out_len:] *= fade_out
            bright_wave[-fade_out_len:] *= fade_out

        if abs(hammer_raw) > 0.005:
            w_dur = 0.028
            w_len = min(self.string_len, int(self.sr * w_dur))
            tw = np.linspace(0.0, w_dur, w_len, endpoint=False, dtype=np.float32)

            # Stulov keçesi: pp için yumuşak geniş darbe, ff için sıkışmış keskin darbe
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

            wood_thump_soft = self._modal_wood_resonator(felt_pulse_soft.astype(np.float32), self.sr, bridge_modes_soft)
            wood_thump_soft = self._convolve_with_soundboard(wood_thump_soft, wet=0.55)
            wood_thump_soft /= (np.max(np.abs(wood_thump_soft)) + 1e-8)

            wood_thump_hard = self._modal_wood_resonator(felt_pulse_hard.astype(np.float32), self.sr, bridge_modes_hard)
            wood_thump_hard = self._convolve_with_soundboard(wood_thump_hard, wet=max(0.38, 0.50 - 0.10 * high_t_ness))
            wood_thump_hard /= (np.max(np.abs(wood_thump_hard)) + 1e-8)

            ramp_in = min(24, w_len // 4)
            r_in = np.linspace(0.0, 1.0, ramp_in, dtype=np.float32)
            wood_thump_soft[:ramp_in] *= r_in
            wood_thump_soft *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.8
            wood_thump_hard[:ramp_in] *= r_in
            wood_thump_hard *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.6

            h_eff = 1.8 * np.tanh(hammer_raw / 1.8)
            thump_gain_base = h_eff * (0.16 + 0.14 * (1.0 - 0.4 * high_t_ness)) * float(np.clip(0.80 + 0.20 * warmth_raw, 0.35, 1.4))

            # pp için çok yumuşak kadife gövde darbesi, ff için perküsyif tokmak vuruşu (baslarda daha net atak)
            bass_attack_boost = 1.0 + 0.40 * max(0.0, (48.0 - note) / 27.0)
            body_wave[:w_len] += wood_thump_soft * (thump_gain_base * 0.20)
            bright_wave[:w_len] += wood_thump_hard * (thump_gain_base * 1.15 * bass_attack_boost)

        # Tablo başına bağımsız akustik kalibrasyon (tizlerde notalar arası sustain eşitlemesi dahil)
        if high_t_ness > 0.0:
            s0, s1 = int(self.sr * 0.015), min(self.string_len, int(self.sr * 0.18))
            rms_b = float(np.sqrt(np.mean(body_wave[s0:s1] ** 2))) + 1e-6
            rms_br = float(np.sqrt(np.mean(bright_wave[s0:s1] ** 2))) + 1e-6
            pk_b = float(np.max(np.abs(body_wave))) + 1e-6
            pk_br = float(np.max(np.abs(bright_wave))) + 1e-6
            target_rms = 0.32
            gain_b = min(1.05 / pk_b, (1.0 - high_t_ness) * (1.0 / pk_b) + high_t_ness * (target_rms / rms_b))
            gain_br = min(1.10 / pk_br, (1.0 - high_t_ness) * (1.0 / pk_br) + high_t_ness * (target_rms / rms_br))
            body_wave *= gain_b
            bright_wave *= gain_br
        else:
            norm_b = max(0.05, float(np.max(np.abs(body_wave))))
            norm_br = max(0.05, float(np.max(np.abs(bright_wave))))
            body_wave /= norm_b
            bright_wave /= norm_br

        pk_all = float(max(np.max(np.abs(body_wave)), np.max(np.abs(bright_wave))))
        if pk_all > 1.2:
            body_wave /= pk_all
            bright_wave /= pk_all

        body_wave = np.ascontiguousarray(body_wave, dtype=np.float32)
        bright_wave = np.ascontiguousarray(bright_wave, dtype=np.float32)
        pair = (body_wave, bright_wave)
        self.string_cache[key] = pair
        self.active_note_table[note] = (body_wave, bright_wave, loop_start, loop_end)
        return pair

    def start(self, device=None):
        if device is not None:
            self.output_device = device
        if self.stream is not None:
            self.stop()
        new_sr = get_native_samplerate(self.output_device)
        if new_sr != self.sr:
            self.sr = new_sr
            if hasattr(self, "fx_rack") and self.fx_rack is not None:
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
                channels=2, dtype='float32', blocksize=self.blocksize, latency='low', callback=self._audio_callback
            )
            self.stream.start()
            self.active = True
            engine_tag = "Faust/C++ v5 True-Lookahead" if self.cpp_lib is not None else "NumPy Vector"
            logger.info(f"Fiziksel Piyano Motoru [{engine_tag}] başlatıldı ({self.sr} Hz, Block: {self.blocksize}).")
            return True
        except Exception as e:
            logger.error(f"Sürücü başlatılamadı: {e}")
            self.stream = None
            self.active = False
            return False

    def stop(self):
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

    def panic_all_notes_off(self):
        self.cmd_queue.append(("panic",))

    def note_on(self, note: int, vel: int):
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

    def note_off(self, note: int):
        self.cmd_queue.append(("note_off", note))

    def set_cc(self, cc: int, val: int):
        self.cmd_queue.append(("cc", cc, val))

    def _process_commands(self):
        p = self.acoustic_params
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

        while self.cmd_queue:
            try:
                cmd = self.cmd_queue.popleft()
            except IndexError:
                break
            if cmd[0] == "note_on":
                _, note, vel, body_arr, bright_arr, loop_start, loop_end = cmd
                vel_norm = float(np.clip(vel / 127.0, 0.01, 1.0))
                amp = (vel_norm ** 1.32)
                if note <= 36:
                    amp *= float(np.clip(1.0 + ((37 - note) / 16.0) * (0.75 * sub_boost), 0.10, 3.0))
                elif note <= 52:
                    amp *= float(np.clip(1.0 + ((53 - note) / 16.0) * (0.35 * warmth) + 0.18, 0.15, 2.8))
                elif note <= 64:
                    # Orta bölge (F3-E4) ses çukurunu kapatan pürüzsüz gövde dengesi
                    amp *= float(np.clip(1.26 + 0.14 * warmth, 0.20, 2.8))
                else:
                    t_ness = (note - 64.0) / 44.0
                    amp *= float(np.clip(1.20 + t_ness * (0.28 + 0.38 * treble_boost), 0.10, 3.0))

                pan = (note - 21) / 87.0
                l_pan, r_pan = self._compute_note_stereo_pan(note, is_mech=False)
                if abs(m_kd_amt) > 0.005 and len(self.voices) < 32:
                    self._mech_round_robin += 1
                    kd_l, kd_r = self._compute_note_stereo_pan(note, is_mech=True)
                    kd_gain = m_kd_amt * (vel_norm ** 1.85) * (1.05 - 0.30 * pan)
                    self._spawn_mech_voice(self.mech_key_down_bank[self._mech_round_robin & 3], kd_gain * kd_l, kd_gain * kd_r)

                if self.soft_level > 0.01:
                    amp *= (1.0 - 0.38 * self.soft_level)
                    vel_norm *= (1.0 - 0.55 * self.soft_level)

                # --- ÇİFT HIZLI SPEKTRAL UYARMA (SOFT/HARD EXCITATION) HARMANLAMA ---
                # Hız (velocity) değerine göre doğrusal olmayan (non-linear) enterpolasyon:
                # pp tuşede yumuşak darbe tablosu (w_soft) tam hakimdir;
                # Hız arttıkça sert darbe tablosu (w_hard) doğal akustik üssel oranla devreye girer.
                w_soft = float(max(0.05, 1.0 - 0.95 * (vel_norm ** 1.40)))
                w_hard = float(min(1.55, 1.50 * (vel_norm ** 2.20)))

                existing_energy = 0.0
                inherited_lp_state = 0.0
                for v in self.voices:
                    if v["note"] == note:
                        e_rem = v["rel_env"] * v["sustain_env"]
                        if e_rem > existing_energy:
                            existing_energy = e_rem
                            inherited_lp_state = v.get("lp_state", 0.0) * 0.25
                        v["key_down"] = False
                        v["retriggered"] = True

                retrig_swell = 1.0
                retrig_bright_boost = 1.0

                if len(self.voices) >= 64:
                    self.voices.sort(key=lambda x: (not x["retriggered"], x["key_down"], x["rel_env"] * x["sustain_env"]), reverse=True)
                    self.voices = self.voices[:58]

                sus_pos = max(0.05, 1.0 + sus_setting) if sus_setting < 0 else max(0.05, sus_setting)
                if note >= 88:
                    # Dampersiz üst tizler (E6-C8) tablo içinde tam fiziksel sönüm taşır; çift sönümleme önlenir
                    blk_rate_body = 1.0
                    blk_rate_bright = 1.0
                else:
                    t60_sec = max(0.35, float((44.0 * ((0.20) ** np.clip((note - 21.0) / 87.0, 0.0, 1.0))) * (0.25 + 1.15 * (sus_pos ** 1.2))))
                    blk_rate_body = float(np.exp(-6.907755 * self.blocksize / (t60_sec * self.sr)))
                    blk_rate_bright = float(np.exp(-6.907755 * self.blocksize / (max(0.20, t60_sec * 0.45) * self.sr)))

                t_boost = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))
                f0_est = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
                br_factor = float(np.clip(0.6 + 0.65 * bright_param, 0.05, 3.2))
                fc_steady = float(np.clip(f0_est * (0.95 + (10.5 - 2.5 * t_boost) * (vel_norm ** 2.10) * br_factor) + 90.0 + 950.0 * (vel_norm ** 2.20), 160.0, self.sr * 0.43))
                fc_strike = float(np.clip(fc_steady * (1.10 + 1.85 * (vel_norm ** 1.40)) * retrig_bright_boost, 220.0, self.sr * 0.45))
                lp_coeff_base = float(1.0 - np.exp(-2.0 * np.pi * fc_steady / float(self.sr)))
                lp_coeff_init = float(1.0 - np.exp(-2.0 * np.pi * fc_strike / float(self.sr)))

                decay_time_s = max(0.085, 0.22 * (1.0 - 0.45 * t_boost))
                lp_decay_mul = float(np.exp(-1.0 / (decay_time_s * self.sr)))

                self.voices.append({
                    "note": note, "body": body_arr, "bright": bright_arr,
                    "loop_start": loop_start, "loop_end": loop_end, "pos": 0,
                    "amp_body": float(amp * w_soft * (1.0 + 0.25 * t_boost) * retrig_swell),
                    "amp_bright": float(amp * w_hard * (1.0 + 0.15 * t_boost) * retrig_bright_boost),
                    "rel_env": 1.0, "sustain_env": 1.0, "bright_env": 1.0,
                    "blk_rate_body": blk_rate_body,
                    "blk_rate_bright": blk_rate_bright,
                    "lp_state": float(inherited_lp_state),
                    "lp_coeff_base": lp_coeff_base,
                    "lp_coeff_Current": lp_coeff_init,
                    "lp_decay_mul": lp_decay_mul,
                    "l_pan": l_pan, "r_pan": r_pan,
                    "key_down": True, "retriggered": False, "sostenuto_captured": False
                })
            elif cmd[0] == "note_off":
                _, note = cmd
                released_energy, was_down, sostenuto_held = 0.0, False, False
                for v in self.voices:
                    if v["note"] == note and v["key_down"]:
                        v["key_down"] = False
                        was_down = True
                        sostenuto_held = v["sostenuto_captured"]
                        if (e := v["rel_env"] * v["sustain_env"] * min(1.2, v["amp_body"])) > released_energy:
                            released_energy = e
                if was_down and len(self.voices) < 28 and released_energy > 0.015:
                    pan = (note - 21) / 87.0
                    l_pan, r_pan = self._compute_note_stereo_pan(note, is_mech=True)
                    e_scale = min(1.0, released_energy * 1.2)
                    if abs(m_ku_amt) > 0.005:
                        rail_gain = m_ku_amt * (0.30 + 0.70 * e_scale) * (1.05 - 0.30 * pan)
                        self._spawn_mech_voice(self.mech_key_up_backrail, rail_gain * l_pan, rail_gain * r_pan)
                    if abs(m_dmp_amt) > 0.005 and self.sustain_level < 0.15 and not (self.sostenuto_level >= 0.15 and sostenuto_held) and note <= 89:
                        dmp_gain = m_dmp_amt * (1.0 - self.sustain_level) * (1.10 - 0.55 * ((note - 21.0) / 68.0)) * e_scale
                        self._spawn_mech_voice(self.mech_key_up_damper, dmp_gain * l_pan, dmp_gain * r_pan)
            elif cmd[0] == "cc":
                _, cc, val = cmd
                lvl = float(np.clip(val / 127.0, 0.0, 1.0))
                is_on = (lvl >= 0.05)
                if cc == 64:
                    prev_lvl = self.sustain_level
                    self.sustain_level = lvl
                    if is_on != self.sustain_on or abs(lvl - prev_lvl) > 0.35:
                        was_on = self.sustain_on
                        self.sustain_on = is_on
                        if abs(m_ped_amt) > 0.005:
                            delta_g = max(0.25, abs(lvl - prev_lvl))
                            ped_l, ped_r = self._compute_pedal_stereo_pan(64)
                            if is_on and not was_on:
                                self._spawn_mech_voice(self.mech_pedal_down_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
                                self._spawn_mech_voice(self.mech_pedal_harp_wash, m_ped_amt * 0.55 * lvl, m_ped_amt * 0.55 * lvl, stop_on_pedal_up=True)
                            elif not is_on and was_on:
                                for mv in self.mech_voices:
                                    if mv["stop_on_pedal_up"]:
                                        mv["releasing"] = True
                                self._spawn_mech_voice(self.mech_pedal_up_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
                elif cc == 66:
                    self.sostenuto_level = lvl
                    if is_on != self.sostenuto_on:
                        self.sostenuto_on = is_on
                        for v in self.voices:
                            if v["key_down"]:
                                v["sostenuto_captured"] = is_on
                        if not is_on:
                            for v in self.voices:
                                v["sostenuto_captured"] = False
                        if abs(m_so_amt) > 0.005:
                            so_l, so_r = self._compute_pedal_stereo_pan(66)
                            self._spawn_mech_voice(self.mech_sostenuto_click, m_so_amt * so_l * max(0.35, lvl), m_so_amt * so_r * max(0.35, lvl))
                elif cc == 67:
                    self.soft_level = lvl
                    if is_on != self.soft_on:
                        self.soft_on = is_on
                        if abs(m_uc_amt) > 0.005:
                            uc_l, uc_r = self._compute_pedal_stereo_pan(67)
                            self._spawn_mech_voice(self.mech_unacorda_shift, m_uc_amt * uc_l * max(0.35, lvl), m_uc_amt * uc_r * max(0.35, lvl))
            elif cmd[0] == "panic":
                for v in self.voices:
                    v["key_down"] = False
                    v["retriggered"] = True
                self.mech_voices.clear()
                self.sustain_on = False
                self.sostenuto_on = False
                self.sustain_level = 0.0
                self.sostenuto_level = 0.0
                for b in self.symp_buffers:
                    b.fill(0.0)

    def _apply_fdn_reverb(self, mix_l: np.ndarray, mix_r: np.ndarray, frames: int, rev_amount: float):
        if rev_amount <= 0.005:
            return mix_l, mix_r
        mono_in = (mix_l + mix_r) * 0.16
        delayed = []
        for i in range(4):
            buf, d_len, ptr = self.rev_buffers[i], self.rev_delays[i], self.rev_ptrs[i]
            if ptr + frames <= d_len:
                out_blk = buf[ptr:ptr + frames].copy()
            else:
                out_blk = np.concatenate((buf[ptr:], buf[:frames - (d_len - ptr)]))
            hist = self.rev_lp_hist[i]
            x_z1, x_z2 = np.empty_like(out_blk), np.empty_like(out_blk)
            x_z1[0], x_z1[1:] = hist[1], out_blk[:-1]
            x_z2[0] = hist[0]
            if frames > 1:
                x_z2[1], x_z2[2:] = hist[1], out_blk[:-2]
            hist[0], hist[1] = out_blk[-2] if frames >= 2 else hist[1], out_blk[-1]
            delayed.append(0.56 * out_blk + 0.31 * x_z1 + 0.13 * x_z2)
        d0, d1, d2, d3 = delayed
        s_sum = (d0 + d1 + d2 + d3) * 0.5
        fb = min(0.83, (0.65 + (0.038 * self.sustain_level)) * (0.48 + 0.36 * min(1.2, rev_amount)))
        for i, sig in enumerate([mono_in + (s_sum - d0) * fb, -mono_in + (s_sum - d1) * fb, mono_in * 0.85 + (s_sum - d2) * fb, -mono_in * 0.85 + (s_sum - d3) * fb]):
            buf, d_len, ptr = self.rev_buffers[i], self.rev_delays[i], self.rev_ptrs[i]
            if ptr + frames <= d_len:
                buf[ptr:ptr + frames] = sig
            else:
                p1 = d_len - ptr
                buf[ptr:], buf[:frames - p1] = sig[:p1], sig[p1:]
            self.rev_ptrs[i] = (ptr + frames) % d_len
        return mix_l + (d0 + d2) * (rev_amount * 0.25), mix_r + (d1 + d3) * (rev_amount * 0.25)

    def _audio_callback(self, outdata, frames, time_info, status):
        outdata.fill(0)
        self._process_commands()
        p = self.acoustic_params
        fx_p = self.fx_rack.params if (hasattr(self, "fx_rack") and self.fx_rack is not None) else {}
        rev_amount = max(0.0, fx_p.get("reverb_wet_level", 24) / 100.0) if int(fx_p.get("reverb_enable", 1)) else 0.0
        master_gain = max(0.0, p.get("master_gain", 85) / 100.0) * 0.34
        mix_l = np.zeros(frames, dtype=np.float32)
        mix_r = np.zeros(frames, dtype=np.float32)
        bridge_bus = np.zeros(frames, dtype=np.float32)

        held_keys_count = 0

        if self.voices:
            base_rel_s = max(8, p.get("release_ms", 230)) / 1000.0
            rel_mul = float(np.exp(-4.6 / (base_rel_s * self.sr)))
            retrig_mul = float(np.exp(-4.6 / (0.007 * self.sr)))
            use_half = (0.03 < self.sustain_level < 0.92)
            half_mul = float(np.exp(-4.6 / (base_rel_s * (16.0 ** (self.sustain_level ** 0.85)) * self.sr))) if use_half else rel_mul

            effective_poly = sum(
                v["rel_env"] * v["sustain_env"] for v in self.voices if not v["retriggered"]
            )
            target_poly_scale = master_gain / np.sqrt(1.0 + max(0.0, effective_poly - 1.0) * 0.12)
            if self._smooth_poly_scale is None:
                self._smooth_poly_scale = target_poly_scale
            poly_start = float(self._smooth_poly_scale)
            poly_end = float(target_poly_scale)
            self._smooth_poly_scale = poly_end

            if self.cpp_lib is not None:
                n_v = min(64, len(self.voices))
                c_arr = self._cpp_voice_array
                for idx in range(n_v):
                    v = self.voices[idx]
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

                self.cpp_lib.render_voices_cpp(
                    c_arr, n_v,
                    mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    frames, poly_start, poly_end,
                    float(self.sustain_level), float(self.sostenuto_level),
                    rel_mul, retrig_mul, half_mul, 1 if use_half else 0
                )

                alive_voices = []
                for idx in range(n_v):
                    st = c_arr[idx]
                    if st.alive:
                        v = self.voices[idx]
                        v["pos"] = int(st.pos)
                        v["rel_env"] = float(st.rel_env)
                        v["sustain_env"] = float(st.sustain_env)
                        v["bright_env"] = float(st.bright_env)
                        v["lp_state"] = float(st.lp_state)
                        v["lp_coeff_Current"] = float(st.lp_coeff_Current)
                        alive_voices.append(v)
                self.voices = alive_voices
            else:
                alive_voices = []
                t_idx = np.arange(frames, dtype=np.float32)
                rel_vec = (rel_mul ** t_idx).astype(np.float32)
                retrig_vec = (retrig_mul ** t_idx).astype(np.float32)
                half_vec = (half_mul ** t_idx).astype(np.float32) if use_half else None
                poly_scale = np.linspace(poly_start, poly_end, frames, dtype=np.float32) if abs(poly_end - poly_start) > 1e-6 else poly_end

                for v in self.voices:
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
                            b_slice[write_idx:write_idx + chunk], br_slice[write_idx:write_idx + chunk] = v["body"][curr_p:curr_p + chunk], v["bright"][curr_p:curr_p + chunk]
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
                    ped_hold_lvl = max(self.sustain_level, self.sostenuto_level if v["sostenuto_captured"] else 0.0, undamped_tail)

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
                self.voices = alive_voices

        if self.cpp_lib is not None:
            symp_activity = max(self.sustain_level, min(0.55, max(0, held_keys_count - 1) * 0.14))
            symp_gain = float(symp_activity * (0.015 + 0.020 * min(1.5, rev_amount)))
            if symp_gain > 0.0004 or self.sustain_level > 0.05:
                fb_symp = float(0.74 + 0.10 * symp_activity)
                damp_symp = float(np.clip(0.25 + 0.15 * (p.get("brightness", 72) / 100.0), 0.08, 0.65))
                self.cpp_lib.process_sympathetic_harp_cpp(
                    bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    frames, symp_gain, fb_symp, damp_symp, float(self._get_signed_stereo_width()),
                    self.symp_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[4].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[5].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._symp_lens_c, self._symp_ptrs_c,
                    self._symp_lp_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._symp_dc_in_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._symp_dc_out_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                )

        if self.mute_strings:
            mix_l.fill(0.0)
            mix_r.fill(0.0)

        if self.mech_voices:
            alive_mech = []
            t_idx = np.arange(frames, dtype=np.float32)
            mech_rel_vec = (float(np.exp(-4.6 / (0.075 * self.sr))) ** t_idx).astype(np.float32)
            for mv in self.mech_voices:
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
            self.mech_voices = alive_mech

        # Doğal ses tahtası stereo genişliği için hafif erken yansıma dekorrelasyonu (~1.6 ms)
        decorr_delay = max(16, int(self.sr * 0.0016))
        if not hasattr(self, "_decorr_buf_l") or len(self._decorr_buf_l) != decorr_delay:
            self._decorr_buf_l = np.zeros(decorr_delay, dtype=np.float32)
            self._decorr_buf_r = np.zeros(decorr_delay, dtype=np.float32)
        delayed_l = np.concatenate((self._decorr_buf_l, mix_l))[:frames]
        delayed_r = np.concatenate((self._decorr_buf_r, mix_r))[:frames]
        self._decorr_buf_l = np.concatenate((self._decorr_buf_l, mix_l))[-decorr_delay:]
        self._decorr_buf_r = np.concatenate((self._decorr_buf_r, mix_r))[-decorr_delay:]
        mix_l = mix_l + 0.16 * delayed_r
        mix_r = mix_r - 0.16 * delayed_l

        if self.bypass_fx:
            np.clip(mix_l, -1.0, 1.0, out=outdata[:, 0])
            np.clip(mix_r, -1.0, 1.0, out=outdata[:, 1])
            if self.recording_audio:
                self.recorded_chunks.append(outdata.copy())
            return

        pb_active = (
            HAS_PEDALBOARD
            and hasattr(self, "fx_rack")
            and self.fx_rack is not None
            and int(self.fx_rack.params.get("fx_master_enable", 1)) == 1
        )
        if pb_active:
            self.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
            if self.cpp_lib is not None:
                self.cpp_lib.process_master_fdn_and_limiter_cpp(
                    mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    frames, 0.0, float(self.sustain_level),
                    self.rev_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.rev_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.rev_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.rev_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    int(self.rev_delays[0]), int(self.rev_delays[1]),
                    int(self.rev_delays[2]), int(self.rev_delays[3]),
                    self._rev_ptrs_c,
                    self._rev_lp_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    ctypes.byref(self._lim_env_c),
                    ctypes.byref(self._lim_gain_smooth_c),
                    self._look_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._look_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    ctypes.byref(self._look_ptr_c),
                    int(self._look_len)
                )
            else:
                np.clip(mix_l, -0.95, 0.95, out=mix_l)
                np.clip(mix_r, -0.95, 0.95, out=mix_r)
            outdata[:, 0] = mix_l
            outdata[:, 1] = mix_r
        elif self.cpp_lib is not None:
            self.cpp_lib.process_master_fdn_and_limiter_cpp(
                mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                frames, float(rev_amount), float(self.sustain_level),
                self.rev_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.rev_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.rev_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.rev_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                int(self.rev_delays[0]), int(self.rev_delays[1]),
                int(self.rev_delays[2]), int(self.rev_delays[3]),
                self._rev_ptrs_c,
                self._rev_lp_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                ctypes.byref(self._lim_env_c),
                ctypes.byref(self._lim_gain_smooth_c),
                self._look_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self._look_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                ctypes.byref(self._look_ptr_c),
                int(self._look_len)
            )
            outdata[:, 0] = mix_l
            outdata[:, 1] = mix_r
        else:
            mix_l, mix_r = self._apply_fdn_reverb(mix_l, mix_r, frames, rev_amount)
            np.clip(mix_l, -0.92, 0.92, out=outdata[:, 0])
            np.clip(mix_r, -0.92, 0.92, out=outdata[:, 1])

        if self.recording_audio:
            self.recorded_chunks.append(outdata.copy())

    def _create_offline_driver(
        self,
        events: list,
        bypass_fx: bool = False,
        mute_strings: bool = False,
        mech_overrides: dict | None = None,
    ) -> "CustomSynthAudioDriver":
        """Çevrimdışı WAV render için yalıtılmış geçici sentezleyici sürücüsü hazırlar."""
        temp = CustomSynthAudioDriver(prewarm=False)
        temp.sr = self.sr
        temp._init_DSP_tables_and_reverb()
        temp.acoustic_params = self.acoustic_params.copy()
        if mech_overrides:
            temp.acoustic_params.update(mech_overrides)
        temp.mute_strings = bool(mute_strings)
        temp.bypass_fx = bool(bypass_fx)
        if hasattr(self, "fx_rack") and self.fx_rack is not None:
            temp.fx_rack.set_samplerate(self.sr)
            fx_params = self.fx_rack.params.copy()
            if bypass_fx:
                fx_params["fx_master_enable"] = 0
                fx_params["reverb_enable"] = 0
                fx_params["reverb_wet_level"] = 0
            temp.fx_rack.update_params(fx_params)
        temp.string_cache = self.string_cache
        temp.loop_points_cache = self.loop_points_cache
        temp.cache_version = self.cache_version
        temp.active_note_table = self.active_note_table.copy()
        for ev in events:
            if ev.get("type") == "note_on" and ev["note"] not in temp.active_note_table:
                p_b, p_br = temp.get_or_synthesize_string(ev["note"], target_ver=temp.cache_version)
                lp_s, lp_e = temp.loop_points_cache.get((temp.cache_version, ev["note"]), (int(temp.sr * 2.15), len(p_b)))
                temp.active_note_table[ev["note"]] = (p_b, p_br, lp_s, lp_e)
        return temp

    def _dispatch_offline_event(self, driver: "CustomSynthAudioDriver", ev: dict) -> None:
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
        self,
        events: list,
        out_wav: str,
        bypass_fx: bool = False,
        mute_strings: bool = False,
        mech_overrides: dict | None = None,
        stop_threshold_db: float | None = None,
        max_duration_sec: float | None = None,
        min_duration_sec: float = 0.25,
        trim_leading: bool = False,
    ) -> bool:
        if not events:
            return False
        sorted_ev = sorted(events, key=lambda x: x["time"])
        temp = self._create_offline_driver(
            sorted_ev, bypass_fx=bypass_fx, mute_strings=mute_strings, mech_overrides=mech_overrides
        )
        duration = float(max_duration_sec) if max_duration_sec is not None else float(sorted_ev[-1]["time"] + 3.5)
        max_frames = max(self.blocksize, int(duration * self.sr))
        thr_lin = db_to_linear(stop_threshold_db) if stop_threshold_db is not None else None
        min_stop_time = max(float(sorted_ev[-1]["time"]) + 0.06, float(min_duration_sec))

        chunks: list[np.ndarray] = []
        ev_idx, quiet_blocks = 0, 0
        for frame_start in range(0, max_frames, self.blocksize):
            curr_time = frame_start / float(self.sr)
            while ev_idx < len(sorted_ev) and sorted_ev[ev_idx]["time"] <= curr_time:
                self._dispatch_offline_event(temp, sorted_ev[ev_idx])
                ev_idx += 1
            n_f = min(self.blocksize, max_frames - frame_start)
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
                output, self.sr, threshold_db=stop_threshold_db,
                min_duration_sec=min_duration_sec, trim_leading=trim_leading,
            )
        sf.write(out_wav, output, self.sr)
        return True


__all__ = [
    "CustomSynthAudioDriver",
    "PedalboardMasterRack",
    "DEFAULT_ACOUSTIC_PARAMS",
    "DEFAULT_PEDALBOARD_FX_PARAMS",
    "get_native_samplerate",
]

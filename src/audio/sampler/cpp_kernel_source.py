"""Saf C++ 4-nokta kübik (Hermite) stereo multi-sample oynatıcı çekirdeği (sıfır efekt, sıfır limiter)."""

SAMPLER_CPP_KERNEL_SOURCE: str = r"""
#include <cmath>
#include <cstdint>

extern "C" {

struct SamplerVoiceState {
    const int16_t* l_a;
    const int16_t* r_a;
    int32_t len_a;
    const int16_t* l_b;
    const int16_t* r_b;
    int32_t len_b;
    double pos;
    double pitch_step;
    float w_a;
    float w_b;
    float gain;
    float rel_env;
    float sustain_env;
    float blk_decay_mul;
    float lp_l;
    float lp_r;
    float lp_coeff;
    int32_t note;
    int32_t key_down;
    int32_t retriggered;
    int32_t sostenuto_captured;
    int32_t alive;
};

static inline float cubic_sample_i16(const int16_t* buf, int32_t len, int32_t i1, float frac) {
    const int32_t i0 = (i1 > 0) ? (i1 - 1) : 0;
    const int32_t i2 = (i1 + 1 < len) ? (i1 + 1) : (len - 1);
    const int32_t i3 = (i1 + 2 < len) ? (i1 + 2) : (len - 1);
    const float y0 = (float)buf[i0];
    const float y1 = (float)buf[i1];
    const float y2 = (float)buf[i2];
    const float y3 = (float)buf[i3];
    const float c0 = y1;
    const float c1 = 0.5f * (y2 - y0);
    const float c2 = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3;
    const float c3 = 0.5f * (y3 - y0) + 1.5f * (y1 - y2);
    return ((c3 * frac + c2) * frac + c1) * frac + c0;
}

void render_sampler_voices_cpp(
    SamplerVoiceState* voices, int32_t num_voices,
    float* mix_l, float* mix_r, int32_t frames,
    float master_gain_start, float master_gain_end,
    float sustain_level, float sostenuto_level,
    float rel_mul, float retrig_mul, float half_mul, int32_t use_half_mul
) {
    if (num_voices <= 0 || frames <= 0) return;
    const float inv_i16 = 1.0f / 32768.0f;
    const float gain_step = (frames > 1) ? ((master_gain_end - master_gain_start) / (float)frames) : 0.0f;

    for (int32_t v_idx = 0; v_idx < num_voices; ++v_idx) {
        SamplerVoiceState& v = voices[v_idx];
        if (!v.alive || !v.l_a || !v.r_a || v.len_a < 2) {
            v.alive = 0;
            continue;
        }

        v.sustain_env *= v.blk_decay_mul;
        if (v.sustain_env < 0.0004f) {
            v.alive = 0;
            continue;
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
        } else if (ped_hold_lvl > 0.03f && use_half_mul) {
            mode = 2;
            env_step_mul = half_mul;
        } else {
            mode = 3;
            env_step_mul = rel_mul;
        }

        double pos = v.pos;
        const double step = v.pitch_step;
        const int32_t len_a = v.len_a;
        const float wa = v.w_a * inv_i16;
        const float base_gain = v.gain * v.sustain_env;
        float rel_env = v.rel_env;
        float lp_l = v.lp_l;
        float lp_r = v.lp_r;
        const float lp_c = v.lp_coeff;
        const bool use_lp = (lp_c < 0.995f);
        float curr_mg = master_gain_start;

        for (int32_t i = 0; i < frames; ++i) {
            const int32_t idx = (int32_t)pos;
            if (idx >= len_a - 1) {
                v.alive = 0;
                break;
            }
            const float frac = (float)(pos - (double)idx);
            float sl = cubic_sample_i16(v.l_a, len_a, idx, frac) * wa;
            float sr = cubic_sample_i16(v.r_a, len_a, idx, frac) * wa;

            if (use_lp) {
                lp_l += lp_c * (sl - lp_l);
                lp_r += lp_c * (sr - lp_r);
                sl = lp_l;
                sr = lp_r;
            }
            if (mode != 0) {
                rel_env *= env_step_mul;
            }
            const float sc = base_gain * rel_env * curr_mg;
            mix_l[i] += sl * sc;
            mix_r[i] += sr * sc;

            pos += step;
            curr_mg += gain_step;
        }

        v.pos = pos;
        v.rel_env = rel_env;
        v.lp_l = lp_l;
        v.lp_r = lp_r;

        if (mode != 0 && rel_env < 0.0006f) {
            v.alive = 0;
        }
    }
}

} // extern "C"
"""

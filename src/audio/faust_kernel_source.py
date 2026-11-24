"""C++ 64-Sample True Lookahead Fiziksel Modelleme DSP Çekirdeği (Ses Sentez & Sempatik Harp)."""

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

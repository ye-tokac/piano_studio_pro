"""Piano in 162 (Steinway Model B) çalışma zamanı V2 Hibrit Sentez Motoru."""

from __future__ import annotations

import json
import os
from typing import Any, Optional

import numpy as np

from src.utils.logger import logger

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

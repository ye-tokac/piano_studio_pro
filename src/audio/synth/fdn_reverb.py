"""C++ DSP kütüphanesi yokken devreye giren NumPy FDN Reverb yedek bloğu."""

from __future__ import annotations

import numpy as np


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

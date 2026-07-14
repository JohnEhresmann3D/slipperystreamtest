"""BRR-style crunch: downsample without a brick-wall filter, then 4-bit
delta quantization with per-block adaptive range (16-sample blocks, like
real BRR).
"""

from __future__ import annotations

import numpy as np
from scipy import signal

from . import WORKING_RATE


def apply_crunch(
    buffer: np.ndarray,
    target_sample_rate: int = 16000,
    bit_depth: int = 4,
    block_size: int = 16,
) -> tuple[np.ndarray, int]:
    """Return (crunched buffer, new sample rate)."""
    if not 8000 <= target_sample_rate <= 32000:
        raise ValueError("target_sample_rate must be in 8000..32000")

    x = buffer.astype(np.float64)

    # Light pre-filter only — deliberately lets some aliasing through
    if target_sample_rate < WORKING_RATE:
        nyq = target_sample_rate / 2.0
        b, a = signal.butter(2, min(0.99, (nyq * 1.2) / (WORKING_RATE / 2.0)))
        x = signal.lfilter(b, a, x)
        n_out = int(round(len(x) * target_sample_rate / WORKING_RATE))
        idx = np.minimum(
            (np.arange(n_out) * WORKING_RATE / target_sample_rate).astype(int),
            len(x) - 1,
        )
        x = x[idx]

    # Delta quantization in blocks with adaptive range (mirrors BRR shift)
    levels = 2 ** (bit_depth - 1)  # signed steps per delta
    out = np.empty_like(x)
    prev = 0.0
    for start in range(0, len(x), block_size):
        block = x[start : start + block_size]
        deltas = np.diff(np.concatenate(([prev], block)))
        peak = np.max(np.abs(deltas))
        step = peak / levels if peak > 1e-9 else 1e-9
        q = np.clip(np.round(deltas / step), -levels, levels - 1) * step
        recon = prev + np.cumsum(q)
        out[start : start + block_size] = recon
        prev = recon[-1]

    return out.astype(np.float32), target_sample_rate

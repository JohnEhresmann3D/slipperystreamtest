"""ADSR envelope modeled on the SPC700 envelope generator.

Attack is linear; decay and release are exponential (the hardware uses a
multiplicative stepped curve — the exponential shape is the audible part
of that behavior).
"""

from __future__ import annotations

import numpy as np

from . import WORKING_RATE

# Exponential stages target this fraction of their start level at the end
# of the stated duration; tau is derived from it.
_EXP_TARGET = 0.01


def _exp_stage(n: int, start: float, end: float) -> np.ndarray:
    """Exponential curve from start toward end over n samples."""
    if n <= 0:
        return np.empty(0, dtype=np.float64)
    tau = n / -np.log(_EXP_TARGET)
    curve = np.exp(-np.arange(n) / tau)
    # Rescale so the curve spans exactly [start .. end-ish] and lands on end
    span = start - end
    return end + span * (curve - curve[-1]) / (1.0 - curve[-1]) if n > 1 else np.array([start])


def apply_adsr(
    buffer: np.ndarray,
    attack_ms: int,
    decay_ms: int,
    sustain_level: float,
    release_ms: int,
) -> np.ndarray:
    """Apply an ADSR envelope in place over the buffer's full duration.

    Attack, decay, and release consume their stated durations; sustain fills
    whatever time remains between decay and release. If the buffer is shorter
    than attack+decay+release, stages are truncated proportionally.
    """
    n = len(buffer)
    sustain_level = float(np.clip(sustain_level, 0.0, 1.0))
    a = int(round(attack_ms * WORKING_RATE / 1000.0))
    d = int(round(decay_ms * WORKING_RATE / 1000.0))
    r = int(round(release_ms * WORKING_RATE / 1000.0))

    total = a + d + r
    if total > n and total > 0:
        scale = n / total
        a, d, r = int(a * scale), int(d * scale), int(r * scale)
    s = max(0, n - a - d - r)

    env = np.empty(n, dtype=np.float64)
    pos = 0
    if a:
        env[pos : pos + a] = np.linspace(0.0, 1.0, a, endpoint=False)
        pos += a
    if d:
        env[pos : pos + d] = _exp_stage(d, 1.0, sustain_level)
        pos += d
    if s:
        env[pos : pos + s] = sustain_level
        pos += s
    rem = n - pos
    if rem:
        start = sustain_level if (d or s) else 1.0
        env[pos:] = _exp_stage(rem, start, 0.0)

    return (buffer * env).astype(np.float32)

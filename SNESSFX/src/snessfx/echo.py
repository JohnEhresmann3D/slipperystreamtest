"""Echo unit: single delay line with a low-pass filter in the feedback
path, approximating the SPC700 echo + 8-tap FIR. Repeats get darker.
"""

from __future__ import annotations

import numpy as np


def apply_echo(
    buffer: np.ndarray,
    sample_rate: int,
    delay_ms: int = 160,
    feedback: float = 0.35,
    filter_cutoff_hz: float = 4000.0,
    mix: float = 0.3,
) -> np.ndarray:
    feedback = float(np.clip(feedback, 0.0, 0.95))
    mix = float(np.clip(mix, 0.0, 1.0))
    delay = max(1, int(round(delay_ms * sample_rate / 1000.0)))

    # Extend the buffer so the tail can ring out (until echoes fall ~60dB)
    if feedback > 0:
        repeats = int(np.ceil(-3.0 / np.log10(max(feedback, 1e-3))))
    else:
        repeats = 1
    n = len(buffer) + delay * (repeats + 1)
    dry = np.zeros(n, dtype=np.float64)
    dry[: len(buffer)] = buffer

    # One-pole low-pass in the feedback path
    alpha = 1.0 - np.exp(-2.0 * np.pi * filter_cutoff_hz / sample_rate)
    wet = np.zeros(n, dtype=np.float64)
    lp_state = 0.0
    delay_line = np.zeros(delay, dtype=np.float64)
    widx = 0
    for i in range(n):
        echoed = delay_line[widx]
        lp_state += alpha * (echoed - lp_state)
        wet[i] = lp_state
        delay_line[widx] = dry[i] + lp_state * feedback
        widx = (widx + 1) % delay

    return ((1.0 - mix) * dry + mix * wet).astype(np.float32)

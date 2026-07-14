"""Oscillator engine: raw float32 mono PCM at the 32kHz working rate.

Waveforms: pulse, saw (polyBLEP bandlimited), triangle, noise (LFSR,
mimicking the SPC700 noise generator), and 2-operator FM.
"""

from __future__ import annotations

import numpy as np

from . import WORKING_RATE

WAVEFORMS = ("pulse", "saw", "triangle", "noise", "fm2op")


def _pitch_curve(
    base_freq_hz: float,
    n_samples: int,
    pitch_envelope: list[dict] | None,
) -> np.ndarray:
    """Per-sample frequency in Hz, applying linear-interpolated semitone offsets."""
    if not pitch_envelope:
        return np.full(n_samples, base_freq_hz, dtype=np.float64)
    t_ms = np.arange(n_samples) * (1000.0 / WORKING_RATE)
    points = sorted(pitch_envelope, key=lambda p: p["time_ms"])
    xs = [p["time_ms"] for p in points]
    ys = [p["semitone_offset"] for p in points]
    semis = np.interp(t_ms, xs, ys)
    return base_freq_hz * (2.0 ** (semis / 12.0))


def _phase(freq: np.ndarray) -> np.ndarray:
    """Cumulative phase in cycles (0..1 wrapped) for a per-sample frequency curve."""
    return np.cumsum(freq / WORKING_RATE) % 1.0


def _poly_blep(phase: np.ndarray, dt: np.ndarray) -> np.ndarray:
    """PolyBLEP residual to smooth discontinuities at phase wrap points."""
    out = np.zeros_like(phase)
    # Just after the discontinuity
    mask = phase < dt
    t = phase[mask] / dt[mask]
    out[mask] = t + t - t * t - 1.0
    # Just before the discontinuity
    mask = phase > 1.0 - dt
    t = (phase[mask] - 1.0) / dt[mask]
    out[mask] = t * t + t + t + 1.0
    return out


def _lfsr_noise(n_samples: int, seed: int | None) -> np.ndarray:
    """15-bit LFSR noise, the same topology as the SPC700 noise generator.

    The hardware clocks the LFSR at a selectable rate; we clock it every
    sample at 32kHz which corresponds to the chip's fastest setting.
    """
    state = (seed if seed is not None else 0x4000) & 0x7FFF or 0x4000
    out = np.empty(n_samples, dtype=np.float32)
    for i in range(n_samples):
        bit = ((state >> 0) ^ (state >> 1)) & 1
        state = (state >> 1) | (bit << 14)
        # Sign comes from bit 0, matching the hardware's bipolar output
        out[i] = 1.0 if (state & 1) else -1.0
    return out


def synthesize(
    waveform: str,
    base_freq_hz: float,
    duration_ms: int,
    duty: float = 0.5,
    pitch_envelope: list[dict] | None = None,
    fm_params: dict | None = None,
    seed: int | None = None,
    gain: float = 1.0,
) -> np.ndarray:
    """Generate a float32 mono buffer at WORKING_RATE."""
    if waveform not in WAVEFORMS:
        raise ValueError(f"unknown waveform {waveform!r}; expected one of {WAVEFORMS}")
    n = max(1, int(round(duration_ms * WORKING_RATE / 1000.0)))

    if waveform == "noise":
        sig = _lfsr_noise(n, seed)
        return (sig * gain).astype(np.float32)

    freq = _pitch_curve(base_freq_hz, n, pitch_envelope)
    dt = freq / WORKING_RATE
    phase = _phase(freq)

    if waveform == "pulse":
        duty = float(np.clip(duty, 0.05, 0.95))
        sig = np.where(phase < duty, 1.0, -1.0)
        # BLEP both edges: the wrap at 0 and the fall at `duty`
        sig = sig + _poly_blep(phase, dt) - _poly_blep((phase - duty) % 1.0, dt)
    elif waveform == "saw":
        sig = 2.0 * phase - 1.0
        sig = sig - _poly_blep(phase, dt)
    elif waveform == "triangle":
        sig = 2.0 * np.abs(2.0 * phase - 1.0) - 1.0
    else:  # fm2op
        p = fm_params or {}
        carrier_ratio = p.get("carrier_ratio", 1.0)
        mod_ratio = p.get("mod_ratio", 2.0)
        mod_index = p.get("mod_index", 2.0)
        mod_phase = _phase(freq * mod_ratio) * 2.0 * np.pi
        car_phase = np.cumsum(freq * carrier_ratio / WORKING_RATE) * 2.0 * np.pi
        sig = np.sin(car_phase + mod_index * np.sin(mod_phase))

    return (sig * gain).astype(np.float32)


def layer(buffers: list[np.ndarray], gains: list[float] | None = None) -> np.ndarray:
    """Mix buffers with per-layer gain; result length is the longest input."""
    if not buffers:
        raise ValueError("layer requires at least one buffer")
    gains = gains or [1.0] * len(buffers)
    if len(gains) != len(buffers):
        raise ValueError("gains length must match buffers length")
    n = max(len(b) for b in buffers)
    out = np.zeros(n, dtype=np.float32)
    for buf, g in zip(buffers, gains):
        out[: len(buf)] += buf * g
    return out

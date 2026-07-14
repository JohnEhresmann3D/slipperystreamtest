"""Post chain: peak normalize, soft limit, fade-out, and WAV encoding."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np


def normalize(buffer: np.ndarray, target_dbfs: float = -1.0) -> np.ndarray:
    peak = np.max(np.abs(buffer))
    if peak < 1e-9:
        return buffer
    target = 10.0 ** (target_dbfs / 20.0)
    return (buffer * (target / peak)).astype(np.float32)


def soft_limit(buffer: np.ndarray, threshold: float = 0.95) -> np.ndarray:
    """tanh limiter above threshold; transparent below it."""
    out = buffer.astype(np.float64)
    over = np.abs(out) > threshold
    out[over] = np.sign(out[over]) * (
        threshold + (1.0 - threshold) * np.tanh((np.abs(out[over]) - threshold) / (1.0 - threshold))
    )
    return out.astype(np.float32)


def fade_out(buffer: np.ndarray, sample_rate: int, fade_ms: int = 5) -> np.ndarray:
    n = min(len(buffer), int(round(fade_ms * sample_rate / 1000.0)))
    if n <= 0:
        return buffer
    out = buffer.copy()
    out[-n:] *= np.linspace(1.0, 0.0, n).astype(np.float32)
    return out


def write_wav(buffer: np.ndarray, sample_rate: int, output_path: str) -> dict:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(buffer, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
    return {
        "file_path": str(path),
        "duration_ms": int(round(len(buffer) * 1000.0 / sample_rate)),
        "sample_rate": sample_rate,
        "bit_depth": 16,
    }

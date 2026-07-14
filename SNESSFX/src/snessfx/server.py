"""MCP server exposing the SNES SFX synthesis tools over stdio."""

from __future__ import annotations

import numpy as np
from mcp.server.fastmcp import FastMCP

from . import WORKING_RATE, crunch, echo, envelope, oscillators, post, presets
from .session import BufferStore

mcp = FastMCP("snes-sfx")
store = BufferStore()


def _stats(data: np.ndarray) -> dict:
    peak = float(np.max(np.abs(data))) if len(data) else 0.0
    rms = float(np.sqrt(np.mean(data.astype(np.float64) ** 2))) if len(data) else 0.0
    to_dbfs = lambda v: round(20.0 * np.log10(v), 2) if v > 1e-9 else -120.0
    return {"peak_dbfs": to_dbfs(peak), "rms_dbfs": to_dbfs(rms)}


@mcp.tool()
def synthesize(
    session_id: str,
    waveform: str,
    base_freq_hz: float,
    duration_ms: int,
    duty: float = 0.5,
    pitch_envelope: list[dict] | None = None,
    fm_params: dict | None = None,
    seed: int | None = None,
    gain: float = 1.0,
) -> dict:
    """Generate a raw waveform (pulse|saw|triangle|noise|fm2op) into a session buffer.

    pitch_envelope: list of {time_ms, semitone_offset} breakpoints for pitch bends.
    fm_params (fm2op only): {carrier_ratio, mod_ratio, mod_index}.
    """
    data = oscillators.synthesize(
        waveform, base_freq_hz, duration_ms,
        duty=duty, pitch_envelope=pitch_envelope, fm_params=fm_params,
        seed=seed, gain=gain,
    )
    buffer_id = store.put(session_id, data)
    return {
        "session_id": session_id,
        "buffer_id": buffer_id,
        "duration_ms": duration_ms,
        "sample_rate": WORKING_RATE,
    }


@mcp.tool()
def layer(session_id: str, buffer_ids: list[str], gains: list[float] | None = None) -> dict:
    """Mix multiple buffers into a new buffer with optional per-layer gains."""
    bufs = [store.get(session_id, bid) for bid in buffer_ids]
    rates = {b.sample_rate for b in bufs}
    if len(rates) > 1:
        raise ValueError("cannot layer buffers with different sample rates")
    data = oscillators.layer([b.data for b in bufs], gains)
    return {"buffer_id": store.put(session_id, data, bufs[0].sample_rate)}


@mcp.tool()
def apply_adsr(
    session_id: str, buffer_id: str,
    attack_ms: int, decay_ms: int, sustain_level: float, release_ms: int,
) -> dict:
    """Apply an SNES-style ADSR envelope (linear attack, exponential decay/release)."""
    buf = store.get(session_id, buffer_id)
    data = envelope.apply_adsr(buf.data, attack_ms, decay_ms, sustain_level, release_ms)
    return {"buffer_id": store.put(session_id, data, buf.sample_rate)}


@mcp.tool()
def apply_crunch(
    session_id: str, buffer_id: str,
    target_sample_rate: int = 16000, bit_depth: int = 4, block_size: int = 16,
) -> dict:
    """Apply BRR-style lo-fi crunch: downsample + per-block 4-bit delta quantization."""
    buf = store.get(session_id, buffer_id)
    data, rate = crunch.apply_crunch(buf.data, target_sample_rate, bit_depth, block_size)
    return {"buffer_id": store.put(session_id, data, rate), "sample_rate": rate}


@mcp.tool()
def apply_echo(
    session_id: str, buffer_id: str,
    delay_ms: int = 160, feedback: float = 0.35,
    filter_cutoff_hz: float = 4000.0, mix: float = 0.3,
) -> dict:
    """Apply SNES-style echo: single delay line with darkening low-pass feedback."""
    buf = store.get(session_id, buffer_id)
    data = echo.apply_echo(buf.data, buf.sample_rate, delay_ms, feedback, filter_cutoff_hz, mix)
    return {"buffer_id": store.put(session_id, data, buf.sample_rate)}


@mcp.tool()
def render(
    session_id: str, buffer_id: str, output_path: str,
    normalize_dbfs: float = -1.0, fade_ms: int = 5,
) -> dict:
    """Normalize, limit, fade, and write the buffer to a 16-bit PCM WAV file."""
    buf = store.get(session_id, buffer_id)
    data = post.normalize(buf.data, normalize_dbfs)
    data = post.soft_limit(data)
    data = post.fade_out(data, buf.sample_rate, fade_ms)
    result = post.write_wav(data, buf.sample_rate, output_path)
    store.drop(session_id, buffer_id)
    return result


@mcp.tool()
def describe_buffer(session_id: str, buffer_id: str) -> dict:
    """Inspect a buffer: duration, sample rate, peak and RMS levels."""
    buf = store.get(session_id, buffer_id)
    return {
        "duration_ms": int(round(len(buf.data) * 1000.0 / buf.sample_rate)),
        "sample_rate": buf.sample_rate,
        **_stats(buf.data),
    }


@mcp.tool()
def generate_preset(
    preset: str, output_path: str,
    intensity: float = 0.5, seed: int | None = None,
    pitch_shift_semitones: float = 0.0,
) -> dict:
    """Render a tuned SFX preset (coin_pickup, jump, laser, explosion, menu_blip,
    powerup, hit, footstep, error, select) straight to a WAV file."""
    return presets.generate(preset, output_path, intensity, seed, pitch_shift_semitones)


@mcp.tool()
def list_presets() -> list[dict]:
    """List available SFX presets with descriptions and tags."""
    return presets.list_presets()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()

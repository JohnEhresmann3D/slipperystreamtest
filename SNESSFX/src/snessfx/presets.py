"""Preset SFX generation: chains oscillators → ADSR → crunch → echo → render
using tuned parameter sets from presets.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import crunch, echo, envelope, oscillators, post

_PRESETS_PATH = Path(__file__).parent / "presets.json"


def _load() -> dict:
    with open(_PRESETS_PATH, encoding="utf-8") as f:
        return json.load(f)["presets"]


def list_presets() -> list[dict]:
    return [
        {"name": name, "description": p["description"], "tags": p["tags"]}
        for name, p in _load().items()
    ]


def generate(
    preset: str,
    output_path: str,
    intensity: float = 0.5,
    seed: int | None = None,
    pitch_shift_semitones: float = 0.0,
) -> dict:
    presets = _load()
    if preset not in presets:
        raise ValueError(f"unknown preset {preset!r}; available: {sorted(presets)}")
    cfg = presets[preset]

    # intensity 0..1 scales pitch (+/-4 semitones around the tuned value),
    # decay length (0.6x..1.4x) and gain (0.7x..1.3x); 0.5 = as tuned
    t = float(min(max(intensity, 0.0), 1.0)) - 0.5
    pitch_mul = 2.0 ** ((t * 8.0 + pitch_shift_semitones) / 12.0)
    time_mul = 1.0 + t * 0.8
    gain_mul = 1.0 + t * 0.6

    layers = []
    gains = []
    for layer in cfg["layers"]:
        layers.append(
            oscillators.synthesize(
                layer["waveform"],
                layer["base_freq_hz"] * pitch_mul,
                int(layer["duration_ms"] * time_mul),
                duty=layer.get("duty", 0.5),
                pitch_envelope=layer.get("pitch_envelope"),
                fm_params=layer.get("fm_params"),
                seed=seed,
            )
        )
        gains.append(layer.get("gain", 1.0) * gain_mul)
    data = oscillators.layer(layers, gains)

    a = cfg["adsr"]
    data = envelope.apply_adsr(
        data,
        a["attack_ms"],
        int(a["decay_ms"] * time_mul),
        a["sustain_level"],
        int(a["release_ms"] * time_mul),
    )

    c = cfg.get("crunch", {})
    data, rate = crunch.apply_crunch(data, c.get("target_sample_rate", 16000))

    if "echo" in cfg:
        e = cfg["echo"]
        data = echo.apply_echo(
            data, rate,
            e.get("delay_ms", 160), e.get("feedback", 0.35),
            e.get("filter_cutoff_hz", 4000), e.get("mix", 0.3),
        )

    data = post.normalize(data)
    data = post.soft_limit(data)
    data = post.fade_out(data, rate)
    return post.write_wav(data, rate, output_path)

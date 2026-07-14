# SNES-Style Sound Effect Generator — Technical Spec

## 1. Purpose

An MCP server exposing tools that let an LLM agent (e.g. Claude Code) synthesize
game sound effects with the sonic character of the SNES SPC700 sound chip —
without requiring actual SNES sample data, emulator ROMs, or hardware.

Output: 16-bit PCM `.wav` files written to a specified path, suitable for direct
use in a game project.

## 2. Non-Goals

- Not a full SPC700/DSP emulator (no S-DSP register-accurate emulation, no
  `.spc`/`.brr` file I/O compatible with real SNES tooling).
- Not a music/tracker tool — this spec covers one-shot and short looped SFX,
  not multi-channel song sequencing.
- Not aiming for bit-exact BRR encoding — aiming for the *perceptual* signature
  (quantization grit, bandwidth limiting, hardware-style envelope, echo).

## 3. Signal Chain

```
Oscillator(s) → Mixer → ADSR Envelope → Pitch/FX Modulation
   → BRR-style Crunch (quantize + downsample) → Echo/FIR
   → Normalize/Limit → WAV Encode
```

Each stage is independently invocable (for iterative sound design) and also
chainable via a single high-level call.

## 4. Core DSP Modules

### 4.1 Oscillator Engine

Generates raw float32 mono PCM at an internal working rate of 32kHz (matches
SNES DSP's native max rate; downsampling happens later in the crunch stage).

Waveform types:
| Type | Params | Notes |
|---|---|---|
| `pulse` | `duty` (0.05–0.95) | classic square/PWM lead |
| `saw` | — | bandlimited (polyBLEP) to avoid harsh digital aliasing beyond what's intentional |
| `triangle` | — | soft tones, low blips |
| `noise` | `seed?` | LFSR-based, mimics SPC700's noise generator (not pure white noise) |
| `fm2op` | `carrier_ratio`, `mod_ratio`, `mod_index` | 2-operator FM for metallic/bell tones |

Supports:
- `base_freq` (Hz) and `duration_ms`
- `pitch_envelope`: list of `{time_ms, semitone_offset}` breakpoints, linearly
  interpolated — covers pitch bends (jumps, lasers, power-ups)
- Multi-oscillator layering via `synthesize_layered(oscillators: [...])`, mixed
  with per-layer gain

### 4.2 ADSR Envelope

Modeled on the SPC700 envelope generator's actual behavior, not a generic
linear ADSR:

- **Attack**: linear ramp to peak, `attack_ms` (SNES range ~0–4.1s; we allow
  0–2000ms as practical default range)
- **Decay**: *exponential* decay from peak down to sustain level (SNES decay
  is a multiplicative/stepped curve, not linear — this is a key part of the
  "hardware" feel)
- **Sustain**: held level (`sustain_level` 0.0–1.0)
- **Release**: exponential decay to zero, `release_ms`

Implementation note: exponential stages implemented as
`level *= exp(-dt / tau)` per sample block, with `tau` derived from the
target duration, rather than a straight `lerp`.

### 4.3 BRR-Style Crunch

Approximates the effect of BRR (Bit Rate Reduction) compression without
implementing the literal 4-predictor-filter codec:

1. **Downsample** working audio from 32kHz to a configurable target
   (`8000`–`32000`Hz, default `16000`Hz) — no anti-aliasing brick-wall filter,
   just a light pre-filter, to allow some aliasing character through (this is
   part of the lo-fi signature).
2. **Quantize** to a reduced effective bit depth by simulating 4-bit ADPCM-like
   step quantization: compute delta between samples, quantize delta to 4-bit
   step range scaled by a per-block adaptive range (mirrors BRR's per-block
   shift/range value), reconstruct.
3. **Block artifacting**: process in 16-sample blocks (matching real BRR block
   size) so quantization error resets/adapts every 16 samples — this produces
   the subtle "stepping" texture on decays and noise.

Params: `target_sample_rate`, `bit_depth` (default 4), `block_size` (default 16).

### 4.4 Echo / FIR Emulator

Approximates the SPC700's built-in echo unit (single delay line + 8-tap FIR
low-pass feedback filter):

- `delay_ms` (SNES native: multiples of 16ms, up to 240ms — we allow free
  values but default to 16ms steps for authenticity)
- `feedback` (0.0–0.95)
- `filter_cutoff` (Hz) — implemented as a simple low-pass in the feedback path
  so repeats get progressively darker, matching hardware
- `mix` (dry/wet, 0.0–1.0)

### 4.5 Post Chain

- Peak normalize to a target dBFS (default −1.0 dBFS)
- Optional soft limiter to prevent clipping after echo feedback buildup
- Optional fade-out (`fade_ms`) to avoid clicks on truncation

## 5. MCP Tool Interface

All tools operate on either a **named in-memory buffer** (so chains can be
built step by step) or accept/return raw sample arrays. A `session_id` groups
related calls for one SFX under design.

### 5.1 `synthesize`
```
synthesize(
  session_id: str,
  waveform: "pulse"|"saw"|"triangle"|"noise"|"fm2op",
  base_freq_hz: float,
  duration_ms: int,
  duty?: float,
  pitch_envelope?: [{time_ms: int, semitone_offset: float}],
  fm_params?: {carrier_ratio: float, mod_ratio: float, mod_index: float},
  gain?: float = 1.0
) -> { session_id, buffer_id, duration_ms, sample_rate }
```

### 5.2 `layer`
```
layer(session_id: str, buffer_ids: [str], gains?: [float]) -> { buffer_id }
```

### 5.3 `apply_adsr`
```
apply_adsr(
  session_id: str, buffer_id: str,
  attack_ms: int, decay_ms: int,
  sustain_level: float, release_ms: int
) -> { buffer_id }
```

### 5.4 `apply_crunch`
```
apply_crunch(
  session_id: str, buffer_id: str,
  target_sample_rate?: int = 16000,
  bit_depth?: int = 4,
  block_size?: int = 16
) -> { buffer_id }
```

### 5.5 `apply_echo`
```
apply_echo(
  session_id: str, buffer_id: str,
  delay_ms?: int = 160, feedback?: float = 0.35,
  filter_cutoff_hz?: float = 4000, mix?: float = 0.3
) -> { buffer_id }
```

### 5.6 `render`
```
render(
  session_id: str, buffer_id: str,
  output_path: str,
  normalize_dbfs?: float = -1.0,
  fade_ms?: int = 5
) -> { file_path, duration_ms, sample_rate, bit_depth }
```

### 5.7 `generate_preset` (high-level convenience)
```
generate_preset(
  preset: "coin_pickup"|"jump"|"laser"|"explosion"|"menu_blip"|
          "powerup"|"hit"|"footstep"|"error"|"select",
  output_path: str,
  intensity?: float = 0.5,   // 0-1, scales pitch/decay/volume
  seed?: int,                // for reproducible noise-based presets
  pitch_shift_semitones?: float = 0
) -> { file_path, duration_ms }
```
Internally chains 5.1–5.6 with tuned parameter sets per preset. Presets are
defined in a versioned config (`presets.json`) so they can be tuned/extended
without code changes.

### 5.8 `list_presets`
```
list_presets() -> [{ name, description, tags: [str] }]
```

### 5.9 `describe_buffer` (debug/inspection)
```
describe_buffer(session_id, buffer_id) -> { duration_ms, sample_rate, peak_dbfs, rms_dbfs }
```

## 6. Data Model

- **Buffers** are float32 numpy arrays kept server-side in memory, keyed by
  `session_id:buffer_id`, evicted after N minutes idle or on `render`.
- No persistence required beyond rendered `.wav` files.
- Internal working sample rate fixed at 32kHz until crunch stage runs.

## 7. Output Format

- WAV, PCM 16-bit, mono (stereo optional post-echo if `stereo_width` param
  added later), sample rate = crunch stage's `target_sample_rate`.
- File naming/path fully controlled by caller (`output_path`), no implicit
  directory assumptions — MCP host handles filesystem access.

## 8. Non-Functional Requirements

- Each tool call should complete in well under 1s for typical SFX (<3s
  duration) — pure numpy/scipy DSP, no external processes.
- Deterministic given a `seed` for noise-based sounds, for reproducibility.
- Stateless across sessions beyond the in-memory buffer cache (safe to
  restart server between unrelated tasks).

## 9. Implementation Stack

- Python 3.11+
- `numpy` for buffer math, `scipy.signal` for filtering/resampling
- Stdlib `wave` (or `soundfile`) for WAV I/O
- MCP server via the official `mcp` Python SDK, stdio transport by default

## 10. Testing / Validation

- Unit tests per DSP stage (e.g. ADSR envelope shape matches expected
  exponential curve within tolerance; crunch stage reduces effective sample
  rate/bit depth as configured).
- Golden-file regression tests: render each preset, compare peak/RMS/spectral
  centroid against stored reference within tolerance (catches accidental
  parameter drift).
- Manual listening pass for the initial preset set before calling v1 done.

## 11. Milestones

1. Oscillator engine + ADSR (playable raw tones)
2. Crunch + echo stages (SNES character achieved)
3. MCP tool wrappers + session/buffer management
4. Initial preset library (10 presets)
5. Preset tuning pass + docs for extending presets

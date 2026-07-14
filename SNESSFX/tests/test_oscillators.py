import numpy as np
import pytest

from snessfx import WORKING_RATE, oscillators


def test_length_matches_duration():
    buf = oscillators.synthesize("pulse", 440, 500)
    assert len(buf) == WORKING_RATE // 2
    assert buf.dtype == np.float32


@pytest.mark.parametrize("waveform", oscillators.WAVEFORMS)
def test_all_waveforms_bounded(waveform):
    buf = oscillators.synthesize(waveform, 440, 100, seed=42)
    assert np.max(np.abs(buf)) <= 1.001
    assert np.max(np.abs(buf)) > 0.1


def test_unknown_waveform_rejected():
    with pytest.raises(ValueError):
        oscillators.synthesize("sine", 440, 100)


def test_noise_deterministic_with_seed():
    a = oscillators.synthesize("noise", 0, 100, seed=7)
    b = oscillators.synthesize("noise", 0, 100, seed=7)
    assert np.array_equal(a, b)
    c = oscillators.synthesize("noise", 0, 100, seed=8)
    assert not np.array_equal(a, c)


def test_pitch_envelope_shifts_frequency():
    # An octave-up bend should end with roughly double the zero crossings per ms
    flat = oscillators.synthesize("triangle", 440, 400)
    bent = oscillators.synthesize(
        "triangle", 440, 400,
        pitch_envelope=[{"time_ms": 0, "semitone_offset": 12},
                        {"time_ms": 400, "semitone_offset": 12}],
    )
    zc = lambda x: np.sum(np.diff(np.sign(x)) != 0)
    assert zc(bent) == pytest.approx(2 * zc(flat), rel=0.05)


def test_layer_mixes_and_pads():
    a = oscillators.synthesize("triangle", 440, 100)
    b = oscillators.synthesize("triangle", 440, 200)
    mixed = oscillators.layer([a, b], [0.5, 0.5])
    assert len(mixed) == len(b)
    assert np.allclose(mixed[len(a):], 0.5 * b[len(a):], atol=1e-6)

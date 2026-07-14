import wave

import numpy as np
import pytest

from snessfx import WORKING_RATE, oscillators
from snessfx.crunch import apply_crunch
from snessfx.echo import apply_echo
from snessfx.post import fade_out, normalize, soft_limit, write_wav


def test_crunch_downsamples():
    buf = oscillators.synthesize("triangle", 440, 500)
    out, rate = apply_crunch(buf, target_sample_rate=16000)
    assert rate == 16000
    assert len(out) == pytest.approx(len(buf) / 2, rel=0.01)


def test_crunch_adds_quantization_error():
    buf = oscillators.synthesize("triangle", 440, 200)
    out, _ = apply_crunch(buf, target_sample_rate=32000)  # no resample, pure quantize
    assert not np.allclose(out, buf, atol=1e-4)
    # but stays close to the original signal overall (the first block can
    # deviate more, since quantization starts from an assumed zero sample)
    assert np.sqrt(np.mean((out - buf) ** 2)) < 0.1


def test_crunch_rejects_bad_rate():
    with pytest.raises(ValueError):
        apply_crunch(np.zeros(100, np.float32), target_sample_rate=4000)


def test_echo_extends_tail_and_repeats():
    buf = np.zeros(1000, dtype=np.float32)
    buf[0] = 1.0
    out = apply_echo(buf, 16000, delay_ms=10, feedback=0.5, mix=0.5)
    assert len(out) > len(buf)
    delay = 160  # 10ms at 16kHz
    assert abs(out[delay]) > 0.05  # first echo present


def test_normalize_hits_target():
    buf = 0.1 * oscillators.synthesize("triangle", 440, 100)
    out = normalize(buf, -1.0)
    assert np.max(np.abs(out)) == pytest.approx(10 ** (-1.0 / 20.0), rel=1e-3)


def test_soft_limit_caps_output():
    buf = np.array([0.5, 1.5, -2.0], dtype=np.float32)
    out = soft_limit(buf)
    assert out[0] == pytest.approx(0.5)
    assert np.max(np.abs(out)) <= 1.0


def test_fade_out_reaches_zero():
    buf = np.ones(1000, dtype=np.float32)
    out = fade_out(buf, 16000, fade_ms=10)
    assert out[-1] == 0.0
    assert out[0] == 1.0


def test_write_wav_roundtrip(tmp_path):
    buf = oscillators.synthesize("pulse", 440, 100)
    path = tmp_path / "sub" / "test.wav"
    info = write_wav(buf, 16000, str(path))
    assert path.exists()
    with wave.open(str(path)) as w:
        assert w.getnchannels() == 1
        assert w.getsampwidth() == 2
        assert w.getframerate() == 16000
        assert w.getnframes() == len(buf)
    assert info["sample_rate"] == 16000
    assert info["bit_depth"] == 16

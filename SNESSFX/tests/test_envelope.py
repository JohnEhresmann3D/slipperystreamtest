import numpy as np

from snessfx import WORKING_RATE
from snessfx.envelope import apply_adsr


def _ones(ms):
    return np.ones(int(WORKING_RATE * ms / 1000), dtype=np.float32)


def test_attack_ramps_from_zero_to_peak():
    out = apply_adsr(_ones(1000), attack_ms=100, decay_ms=100, sustain_level=0.5, release_ms=100)
    a = int(WORKING_RATE * 0.1)
    assert out[0] == 0.0
    assert out[a - 1] > 0.99


def test_decay_is_exponential_not_linear():
    out = apply_adsr(_ones(1000), attack_ms=0, decay_ms=400, sustain_level=0.1, release_ms=0)
    d = int(WORKING_RATE * 0.4)
    midpoint = out[d // 2]
    linear_mid = (1.0 + 0.1) / 2
    # Exponential decay is below the linear chord at the midpoint
    assert midpoint < linear_mid - 0.05


def test_sustain_level_held():
    out = apply_adsr(_ones(1000), attack_ms=50, decay_ms=100, sustain_level=0.6, release_ms=100)
    mid = int(WORKING_RATE * 0.5)
    assert abs(out[mid] - 0.6) < 0.01


def test_release_ends_near_zero():
    out = apply_adsr(_ones(500), attack_ms=10, decay_ms=50, sustain_level=0.5, release_ms=100)
    assert abs(out[-1]) < 0.02


def test_stages_truncated_when_buffer_short():
    out = apply_adsr(_ones(50), attack_ms=100, decay_ms=100, sustain_level=0.5, release_ms=100)
    assert len(out) == int(WORKING_RATE * 0.05)
    assert np.isfinite(out).all()

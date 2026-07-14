import wave

import pytest

from snessfx import presets

PRESET_NAMES = [p["name"] for p in presets.list_presets()]


def test_ten_presets_available():
    assert len(PRESET_NAMES) == 10


@pytest.mark.parametrize("name", PRESET_NAMES)
def test_preset_renders_valid_wav(name, tmp_path):
    path = tmp_path / f"{name}.wav"
    info = presets.generate(name, str(path), seed=42)
    assert path.exists()
    with wave.open(str(path)) as w:
        assert w.getnframes() > 0
        assert w.getframerate() == info["sample_rate"]


def test_unknown_preset_rejected(tmp_path):
    with pytest.raises(ValueError):
        presets.generate("kaboom", str(tmp_path / "x.wav"))


def test_seed_reproducible(tmp_path):
    p1, p2 = tmp_path / "a.wav", tmp_path / "b.wav"
    presets.generate("explosion", str(p1), seed=7)
    presets.generate("explosion", str(p2), seed=7)
    assert p1.read_bytes() == p2.read_bytes()


def test_intensity_changes_output(tmp_path):
    p1, p2 = tmp_path / "a.wav", tmp_path / "b.wav"
    presets.generate("jump", str(p1), intensity=0.2)
    presets.generate("jump", str(p2), intensity=0.9)
    assert p1.read_bytes() != p2.read_bytes()

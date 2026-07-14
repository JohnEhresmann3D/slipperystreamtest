"""Render every preset to out/ for a listening pass."""

from pathlib import Path

from snessfx import presets

out = Path(__file__).parent.parent / "out"
for p in presets.list_presets():
    info = presets.generate(p["name"], str(out / f"{p['name']}.wav"), seed=42)
    print(f"{p['name']:12s} {info['duration_ms']:5d}ms @ {info['sample_rate']}Hz")

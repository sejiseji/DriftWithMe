# ruff: noqa: E402
"""Generate exact atmosphere dithering thresholds for 0<=x,y<256."""

import hashlib
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "src"))
from drift_with_me.render import Renderer

data = bytes(Renderer.atmosphere_dither_threshold(x, y) for y in range(256) for x in range(256))
path = root / "src/drift_with_me/assets/atmosphere_thresholds.bin"
path.write_bytes(data)
print(len(data), hashlib.sha256(data).hexdigest())

# ruff: noqa: E402
"""Regenerate the exact reference-scale cloud silhouette from the game's current profile."""

import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "src"))
from drift_with_me.cloud_shadow import LEVELS, LOBES, projected_runs
from drift_with_me.config import load_runtime_config
from drift_with_me.math3d import AffineCameraState, AffineProjectionProfile, Vec3

config = load_runtime_config().raw
profile = AffineProjectionProfile.from_config(config)
camera = AffineCameraState(
    Vec3(0, 0, 0),
    profile,
    1.0,
    0.5,
    0.5,
    profile.reference_viewport_width,
    profile.reference_viewport_height,
)
runs = projected_runs(camera)
result = {
    "schema": 1,
    "matrix": [
        profile.basis_x.x,
        profile.basis_x.y,
        profile.basis_z.x,
        profile.basis_z.y,
        camera.effective_scale,
    ],
    "levels": LEVELS,
    "lobes": LOBES,
    "runs": runs,
}
output = root / "src/drift_with_me/data/cloud_shadow_reference.json"
output.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
print(f"{sum(map(len, runs))} spans, {output.stat().st_size} bytes")

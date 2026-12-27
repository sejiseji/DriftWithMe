# ruff: noqa: E402
"""Generate immutable grass-edge transition cells for the authored map."""

import json
import sys
from dataclasses import astuple
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "src"))
from drift_with_me.config import load_runtime_config
from drift_with_me.render import Renderer
from drift_with_me.world import load_world_data

config = load_runtime_config().raw["grassland_micro"]
world = load_world_data()
r = Renderer(None)
r._allow_static_grass_transition = False
records = []
for area in config["areas"]:
    rect = r.grassland_micro_world_rect(world, area)
    color = r.clamped_palette_color(area.get("base_color", config.get("base_color", 3)))
    soft = r.grassland_transition_soft_color(area, config, color)
    transition = r.grassland_transition_world(area, config)
    tile = r.grassland_transition_cell_world(area, config)
    phase = int(area.get("phase", config.get("phase", 0)))
    cells = r.grassland_transition_cells(rect, area, config, color, soft, transition, tile, phase)
    records.append(
        {
            "signature": [list(rect), area, config, color, soft, transition, tile, phase],
            "cells": [astuple(c) for c in cells],
        }
    )
path = root / "src/drift_with_me/data/grass_transition_reference.json"
path.write_text(
    json.dumps({"schema": 1, "records": records}, separators=(",", ":")) + "\n", encoding="utf-8"
)
print(sum(len(r["cells"]) for r in records), path.stat().st_size)

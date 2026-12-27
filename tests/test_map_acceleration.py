"""Actual WorldData culling and ground pixels must match the original math."""

from dataclasses import replace

from drift_with_me import map_acceleration as accel
from drift_with_me.config import load_runtime_config
from drift_with_me.math3d import (
    AffineProjectionProfile,
    CameraState,
    Vec3,
    affine_camera_from_perspective,
)
from drift_with_me.render import Renderer
from drift_with_me.world import load_world_data


def cases():
    rt = load_runtime_config()
    w = load_world_data()
    base = CameraState.from_config(rt.raw, Vec3(w.spawn_x, 0, w.spawn_z), 512, 236)
    profile = AffineProjectionProfile.from_config(rt.raw)
    for x, z in [(160, 160), (400, 300), (928, 144), (936, 274), (848, 888)]:
        for zoom in [0.65, 1.0, 1.55]:
            for yaw in [-20.0, 20.0, 65.0]:
                c = replace(base, target=Vec3(x, 0, z), distance=base.distance / zoom, yaw_deg=yaw)
                yield c
                yield affine_camera_from_perspective(c, profile, base_distance=base.distance)


def test_visible_query_matches_off(monkeypatch):
    world = load_world_data()
    cameras = list(cases())
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "off")
    expected = [world.query_visible_static_objects(c, 8.0) for c in cameras]
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "python")
    assert [world.query_visible_static_objects(c, 8.0) for c in cameras] == expected
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "auto")
    fresh = load_world_data()
    assert [fresh.query_visible_static_objects(c, 8.0) for c in cameras] == expected


def test_decal_pixels_match_off(monkeypatch):
    pixels = tuple((x, y, "5") for y in range(136) for x in range(64) if (x + y) % 5)
    for c in list(cases())[::8]:
        for step in [1, 2]:
            monkeypatch.setenv("DRIFT_ACCEL_MODE", "off")
            expected = list(
                Renderer.project_ground_source_pixels(c, pixels, 930.0, 170.0, 0.5, 0.4, step)
            )
            monkeypatch.setenv("DRIFT_ACCEL_MODE", "python")
            assert (
                list(Renderer.project_ground_source_pixels(c, pixels, 930.0, 170.0, 0.5, 0.4, step))
                == expected
            )
            monkeypatch.setenv("DRIFT_ACCEL_MODE", "auto")
            assert (
                list(Renderer.project_ground_source_pixels(c, pixels, 930.0, 170.0, 0.5, 0.4, step))
                == expected
            )


def test_failed_backend_falls_back(monkeypatch):
    monkeypatch.setattr(accel, "_ground_runtime_failed", False)
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "auto")

    class Broken:
        def __init__(self, _):
            pass

        def flags(self, _):
            raise RuntimeError("wasm")

        def call(self, *_):
            raise RuntimeError("wasm")

    monkeypatch.setattr(accel, "_factory", lambda _: Broken)
    w = load_world_data()
    c = next(cases())
    actual = w.query_visible_static_objects(c, 8.0)
    pixels = ((0, 0, "5"), (1, 0, "6"))
    result = list(Renderer.project_ground_source_pixels(c, pixels, 930.0, 170.0, 0.5, 0.4, 1))
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "off")
    assert actual == w.query_visible_static_objects(c, 8.0)
    assert result == list(
        Renderer.project_ground_source_pixels(c, pixels, 930.0, 170.0, 0.5, 0.4, 1)
    )


def test_quad_cache_keeps_original_semantics(monkeypatch):
    import math
    import random

    from drift_with_me.math3d import ProjectedPoint

    rng = random.Random(43)
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "off")
    original = Renderer(None)
    monkeypatch.setenv("DRIFT_ACCEL_MODE", "python")
    optimized = Renderer(None)
    cases = [
        tuple(ProjectedPoint(rng.uniform(-100, 100), rng.uniform(-100, 100), 1.0) for _ in range(4))
        for _ in range(100)
    ]
    cases += [
        (None,) * 4,
        tuple(ProjectedPoint(0.0, 0.0, 1.0) for _ in range(4)),
        tuple(ProjectedPoint(math.nan, 0.0, 1.0) for _ in range(4)),
    ]
    for corners in cases:
        for _ in range(100):
            x, y = rng.uniform(-200, 200), rng.uniform(-200, 200)
            assert optimized.point_in_projected_quad(
                x, y, corners
            ) == original.point_in_projected_quad(x, y, corners)


def test_copied_world_does_not_share_native_or_wasm_handle(monkeypatch):
    from copy import deepcopy

    monkeypatch.setenv("DRIFT_ACCEL_MODE", "auto")
    world = load_world_data()
    c = next(cases())
    query = world.query_visible_static_objects(c, 8.0)
    twin = deepcopy(world)
    assert twin._visibility_acceleration_cache is None
    assert twin.query_visible_static_objects(c, 8.0) == query
    assert twin._visibility_acceleration_cache is not world._visibility_acceleration_cache


def test_baked_atmosphere_thresholds_match_exact_old_function():
    table = Renderer._atmosphere_reference_thresholds()
    assert len(table) == 65536
    assert table == bytes(
        Renderer.atmosphere_dither_threshold(x, y) for y in range(256) for x in range(256)
    )
    for w, h, cells in ((64, 64, 2), (32, 72, 4), (128, 64, 7), (31, 31, 16)):
        expected = tuple(
            y * w + x
            for y in range(h)
            for x in range(w)
            if Renderer.atmosphere_dither_threshold(x, y) < cells
        )
        assert Renderer._atmosphere_fog_offsets(w, h, cells) == expected


def test_grass_transition_reference_matches_exact_original_cells():
    cfg = load_runtime_config().raw["grassland_micro"]
    area = cfg["areas"][0]
    w = load_world_data()
    original = Renderer(None)
    original._allow_static_grass_transition = False
    optimized = Renderer(None)
    rect = original.grassland_micro_world_rect(w, area)
    color = original.clamped_palette_color(area.get("base_color", cfg.get("base_color", 3)))
    soft = original.grassland_transition_soft_color(area, cfg, color)
    transition = original.grassland_transition_world(area, cfg)
    tile = original.grassland_transition_cell_world(area, cfg)
    phase = int(area.get("phase", cfg.get("phase", 0)))
    args = (rect, area, cfg, color, soft, transition, tile, phase)
    expected = original.grassland_transition_cells(*args)
    actual = optimized.grassland_transition_cells(*args)
    assert actual == expected and actual

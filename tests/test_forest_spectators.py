from dataclasses import replace
from math import isclose
from types import SimpleNamespace

import pytest

from drift_with_me.config import load_runtime_config
from drift_with_me.forest_spectators import draw_commands, placements, pose, reaction
from drift_with_me.math3d import (
    AffineProjectionProfile,
    CameraState,
    Vec3,
    affine_camera_from_perspective,
)
from drift_with_me.render import ScreenRect
from drift_with_me.world import WorldRect


def test_spectators_stagger_entry_and_victory():
    assert pose("COMBAT_ENTRY", 0.0, 0.0, 0) is None
    assert pose("COMBAT_ENTRY", 0.17, 0.17, 0)
    assert pose("COMBAT_ENTRY", 0.17, 0.17, 1) is None
    assert pose("VICTORY_CUE", 4.0, 0.16, 0)[1] > 0
    assert pose("VICTORY_CUE", 4.0, 0.16, 1)[1] == 0
    assert pose("COMBAT_EXIT_PLAYER_KNOCKBACK", 4.0, 0.27, 0) is None
    assert pose("COMBAT_RESTORE_JUMP", 4.0, 0.0, 0) is None


def test_worry_capture_victory_are_driven_by_game_state():
    s = SimpleNamespace(
        phase="PARRY_RESOLVE",
        result="failure",
        failed_round_count=0,
        elapsed_sec=1.0,
        spectator_capture_at_sec=None,
    )
    assert reaction(s) == "worry"
    s.phase = "PARRY_TIMING"
    assert reaction(s) == ""
    s.phase = "PERFECT_ZAP_WINDOW"
    s.spectator_capture_at_sec = 0.9
    assert reaction(s) == "capture"
    s.elapsed_sec = 1.6
    assert reaction(s) == ""
    s.phase = "VICTORY_CUE"
    assert reaction(s) == "victory"


def test_scoped_to_individual_battle():
    renderer = SimpleNamespace()
    assert draw_commands(renderer, SimpleNamespace(combat_session=None), None, None) == []
    model = SimpleNamespace(
        combat_session=SimpleNamespace(phase="PARRY_TIMING"), swarm_presentation=object()
    )
    assert draw_commands(renderer, model, None, None) == []


def setup(affine=True):
    cfg = load_runtime_config().raw
    target = Vec3(404, 0, 404)
    c = CameraState.from_config(cfg, target, 512, 236, zoom=1.45)
    c = replace(c, anchor_y=0.53)
    if affine:
        c = affine_camera_from_perspective(
            c, AffineProjectionProfile.from_config(cfg), base_distance=480
        )
    snap = SimpleNamespace(
        player=SimpleNamespace(x=400, z=400), enemy=SimpleNamespace(x=408, z=408)
    )
    s = SimpleNamespace(
        phase="PARRY_TIMING",
        elapsed_sec=3.1,
        phase_elapsed_sec=0.2,
        failed_round_count=0,
        spectator_capture_at_sec=None,
        opening_visual_cue=False,
        snapshot=snap,
    )
    m = SimpleNamespace(
        combat_session=s,
        config=cfg,
        world=SimpleNamespace(
            visual_ground_rect=WorldRect(0, 0, 1000, 1000),
        ),
    )
    return m, c


@pytest.mark.parametrize("affine", [True, False])
def test_all_cast_have_fixed_world_anchors_and_follow_shake(affine):
    m, c = setup(affine)
    if affine:
        shifted = replace(c, fx_offset_x=7, fx_offset_y=-3)
        zoomed = replace(c, zoom=c.zoom * 1.11)
    else:
        shifted = replace(c, anchor_x=c.anchor_x + 7 / 512, anchor_y=c.anchor_y - 3 / 236)
        zoomed = replace(c, distance=c.distance / 1.11)
    spots = tuple(placements(m, c))
    assert len(spots) == 24
    assert {spot[0] for _, spot, _ in spots} == {"acorn", "leaf", "mole", "wiggler", "fluff"}
    assert spots == tuple(placements(m, shifted)) == tuple(placements(m, zoomed))
    for _, _, p in spots:
        a, b, z = (view.project(p) for view in (c, shifted, zoomed))
        assert isclose(b.x - a.x, 7)
        assert isclose(b.y - a.y, -3)
        assert abs(z.x - 256) > abs(a.x - 256)


def test_render_commands_respect_reserved_screen_area():
    m, c = setup()
    renderer = SimpleNamespace(pyxel=None)
    both = draw_commands(renderer, m, c, None)
    only_right = draw_commands(renderer, m, c, ScreenRect(0, 0, 260, 236))
    assert 4 <= len(only_right) < len(both)
    assert all(
        cmd.draw.args[1].x > 260 for cmd in only_right if int(cmd.stable_id.split(":")[-1]) < 16
    )


def test_foreground_spans_below_center_without_crossing_into_hud():
    m, c = setup()
    renderer = SimpleNamespace(pyxel=None)
    protected = ScreenRect(150, 0, 195, 236)
    base = draw_commands(renderer, m, c, protected)
    front = [cmd for cmd in base if int(cmd.stable_id.split(":")[-1]) >= 16]
    assert len(front) == 8
    assert any(150 < cmd.draw.args[1].x < 300 for cmd in front)
    assert all(cmd.draw.args[1].y >= 200 for cmd in front)
    # Move the stage abruptly up and right. No foreground can cover the
    # controls, and a camera pullup cannot move the foreground into combat.
    shifted = replace(c, fx_offset_x=35, fx_offset_y=-24)
    moved = draw_commands(renderer, m, shifted, protected)
    front_moved = [cmd for cmd in moved if int(cmd.stable_id.split(":")[-1]) >= 16]
    assert 0 < len(front_moved) < len(front)
    for cmd in front_moved:
        p, zoom = cmd.draw.args[1:3]
        assert p.y - 18 * zoom >= 179
        assert p.x + 8 * zoom < 335


def test_failed_parry_speech_never_sits_under_enemy_timing_panel(monkeypatch):
    from drift_with_me import forest_spectators

    m, camera = setup()
    renderer = SimpleNamespace(pyxel=SimpleNamespace(Font=object()))
    m.combat_session.phase = "PARRY_RESOLVE"
    m.combat_session.result = "failure"
    m.combat_session.enemy_id = "urchin"
    m.combat_session.spectator_voice_variant = 0
    m.enemy_by_id = lambda _: SimpleNamespace(kind="abnormal")
    monkeypatch.setattr(
        forest_spectators,
        "_speech_font",
        lambda _: SimpleNamespace(text_width=lambda t: 10 * len(t)),
    )

    def boxes():
        return [
            cmd.draw.args[1]
            for cmd in draw_commands(renderer, m, camera, ScreenRect(151, 0, 205, 236))
            if cmd.stable_id.startswith("forest_speech:")
        ]

    baseline = boxes()
    assert len(baseline) == 2
    # Match a wide enemy-specific bar whose leading edge crosses the first voice.
    covered = baseline[0]
    renderer._forest_speech = None
    m.combat_parry_timing_bar_rect_ref = lambda *, session: (
        covered.x,
        covered.y,
        covered.width,
        covered.height,
    )
    adjusted = boxes()
    assert adjusted != baseline
    assert not any(covered.overlaps(box) for box in adjusted)


@pytest.mark.parametrize("kind", ["acorn", "leaf", "mole", "fluff", "wiggler"])
def test_cached_body_runs_preserve_sprite_geometry(kind):
    from drift_with_me.forest_spectators import _SPRITES, _body_runs, _runs

    rows = _SPRITES[kind]
    span = len(rows[0])
    for blink in (False, True):
        for mirror in (False, True):
            body = _body_runs(kind, blink, mirror)
            assert body is _body_runs(kind, blink, mirror)
            for raw, transformed in zip(_runs(kind, blink), body, strict=True):
                x, y, width, color = raw
                dx, ry, w, c, upper, amplitude = transformed
                left = span - x - width if mirror else x
                assert (dx + span // 2, ry, w, c) == (left, y, width, color)
                assert upper == (1 - y / (len(rows) - 1)) ** 2
                assert amplitude == (1 - y / len(rows)) * 2

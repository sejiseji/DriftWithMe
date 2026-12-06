from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict

import pytest

from drift_with_me import opening_combat_cue as cue
from drift_with_me.hex_assets import SpritePlacement
from drift_with_me.model import InputIntent
from test_combat_resources import (
    make_model,
    start_fast_abnormal_combat,
    start_fast_combat,
    step_to_combat_phase,
)


@pytest.mark.parametrize("start", [start_fast_combat, start_fast_abnormal_combat])
def test_enemy_winds_up_then_strikes_in_existing_window(start):
    model, camera = make_model()
    enemy = start(model, camera)
    step_to_combat_phase(model, camera, "PARRY_TIMING")
    session = model.combat_session
    assert session is not None and session.opening_visual_cue
    marker = session.marker_positions[0]
    sweep = model.combat_parry_sweep_sec()
    radius = model.combat_parry_hit_radius_normalized(session)
    start_window = marker - radius
    session.timing_elapsed_sec = (start_window - 0.03) * sweep
    assert cue.enemy_pose(model, enemy.id)[0] < 0.95
    assert not cue.enemy_pose(model, enemy.id)[1]
    session.timing_elapsed_sec = (start_window + radius * 0.25) * sweep
    assert cue.enemy_pose(model, enemy.id) == (1.08, True)
    assert cue.enemy_pose(model, "some-other-enemy") == (1.0, False)
    session.timing_elapsed_sec = (marker + radius + 0.005) * sweep
    assert not cue.enemy_pose(model, enemy.id)[1]
    session.timing_elapsed_sec = marker * sweep
    session.marker_judgements = ("HIT", *session.marker_judgements[1:])
    assert not cue.enemy_pose(model, enemy.id)[1]
    model.combat_session = None
    model.start_contact_combat(enemy, [])
    assert model.combat_session is not None and not model.combat_session.opening_visual_cue


def test_fuse_only_lifts_after_bubble_while_finisher_is_available():
    model, camera = make_model()
    start_fast_abnormal_combat(model, camera)
    s = model.combat_session
    assert s is not None
    s.phase = "PERFECT_BUBBLE_WINDOW"
    assert cue.fuse_pose(model) == 0
    s.bubble_used = True
    s.phase = "PERFECT_ZAP_WINDOW"
    assert 0 < cue.fuse_pose(model) < 1
    s.phase_elapsed_sec = 0.14
    assert cue.fuse_pose(model) == 1
    model.energy = 0
    assert cue.fuse_pose(model) == 0


def test_sampling_cues_does_not_change_combat_input_events_or_resources():
    model, camera = make_model()
    enemy = start_fast_abnormal_combat(model, camera)
    step_to_combat_phase(model, camera, "PARRY_TIMING")
    reference = deepcopy(model)
    assert reference.combat_session is not None
    reference.combat_session.opening_visual_cue = False
    for i in range(100):
        intent = InputIntent(barrier=i % 5 == 0)
        cue.enemy_pose(model, enemy.id)
        cue.fuse_pose(model)
        assert model.step(intent, camera, 1 / 60) == reference.step(intent, camera, 1 / 60)
        assert (model.water, model.energy) == (reference.water, reference.energy)
        if model.combat_session is None:
            assert reference.combat_session is None
            break
        assert reference.combat_session is not None
        a, b = (asdict(s) for s in (model.combat_session, reference.combat_session))
        assert {k: v for k, v in a.items() if k != "opening_visual_cue"} == {
            k: v for k, v in b.items() if k != "opening_visual_cue"
        }


def test_sprite_reshapes_about_unchanged_anchor():
    before = SpritePlacement(100, 80, 10, 2, False, 80, 55, 80, 40, 120, 80)
    after = cue.scale_at_anchor(before, 0.75)
    assert (after.anchor_x, after.anchor_y, after.depth) == (100, 80, 10)
    assert after.rect == (85, 50, 30, 30)
    assert after.blt_y == 60

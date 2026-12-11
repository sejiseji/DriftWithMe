import pytest

from drift_with_me.octopus_parry import arm_pose, draw_arm


def test_anticipation_never_reveals_a_hit_and_sweep_only_follows_a_success():
    assert arm_pose("ENEMY_WINDUP", 1.0, 0, None) is None
    assert arm_pose("PARRY_TIMING", 0.7, 0, None) is None
    loaded = arm_pose("PARRY_TIMING", 1.0, 0, None)
    assert loaded is not None and loaded.sweep == 0.0
    for result in ("perfect", "defense_success", "failure"):
        assert arm_pose("PARRY_TIMING", 1.0, 0, result) == loaded
    assert arm_pose("PARRY_RESOLVE", 1.0, 0, "perfect") == loaded
    miss = arm_pose("PARRY_RESOLVE", 1.0, 0.12, "failure")
    assert miss is not None and miss.reveal < loaded.reveal and miss.sweep == 0.0
    for result in ("perfect", "defense_success"):
        peak = arm_pose("PARRY_RESOLVE", 1.0, 0.07, result)
        assert peak is not None and peak.reveal == peak.sweep == 1.0
        assert arm_pose("PARRY_RESOLVE", 1.0, 0.44, result) is None
    assert arm_pose("PARRY_RESOLVE", 1.0, 0.26, "failure") is None


@pytest.mark.parametrize("sign", [-1, 1])
def test_draw_calls_are_local_bounded_and_deterministic(sign):
    class Canvas:
        def __init__(self):
            self.calls = []

        def __getattr__(self, name):
            return lambda *args: self.calls.append((name, args))

    result = Canvas()
    peak = arm_pose("PARRY_RESOLVE", 1.0, 0.08, "perfect")
    assert peak is not None
    draw_arm(result, (100, 140), (100 + sign * 38, 117), 1, peak)
    twin = Canvas()
    draw_arm(twin, (100, 140), (100 + sign * 38, 117), 1, peak)
    assert 60 < len(result.calls) <= 110 and result.calls == twin.calls
    assert {kind for kind, _ in result.calls} == {"elli", "ellib", "line", "tri"}


def test_arm_does_not_draw_before_or_during_any_first_fight_cue():
    from drift_with_me.octopus_parry import opening_rise_start
    from drift_with_me.opening_combat_cue import enemy_pose
    from test_combat_resources import make_model, start_fast_combat, step_to_combat_phase

    model, camera = make_model()
    enemy = start_fast_combat(model, camera)
    step_to_combat_phase(model, camera, "PARRY_TIMING")
    session = model.combat_session
    assert session is not None and session.opening_visual_cue
    radius = model.combat_parry_hit_radius_normalized(session)
    for pattern in model.combat_marker_patterns("normal"):
        session.marker_positions = pattern
        start = opening_rise_start(pattern, radius)
        visible_cues = 0
        for step in range(501):
            slider = step / 500
            session.timing_elapsed_sec = slider * model.combat_parry_sweep_sec()
            scale, striking = enemy_pose(model, enemy.id)
            if scale != 1 or striking:
                visible_cues += 1
                assert arm_pose(session.phase, slider, 0, None, start) is None
        assert visible_cues >= 10


def test_late_opening_cue_cannot_discontinuously_jump_into_an_extended_arm():
    from drift_with_me.octopus_parry import opening_rise_start

    start = opening_rise_start((0.4, 0.7, 0.95), 0.06)
    assert start == 1.0
    assert arm_pose("PARRY_TIMING", 1, 0, None, start) is None
    assert arm_pose("PARRY_RESOLVE", 1, 0, "defense_success", start) is None
    assert arm_pose("PARRY_RESOLVE", 1, 0.09, "defense_success", start) is not None


@pytest.mark.parametrize("kind", ["normal", "abnormal"])
@pytest.mark.parametrize("species", ["urchin", "electric_nudibranch", "unknown"])
def test_individual_enemy_eligibility_and_zigzag_warning(kind, species):
    from drift_with_me.render import Renderer
    from test_combat_resources import make_model, start_fast_combat

    model, camera = make_model()
    enemy = start_fast_combat(model, camera)
    enemy.kind = kind
    enemy.species = species
    renderer = Renderer(None)
    session = model.combat_session
    assert session is not None
    session.opening_visual_cue = False
    session.phase = "PARRY_TIMING"
    session.timing_elapsed_sec = 0.97 * model.combat_parry_sweep_sec()
    actor = renderer.player_actor_presentation(model, camera)
    allowed = species != "unknown"
    has_warning = species == "electric_nudibranch" and kind == "abnormal"
    assert (renderer.octopus_parry_command(model, camera, actor) is not None) == (
        allowed and not has_warning
    )
    session.phase = "PARRY_RESOLVE"
    session.phase_elapsed_sec = 0.14
    session.result = "perfect"
    actor = renderer.player_actor_presentation(model, camera)
    assert (renderer.octopus_parry_command(model, camera, actor) is not None) == allowed
    model.swarm_presentation = object()
    assert renderer.octopus_parry_command(model, camera, actor) is None

"""July inspection captions and an angle-specific in-story puzzle hint."""

from types import SimpleNamespace

import pytest

from drift_with_me.flowerbed import BED_ID, FUJI_ID, install_flowerbed_world
from drift_with_me.july_week4 import PARK
from drift_with_me.ring_linkage import LINKED_INITIAL, solution_counts
from drift_with_me.save_state import decode, encode, snapshot
from test_july_week3 import app3, parent_ready
from test_july_week4 import field_app


def inspect(app, ident):
    target = app.world.object_by_id(ident)
    assert target is not None
    app.model.player.x, app.model.player.z = target.x, target.z - 4
    events = []
    app.model.try_start_interaction(events, None)
    assert [(e.kind, e.target_id) for e in events] == [("interaction_started", ident)]
    app.process_events(events)


@pytest.mark.parametrize("week,setup", [(3, app3), (4, field_app)])
def test_flowers_are_not_fuji_and_observation_resumes_without_goal_flags(week, setup):
    app, _ = setup()
    install_flowerbed_world(app)
    name = f"week{week}"
    progress_attr, dialogue_attr = name + "_progress", name + "_dialogue"
    update = getattr(app, f"update_july_week{week}")
    advance = getattr(app, f"advance_week{week}_dialogue")

    inspect(app, BED_ID)
    progress = getattr(app.office, progress_attr)
    assert not progress.fuji_seen
    dialogue = getattr(app, dialogue_attr)
    assert dialogue.target_id == BED_ID and dialogue.lines[0][0] == "ジャック"
    assert "花" in dialogue.lines[0][1]
    app.office = decode(encode(snapshot(app)))[1][app.work_week]
    setattr(app, dialogue_attr, None)
    assert update(0)
    assert getattr(app, dialogue_attr).lines == dialogue.lines
    assert advance()
    assert not getattr(app.office, progress_attr).fuji_seen

    if week == 4:
        assert app.begin_week4_target(PARK)
        while app.week4_dialogue:
            assert advance()
        assert app.office.week4_progress.park_seen
        assert not app.office.week4_progress.ready

    inspect(app, FUJI_ID)
    assert getattr(app, dialogue_attr).target_id == "fuji"
    assert getattr(app, dialogue_attr).lines[0][0] == "フジ"
    assert advance()
    assert getattr(app.office, progress_attr).fuji_seen
    if week == 4:
        assert app.office.week4_progress.ready


@pytest.mark.parametrize("state", ("initial", "rotated", "helped", "undone"))
def test_story_ring_hints_only_for_unmodified_layout_and_linkage(state):
    app, _ = app3()
    parent_ready(app)
    assert app.open_story_ring()
    app.pointer_snapshot = SimpleNamespace(pressed=False)
    app.ring_intro_done = True
    puzzle = app.ring_preview
    if state in {"rotated", "undone"}:
        assert puzzle.rotate(-1) and puzzle.tick(1)
        assert tuple(puzzle.angles) != LINKED_INITIAL
        assert sum(min(c, 12 - c) for c in solution_counts(puzzle.angles)) == 6
        if state == "undone":
            assert puzzle.undo()
    elif state == "helped":
        assert puzzle.assist()
        assert tuple(puzzle.angles) == LINKED_INITIAL  # Links, not angles, changed.
    app.presentation_time += 11
    assert app.update_july_week3(0)
    expected = state in {"initial", "undone"}
    assert app.ring_idle_hint_visible() is expected
    assert app.ring_idle_hint.shown_once is expected

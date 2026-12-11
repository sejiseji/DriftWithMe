from types import SimpleNamespace

import pytest

from drift_with_me.august_patrol import BY_ID
from drift_with_me.east_site import SITE_FACTS, SITE_SCENERY_TEXT
from drift_with_me.ui_text import TextResources
from test_august_patrol import patrol_app
from test_august_wave1 import dispatch


def approach_and_interact(app, target_id):
    target = app.world.object_by_id(target_id)
    assert target.inspectable
    app.model.player.x, app.model.player.z = target.x, target.z
    events = []
    app.model.try_start_interaction(events, None)
    assert [event.target_id for event in events] == [target_id]
    app.process_events(events)


@pytest.mark.parametrize("june_seen", (False, True))
@pytest.mark.parametrize("target_id", SITE_FACTS)
def test_free_patrol_inspects_current_scenery_without_changing_june_facts(target_id, june_seen):
    app, _ = patrol_app()
    dispatch(app)
    app.ui_text = SimpleNamespace(resources=TextResources.load("ja"))
    progress = app.east_site_progress
    progress.facts = set(SITE_FACTS.values()) if june_seen else set()
    progress.positions = {} if june_seen else {target_id: 1}
    facts, positions = progress.facts.copy(), progress.positions.copy()

    approach_and_interact(app, target_id)
    assert app.field_conversation is None
    assert app.interaction_lines(app.model.interaction) == tuple(SITE_SCENERY_TEXT[target_id]["ja"])
    app.process_events(app.model.complete_interaction())
    assert app.model.interaction is None
    assert progress.facts == facts
    assert progress.positions == positions
    assert progress.pending_completion is None


def test_ura_and_the_closed_hatch_have_independent_patrol_text():
    app, _ = patrol_app()
    dispatch(app)
    app.ui_text = SimpleNamespace(resources=TextResources.load("ja"))
    approach_and_interact(app, "jun_w2_old_hatch")
    assert "ふたは閉じている" in app.interaction_lines(app.model.interaction)[0]
    app.process_events(app.model.complete_interaction())
    approach_and_interact(app, "aug_patrol_ura")
    assert app.patrol_dialogue.lines == (("ウラ", BY_ID["aug_patrol_ura"].line),)
    assert "ふたは開けてません" in app.patrol_dialogue.lines[0][1]

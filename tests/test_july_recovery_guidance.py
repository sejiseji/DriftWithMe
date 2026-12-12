"""Story pickup, handoff and survey hints use only committed discoveries."""

import pytest

from drift_with_me.july_week2 import SITES
from drift_with_me.july_week3 import DURATIONS, PARENT, SMALL
from drift_with_me.map_objectives import map_goals
from drift_with_me.save_state import SAVE_KEY, decode, encode, snapshot
from drift_with_me.week_cycle import WorkWeek
from test_july_week2 import app2, observe
from test_july_week3 import app3, begin_scene, parent_ready
from test_july_week4 import app4, close_case, field_app


def interrupted(ident, step):
    app, storage = app3()
    if ident == PARENT:
        parent_ready(app)
        app.office.week3_progress.ring_unlocked = True
        assert app.begin_parent_disconnect()
    else:
        begin_scene(app, ident)
    for dt in DURATIONS[:step]:
        assert app.update_july_week3(dt)
    before = encode(snapshot(app))
    storage.fail = True
    assert app.update_july_week3(DURATIONS[step])
    assert app.week3_error
    assert encode(snapshot(app)) == before == storage.items[SAVE_KEY] == app.progress_store.session
    return app, storage


@pytest.mark.parametrize("ident", [*SMALL, PARENT])
@pytest.mark.parametrize("step", range(len(DURATIONS)))
def test_pickup_pauses_until_explicit_retry(ident, step):
    app, storage = interrupted(ident, step)
    before = app.progress_store.session
    app.key_pressed = lambda *keys: "KEY_RETURN" in keys
    app.update_july_week3(1)
    app.key_pressed = lambda *keys: False
    storage.fail = False
    for _ in range(5):
        app.update_july_week3(1)
    assert before == app.progress_store.session == storage.items[SAVE_KEY] == encode(snapshot(app))
    app.mouse_pressed_in = lambda rect: rect == app.week2_return_choice_rects()[0]
    app.update_july_week3(0)
    assert not app.week3_error
    app.mouse_pressed_in = lambda rect: False
    for dt in DURATIONS[step + 1 :]:
        app.update_july_week3(dt)
    assert storage.items[SAVE_KEY] == app.progress_store.session == encode(snapshot(app))
    p = decode(storage.items[SAVE_KEY])[1][WorkWeek(7, 3)].week3_progress
    assert p.active_scene is None and (
        p.parent_recovered if ident == PARENT else p.recovered == {ident}
    )
    assert not app.begin_week3_target(ident)


@pytest.mark.parametrize("ident", [*SMALL, PARENT])
@pytest.mark.parametrize("still_down", [True, False])
def test_leave_failed_pickup_then_revisit(ident, still_down):
    app, storage = interrupted(ident, len(DURATIONS) - 1)
    old = storage.items[SAVE_KEY]
    storage.fail = still_down
    app.mouse_pressed_in = lambda rect: rect == app.week2_return_choice_rects()[1]
    app.update_july_week3(0)
    p = app.office.week3_progress
    assert not p.active_scene and ident not in p.recovered and not p.parent_recovered
    assert not p.parent_stopped and app.world.object_by_id(ident)
    assert app.progress_store.available
    assert (
        storage.items[SAVE_KEY]
        == app.progress_store.session
        == (old if still_down else encode(snapshot(app)))
    )
    storage.fail = False
    app.mouse_pressed_in = lambda rect: False
    begin_scene(app, ident)
    for dt in DURATIONS:
        app.update_july_week3(dt)
    assert app.world.object_by_id(ident) is None
    assert storage.items[SAVE_KEY] == encode(snapshot(app))


def test_handoff_retry_reuses_same_store_and_only_commits_once():
    app, storage = app4()
    close_case(app)
    assert app.progress_store.write(snapshot(app))
    before = app.progress_store.session
    storage.fail = True
    app.activate_office_footer_action()
    assert app.week4_error and app.progress_store.session == before == encode(snapshot(app))
    storage.fail = False
    assert app.update_july_week4(1) and app.week4_handoff_failed()
    app.mouse_pressed_in = lambda rect: rect == app.office_footer_action_rect()
    assert app.update_july_week4(0)
    assert not app.week4_error
    assert storage.items[SAVE_KEY] == app.progress_store.session == encode(snapshot(app))
    history = decode(storage.items[SAVE_KEY])[1]
    assert history[WorkWeek(7, 4)].week4_progress.handoff_received
    assert history[WorkWeek(7, 3)].week3_progress.professor_handoff_completed
    assert not app.advance_week4_case()


@pytest.mark.parametrize("fuji,park", [(False, False), (True, False), (False, True)])
def test_park_reminder_after_resume(fuji, park):
    app, _ = field_app()
    p = app.office.week4_progress
    p.fuji_seen, p.park_seen = fuji, park
    assert app.return_week4()
    app.office = decode(encode(snapshot(app)))[1][WorkWeek(7, 4)]
    text = app.week4_return_guidance()
    assert ("フジ" in text) == (not fuji)
    assert ("北東公園" in text) == (not park)


def test_survey_device_hints_follow_discovery():
    app, _ = app3()
    major, rows = map_goals(app)
    for text in (major.text, rows[0].text, app.week3_return_guidance()):
        assert "葉" in text and "装置" not in text
    p = app.office.week3_progress
    p.parent_seen = True
    assert "大きい" in map_goals(app)[1][0].text
    assert "小端末" not in str(map_goals(app))
    p.parent_seen = False
    p.found = {next(iter(SMALL))}
    assert "小端末" in str(map_goals(app)) and "/2" not in str(map_goals(app))
    assert "大きい" not in str(map_goals(app))
    assert "小さい" in app.week3_return_guidance()
    p.recovered = p.found.copy()
    assert "ほか" in app.week3_return_guidance()
    assert app.return_week3() and "残りの装置" not in app.field_transition.lines[0][1]


@pytest.mark.parametrize("full", [False, True])
def test_fuji_after_visiting_northeast_or_all_sites(full):
    app, _ = app2(True)
    for ident in SITES if full else ["jul_w2_obs_ne"]:
        observe(app, ident)
    assert app.start_flowerbed_visit()
    for _ in range(9):
        assert app.advance_flowerbed_visit()
    lines = app.flowerbed_dialogue.lines
    assert "回ります" not in lines[9][1]
    assert ("残り" in lines[5][1]) == (not full)
    assert ("四か所" in lines[9][1]) == full
    app.saved_progress = decode(encode(snapshot(app)))
    app.start_game()
    assert app.flowerbed_dialogue.lines == lines and app.flowerbed_dialogue.index == 9

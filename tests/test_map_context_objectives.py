import pytest

from drift_with_me.app import AppScreen
from drift_with_me.map_objectives import map_goals
from drift_with_me.save_state import decode, encode, snapshot
from drift_with_me.week3 import KEY_ID, SITE_FACTS
from drift_with_me.week_cycle import WorkWeek
from field_transition_helpers import finish_travel
from test_august_wave1 import august_app, complete_week, dispatch
from test_field_visit import inspect, make_visit
from test_july_week3 import SMALL
from test_july_week3 import app3 as july_app
from test_office_jack_portrait import OfficeFont
from test_week3 import app3 as june_app
from test_week3 import read_site, restored


def advance_august_week(app):
    complete_week(app)
    assert app.begin_next_week()
    app.update_week_transition(0.56)
    app.update_week_transition(4)
    app.week_input_wait_for_release = False
    app.office.begin_current_case()


@pytest.mark.parametrize("number", [1, 2, 3])
def test_august_goals_follow_each_week_survey_and_its_saved_progress(number):
    app, _ = august_app()
    for _ in range(1, number):
        advance_august_week(app)
    dispatch(app)
    action = "幼体を目撃" if number == 1 else "群れを撃退"
    source = "sighting" if number == 1 else "swarm"
    major, rows = map_goals(app)
    assert not major.done
    assert [row.text for row in rows] == [
        f"{place}：{action}" for place in ("北西", "北東", "南東")
    ]
    assert [row.done for row in rows] == [False, False, False]

    for completed, site in enumerate(("northeast", "northwest", "southeast"), 1):
        assert app.record_august_site(site, source)
        expected = map_goals(app)
        assert sum(row.done for row in expected[1]) == completed
        assert expected[0].done == (completed == 3)
        week, offices, *_ = decode(encode(snapshot(app)))
        app.office = offices[week]
        assert map_goals(app) == expected


def test_august_final_patrol_still_has_no_required_map_goals():
    app, _ = august_app()
    for _ in range(3):
        advance_august_week(app)
    dispatch(app)
    assert app.work_week == WorkWeek(8, 4) and map_goals(app) == (None, ())


def test_july_terminal_goal_can_be_done_without_optional_checking_with_fuji():
    app, _ = july_app()
    app.ui_text = OfficeFont()
    app.map_objective_mode = 1
    p = app.office.week3_progress
    p.recovered = set(SMALL)
    p.parent_recovered = True
    major, rows = map_goals(app)
    assert major.done and all(goal.done for goal in rows[:2])
    assert rows[-1].optional and not rows[-1].done
    pages, required_done = app.map_objective_pages()
    assert required_done and "任意 造園の進み具合を聞く" in "".join(
        line for page in pages for line in page
    )
    p.fuji_seen = True
    assert map_goals(app)[1][-1].display_text() == "任意・済 造園の進み具合を聞く"


def test_june_key_guidance_follows_field_discovery_and_save():
    app = june_app()
    assert len(map_goals(app)[1]) == 3  # Do not reveal the key on departure.
    for target in SITE_FACTS:
        read_site(app, target)
    major, rows = map_goals(app)
    assert not major.done and "鍵の手がかり" in major.text
    assert all(row.done for row in rows[:3]) and not rows[-1].done
    assert rows[-1].text == "鍵の手がかりを探す"
    restored(app)
    assert map_goals(app) == (major, rows)

    read_site(app, KEY_ID)
    restored(app)
    major, rows = map_goals(app)
    assert not major.done and "ウラ" in major.text
    assert rows[-1].text == "ウラに鍵の札を見せる" and not rows[-1].done


def test_june_early_key_pickup_and_legacy_save_do_not_show_a_false_unfinished_search():
    app = june_app()
    read_site(app, KEY_ID)
    assert map_goals(app)[1][-1].text == "ウラに鍵の札を見せる"
    for target in SITE_FACTS:
        read_site(app, target)
    p = app.office.site_progress
    p.key_consulted = True
    major, rows = map_goals(app)
    assert major.done and all(row.done for row in rows)

    p.key_seen = p.key_collected = p.key_consulted = False
    p.legacy_complete = True
    major, rows = map_goals(app)
    assert major.done and len(rows) == 3 and all(row.done for row in rows)


def test_regular_inspection_does_not_revive_arrival_banner():
    app = make_visit()
    # The fixture bypasses drawing; restore the real title trigger.
    app.show_location_label = type(app).show_location_label.__get__(app)
    assert app.complete_office_field_task()
    finish_travel(app)
    app.activate_office_footer_action()
    finish_travel(app)
    assert app.screen == AppScreen.PLAY and app.location_label_visible()
    app.update_location_label(app.location_label_duration())
    assert not app.location_label_visible()

    inspect(app, "sign_start")
    app.process_events(app.model.complete_interaction())
    assert not app.location_label_visible()

"""June–August review regressions through the July field and counter handlers."""

import pytest

from drift_with_me.app import AppScreen
from drift_with_me.flowerbed import FLOWER_IDS
from drift_with_me.flowerbed_visit import FlowerbedVisit
from drift_with_me.july_week2 import SITES, YOAKE_FEEDBACK
from drift_with_me.july_week3 import PARENT, PARENT_REVISIT, SMALL
from drift_with_me.july_week4 import FIELD_LINES, REPORT
from drift_with_me.office import CaseState
from drift_with_me.save_state import ProgressStore, decode, encode, snapshot
from field_transition_helpers import finish_travel
from test_july_story import july_app
from test_july_week2 import app2, drain
from test_july_week3 import app3, recovered_app


def complete_flowerbed(app, stage="complete"):
    app.east_site_progress.flowerbed_order = FLOWER_IDS
    app.east_site_progress.flowerbed_visit = FlowerbedVisit(stage).snapshot()


@pytest.mark.parametrize("done", [False, True])
@pytest.mark.parametrize("cancel", [False, True])
def test_week2_return_confirm_and_cancel_keep_screen_after_continue(done, cancel):
    app, storage = app2(True)
    if done:
        complete_flowerbed(app)
        app.office.week2_progress.checked = set(SITES)
    assert app.return_week2()
    if cancel:
        app.field_transition.wait_release = False
        app.key_pressed = lambda *names: "KEY_ESCAPE" in names
        assert app.update_field_transition(0)
    else:
        finish_travel(app)
    expected_screen = AppScreen.PLAY if cancel else AppScreen.OFFICE
    expected_phase = "field" if cancel else "report" if done else "office"
    assert app.field_transition is None and app.screen == expected_screen
    app.saved_progress = ProgressStore(browser_storage=storage).load()
    app.start_game()
    assert app.screen == expected_screen
    assert app.office.week2_progress.phase == expected_phase


@pytest.mark.parametrize("done", [False, True])
@pytest.mark.parametrize("page", [0, 1])
def test_week2_return_cancel_does_not_commit_when_saving_fails(done, page):
    app, storage = app2(True)
    if done:
        complete_flowerbed(app)
        app.office.week2_progress.checked = set(SITES)
    assert app.return_week2()
    saved = app.progress_store.read_raw()
    transition = app.field_transition
    if page == 1:
        transition.advance()
    assert transition.phase == "dialogue" and transition.index == page
    transition.wait_release = False
    storage.fail = True
    app.key_pressed = lambda *names: "KEY_ESCAPE" in names
    assert app.update_field_transition(0)
    assert app.field_transition is transition
    assert app.office.week2_progress.phase == ("report" if done else "office")
    assert app.progress_store.read_raw() == saved


@pytest.mark.parametrize(
    "seen,recovered,fragment",
    [
        (False, False, "調査の続き"),
        (True, False, "見つけた装置"),
        (True, True, "残りの装置"),
    ],
)
def test_week3_return_dialogue_does_not_reveal_unknown_devices(seen, recovered, fragment):
    app, _ = app3()
    p = app.office.week3_progress
    p.parent_seen = seen
    if recovered:
        p.found = p.recovered = {next(iter(SMALL))}
    assert app.return_week3()
    assert fragment in app.field_transition.lines[0][1]


def test_week3_garden_is_optional_and_does_not_prevent_report():
    app, _ = recovered_app()
    p = app.office.week3_progress
    assert not p.fuji_seen
    office = app.office
    assert "造園" not in office.active_field_task.objective
    opening = office.current_counter_script.opening[0]
    assert "会えたら" in opening.jack_text
    assert app.return_week3() and p.phase == "report"


def test_week2_yoake_referred_to_registration_desk_without_claiming_result():
    app, _ = app2()
    drain(app.office)
    assert app.office.ask_question("talk")
    drain(app.office)
    session = app.office.current_session
    assert session.state == CaseState.CLOSED_COUNTER
    assert session.feedback == YOAKE_FEEDBACK
    assert any("手続きの窓口で登録があるか" in line.text for line in session.dialogue)
    assert "そちらで聞いてみます" in session.dialogue[-1].text


def test_week1_departure_lists_only_unfinished_checks():
    app = july_app()
    progress = app.office.july_progress
    progress.defeated = {enemy.id for enemy in app.model.enemies}
    progress.researchers_arrived = progress.researchers_talked = True
    progress.materials_checked = progress.souvenir_received = progress.departed = True
    app.enter_exploration_from_office()
    assert app.field_transition.lines[0] == ("ジャック", "水源を見たら戻ろうか。")


def test_week2_completed_observations_leave_only_fuji_field_followup():
    app, _ = app2(True)
    complete_flowerbed(app, "thanks")
    app.office.week2_progress.checked = set(SITES)
    assert app.return_week2()
    assert "また来たときにフジさんに見てもらおう" in app.field_transition.lines[0][1]
    finish_travel(app)
    app.enter_exploration_from_office()
    assert app.field_transition.lines[0] == ("ジャック", "花壇をフジさんに見てもらおう。")


def test_week3_parent_revisit_resumes_independently_and_keeps_new_discoveries():
    app, _ = app3()
    assert app.begin_week3_target(PARENT)
    first = app.week3_dialogue.lines
    assert app.advance_week3_dialogue()
    app.saved_progress = decode(encode(snapshot(app)))
    app.start_game()
    assert app.update_july_week3(0)
    assert app.week3_dialogue.lines == first and app.week3_dialogue.index == 1
    assert app.advance_week3_dialogue()
    assert app.begin_week3_target(PARENT)
    assert app.week3_dialogue.target_id == PARENT_REVISIT
    assert "ほかを見てから" in app.week3_dialogue.lines[0][1]
    app.saved_progress = decode(encode(snapshot(app)))
    app.start_game()
    assert app.update_july_week3(0)
    assert app.week3_dialogue.target_id == PARENT_REVISIT
    assert app.advance_week3_dialogue()
    seen = next(iter(SMALL))
    app.office.week3_progress.found = app.office.week3_progress.recovered = {seen}
    assert app.begin_week3_target(PARENT)
    assert "同じ白い枠" in app.week3_dialogue.lines[0][1]


def test_week4_park_report_distinguishes_fuji_and_firsthand_observation():
    assert "北東公園の花壇" in FIELD_LINES["fuji"][0][1]
    assert "フジさんから進み具合" in REPORT[0][1]
    assert "現地では花壇に花が入り" in REPORT[0][1]

"""June writing pass: route conditions, map sign, and office turn order."""

from types import SimpleNamespace

import pytest

from drift_with_me.week3 import KEY_ID
from drift_with_me.week_cycle import WorkWeek, load_week_office
from field_transition_helpers import finish_travel
from test_field_visit import inspect, make_visit
from test_week2_loop import resolve
from test_week3 import app3, read_site, report, restored


def test_key_then_hatch_in_same_visit_still_needs_first_consultation():
    app = app3()
    read_site(app, KEY_ID)
    inspect(app, "jun_w2_old_hatch")
    assert "ウラさんに確かめましょう" in app.field_conversation.lines[-1][1]
    assert not app.office.site_progress.key_consulted


def test_key_consulted_before_hatch_only_requires_reporting_match_after_restore():
    app = app3()
    read_site(app, KEY_ID)
    report(app)
    assert app.office.site_progress.key_consulted
    assert not app.office.complete
    restored(app)
    app.activate_office_footer_action()
    finish_travel(app)
    inspect(app, "jun_w2_old_hatch")
    lines = [text for _, text in app.field_conversation.lines]
    assert "札と同じ番号" in lines[-2]
    assert "番号が合っていたと伝えましょう" in lines[-1]
    assert "確かめましょう" not in lines[-1]


@pytest.mark.parametrize(
    ("target", "subject"),
    [
        ("jun_w2_canal_bank", "へこみ"),
        ("jun_w2_shade", "石"),
        ("jun_w2_old_hatch", "番号"),
    ],
)
def test_return_to_checked_site_mentions_its_feature_not_time(target, subject):
    app = app3()
    read_site(app, target)
    report(app)
    restored(app)
    app.activate_office_footer_action()
    finish_travel(app)
    inspect(app, target)
    assert len(app.field_conversation.lines) == 1
    line = app.field_conversation.lines[0][1]
    assert subject in line
    assert "さっき" not in line


@pytest.mark.parametrize(
    ("locale", "needles"),
    [("ja", ("水場", "日なた", "休憩場所")), ("ascii", ("tap", "sunny rest area"))],
)
def test_working_map_sign_tells_you_what_is_nearby(locale, needles):
    app = make_visit()
    app.ui_text = SimpleNamespace(resources=SimpleNamespace(locale=locale))
    inspect(app, "sign_start")
    assert app.field_conversation is None
    assert app.model.interaction.object_id == "sign_start"
    (line,) = app.interaction_lines(app.model.interaction)
    assert all(needle in line for needle in needles)
    assert "試験区画" not in line and "Test field" not in line


@pytest.mark.parametrize("asked_sound", [False, True])
def test_damaged_tap_examines_then_decides_without_parroting(asked_sound):
    questions = ("place", "damage", "sound") if asked_sound else ("place", "damage")
    app = make_visit(questions)
    inspect(app, "tap_stopped")
    lines = app.field_conversation.lines
    if asked_sound:
        assert "低い音" in lines[-2][1]
        assert "まだ分からない" in lines[-1][1]
    else:
        assert "奥の管までは見えない" in lines[-2][1]
        assert lines[-1] == ("ヒューズ", "管には触らずにおこう。")


def test_yoake_hears_new_map_action_before_expressing_relief():
    office = load_week_office(WorkWeek(6, 3))
    resolve(office)
    first, last = office.active_dialogue_lines()
    assert "地図に印を付け" in first.text
    assert last.speaker == "ヨアケ"
    assert "聞いてよかった" in last.text

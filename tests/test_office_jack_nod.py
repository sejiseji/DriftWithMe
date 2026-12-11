from importlib import resources

import pytest

from drift_with_me import office_jack_nod
from drift_with_me.app import AppScreen, OfficeDialoguePlayback
from drift_with_me.field_dialogue import FieldConversation
from drift_with_me.july_week3 import REPORT
from drift_with_me.office import OfficePrototype
from drift_with_me.week_cycle import WorkWeek, load_week_office
from test_office_jack_portrait import make_app


def reach_acknowledgment(app):
    app.office.begin_current_case()
    for _ in range(24):
        if "mina_open_04" in app.office.current_session.completed_dialogue_turn_ids:
            return app.sync_office_dialogue_playback()
        assert app.advance_office_dialogue_page()
    pytest.fail("Mina's acknowledgment was not reached")


@pytest.mark.parametrize("profile", ["low", "medium", "high"])
@pytest.mark.parametrize("reveal_all", [False, True])
def test_only_live_acknowledgment_nods_once_at_text_completion(profile, reveal_all):
    app, calls = make_app(profile)
    app._office_jack_nod_poses = ("incline", "dip")
    app.presentation_time = 4.0
    playback = reach_acknowledgment(app)
    assert playback.jack_nod_page is not None and playback.jack_nod_started_at is None

    for _ in range(8):
        if playback.page_index + 1 == len(playback.pages):
            break
        assert app.advance_office_dialogue_page()
    page = app.office_dialogue_current_page(playback)
    app.draw_office_jack(page)
    assert calls[-1][0][2] not in app._office_jack_nod_poses
    if reveal_all:
        assert app.advance_office_dialogue_page()
    else:
        app.update_office_dialogue_playback(10.0)
    assert playback.jack_nod_page == playback.page_index and playback.jack_nod_started_at == 4.0

    positions = []
    for seconds, name in ((0.02, "incline"), (0.13, "dip"), (0.24, "incline")):
        app.presentation_time = 4.0 + seconds
        app.update_office_dialogue_playback(seconds)
        app.draw_office_jack(page)
        args, kwargs = calls[-1]
        positions.append(args[:2])
        assert args[2:] == (name, 0, 0, 32, 32)
        assert kwargs == {"colkey": 0}
    assert len(set(positions)) == 1
    app.presentation_time = 4.40
    app.update_office_dialogue_playback(10.0)
    app.draw_office_jack(page)
    assert calls[-1][0][2] not in app._office_jack_nod_poses
    assert playback.jack_nod_started_at == 4.0


def test_existing_dialogue_cursor_does_not_arm_after_reload():
    app, calls = make_app()
    app.office.begin_current_case()
    while "mina_open_04" not in app.office.current_session.completed_dialogue_turn_ids:
        assert app.office.advance_dialogue_step()
    playback = app.sync_office_dialogue_playback()
    app.update_office_dialogue_playback(10.0)
    assert playback.jack_nod_page is None and playback.jack_nod_started_at is None
    app.draw_office_jack(app.office_dialogue_current_page(playback))
    assert calls[-1][0][2] in {"jack_front_32", "jack_front_blink_32"}


def test_nod_assets_preserve_palette_and_planted_feet():
    assets = resources.files("drift_with_me").joinpath("assets")
    base = assets.joinpath("jack_front_00.hex").read_text().lower().splitlines()
    variants = []
    for name in office_jack_nod.ASSETS:
        pixels = assets.joinpath(name).read_text().lower().splitlines()
        assert len(pixels) == 32 and all(len(line) == 32 for line in pixels)
        assert set("".join(pixels)) <= set("0123456789abcdef")
        assert pixels[26:] == base[26:]
        assert pixels != base
        variants.append(pixels)
    assert variants[0] != variants[1]


def office_for_case(app, case_id):
    offices = [OfficePrototype.load()]
    for month in (6, 7, 8):
        for week in range(1, 5):
            office = load_week_office(WorkWeek(month, week))
            if office is not None:
                offices.append(office)
    for office in offices:
        for index, case in enumerate(office.cases):
            if case.case_id == case_id:
                app.office = office
                office.current_index = index
                office.begin_current_case()
                return case
    pytest.fail(f"Missing case {case_id}")


def drain(app):
    cues = []
    while app.office_dialogue_requires_advance():
        playback = app.sync_office_dialogue_playback()
        page = app.office_dialogue_current_page(playback)
        started_before = playback.jack_nod_started_at
        app.update_office_dialogue_playback(30.0)
        if started_before is None and playback.jack_nod_started_at is not None:
            assert page[0].speaker in {"Jack", "ジャック"}
            assert not any(line.visual_action for line in page)
            assert not app.office_document_reading_active(page)
            cues.append(app.office.active_dialogue_lines())
        if app.office_dialogue_requires_advance():
            assert app.advance_office_dialogue_page()
    return cues


@pytest.mark.parametrize("case_id", sorted(office_jack_nod.SCRIPT_TURNS))
def test_every_script_cue_is_reachable_on_authored_counter_route(case_id):
    app, _ = make_app()
    case = office_for_case(app, case_id)
    # The construction desk is reached after the hero field report.
    if case_id == "OFF-JUN-W2-CONSTRUCTION":
        from types import SimpleNamespace

        app.office.sessions["OFF-JUN-W2-HERO"].field_result = SimpleNamespace(
            discovered_fact_ids=("bank_unsafe", "shade_no_seat", "hatch_present")
        )
    expected = [
        app.office._step_from_turn(turn, case.visitor.name).lines
        for script in [app.office.current_counter_script]
        for turn in (
            *script.opening,
            *(turn for turns in script.after_question.values() for turn in turns),
            *script.resolution.turns,
        )
        if turn.turn_id in office_jack_nod.SCRIPT_TURNS[case_id]
    ]
    assert len(expected) == len(office_jack_nod.SCRIPT_TURNS[case_id])
    actual = drain(app)
    for question in case.questions:
        assert app.ask_or_select_office_question(question)
        actual.extend(drain(app))
    if app.classify_office_case(case.expected_classification):
        actual.extend(drain(app))
    assert all(actual.count(lines) == 1 for lines in expected)
    assert len(actual) == len(expected) + sum(
        (case_id, question.question_id) in office_jack_nod.QUESTION_TURNS
        for question in case.questions
    )


@pytest.mark.parametrize(("case_id", "question_id"), sorted(office_jack_nod.QUESTION_TURNS))
@pytest.mark.parametrize("profile", ["low", "medium", "high"])
def test_live_question_cues_do_not_repeat_on_answer_recall(case_id, question_id, profile):
    app, _ = make_app(profile)
    case = office_for_case(app, case_id)
    drain(app)
    question = next(q for q in case.questions if q.question_id == question_id)
    assert app.ask_or_select_office_question(question)
    marked = app.sync_office_dialogue_playback()
    cue = marked.jack_nod_page
    assert cue is not None
    assert marked.pages[cue][0].speaker in {"Jack", "ジャック"}
    assert len(drain(app)) == 1
    assert question_id in app.office.current_session.asked_question_ids
    app.office_dialogue_playback = OfficeDialoguePlayback()
    assert app.ask_or_select_office_question(question)
    assert not drain(app)


def test_report_transition_can_nod_but_resuming_same_report_line_does_not():
    app, _ = make_app()
    app.work_week = WorkWeek(7, 3)
    app.office = load_week_office(app.work_week)
    app.screen = AppScreen.OFFICE
    app.office.week3_progress.phase = "report"
    app.office.week3_progress.report_index = 2
    app.week3_dialogue = FieldConversation("week3_report", REPORT, 2)
    app.save_week3 = lambda _previous: True
    app.update_office_dialogue_playback(30.0)
    assert app.advance_office_dialogue_page()
    assert app.office.week3_progress.report_index == 3
    app.update_office_dialogue_playback(30.0)
    assert app.sync_office_dialogue_playback().jack_nod_started_at == 0.0
    app.office_dialogue_playback = OfficeDialoguePlayback()
    app.update_office_dialogue_playback(30.0)
    assert app.sync_office_dialogue_playback().jack_nod_started_at is None


def test_leaving_jack_page_hides_nod_even_if_time_has_not_run_out():
    app, calls = make_app()
    app._office_jack_nod_poses = ("incline", "dip")
    case = office_for_case(app, "OFF-AUG-W2-SURVEY")
    drain(app)
    assert app.ask_or_select_office_question(case.questions[0])
    p = app.sync_office_dialogue_playback()
    app.update_office_dialogue_playback(30.0)
    assert p.jack_nod_started_at == 0.0
    app.draw_office_jack(app.office_dialogue_current_page(p))
    assert calls[-1][0][2] == "incline"
    assert app.advance_office_dialogue_page()
    calls.clear()
    app.draw_office_jack(app.office_dialogue_current_page(p))
    assert not calls

"""Check the spoken entry points, not only their raw text definitions."""

import pytest

from drift_with_me.model import InputIntent
from drift_with_me.office import Classification, OfficePrototype
from drift_with_me.week3 import KEY_ID, SITE_FACTS
from field_transition_helpers import finish_travel
from test_field_visit import drain
from test_first_sight import app_with_viewport
from test_week3 import app3, read_site, restored


def test_certificate_resolution_uses_a_natural_confirmation():
    office = OfficePrototype.load()
    drain(office)
    for q in office.current_case.questions:
        assert office.ask_question(q.question_id)
        drain(office)
    assert office.classify(Classification.COUNTER_COMPLETE)
    drain(office)
    assert any(
        line.speaker == "Jack"
        and line.text == "申請書の記載内容も問題ありませんので、発行しますね。"
        for line in office.current_session.dialogue
    )


@pytest.mark.parametrize("read_hatch", (False, True))
def test_week3_report_opens_with_a_question_not_a_case_title(read_hatch):
    app = app3()
    if read_hatch:
        for target in SITE_FACTS:
            read_site(app, target)
        read_site(app, KEY_ID)
    else:
        # Returning after one known route fact must not claim the hatch was checked.
        route = next(target for target, fact in SITE_FACTS.items() if fact == "route_bank")
        read_site(app, route)
    assert app.complete_office_field_task()
    finish_travel(app)
    restored(app)
    if read_hatch:
        case = app.office.current_case
        assert case.title == "点検口の確認報告"
        (line,) = app.office.active_dialogue_lines()
        assert (line.speaker, line.text) == (
            "ウラ",
            "お戻りでしたか。点検口の件、何か分かりましたか？",
        )
        assert app.office.ask_question("talk")
        drain(app.office)
        assert app.office.classify(Classification.COUNTER_COMPLETE)
        drain(app.office)
        assert app.office.advance_case()
    assert app.office.current_case.title == "資材の運搬経路の報告"
    (line,) = app.office.active_dialogue_lines()
    assert (line.speaker, line.text) == (
        "サガン",
        "おう、戻ったか！ 資材を運ぶ道はどうだった？",
    )


@pytest.mark.parametrize("kind", ("normal", "abnormal"))
def test_first_sighting_explains_defense_before_the_counter_for_either_urchin(kind):
    app, rects = app_with_viewport()
    enemy = next(e for e in app.model.enemies if e.kind == kind)
    rects[enemy.id] = (100, 70, 32, 32)
    assert app.update_first_sight(0.01)
    conversation = app.first_sight_conversation
    assert conversation.kind == kind and len(conversation.lines) == 3
    assert conversation.lines[1][0] == conversation.lines[2][0] == "ヒューズ"
    assert "突進に合わせて防御" in conversation.lines[1][1]
    assert "全部防げたら泡で捕まえて" in conversation.lines[2][1]
    assert "電撃の合図" in conversation.lines[2][1]
    assert app.model.combat_v1_enabled()
    # Confirm the real configured combat route, after closing the first dialogue.
    for _ in conversation.lines:
        app.key_pressed = lambda *_: False
        app.update_first_sight(0.01)
        app.key_pressed = lambda *keys: "KEY_RETURN" in keys
        app.update_first_sight(0.01)
    assert app.first_sight_seen == {kind}
    app.key_pressed = lambda *_: False
    # Use the real camera from the field task fixture, rather than the sighting
    # projection test's viewport-only stand-in.
    from drift_with_me.math3d import CameraState, Vec3

    camera = CameraState.from_config(app.runtime.raw, Vec3(576, 0, 768), 512, 236)
    app.camera_controller.current = camera
    app.model.start_contact_combat(enemy, [])
    sequence = []
    for _ in range(10000):
        session = app.model.combat_session
        if session is None:
            break
        if not sequence or sequence[-1] != session.phase:
            sequence.append(session.phase)
        press = False
        if session.phase == "PARRY_TIMING":
            slider = app.model.combat_timing_slider_position(session)
            radius = app.model.combat_parry_hit_radius_normalized(session)
            press = any(
                j is None and abs(slider - marker) < radius * 0.5
                for marker, j in zip(
                    session.marker_positions, session.marker_judgements, strict=True
                )
            )
        app.model.update_combat_session(
            InputIntent(
                barrier=press,
                action_pressed=session.phase in {"PERFECT_BUBBLE_WINDOW", "PERFECT_ZAP_WINDOW"},
            ),
            camera,
            0.005,
            [],
        )
    assert sequence.index("PARRY_TIMING") < sequence.index("PERFECT_BUBBLE_WINDOW")
    assert sequence.index("PERFECT_BUBBLE_WINDOW") < sequence.index("PERFECT_ZAP_WINDOW")
    assert enemy.state == "DEFEATED"

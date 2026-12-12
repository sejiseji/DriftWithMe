import pytest

from drift_with_me.save_state import decode, encode, snapshot
from field_transition_helpers import finish_travel
from twelve_week_driver import close_case, dispatch, new_game, next_week, play_week, read, resume


@pytest.mark.parametrize("danger", [False, True])
def test_lamel_return_commits_interruption_only_after_confirm_and_saves_next_week(danger):
    app, _, _ = new_game()
    for _ in range(2):
        close_case(app)
        assert app.office.advance_case()
    close_case(app)
    dispatch(app)
    read(app, "tap_stopped")
    if danger:
        app.model.player.x, app.model.player.z = 239.62, 175.92
    assert app.model.danger_blocks_interaction() is danger
    assert app.model.combat_session is None
    before = snapshot(app)
    assert app.complete_office_field_task()
    app.key_pressed = lambda *names: "KEY_ESCAPE" in names
    app.update_field_transition(0)
    app.update_field_transition(0)
    assert app.field_transition is None
    assert snapshot(app) == before
    assert app.complete_office_field_task()
    finish_travel(app)
    session = app.office.current_session
    assert session.field_progress.interrupted is danger
    assert session.field_result.result_code == ("INTERRUPTED" if danger else "OBSERVED")
    assert session.field_result.discovered_fact_ids == session.field_progress.report()[1]
    app.checkpoint_progress()
    resume(app)
    if danger:
        invalid = snapshot(app)
        app.office.current_session.field_progress.interrupted = False
        with pytest.raises(ValueError):
            decode(encode(snapshot(app)))
        app.office.current_session.field_progress.interrupted = True
        assert snapshot(app) == invalid
    while app.office.current_case:
        close_case(app)
        assert app.office.advance_case()
    app.checkpoint_progress()
    resume(app)
    next_week(app)
    play_week(app)
    app.checkpoint_progress()
    resume(app)
    assert app.office.complete

from copy import deepcopy
from itertools import permutations

import pytest

from drift_with_me.app import AppScreen
from drift_with_me.august import REPORTS, SITES, AugustProgress
from drift_with_me.model import InputIntent
from drift_with_me.save_state import decode, encode, snapshot
from drift_with_me.swarm_battle import SwarmBattle
from drift_with_me.week_cycle import WorkWeek
from test_august_wave1 import august_app, dispatch


def sight(app, site):
    from drift_with_me.config import load_data_json

    app.model.player.x, app.model.player.z = load_data_json("swarm_config.json")["sites"][site]
    assert app.update_august_sightings(0.01)
    assert app.office.august_progress.pending_sighting == site
    for _ in range(14):
        app.update_august_sightings(0.1)
    assert app.august_crossing is None
    assert app.advance_august_sighting()
    assert app.advance_august_sighting()


def report_and_next(app):
    assert app.return_august()
    app.field_transition = None
    app.screen = AppScreen.OFFICE
    for _ in REPORTS[app.work_week.number]:
        assert app.advance_august_report()
    assert app.begin_next_week()
    app.update_week_transition(0.56)
    app.update_week_transition(4)
    app.week_input_wait_for_release = False
    app.office.begin_current_case()


@pytest.mark.parametrize("order", list(permutations(sorted(SITES))))
def test_real_proximity_sightings_any_order_and_only_once(order):
    app, _ = august_app()
    dispatch(app)
    enemies = deepcopy(app.model.enemies)
    for site in order:
        sight(app, site)
        assert site in app.office.august_progress.sites
        assert not app.update_august_sightings(0.1)
    assert app.office.august_progress.ready
    assert app.model.enemies == enemies and app.model.swarm_field is None
    assert decode(encode(snapshot(app)))[1][WorkWeek(8, 1)].august_progress.ready


def restore_saved_game(app):
    app.saved_progress = app.progress_store.load()
    assert app.saved_progress is not None
    app.start_game()
    assert app.screen == AppScreen.PLAY
    return app.office.august_progress


@pytest.mark.parametrize("site", sorted(SITES))
@pytest.mark.parametrize("mid_cue", [False, True])
def test_sighting_continue_replays_unfinished_cue_at_saved_site(site, mid_cue):
    from drift_with_me.august_sightings import crossing_path, sighting_camera
    from drift_with_me.config import load_data_json

    app, _ = august_app()
    dispatch(app)
    x, z = load_data_json("swarm_config.json")["sites"][site]
    app.model.player.x, app.model.player.z = (x, z)
    assert app.update_august_sightings(0.1)
    if mid_cue:
        for _ in range(5):
            assert app.update_august_sightings(0.1)
    restored = restore_saved_game(app)
    assert restored.pending_sighting == site and not restored.sighting_cue_complete
    assert (app.model.player.x, app.model.player.z) == (x, z)
    assert app.august_crossing == (site, 0.0)
    camera = app.camera()
    crossing = crossing_path(app.model, camera, site)
    assert crossing is not None
    for _ in range(2):
        assert app.update_august_sightings(0.1)
    framed = sighting_camera(app.model, camera, app.august_sighting_view())
    for endpoint in crossing:
        point = framed.project(endpoint)
        assert 0 < point.x < framed.viewport_width
        assert 0 < point.y < framed.viewport_height
    assert app.active_field_dialogue() is None
    assert not app.advance_august_sighting()
    assert app.model.sighting_locked
    for _ in range(14):
        assert app.update_august_sightings(0.1)
    assert app.august_crossing is None
    assert app.active_field_dialogue()[1].index == 0
    assert app.advance_august_sighting()
    assert app.advance_august_sighting()
    assert not app.update_august_sightings(0.1)
    assert app.office.august_progress.sites == [site]


@pytest.mark.parametrize("index", [0, 1])
def test_sighting_continue_resumes_reading_without_replaying_finished_cue(index):
    app, _ = august_app()
    dispatch(app)
    app.model.player.x, app.model.player.z = 200, 800
    assert app.update_august_sightings(0.1)
    for _ in range(14):
        assert app.update_august_sightings(0.1)
    if index:
        assert app.advance_august_sighting()
    restored = restore_saved_game(app)
    assert restored.pending_sighting == "northwest" and restored.sighting_cue_complete
    assert restored.sighting_index == index
    assert app.august_crossing is None
    assert app.active_field_dialogue()[1].index == index
    if not index:
        assert app.advance_august_sighting()
    assert app.advance_august_sighting()
    assert not app.update_august_sightings(0.1)
    assert app.office.august_progress.sites == ["northwest"]


@pytest.mark.parametrize("reopen", [False, True])
def test_cue_checkpoint_failure_keeps_live_dialogue_and_replays_only_after_restore(reopen):
    app, _ = august_app()
    dispatch(app)
    app.model.player.x, app.model.player.z = 200, 800
    assert app.update_august_sightings(0.1)
    original = app.progress_store.write
    app.progress_store.write = lambda _: False
    for _ in range(14):
        assert app.update_august_sightings(0.1)
    assert app.august_crossing is None
    assert not app.office.august_progress.sighting_cue_complete
    assert app.active_field_dialogue()[1].index == 0
    assert not app.advance_august_sighting()
    assert app.progress_store.load()[1][app.work_week].august_progress.sighting_index == 0
    assert not app.progress_store.load()[1][app.work_week].august_progress.sighting_cue_complete
    app.progress_store.write = original
    if reopen:
        assert not restore_saved_game(app).sighting_cue_complete
        assert app.august_crossing == ("northwest", 0.0)
        assert app.active_field_dialogue() is None
        for _ in range(14):
            assert app.update_august_sightings(0.1)
    assert app.advance_august_sighting()
    assert restore_saved_game(app).sighting_cue_complete
    assert app.active_field_dialogue()[1].index == 1


@pytest.mark.parametrize(
    "kinds,cost,phases",
    [
        (("urchin",) * 6, (12, 20), {"electric"}),
        (("slug",) * 6, (24, 0), {"circle", "converge", "spear"}),
        (("urchin", "slug") * 3, (24, 20), {"electric", "circle", "converge", "spear"}),
    ],
)
def test_species_attacks_charge_once_and_skip_irrelevant_actions(kinds, cost, phases):
    b = SwarmBattle(kinds=kinds)
    b.phase = "approach"
    b.progress = b.settings.target
    b.input()
    b.input()  # Held/spam capture cannot pay a second time.
    seen = set()
    for _ in range(1000):
        if b.phase == "finish_wait":
            b.input()
            b.finish()
            b.finish()
        b.tick(0.02)
        seen.add(b.phase)
        if b.phase == "victory":
            break
    assert b.phase == "victory" and b.defeated == set(range(6))
    assert (b.water, b.energy) == (100 - cost[0], 100 - cost[1])
    assert (seen & {"electric", "circle", "converge", "spear"}) == phases


def test_normal_story_dispatch_creates_site_specific_swarm_without_developer_flags():
    app, _ = august_app()
    dispatch(app)
    for site in sorted(SITES):
        sight(app, site)
    report_and_next(app)
    dispatch(app)
    assert app.work_week == WorkWeek(8, 2)
    assert not getattr(app, "swarm_field_enabled", False)
    field = app.ensure_swarm_field()
    assert field.config["compositions"]["northwest"] == ["urchin"] * 6
    assert field.config["compositions"]["northeast"] == ["slug"] * 6
    assert field.config["compositions"]["southeast"] == ["urchin", "slug"] * 3
    app.model.player.x, app.model.player.z = 200, 800
    events = []
    field.step(InputIntent(), app.camera(), 0.02, events)
    assert field.battle and field.battle.kinds == ("urchin",) * 6
    assert [e.kind for e in events] == ["swarm_started"]


@pytest.mark.parametrize(
    "kinds,water,energy,message",
    [
        (("urchin",) * 6, 12, 0, "電力"),
        (("slug",) * 6, 12, 100, "とどめ"),
        (("urchin", "slug") * 3, 12, 100, "二種類"),
    ],
)
def test_shortages_keep_successful_capture_cost_without_partial_kills(
    kinds, water, energy, message
):
    b = SwarmBattle(water, energy, kinds=kinds)
    b.phase = "approach"
    b.progress = b.settings.target
    b.input()
    b.phase = "finish_wait"
    b.finish()
    assert b.phase == "retreat_line" and message in b.message
    assert not b.defeated and b.water == 0 and b.energy == energy


def test_wave1_progress_old_schema_accepted_and_pending_is_validated():
    p = AugustProgress.restore({"phase": "field", "sites": [], "report_index": 0}, 1)
    assert p.pending_sighting is None
    bad = p.snapshot()
    bad["pending_sighting"] = "northwest"
    with pytest.raises(ValueError):
        AugustProgress.restore(bad, 2)
    bad["pending_sighting"] = []
    with pytest.raises(ValueError):
        AugustProgress.restore(bad, 1)

    legacy = {"phase": "field", "sites": [], "report_index": 0, "pending_sighting": "northwest"}
    assert not AugustProgress.restore({**legacy, "sighting_index": 0}, 1).sighting_cue_complete
    assert AugustProgress.restore({**legacy, "sighting_index": 1}, 1).sighting_cue_complete
    assert "sighting_cue_complete" not in p.snapshot()
    assert (
        "sighting_cue_complete"
        not in AugustProgress.restore({**legacy, "sighting_index": 1}, 1).snapshot()
    )
    for extra in (
        {"sighting_index": 1, "sighting_cue_complete": False},
        {"pending_sighting": None, "sighting_cue_complete": True},
        {"sighting_cue_complete": None},
    ):
        with pytest.raises(ValueError):
            AugustProgress.restore({**legacy, **extra}, 1)


def test_story_swarm_does_not_swallow_departure_or_week_fades():
    app, _ = august_app()
    dispatch(app)
    for site in sorted(SITES):
        sight(app, site)
    report_and_next(app)
    from test_july_week4 import close_case

    close_case(app)
    assert app.office.prepare_field_task()
    app.enter_exploration_from_office()
    app.screen = AppScreen.PLAY
    assert app.field_transition is not None
    assert not app.update_swarm_frame(0.1)
    assert app.model.swarm_field is None


def test_sighting_claim_and_dialogue_completion_rollback_on_write_failure():
    app, _ = august_app()
    dispatch(app)
    app.model.player.x, app.model.player.z = 200, 800
    original = app.progress_store.write
    app.progress_store.write = lambda _: False
    assert app.update_august_sightings(0.1)
    assert app.office.august_progress.pending_sighting is None
    assert not getattr(app, "august_crossing", None)
    app.progress_store.write = original
    app.travel_input_held = lambda: False
    app.key_pressed = lambda *keys: "KEY_RETURN" in keys
    app.mouse_pressed_in = lambda *_: False
    assert app.update_august_sightings(0.1)  # release
    assert app.update_august_sightings(0.1)  # retry
    for _ in range(14):
        app.update_august_sightings(0.1)
    assert app.advance_august_sighting()
    app.progress_store.write = lambda _: False
    assert not app.advance_august_sighting()
    assert app.office.august_progress.pending_sighting == "northwest"
    assert app.office.august_progress.sighting_index == 1
    assert not app.office.august_progress.sites


def enter_august_report(app):
    assert app.return_august()
    app.field_transition = None
    app.screen = AppScreen.OFFICE
    assert app.office_story_report_active()
    report, index = app.office_story_report()
    assert index == 0
    return report


def test_august_week1_report_states_sightings_not_population_trends():
    app, _ = august_app()
    dispatch(app)
    for site in sorted(SITES):
        sight(app, site)

    report = enter_august_report(app)
    assert report[0] == (
        "ジャック",
        "幼体は三か所にいました。南東ではウニもウミウシも見ました。",
    )
    assert "幼体がいた場所と、装置があった場所を比べてみよう" in report[1][1]
    assert "薬剤" not in "".join(text for _, text in report)
    assert "まだ分からん" in report[2][1]


@pytest.mark.parametrize("use_assist", [False, True])
def test_august_week2_report_is_valid_with_or_without_fuji_assist(use_assist):
    app, _ = august_app()
    dispatch(app)
    for site in sorted(SITES):
        sight(app, site)
    report_and_next(app)
    dispatch(app)
    field = app.ensure_swarm_field()

    for site in sorted(SITES):
        field.cooldown = 0
        assert field.start(site, app.camera(), [])
        battle = field.battle
        assisted = False
        attempted_miss = False
        for _ in range(2000):
            press = battle.phase in {"approach", "finish_wait"}
            if battle.phase == "approach":
                if use_assist and not attempted_miss:
                    battle.progress = 0
                    attempted_miss = True
                else:
                    battle.progress = battle.settings.target
            field.step(InputIntent(action_pressed=press), app.camera(), 0.02, [])
            assisted |= battle.phase == "assist"
            if field.battle is None:
                break
        assert site in field.cleared
        assert assisted is use_assist

    app.sync_august_swarm_sites()
    assert enter_august_report(app)[0] == (
        "ジャック",
        "三か所とも群れを追い払いました。先週、幼体を見た辺りです。",
    )


def test_august_week3_briefing_and_report_follow_rain_and_the_same_sites():
    from drift_with_me.august_scenery import environment

    app, _ = august_app()
    dispatch(app)
    for site in sorted(SITES):
        sight(app, site)
    report_and_next(app)
    dispatch(app)
    week2_field = app.ensure_swarm_field()
    for site in sorted(SITES):
        assert app.record_august_site(site, "swarm")
    report_and_next(app)
    assert app.work_week == WorkWeek(8, 3)
    assert app.office.current_case.questions[0].visitor_reply == (
        "うむ。雨でも、先週と同じ所に出とるか見てきてくれ。"
    )
    dispatch(app)
    week3_field = app.ensure_swarm_field()
    assert environment(app) == (True, False)
    for key in ("sites", "compositions"):
        assert week3_field.config[key] == week2_field.config[key]
    for site in sorted(SITES):
        assert app.record_august_site(site, "swarm")

    assert enter_august_report(app) == (
        ("ジャック", "雨でも、三か所とも群れが出ていました。全部、追い払いました。"),
        ("エトウ", "雨でも出たか。あの装置と関係あるかは、まだ決めつけられんな。"),
    )


@pytest.mark.parametrize("week", [1, 2, 3])
@pytest.mark.parametrize(
    "completed,expected",
    [
        (0, "いったん戻ろうか。見回りはまた続けよう。"),
        (1, "見た分だけ先にまとめようか。"),
        (3, "そろそろ戻ろうか。忘れないうちに書いておきたいな。"),
    ],
)
def test_august_return_reflects_field_progress(week, completed, expected):
    from test_august_wave1 import complete_week

    app, _ = august_app()
    for _ in range(1, week):
        complete_week(app)
        assert app.begin_next_week()
        app.update_week_transition(0.56)
        app.update_week_transition(4)
        app.week_input_wait_for_release = False
        app.office.begin_current_case()
    assert app.work_week == WorkWeek(8, week)
    dispatch(app)
    for site in sorted(SITES)[:completed]:
        if week == 1:
            sight(app, site)
        else:
            assert app.record_august_site(site, "swarm")
    assert app.return_august()
    assert app.field_transition.lines[0] == ("ジャック", expected)
    assert app.office.august_progress.phase == ("report" if completed == 3 else "office")


def test_northeast_sighting_reply_uses_the_nearby_cover_before_any_other_site():
    from drift_with_me.august_sightings import EXIT_COVERS
    from drift_with_me.config import load_data_json

    app, _ = august_app()
    dispatch(app)
    site = "northeast"
    cover = app.world.object_by_id(EXIT_COVERS[site])
    assert cover.id == "tree_11"
    app.model.player.x, app.model.player.z = load_data_json("swarm_config.json")["sites"][site]
    assert app.update_august_sightings(0)
    for _ in range(14):
        assert app.update_august_sightings(0.1)
    assert app.advance_august_sighting()
    assert not app.office.august_progress.sites
    owner, conversation = app.active_field_dialogue()
    assert owner == "august_sighting" and conversation.index == 1
    assert conversation.lines[1] == ("ヒューズ", "ええ。あの木の陰に隠れたわ。")


@pytest.mark.parametrize("cancel", [False, True])
def test_initial_sighting_io_failure_waits_for_retry_or_releases_until_reentry(cancel):
    from drift_with_me.save_state import SAVE_KEY

    app, storage = august_app()
    dispatch(app)
    app.east_site_progress.collectibles.add("herb_flower")
    assert app.record_august_site("northeast", "sighting")
    app.model.player.x, app.model.player.z = 200, 800
    previous = app.progress_store.session
    original = storage.setItem
    attempts = []

    def fail_once(key, value):
        if key == SAVE_KEY:
            attempts.append(value)
            if len(attempts) == 1:
                raise OSError("temporary failure")
        original(key, value)

    storage.setItem = fail_once
    app.key_pressed = lambda *_: False
    app.mouse_pressed_in = lambda *_: False
    app.travel_input_held = lambda: False
    for _ in range(10):
        assert app.update_august_sightings(0.1)
        assert not app.checkpoint_progress()
    assert len(attempts) == 1 and app.progress_store.session == previous
    assert app.office.august_progress.pending_sighting is None
    assert app.office.august_progress.sites == ["northeast"]
    assert not app.model.sighting_locked and not app.august_sighting_view()
    assert app.active_field_dialogue() is None
    labels = []
    app.draw_panel_frame = lambda *a, **kw: None
    app.draw_office_wrapped_lines = lambda *a: None
    app.draw_office_text_in_rect = lambda rect, label, color: labels.append((rect, label))
    app.draw_august_sighting_dialogue()
    assert (app.collectible_retry_rect(), "もう一度 →") in labels
    assert (app.site_cancel_rect(), "やめる") in labels
    if cancel:
        app.mouse_pressed_in = lambda rect: rect == app.site_cancel_rect()
        assert app.update_august_sightings(0.1)
        assert app.update_field_transition(0)
        for _ in range(10):
            assert not app.update_august_sightings(0.1)
        assert len(attempts) == 1 and app.progress_store.session == previous
        assert app.progress_store.available
        app.model.player.x = 240
        assert not app.update_august_sightings(0.1)
        app.model.player.x = 200
    else:
        app.mouse_pressed_in = lambda rect: rect == app.collectible_retry_rect()
    assert app.update_august_sightings(0.1)
    assert len(attempts) == 2 and app.august_crossing == ("northwest", 0.0)
    assert app.model.sighting_locked
    for _ in range(14):
        assert app.update_august_sightings(0.1)
    assert restore_saved_game(app).sighting_cue_complete
    assert not app.august_crossing and app.active_field_dialogue()[1].index == 0
    assert app.advance_august_sighting() and app.advance_august_sighting()
    assert restore_saved_game(app).sites == ["northeast", "northwest"]
    assert "herb_flower" in app.east_site_progress.collectibles
    app.model.player.x, app.model.player.z = 200, 800
    assert not app.update_august_sightings(0.1)

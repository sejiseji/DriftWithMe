"""The combat HUD advertises the current action, not the last animation."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from drift_with_me import counter_guide as guide
from drift_with_me.app import DriftWithMeApp
from drift_with_me.config import load_runtime_config
from drift_with_me.july_combat import configure_july_enemies
from drift_with_me.save_state import decode, encode, snapshot
from drift_with_me.swarm_battle import SwarmBattle
from drift_with_me.swarm_field import SwarmField
from test_combat_resources import make_model
from test_july_story import july_app


def hud():
    app = DriftWithMeApp.__new__(DriftWithMeApp)
    app.runtime = load_runtime_config()
    app.model, camera = make_model()
    app.model._july_combat_camera = camera
    app.pyxel = Mock(spec=["circb", "circ", "line"])
    app.effects = SimpleNamespace(screen_cues=[])
    app.draw_panel_frame = Mock()
    app.draw_ui_text_center = Mock()
    return app


def cue_text(app):
    cue = guide.current(app.model)
    return cue.text if cue else None


@pytest.mark.parametrize(
    "slug,energy,label,hint",
    [(False, 60, "電撃", "電撃で撃退"), (True, 0, "集中", "集中ビームで撃退"), (False, 0, "", "")],
)
def test_individual_action_matches_route_and_stops_without_waiting_for_fx(
    slug, energy, label, hint
):
    app = hud()
    model = app.model
    if slug:
        configure_july_enemies(model)
    model.config["combat_v1"]["enabled"] = True
    model.start_contact_combat(next(e for e in model.enemies if e.kind == "abnormal"), [])
    session = model.combat_session
    session.phase = "PERFECT_BUBBLE_WINDOW"
    model.energy, model.water = energy, 100
    app.effects.screen_cues.append(SimpleNamespace(kind="combat_bubble_chance", progress=0.5))
    assert cue_text(app) == "捕まえられそう！"
    model.try_combat_counter_bubble(session, [])
    if not label:
        assert guide.current(model) == guide.Cue(None, "充電不足だわ！", True)
        return
    app.effects.screen_cues.append(SimpleNamespace(kind="combat_zap_chance", progress=0.5))
    assert app.action_button_mode() == "ZAP"
    assert app.action_button_label() == label
    assert app.tooltip_for_token("ZAP") == hint
    assert cue_text(app) == ("息を合わせよう。" if slug else "いまなら！")
    app.draw_button_icon_at("ZAP", 0, 0, 12, 7)
    assert app.pyxel.circb.called == slug
    assert app.pyxel.line.called != slug
    model.try_combat_counter_zap(session, [])
    assert cue_text(app) is None


@pytest.mark.parametrize("pair", [("slug", "slug"), ("urchin", "urchin"), ("urchin", "slug")])
def test_swarm_label_is_neutral_and_chance_does_not_survive_finish(pair):
    app = hud()
    field = app.model.swarm_field = SwarmField(app.model, "8:3", {})
    battle = field.battle = SwarmBattle(kinds=pair * 3)
    battle.enter("finish_wait")
    app.effects.screen_cues.append(SimpleNamespace(kind="combat_zap_chance", progress=0.5))
    assert app.action_button_label() == "トドメ"
    assert app.tooltip_for_token("ZAP") == "トドメをさす"
    assert cue_text(app) == "これでどうだ！"
    app.draw_button_icon_at("ZAP", 0, 0, 12, 7)
    assert app.pyxel.circb.called and not app.pyxel.line.called
    battle.finish()
    assert cue_text(app) is None


def test_guide_persists_only_after_action_at_cost_boundary():
    app = july_app()
    assert decode(encode(snapshot(app)))[2].counter_guides == set()
    model, _ = make_model()
    model.config["combat_v1"]["enabled"] = True
    model.start_contact_combat(next(e for e in model.enemies if e.kind == "abnormal"), [])
    model.combat_session.phase = "PERFECT_BUBBLE_WINDOW"
    original = app.model
    app.model = model
    app.clear_world_input_latches = Mock()
    model.water = model.combat_bubble_water_cost() - 1
    assert guide.current(model) == guide.Cue(None, "水が足りないか・・・")
    assert not guide.wait_for_action(app)
    model.water += 1
    assert guide.current(model) == guide.Cue("bubble", "水は一回分だ！")
    assert guide.wait_for_action(app)
    assert not app.east_site_progress.counter_guides
    app.key_pressed = lambda key: key == "KEY_X"
    assert not guide.wait_for_action(app)
    app.key_pressed = lambda key: False
    assert not guide.wait_for_action(app)
    app.model = original
    assert decode(encode(snapshot(app)))[2].counter_guides == {"bubble"}


@pytest.mark.parametrize("kinds", [("slug",), ("urchin",), ("slug", "urchin")])
def test_swarm_shortage_uses_species_and_real_costs(kinds):
    app = hud()
    field = app.model.swarm_field = SwarmField(app.model, "8:3", {})
    battle = field.battle = SwarmBattle(kinds=kinds * (6 // len(kinds)))
    battle.enter("finish_wait")
    app.model.water, app.model.energy = battle.finish_costs()
    assert guide.current(app.model).action == "finish"
    if "urchin" in kinds:
        app.model.energy -= 1
        assert guide.current(app.model) == guide.Cue(None, "充電不足だわ！", True)
        app.model.energy += 1
    if "slug" in kinds:
        app.model.water -= 1
        assert guide.current(app.model) == guide.Cue(None, "水が足りないか・・・")
        app.model.water += 1
    battle.input()
    assert guide.current(app.model) is None

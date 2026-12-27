"""Contextual counter speech and first-use guidance, independent of combat timing."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, floor

from drift_with_me.speech_panel import draw_speech_panel

GUIDES = frozenset({"bubble", "zap", "focus", "finish"})


@dataclass(frozen=True)
class Cue:
    action: str | None
    text: str
    buddy: bool = False


def current(model) -> Cue | None:
    battle = getattr(getattr(model, "swarm_field", None), "battle", None)
    if battle is not None:
        if battle.phase != "finish_wait" or battle.finish_requested:
            return None
        water, energy = battle.finish_costs()
        if model.energy < energy:
            return Cue(None, "充電不足だわ！", True)
        if model.water < water:
            return Cue(None, "水が足りないか・・・")
        return Cue("finish", "これでどうだ！")

    session = getattr(model, "combat_session", None)
    phase = getattr(session, "phase", None)
    if phase in {"PERFECT_FREEZE", "PERFECT_BUBBLE_WINDOW", "COMBAT_EXIT_DEFLECT"}:
        # An underfunded perfect parry goes straight to deflection, skipping the window.
        cost = model.combat_bubble_water_cost()
        if model.water + 1e-9 < cost and (
            phase != "COMBAT_EXIT_DEFLECT" or session.result == "perfect"
        ):
            return Cue(None, "水が足りないか・・・")
        if phase == "PERFECT_BUBBLE_WINDOW" and model.combat_bubble_counter_available():
            return Cue(
                "bubble", "水は一回分だ！" if model.water + 1e-9 < 2 * cost else "捕まえられそう！"
            )
    if phase == "COMBAT_EXIT_COUNTER" and session.outcome == "capture":
        enemy = model.combat_counter_enemy()
        if enemy is not None:
            route, cost = model.combat_counter_finisher(enemy)
            if route == "discharge" and model.energy + 1e-9 < cost:
                return Cue(None, "充電不足だわ！", True)
    if phase == "PERFECT_ZAP_WINDOW" and model.combat_zap_counter_available():
        route, _ = model.combat_counter_finisher(model.combat_counter_enemy())
        if route == "focus":
            return Cue("focus", "息を合わせよう。", True)
        return Cue("zap", "いまなら！")
    return None


def unseen(app, cue):
    return (
        cue is not None
        and cue.action is not None
        and cue.action not in app.east_site_progress.counter_guides
    )


def wait_for_action(app):
    """Only a new action press releases the guide. Normal input consumes that very press."""
    cue = current(getattr(app, "model", None))
    if not unseen(app, cue):
        return False
    app.clear_world_input_latches()
    if app.key_pressed("KEY_ESCAPE") or app.mouse_pressed_in(app.pause_button_rect()):
        app.enter_pause_from_play()
    elif app.key_pressed("KEY_M") or app.mouse_pressed_in(app.sound_button_rect()):
        app.audio.toggle_mute()
    elif app.key_pressed("KEY_X") or app.mouse_pressed_in(app.action_button_rect()):
        app.east_site_progress.counter_guides.add(cue.action)
        # Pyxel's pressed edge and the pointer snapshot stay valid for the callback.
        # Leave the existing hitstop buffer and the normal action dispatch in charge.
        return False
    return True


def jack_speech_box(actor, width, height, screen_w, screen_h, blocked=()):
    """Below the sprite, or offset to its lower side if it is at the screen edge."""
    from drift_with_me.render import ScreenRect

    margin = 3
    max_x, max_y = screen_w - width - margin, screen_h - height - margin
    if max_x < margin or max_y < margin:
        return None
    x, y, w, h = actor
    desired_x = round(x + w / 2 - width / 2)
    desired_y = ceil(y + h) + 3
    left = max(margin, min(max_x, desired_x))
    top = max(margin, min(max_y, desired_y))
    actor_box = ScreenRect(floor(x), floor(y), ceil(x + w) - floor(x), ceil(y + h) - floor(y))
    blockers = (*blocked, actor_box)
    primary = ScreenRect(left, top, width, height)
    if desired_y == top and not any(primary.overlaps(b) for b in blockers):
        return primary

    cols = {left, margin, max_x}
    rows = {top, min(max_y, max(margin, round(y + h / 2)))}
    for block in blockers:
        cols.update((block.x - width, block.max_x))
        rows.update((block.y - height, block.max_y))
    boxes = (
        ScreenRect(left_pos, top_pos, width, height)
        for left_pos in cols
        for top_pos in rows
        if margin <= left_pos <= max_x
        and max(margin, min(top, round(y + h / 2))) <= top_pos <= max_y
    )
    return min(
        (b for b in boxes if not any(b.overlaps(panel) for panel in blockers)),
        key=lambda b: (
            b.y < desired_y,
            abs(b.y - desired_y) + 0.5 * abs(b.x - desired_x),
            abs(b.x - desired_x),
            b.x,
            b.y,
        ),
        default=None,
    )


def panel_keepout(rect, margin):
    from drift_with_me.render import ScreenRect

    left, top = floor(rect.x) - margin, floor(rect.y) - margin
    return ScreenRect(
        left,
        top,
        ceil(rect.x + rect.width) - left + margin,
        ceil(rect.y + rect.height) - top + margin,
    )


def prepare(app, model, camera):
    """Reserve just the speech rectangle, not the world beneath it, from crowd text."""
    from drift_with_me.render import ScreenRect

    renderer = app.renderer
    renderer.counter_caption = None
    cue = current(getattr(app, "model", None))
    if not cue:
        return
    time = app.presentation_time
    if cue.buddy:
        actor = renderer.buddy_actor_presentation(model, camera, time)
        sprite = renderer.buddy_sprite_placement(model, camera, actor.jump_y, actor.x, actor.z)
    else:
        actor = renderer.player_actor_presentation(model, camera)
        sprite = renderer.player_sprite_placement(model, camera, time, actor.x, actor.z)
    if sprite is None:
        return
    x, y, w, _ = sprite.rect
    center = round(x + w / 2)
    width = (
        app.ui_renderer.text_width(
            getattr(app, "display_text", lambda value: value)(cue.text), "japanese"
        )
        + 12
    )
    height = app.ui_renderer.text_height("japanese") + 8
    if not cue.buddy:
        blocked = tuple(
            panel_keepout(rect, margin)
            for rect, margin in (
                (app.resource_panel_rect(), 3),
                (app.sound_visual_rect(), 3),
                (app.pause_visual_rect(), 3),
                (app.tooltip_rect(True), 3),
                (app.interact_button_visual_rect(), 3),
                (app.action_button_visual_rect(), 11),
            )
        )
        box = jack_speech_box(
            sprite.rect,
            width,
            height + 5,
            app.runtime.screen_width,
            app.runtime.screen_height,
            blocked,
        )
        if box is not None:
            renderer.counter_caption = (box, cue, center)
        return

    left = max(3, min(app.runtime.screen_width - width - 3, center - width // 2))
    top = max(3, round(y) - height - 6)
    panel = app.resource_panel_rect()
    if top < panel.y + panel.height + 3:
        left = max(left, round(panel.x + panel.width) + 4)
        left = min(left, round(app.sound_visual_rect().x) - width - 4)
    box = ScreenRect(left, top, width, height + 5)
    renderer.counter_caption = (box, cue, center)


def draw(app):
    caption = getattr(app.renderer, "counter_caption", None)
    if caption is not None:
        draw_caption(app, caption)
    cue = caption[1] if caption else current(app.model)
    p = app.pyxel

    if unseen(app, cue):
        rect = app.action_button_visual_rect()
        x, y, w, h = (int(v) for v in (rect.x, rect.y, rect.width, rect.height))
        pulse = (app.frame // 12) % 2
        p.rectb(x - 3, y - 3, w + 6, h + 6, 1)
        p.rectb(x - 2, y - 2, w + 4, h + 4, 10 if pulse else 7)
        tx, ty = x + w // 2, y - 5 - pulse
        p.tri(tx - 6, ty - 5, tx + 6, ty - 5, tx, ty + 1, 1)
        p.tri(tx - 4, ty - 4, tx + 4, ty - 4, tx, ty, 10)


def draw_caption(app, caption):
    box, cue, center = caption
    p = app.pyxel
    x, w, h = box.x, box.width, box.height - 5
    y = box.y if cue.buddy else box.y + 5
    tail = max(x + 8, min(box.max_x - 8, center))
    fill = 6 if cue.buddy else 7
    draw_speech_panel(p, x, y, w, h, fill)
    if cue.buddy:
        p.tri(tail - 4, y + h - 1, tail + 4, y + h - 1, tail, box.max_y - 1, 1)
        p.tri(tail - 3, y + h - 1, tail + 3, y + h - 1, tail, box.max_y - 3, fill)
    else:
        p.tri(tail - 4, y, tail + 4, y, tail, box.y, 1)
        p.tri(tail - 3, y + 1, tail + 3, y + 1, tail, box.y + 2, fill)
    app.draw_ui_text_center(x + w // 2, y + 8, cue.text, 1, "japanese")

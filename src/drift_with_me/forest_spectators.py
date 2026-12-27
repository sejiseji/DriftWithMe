"""A forest audience at the edge of individual battles; draw-only, no NPC state."""

from __future__ import annotations

import math
from dataclasses import replace
from functools import lru_cache, partial
from typing import TYPE_CHECKING

from drift_with_me.forest_banter import battle_remark
from drift_with_me.math3d import (
    AffineCameraState,
    AffineProjectionProfile,
    CameraState,
    Vec3,
    affine_camera_from_perspective,
    screen_to_ground_affine,
    screen_to_ground_point,
)
from drift_with_me.speech_panel import draw_speech_panel

if TYPE_CHECKING:
    from drift_with_me.render import DrawCommand

# Little seed folk: their hats and silhouettes are distinct, even at native 1x.
_ACORN = (
    "....dd.....",
    "...dyydd...",
    "..dyyhyyd..",
    ".dydyyyyd..",
    ".ddddddddd.",
    "..dcccccd..",
    ".dckcckcd..",
    ".dccccccd..",
    "..dccbcd...",
    "...dddd....",
    "...d..d....",
)
_LEAF = (
    ".......d...",
    "......dgd..",
    "....ddgld..",
    "...dgggd...",
    "..dggdd....",
    "..ddccdd...",
    ".dcckckcd..",
    ".dccccccd..",
    "..dcbccd...",
    "...dddd....",
    "...d..d....",
)
_MOLE = (
    "...ddddddd...",
    "..dffffccfd..",
    ".dffffffccfd.",
    ".dfkfffffkd..",
    ".dfffppffffd.",
    "dfffppppfffdd",
    "dfffppppfffd.",
    "dcpffffffpcd.",
    ".dddffffddd..",
    "...dddddd....",
)
_WIGGLER = (
    "...dd....",
    "..dwwd...",
    ".dwwwwd..",
    ".dwkwwkd.",
    ".dwwwwd..",
    "..dwwd...",
    "...dwwd..",
    "....dwcd.",
    "...dwwd..",
    "..dwwd...",
    "..dwcd...",
    "...dd....",
)
_FLUFF = (
    "....dwwd.....",
    "..dwwwwwwd...",
    ".dwwrwwwwwd..",
    ".dwrrwwrwwd..",
    "dwrrwkwkwcwd.",
    ".dwrrwwrwwd..",
    "..dwwrwwd....",
    "....ddd......",
)
_GRASS = (
    "...............",
    ".d..........d..",
    ".dg.d.....dgd..",
    "..dgd.dg..dg.d.",
    "..ddggdg.dgdd..",
    "....dgddggdd...",
    ".....dddddd....",
)
_COLORS = dict(d=1, y=4, g=3, l=11, c=15, k=0, b=14, h=9, f=4, p=14, w=7, r=13)
_SPRITES = dict(acorn=_ACORN, leaf=_LEAF, mole=_MOLE, wiggler=_WIGGLER, fluff=_FLUFF, grass=_GRASS)
# Marks in the authored, unshaken reference shot. Converted to WORLD offsets once.
# The actual combat camera only projects them; it never places or re-centers them.
_SIDE_CAST = (
    ("acorn", 108, 150, 0.92),
    ("leaf", 401, 141, 0.89),
    ("mole", 76, 131, 1.36),
    ("wiggler", 433, 114, 1.40),
    ("fluff", 118, 114, 1.08),
    ("mole", 447, 145, 1.31),
    ("leaf", 55, 151, 0.72),
    ("acorn", 135, 133, 0.74),
    ("acorn", 380, 108, 0.74),
    ("fluff", 394, 117, 0.83),
    ("leaf", 99, 123, 0.70),
    ("wiggler", 57, 109, 0.98),
    ("leaf", 423, 150, 0.76),
    ("acorn", 463, 122, 0.77),
    ("acorn", 87, 154, 0.70),
    ("leaf", 373, 148, 0.72),
)
_FRONT_CAST = (
    ("leaf", 39, 208, 0.98),
    ("acorn", 77, 221, 1.08),
    ("mole", 111, 207, 1.29),
    ("fluff", 153, 222, 1.13),
    ("acorn", 193, 212, 1.02),
    ("wiggler", 230, 224, 1.16),
    ("leaf", 269, 215, 0.96),
    ("acorn", 309, 225, 0.93),
)
_CAST = _SIDE_CAST + _FRONT_CAST
_HIDE = {"COMBAT_RESTORE_JUMP"}
_HOLD = {
    "COMBAT_READY",
    "PARRY_TIMING",
    "PARRY_RESOLVE",
    "PERFECT_FREEZE",
    "PERFECT_BUBBLE_WINDOW",
    "PERFECT_ZAP_WINDOW",
    "FOCUS_LASER",
}


@lru_cache(maxsize=16)
def _runs(kind: str, blink: bool = False) -> tuple[tuple[int, int, int, int], ...]:
    rows = _SPRITES[kind]
    result = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            char = row[x]
            end = x + 1
            while end < len(row) and row[end] == char:
                end += 1
            if char != ".":
                result.append((x, y, end - x, _COLORS["d" if blink and char == "k" else char]))
            x = end
    return tuple(result)


@lru_cache(maxsize=20)
def _body_runs(kind: str, blink: bool, mirror: bool):
    """Precompute sprite-space geometry; screen rounding still depends on the camera."""
    pixels = _SPRITES[kind]
    span, height = len(pixels[0]), len(pixels)
    return tuple(
        (
            (span - rx - width if mirror else rx) - span // 2,
            ry,
            width,
            color,
            (1 - ry / (height - 1)) ** 2,
            (1 - ry / height) * 2,
        )
        for rx, ry, width, color in _runs(kind, blink)
    )


def _ease(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return value * value * (3.0 - 2.0 * value)


def pose(phase: str, age: float, phase_age: float, index: int) -> tuple[int, int, bool] | None:
    if phase in _HIDE:
        return None
    # Stagger arrivals; the renderer keeps them still near the opening timing prompts.
    show = max(0, min(9, round(9 * _ease((age - 0.05 - (index % 5) * 0.15) / 0.38))))
    if show == 0:
        return None
    if phase == "COMBAT_EXIT_PLAYER_KNOCKBACK":
        show = min(show, round(9 * (1.0 - _ease((phase_age - (index % 4) * 0.025) / 0.19))))
        return (show, 0, False) if show > 0 else None
    if phase == "VICTORY_CUE":
        t = (phase_age - (0.06 + (index % 4) * 0.10)) / 0.29
        hop = round(5 * math.sin(math.pi * t)) if 0 < t < 1 else 0
        return show, hop, False
    blink = phase not in _HOLD and (age + index * 0.79) % 2.9 > 2.81
    return show, 0, blink


def reaction(session) -> str:
    if session.phase == "VICTORY_CUE":
        return "victory"
    if (
        session.phase in {"PARRY_RESOLVE", "COMBAT_EXIT_PLAYER_KNOCKBACK"}
        and session.result == "failure"
    ) or (session.failed_round_count > 0 and session.phase in {"ENEMY_WINDUP", "ENEMY_CHARGE"}):
        return "worry"
    captured_at = session.spectator_capture_at_sec
    if captured_at is not None and 0 <= session.elapsed_sec - captured_at <= 0.58:
        return "capture"
    return ""


_SPEECH_SIZE_PX = 10
_SPEECH_TEXT_Y = 2
_SPEECH_BOX_HEIGHT = 14
_SPEECH_TAIL_HEIGHT = 3
_SPEECH_PAD_X = 2


@lru_cache(maxsize=1)
def _speech_font(pyxel):
    from drift_with_me.ui_text import _load_font

    return _load_font(pyxel, "assets/fonts/umplus_j10r_forest.bdf", _SPEECH_SIZE_PX)


def _speech_rect(point, zoom: float, width: int, viewport_width: int):
    from drift_with_me.render import ScreenRect

    total_height = _SPEECH_BOX_HEIGHT + _SPEECH_TAIL_HEIGHT
    padded_width = width + 2 * _SPEECH_PAD_X
    x = min(viewport_width - padded_width - 3, max(3, round(point.x - padded_width / 2)))
    y = round(point.y - 18 * zoom) - total_height + 2
    return ScreenRect(x, y, padded_width, total_height)


def _speech(pyxel, box, text: str, font, speaker_x: float) -> None:
    draw_speech_panel(pyxel, box.x, box.y, box.width, _SPEECH_BOX_HEIGHT, 15)
    tail = max(box.x + 4, min(box.max_x - 4, round(speaker_x)))
    pyxel.line(tail, box.y + _SPEECH_BOX_HEIGHT - 2, tail - 2, box.max_y - 1, 15)
    if font is None:
        pyxel.text(box.x + _SPEECH_PAD_X, box.y + _SPEECH_TEXT_Y + 2, text, 1)
    else:
        pyxel.text(box.x + _SPEECH_PAD_X, box.y + _SPEECH_TEXT_Y, text, 1, font)


def beat_lean(phase: float | None, index: int) -> float:
    if phase is None:
        return 0.0
    # Shared beat, alternating direction. Move the crown, not the feet or shadow.
    return (1 if index % 2 else -1) * 2 * math.cos(math.tau * phase)


def draw_spectator(
    pyxel,
    point,
    zoom: float,
    spot: tuple,
    index: int,
    state,
    age: float,
    mood: str,
    lean: float,
) -> None:
    kind, ref_x, _, _ = spot
    show, hop, blink = state
    sx, sy = point.x, point.y
    mirror = ref_x > 256
    flinch = (1 if math.sin(age * 31 + index * 1.6) > 0 else -1) if mood == "worry" else 0
    if mood == "capture":
        hop += max(0, round(3 * math.sin(age * 16 + index)))
    turn = 1.0
    if age and mood not in {"worry", "capture", "victory"}:
        if kind == "acorn":
            idle = ((age + index * 0.29) % 1.68) / 0.48
            if idle < 1:
                hop += round(3 * math.sin(math.pi * idle))
        if kind in {"leaf", "mole"}:
            glance = (age + index * 0.43) % 3.2
            mirror ^= 1.5 < glance < 2.1
        if kind == "wiggler":
            spin = ((age + index * 0.21) % 2.35) / 0.47
            if spin < 1:
                turn = math.cos(spin * math.tau)
                mirror ^= turn < 0
    if kind == "fluff":
        # The tuft floats, but the shadow stays at the projected ground point.
        hop += 5 + 2 * math.sin(age * 2.4 + index)
    grass = kind in {"leaf", "acorn"}
    pyxel.elli(round(sx - 5 * zoom), round(sy - zoom), round(11 * zoom), max(1, round(3 * zoom)), 5)

    def run(left, top, width, color, stretch=1.0):
        x = round(sx + left * zoom * stretch)
        y = round(sy + top * zoom)
        w = round(sx + (left + width) * zoom * stretch) - x
        h = round(sy + (top + 1) * zoom) - y
        if w > 0 and h > 0:
            pyxel.rect(x, y, w, h, color)

    reveal = show * (len(_SPRITES[kind]) - (2 if grass else 0)) / 9
    offset = reveal + hop
    stretch = 0.55 + 0.45 * abs(turn)
    wave = math.sin(age * 3.5 + index) if kind == "wiggler" else None
    back = turn < -0.22  # Only the wiggler spins.
    for dx, ry, width, color, upper, amplitude in _body_runs(kind, blink, mirror):
        dy = ry - offset
        if dy < -0.45:
            if wave is not None:
                dx += round(amplitude * wave)
            if back and color in {0, 15}:
                color = 7  # back of the face during the middle of the spin
            run(dx + flinch + lean * upper, dy, width, color, stretch)
    if grass:
        for rx, ry, width, color in _runs("grass"):
            run(rx - 7, ry - 3, width, color)
    elif kind == "mole":
        # A simple lip of loosened soil keeps the peek grounded.
        run(-5, 0, 11, 4)
        run(-3, 1, 7, 1)
    if mood == "worry" and index % 2 == 0:
        run(7, -12, 1, 12)
        run(8, -11, 1, 12)
        run(8, -10, 1, 7)


@lru_cache(maxsize=8)
def _ground_offsets(reference: CameraState | AffineCameraState):
    inverse = (
        screen_to_ground_affine
        if isinstance(reference, AffineCameraState)
        else screen_to_ground_point
    )
    return tuple(inverse(reference, spec[1], spec[2]) for spec in _CAST)


def _reference(model, camera) -> CameraState | AffineCameraState:
    config = model.config
    reference = CameraState.from_config(config, Vec3(0, 0, 0), 512, 236, zoom=1.45)
    reference = replace(reference, anchor_x=0.5, anchor_y=0.53)
    if isinstance(camera, AffineCameraState):
        profile = AffineProjectionProfile.from_config(config)
        return affine_camera_from_perspective(
            reference, profile, base_distance=config["camera"]["base_distance"]
        )
    return reference


def placements(model, camera):
    """Yield stable world anchors, independent of live camera scale, target and shake."""
    snapshot = model.combat_session.snapshot
    x = (snapshot.player.x + snapshot.enemy.x) / 2
    z = (snapshot.player.z + snapshot.enemy.z) / 2
    rect = model.world.visual_ground_rect
    for index, (spec, offset) in enumerate(
        zip(_CAST, _ground_offsets(_reference(model, camera)), strict=True)
    ):
        if offset is None:
            continue
        anchor = Vec3(x + offset.x, 0.0, z + offset.y)
        if rect.contains_point(anchor.x, anchor.z):
            yield index, spec, anchor


def draw_commands(renderer, model, camera, excluded) -> list[DrawCommand]:
    from drift_with_me.render import DrawCommand, ScreenRect

    session = model.combat_session
    if (
        session is None
        or session.phase in _HIDE
        or getattr(model, "swarm_presentation", None) is not None
    ):
        return []
    sx, sy = camera.viewport_width / 512, camera.viewport_height / 236
    viewport = ScreenRect(0, 0, camera.viewport_width, camera.viewport_height)
    # HUD is screen space; protect it without pinning the audience to those coordinates.
    hud = (
        ScreenRect(0, 0, round(149 * sx), round(56 * sy)),
        ScreenRect(round(425 * sx), 0, round(87 * sx), round(61 * sy)),
        ScreenRect(round(336 * sx), round(160 * sy), round(176 * sx), round(76 * sy)),
    )
    timing_rect = getattr(model, "combat_parry_timing_bar_rect_ref", None)
    if timing_rect is not None and session.phase in {
        "COMBAT_READY",
        "PARRY_TIMING",
        "PARRY_RESOLVE",
    }:
        x, y, width, height = timing_rect(session=session)
        # Match the HUD's per-enemy timing panel, including its border and breathing room.
        left, top = math.floor(x * sx) - 2, math.floor(y * sy) - 2
        right = math.ceil((x + width) * sx) + 2
        bottom = math.ceil((y + height) * sy) + 2
        hud += (ScreenRect(left, top, right - left, bottom - top),)
    commands = []
    mood = reaction(session)
    progress = model.combat_victory_progress(session) if mood == "victory" else 0.0
    remark = battle_remark(model, session, progress)
    candidates = []
    for index, spot, anchor in placements(model, camera):
        state = pose(session.phase, session.elapsed_sec, session.phase_elapsed_sec, index)
        if state is not None and session.phase == "VICTORY_CUE":
            remaining = round(
                state[0] * (1.0 - _ease((progress - 0.72 - 0.02 * (index % 5)) / 0.19))
            )
            state = (remaining, state[1], False) if remaining else None
        if state is None:
            continue
        point = camera.project(anchor)
        if point is None:
            continue
        zoom = spot[3] * (
            camera.effective_scale / 1.45
            if isinstance(camera, AffineCameraState)
            else sx * (model.config["camera"]["base_distance"] / 1.45) / point.depth
        )
        age = session.elapsed_sec
        if (
            session.phase in {"PERFECT_BUBBLE_WINDOW", "PERFECT_ZAP_WINDOW", "FOCUS_LASER"}
            or (session.opening_visual_cue and session.phase in {"COMBAT_READY", "PARRY_TIMING"})
        ) and not mood:
            age = 0.0
        bounds = ScreenRect(
            math.floor(point.x - 9 * zoom),
            math.floor(point.y - (18 if spot[0] == "fluff" else 17) * zoom),
            math.ceil(18 * zoom) + 1,
            math.ceil((23 if spot[0] == "fluff" else 22) * zoom) + 1,
        )
        if not viewport.overlaps(bounds) or any(panel.overlaps(bounds) for panel in hud):
            continue
        foreground = index >= len(_SIDE_CAST)
        if foreground:
            # The foreground may span the center only below the action. Under a
            # wide pullback or a shake, hide candidates that cross that line.
            if bounds.y < math.ceil(180 * sy) or bounds.max_x > math.floor(335 * sx):
                continue
        elif excluded is not None and excluded.overlaps(bounds):
            continue
        candidates.append((index, spot, state, point, zoom, age))

    speech_state = getattr(renderer, "_forest_speech", None)
    if speech_state is None or speech_state[0] is not session or speech_state[1] != remark:
        speech_state = (session, remark, {})
    renderer._forest_speech = speech_state
    pinned = speech_state[2]
    caption = getattr(renderer, "counter_caption", None)
    boxes = [caption[0]] if caption else []
    font = (
        _speech_font(renderer.pyxel)
        if remark is not None and getattr(renderer.pyxel, "Font", None) is not None
        else None
    )
    if font is not None:
        for slot, line in enumerate(remark.started_lines()):
            source = line
            line = getattr(renderer, "display_text", lambda value: value)(line)
            latin = line != source and line.isascii()
            width = len(line) * 4 if latin else font.text_width(line)
            speaker = pinned.get(slot)
            preferred = remark.voices[slot % len(remark.voices)]
            remaining = sorted(
                candidates,
                key=lambda actor: (
                    actor[1][0] != preferred,
                    actor[0] >= len(_SIDE_CAST) and slot != 2,
                    (actor[0] - session.spectator_voice_variant * 7) % len(_CAST),
                ),
            )
            for index, _, _, point, zoom, _ in remaining:
                if speaker is not None and index != speaker:
                    continue
                if speaker is None and index in pinned.values():
                    continue
                box = _speech_rect(point, zoom, width, viewport.width)
                margin = 3 if speaker is None else 0
                foreground = index >= len(_SIDE_CAST)
                if not (
                    box.x >= margin
                    and box.max_x <= viewport.width - margin
                    and box.y >= 0
                    and box.max_y <= viewport.height
                    and not any(panel.overlaps(box) for panel in hud)
                    and not any(box.overlaps(other) for other in boxes)
                    and (
                        excluded is None
                        or not excluded.overlaps(box)
                        or foreground
                        and box.y >= math.ceil(180 * sy)
                    )
                    and (not foreground or box.y >= math.ceil(180 * sy) + margin)
                ):
                    continue
                boxes.append(box)
                # Draw the world-anchored bubbles above scenery, before the HUD.
                commands.append(
                    DrawCommand(
                        depth=0.0,
                        layer_bias=0,
                        stable_id=f"forest_speech:{index}",
                        draw=partial(
                            _speech, renderer.pyxel, box, line, None if latin else font, point.x
                        ),
                        atmosphere_strength=0.0,
                    )
                )
                # Never hand a partially displayed sentence to a different creature.
                pinned[slot] = index
                break

    # Opening timing cues keep their quiet background; beats still run in audio.
    phase = (
        getattr(renderer, "forest_beat_phase", None)
        if not (session.opening_visual_cue and session.phase in {"COMBAT_READY", "PARRY_TIMING"})
        else None
    )
    for index, spot, state, point, zoom, age in candidates:
        commands.append(
            DrawCommand(
                depth=point.depth,
                layer_bias=-1,
                stable_id=f"forest_spectator:{index}",
                draw=partial(
                    draw_spectator,
                    renderer.pyxel,
                    point,
                    zoom,
                    spot,
                    index,
                    state,
                    age,
                    mood,
                    beat_lean(phase, index),
                ),
                atmosphere_strength=0.0,
            )
        )
    return commands

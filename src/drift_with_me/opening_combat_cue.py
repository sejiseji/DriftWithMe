"""Presentation-only cues for the first individual urchin encounter."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from drift_with_me.hex_assets import SpritePlacement
    from drift_with_me.model import CombatSession, GameModel

# Screen-space body change: wind up, snap back outward on the actual hit window.
# The body, IK parts and their anchor all use the same placement.
WINDUP_SEC = 0.15


def enemy_pose(model: GameModel, enemy_id: str) -> tuple[float, bool]:
    session = model.combat_session
    if (
        session is None
        or not session.opening_visual_cue
        or session.enemy_id != enemy_id
        or session.phase != "PARRY_TIMING"
    ):
        return 1.0, False
    slider = model.combat_timing_slider_position(session)
    if slider is None:
        return 1.0, False
    radius = model.combat_parry_hit_radius_normalized(session)
    lead = WINDUP_SEC / model.combat_parry_sweep_sec()
    for marker, judgement in zip(session.marker_positions, session.marker_judgements, strict=True):
        if judgement is not None:
            continue
        delta = marker - slider
        if -radius - 1e-12 <= delta <= radius + 1e-12:
            return 1.08, True
        if radius < delta < radius + lead:
            return 1.0 - 0.23 * (1.0 - (delta - radius) / lead), False
    return 1.0, False


def fuse_pose(model: GameModel) -> float:
    session = model.combat_session
    if not _fuse_can_act(model, session):
        return 0.0
    assert session is not None
    # A quick lift establishes a held pose rather than another timing cue.
    t = min(1.0, max(0.0, session.phase_elapsed_sec / 0.14))
    return 0.35 + 0.65 * t * (2.0 - t)


def _fuse_can_act(model: GameModel, session: CombatSession | None) -> bool:
    return bool(
        session is not None
        and session.opening_visual_cue
        and session.bubble_used
        and session.phase == "PERFECT_ZAP_WINDOW"
        and model.combat_zap_counter_available(session)
    )


def scale_at_anchor(placement: SpritePlacement, factor: float) -> SpritePlacement:
    if factor == 1.0:
        return placement
    # Pyxel's blit position includes the unscaled source centre.
    cx = (placement.right + placement.left) * 0.5
    cy = (placement.bottom + placement.top) * 0.5
    return replace(
        placement,
        scale=placement.scale * factor,
        blt_x=placement.blt_x + (cx - placement.anchor_x) * (factor - 1.0),
        blt_y=placement.blt_y + (cy - placement.anchor_y) * (factor - 1.0),
        left=placement.anchor_x + (placement.left - placement.anchor_x) * factor,
        right=placement.anchor_x + (placement.right - placement.anchor_x) * factor,
        top=placement.anchor_y + (placement.top - placement.anchor_y) * factor,
        bottom=placement.anchor_y + (placement.bottom - placement.anchor_y) * factor,
    )

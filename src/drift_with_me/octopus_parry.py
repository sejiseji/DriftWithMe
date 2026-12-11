"""Presentation-only tentacle for Jack's individual normal-urchin parry trial."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


def _smooth(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return value * value * (3.0 - 2.0 * value)


@dataclass(frozen=True)
class ArmPose:
    reveal: float
    sweep: float
    reverse: float = 0.0


BASE_RISE_START = 0.72


def opening_rise_start(markers: tuple[float, ...], hit_radius: float) -> float:
    """Wait until the last existing timing cue is over in the tutorial encounter."""
    if not markers:
        return BASE_RISE_START
    return min(1.0, max(BASE_RISE_START, max(markers) + hit_radius + 0.014))


def arm_pose(
    phase: str,
    progress: float,
    elapsed: float,
    result: str | None,
    rise_start: float = BASE_RISE_START,
) -> ArmPose | None:
    # Keep the first rise from rushing if the last tutorial cue is late.
    available = max(0.0, 1.0 - rise_start)
    loaded = 0.83 * _smooth(available / 0.16)
    if phase == "PARRY_TIMING":
        if progress <= rise_start:
            return None
        # All results share the same rise. It never previews a successful input.
        reveal = loaded * _smooth((progress - rise_start) / available)
        return ArmPose(reveal, 0.0) if reveal > 0.025 else None
    if phase != "PARRY_RESOLVE":
        return None
    if result in {"defense_success", "perfect"}:
        if elapsed >= 0.44:
            return None
        strike = _smooth(elapsed / (0.065 + 0.045 * (1 - loaded / 0.83)))
        retreat = _smooth((elapsed - 0.115) / 0.325)
        reveal = (loaded + (1 - loaded) * strike) * (1 - retreat)
        return ArmPose(reveal, strike, retreat) if reveal > 0.025 else None
    # A missed parry still retreats, but the tip never reaches the opponent.
    if result == "failure" and elapsed < 0.26:
        retreat = _smooth(elapsed / 0.26)
        reveal = loaded * (1 - retreat)
        return ArmPose(reveal, 0.0, retreat) if reveal > 0.025 else None
    return None


Point = tuple[float, float]


def _mix(a: Point, b: Point, value: float) -> Point:
    return (a[0] + (b[0] - a[0]) * value, a[1] + (b[1] - a[1]) * value)


def _cubic(a: Point, b: Point, c: Point, d: Point, t: float) -> Point:
    u = 1 - t
    return (
        u**3 * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t**3 * d[0],
        u**3 * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t**3 * d[1],
    )


def _quad(pyx: Any, a: Point, b: Point, c: Point, d: Point, color: int) -> None:
    ai, bi, ci, di = ((round(x), round(y)) for x, y in (a, b, c, d))
    pyx.tri(*ai, *bi, *ci, color)
    pyx.tri(*ai, *ci, *di, color)


def draw_arm(pyx: Any, root: Point, target: Point, scale: float, pose: ArmPose) -> None:
    """Draw an opaque, tapered ribbon with a line of suction cups on its underside."""
    if pose.reveal <= 0.025:
        return
    x, y = root
    target_x, target_y = target
    sign = 1 if target_x >= x else -1
    scale = min(1.5, max(0.65, scale))
    tx = target_x + sign * 12 * scale
    ty = target_y
    arm_dx = tx - x
    # The loaded shape coils upright; the existing resolve then sweeps the tip through.
    tip = _mix((x + arm_dx * 0.24, ty - 25 * scale), (tx, ty + 3 * scale), pose.sweep)
    p1 = _mix(
        (x - sign * 12 * scale, y - 46 * scale),
        (x - sign * 10 * scale, y - 43 * scale),
        pose.sweep,
    )
    p2 = _mix(
        (x + arm_dx * 0.69, y - 56 * scale),
        (x + arm_dx * 0.53, ty - 24 * scale),
        pose.sweep,
    )
    root_i = round(x), round(y)
    rim = max(3, round(scale * (5 + 7 * min(1.0, pose.reveal * 1.9))))
    pyx.ellib(root_i[0] - rim - 2, root_i[1] - 3, 2 * rim + 4, 7, 5)
    pyx.elli(root_i[0] - rim, root_i[1] - 2, 2 * rim, 5, 1)
    for index, dx in enumerate((-1, 1, 0)):
        distance = (rim + 4 + 3 * pose.reverse) * dx
        dy = (5 if index == 2 else -2) * scale
        px, py = round(x + distance), round(y + dy)
        pyx.line(px, py, px + dx * 2, py - (2 if index < 2 else -1), 12)

    # Use consistently oriented normals so the peach underside rolls with the bend.
    section_count = 11
    records = []
    for i in range(section_count + 1):
        along = i / section_count
        t = along * pose.reveal
        center = _cubic(root, p1, p2, tip, t)
        ahead = _cubic(root, p1, p2, tip, min(1.0, t + 0.006))
        behind = _cubic(root, p1, p2, tip, max(0.0, t - 0.006))
        dx, dy = ahead[0] - behind[0], ahead[1] - behind[1]
        magnitude = max(0.001, math.hypot(dx, dy))
        nx, ny = -dy / magnitude * sign, dx / magnitude * sign
        width = scale * (0.95 + 8.9 * (1 - along) ** 0.77)
        width *= min(1.0, 0.28 + pose.reveal * 1.5)

        max_y = y + 1 if i == 0 else math.inf
        row = [
            (
                center[0] + nx * width * amount,
                min(center[1] + ny * width * amount, max_y),
            )
            for amount in (-1, -0.58, 0.25, 1, 0.56)
        ]
        records.append((*row, width))

    for i in range(section_count):
        a, b = records[i], records[i + 1]
        _quad(pyx, a[0], a[1], b[1], b[0], 2)
        _quad(pyx, a[1], a[2], b[2], b[1], 14)
        _quad(pyx, a[2], a[3], b[3], b[2], 15)
    for i in range(section_count):
        a, b = records[i], records[i + 1]
        for side in (0, 3):
            pyx.line(*(round(v) for p in (a[side], b[side]) for v in p), 1)

    count = min(7, int(10 * pose.reveal))
    for index in range(count):
        i = min(section_count - 1, round(1 + (index + 0.5) * 8 / max(1, count)))
        (_, _, _, _, (cx, cy), width) = records[i]
        r = max(1, round(0.35 * width))
        pyx.elli(round(cx) - r, round(cy) - 1, 2 * r + 1, 3, 4)
        pyx.line(round(cx) - r + 1, round(cy), round(cx) + r - 1, round(cy), 7)

    # A small directional glint at contact, not a screen flash.
    if pose.sweep > 0.90 and pose.reveal > 0.965 and pose.reverse < 0.08:
        sx, sy = round(target_x + sign * 4 * scale), round(target_y)
        for dx, dy, col in ((7, -7, 7), (10, 0, 10), (6, 6, 7)):
            pyx.line(sx, sy, sx + sign * round(dx * scale), sy + round(dy * scale), col)

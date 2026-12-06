"""Travel presentation; world simulation and reporting remain separate."""

from __future__ import annotations

import math
from dataclasses import dataclass

from drift_with_me.field_visit import FieldProgress
from drift_with_me.office import FieldResult


def travel_lines(
    direction: str,
    progress: FieldProgress | None,
    *,
    interrupted: bool = False,
    case_id: str | None = "OFF-PROT-003",
) -> tuple[tuple[str, str], ...]:
    if case_id != "OFF-PROT-003" and progress is not None:
        if direction == "out":
            return (
                ("ジャック", "まず近くの様子から見ようか。"),
                ("ヒューズ", "ええ。気になっても、足元だけは忘れないでね。"),
            )
        if progress.can_report:
            return (
                ("ジャック", "忘れないうちに戻って話そう。"),
                ("ヒューズ", "ええ。順番は気にしなくていいわ。分かったところからね。"),
            )
    if direction == "out":
        jack = (
            "北側の浅瀬だね。先に足元を見ておこう。"
            if progress is not None
            else "少し外へ出ようか。"
        )
        fuse = "ええ。手近なところから、一つずつね。"
    elif progress is None or (not progress.can_report and not interrupted):
        jack, fuse = (
            "まだ分かったことはないけど、一度戻ろうか。",
            "ええ。続きはまた見に来ればいいわ。",
        )
    elif progress.dealt_target_ids:
        jack, fuse = (
            "あの個体には対処できた。いったん戻ろう。",
            "ええ。でも、あれが音を立ててたとは言い切れないわ。",
        )
    elif interrupted or progress.interrupted:
        jack, fuse = (
            "ここから先は足が止まるな。……戻ろう。",
            "ええ。危なくて引き返したことも、ちゃんと伝えましょう。",
        )
    elif progress.enemy_ids:
        jack, fuse = (
            "妙な個体は見た。でも、音の出どころまでは分からないね。",
            "そうね。「見た」と「分かった」は分けて話しましょう。",
        )
    elif len(progress.observations) >= 3:
        jack, fuse = (
            "蛇口、ロボ、柱。うん、三つとも見られたね。戻ろうか。",
            "ええ。ただ、音のことはまだ別ね。",
        )
    else:
        jack, fuse = (
            "残りは気になるけど……いったん戻ろう。",
            "ええ。見たところと、次に見るところを伝えましょう。",
        )
    return (("ジャック", jack), ("ヒューズ", fuse))


@dataclass
class FieldTransition:
    direction: str
    lines: tuple[tuple[str, str], ...]
    report: FieldResult | None = None
    phase: str = "fade_out"
    elapsed: float = 0.0
    index: int = 0
    applied: bool = False
    wait_release: bool = True
    fade_out: float = 0.45
    fade_in: float = 0.55

    def __post_init__(self) -> None:
        if self.direction not in {"out", "back"} or len(self.lines) != 2:
            raise ValueError("travel needs a direction and one exchange")
        if self.direction == "back":
            self.phase = "dialogue"

    @property
    def darkness(self) -> float:
        if self.phase == "fade_out":
            return min(1.0, self.elapsed / self.fade_out)
        if self.phase == "black":
            return 1.0
        if self.phase == "fade_in":
            return max(0.0, 1.0 - self.elapsed / self.fade_in)
        return 0.0

    def tick(self, dt: float) -> None:
        if not math.isfinite(dt) or dt < 0:
            raise ValueError("elapsed must be finite and nonnegative")
        if self.phase not in {"fade_out", "fade_in"}:
            return
        self.elapsed += dt
        if self.phase == "fade_out" and self.elapsed >= self.fade_out:
            self.phase, self.elapsed = "black", 0.0
        elif self.phase == "fade_in" and self.elapsed >= self.fade_in:
            self.phase, self.elapsed = ("dialogue" if self.direction == "out" else "done"), 0.0
            self.wait_release = True

    def advance(self) -> None:
        if self.phase != "dialogue":
            return
        if self.index == 0:
            self.index = 1
        else:
            self.phase = "done" if self.direction == "out" else "fade_out"
            self.elapsed = 0.0
        self.wait_release = True

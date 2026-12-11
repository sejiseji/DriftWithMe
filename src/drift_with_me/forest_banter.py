"""Short spectator remarks; only speak about the state that actually occurred."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Remark:
    text: str
    voices: tuple[str, ...]
    replies: tuple[str, ...] = ()
    age: float = field(default=0.0, compare=False)

    def started_lines(self) -> tuple[str, ...]:
        """Start a fresh voice every five frames at 60 Hz, without queuing stale calls."""
        lines = (self.text, *self.replies)
        return tuple(text for slot, text in enumerate(lines) if self.age + 1e-9 >= slot / 12)


# Rows are normal urchin, abnormal urchin, normal slug, abnormal slug.
# Variants alternate between encounters and never use gameplay RNG.
_LINES = {
    "danger": (
        ("あわわ…", "うわっ！"),
        ("とげが…！", "ひゃっ！"),
        ("だいじょうぶ？", "あわわ…"),
        ("ひゃっ…！", "わわわっ！"),
    ),
    "chance": (
        ("いまだよ！", "いけえっ！"),
        ("そこだあっ！", "いまっ！"),
        ("いまだよ！", "いけるよ！"),
        ("そこだあっ！", "いけえっ！"),
    ),
    "capture": (
        ("あわにはいった！", "とれた！"),
        ("つかまえた！", "あわにすっぽり！"),
        ("あわにはいったね！", "とれたよ！"),
        ("あわでとまった！", "つかまえたね！"),
    ),
    "deflect": (
        ("はじいたね！", "おおっ！"),
        ("おいかえした！", "はじいたあ！"),
        ("おしかえした！", "はじいたね！"),
        ("はじいたあ！", "わああっ！"),
    ),
    "victory": (
        ("やったあ！", "おおっ！"),
        ("おおっ！", "やったね！"),
        ("やったよ！", "やったね！"),
        ("わああっ！", "やったあ！"),
    ),
}
_VOICES = {
    "danger": ("fluff", "leaf"),
    "chance": ("acorn", "wiggler"),
    "capture": ("mole", "leaf"),
    "deflect": ("wiggler", "acorn"),
    "victory": ("wiggler", "acorn"),
}


_REPLIES = {
    "danger": (("ひゃっ！",), ("ちくちく…",), ("きをつけて！",), ("おっとと…",)),
    "chance": (
        ("いけるよ！", "いけえっ！"),
        ("ねらって！", "いまだよ！"),
        ("そのまま！", "いまっ！"),
        ("いけるよ！", "いまっ！"),
    ),
    "capture": (("おおっ！",), ("すっぽり！",), ("わあっ！",), ("やったね！",)),
    "deflect": (
        ("ふう…", "おおっ！"),
        ("よかった…", "ぱちぱち！"),
        ("ふう…", "わあっ！"),
        ("よかった…", "ぱちぱち！"),
    ),
    "victory": (
        ("わあっ！", "ぱちぱち！"),
        ("ふう…", "ぱちぱち！"),
        ("よかった…", "わあっ！"),
        ("ぱちぱち！", "ふう…"),
    ),
}


def battle_remark(model, session, progress: float) -> Remark | None:
    from drift_with_me.july_combat import is_nudibranch

    phase = session.phase
    age = session.phase_elapsed_sec
    category = None
    if phase == "VICTORY_CUE" and session.outcome in {"capture", "defeat", "deflect"}:
        if 0.08 <= progress < 0.72:
            category = "deflect" if session.outcome == "deflect" else "victory"
            age *= (progress - 0.08) / progress
    elif phase == "PARRY_RESOLVE" and session.result == "failure" and 0.04 <= age < 0.44:
        category = "danger"
        age -= 0.04
    elif (
        phase == "PERFECT_BUBBLE_WINDOW"
        and age < 0.55
        and model.combat_bubble_counter_available(session)
    ):
        category = "chance"
    elif (
        session.spectator_capture_at_sec is not None
        and 0 <= session.elapsed_sec - session.spectator_capture_at_sec < 0.58
        and phase in {"PERFECT_ZAP_WINDOW", "FOCUS_LASER", "COMBAT_EXIT_COUNTER"}
    ):
        category = "capture"
        age = session.elapsed_sec - session.spectator_capture_at_sec
    if category is None:
        return None
    enemy = model.enemy_by_id(session.enemy_id)
    if (
        enemy is None
        or enemy.kind not in {"normal", "abnormal"}
        or getattr(enemy, "species", "urchin") not in {"urchin", "electric_nudibranch"}
    ):
        return None
    family = 2 * int(is_nudibranch(enemy)) + int(enemy.kind == "abnormal")
    choice = session.spectator_voice_variant
    if category == "danger":
        choice += max(0, session.failed_round_count - 1)
    voices = _VOICES[category]
    if family % 2:
        # Captured normal battles favor the mole, abnormal ones the leaf.
        voices = voices[::-1]
    text = _LINES[category][family][choice % 2]
    replies = tuple(line for line in _REPLIES[category][family] if line != text)
    if len(replies) < len(_REPLIES[category][family]):
        replies = (*replies, "よしっ！" if category == "chance" else "うんうん！")
    return Remark(text, voices, replies=replies, age=age)

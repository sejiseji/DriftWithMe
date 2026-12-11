import re
from importlib import resources
from types import SimpleNamespace

import pytest

from drift_with_me.forest_banter import _LINES, _REPLIES, battle_remark


def scene(species="urchin", kind="normal"):
    enemy = SimpleNamespace(kind=kind, species=species)
    m = SimpleNamespace(enemy_by_id=lambda _: enemy, combat_bubble_counter_available=lambda _: True)
    s = SimpleNamespace(
        phase="PARRY_TIMING",
        result=None,
        outcome=None,
        elapsed_sec=3,
        phase_elapsed_sec=0.2,
        spectator_capture_at_sec=None,
        failed_round_count=1,
        spectator_voice_variant=0,
        enemy_id="target",
    )
    return m, s


@pytest.mark.parametrize("species", ["urchin", "electric_nudibranch"])
@pytest.mark.parametrize("kind", ["normal", "abnormal"])
def test_state_gates_and_distinct_voices(species, kind):
    m, s = scene(species, kind)
    assert battle_remark(m, s, 0) is None
    s.phase = "PARRY_RESOLVE"
    s.result = "failure"
    worry = battle_remark(m, s, 0)
    assert worry
    s.result = "perfect"
    assert battle_remark(m, s, 0) is None
    s.phase = "PERFECT_BUBBLE_WINDOW"
    chance = battle_remark(m, s, 0)
    assert chance and chance.voices[0] != worry.voices[0]
    s.spectator_voice_variant = 1
    assert battle_remark(m, s, 0).text != chance.text
    m.combat_bubble_counter_available = lambda _: False
    assert battle_remark(m, s, 0) is None
    s.phase = "PERFECT_ZAP_WINDOW"
    assert battle_remark(m, s, 0) is None
    s.spectator_capture_at_sec = 2.8
    captured = battle_remark(m, s, 0)
    assert captured and captured.voices[0] != chance.voices[0]
    s.elapsed_sec = 3.4
    assert battle_remark(m, s, 0) is None
    s.phase = "VICTORY_CUE"
    s.outcome = "deflect"
    win = battle_remark(m, s, 0.2)
    assert win and not any(w in win.text for w in ("とれた", "つかま", "倒した", "捕獲"))
    s.phase_elapsed_sec = 0.41
    chorus = battle_remark(m, s, 0.57)
    assert chorus == win
    assert len(chorus.started_lines()) == 3
    assert battle_remark(m, s, 0.8) is None
    s.outcome = "player_knockback"
    assert battle_remark(m, s, 0.2) is None


def test_game_font_has_all_speech_glyphs():
    font = (
        resources.files("drift_with_me")
        .joinpath("assets/fonts/umplus_j10r_forest.bdf")
        .read_text(encoding="ascii")
    )
    glyphs = {int(line.split()[1]) for line in font.splitlines() if line.startswith("ENCODING ")}
    lines = [
        text
        for group in (_LINES, _REPLIES)
        for rows in group.values()
        for options in rows
        for text in options
    ] + ["よしっ！", "うんうん！"]
    assert all(re.fullmatch(r"[ぁ-ゖ！？…]+", line) for line in lines)
    chars = set("".join(lines))
    assert not {c for c in chars if ord(c) not in glyphs}


def test_short_stagger_and_no_late_chance_after_action():
    m, s = scene()
    s.phase = "PERFECT_BUBBLE_WINDOW"
    for frames, expected in ((0, 1), (4, 1), (5, 2), (9, 2), (10, 3), (28, 3)):
        s.phase_elapsed_sec = frames / 60
        lines = battle_remark(m, s, 0).started_lines()
        assert len(lines) == len(set(lines)) == expected
    m.combat_bubble_counter_available = lambda _: False
    assert battle_remark(m, s, 0) is None

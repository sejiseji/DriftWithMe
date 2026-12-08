"""The revision must not invalidate a cursor saved part-way through a counter session."""

from itertools import product

import pytest

from drift_with_me.save_state import legacy_counter_dialogue, restore_counter
from drift_with_me.week_cycle import WorkWeek, load_week_office

WEEKS_WITH_STORED_COUNTER = ((6, 4), (7, 2), (7, 3), (7, 4), *product((8,), range(1, 5)))


@pytest.mark.parametrize("month,week", WEEKS_WITH_STORED_COUNTER)
def test_revised_counter_accepts_saved_previous_text(month, week):
    office = load_week_office(WorkWeek(month, week))
    aliases = legacy_counter_dialogue()
    hit = 0
    for index, case in enumerate(office.cases):
        office.current_index = index
        rows = aliases.get(case.case_id, {})
        if not rows:
            continue
        previous_lines = [list(key) for key in rows]
        cursor = {
            "lines": previous_lines,
            "count": 1,
            "pending": [],
            "completed": [],
            "question": None,
        }
        restore_counter(office, cursor)
        assert [
            (line.speaker, line.text, line.visual_action)
            for line in office.current_session.dialogue
        ] == [(speaker, new, action) for (speaker, _, action), new in rows.items()]
        assert office.current_session.active_dialogue_line_count == 1
        assert all(before[1] != after for before, after in rows.items())
        cursor["lines"] = [[previous_lines[0][0], "未登録の台詞", previous_lines[0][2]]]
        with pytest.raises(ValueError, match="unknown counter dialogue"):
            restore_counter(office, cursor)
        hit += len(rows)
    assert hit


def test_shared_questions_keep_their_approved_case_and_week_variants():
    office = load_week_office(WorkWeek(7, 2))
    assert office.cases[0].questions[0].jack_text == "はい。詳しく伺ってもよろしいですか。"
    assert office.cases[1].questions[0].jack_text == "それは何よりです。今日はどうされましたか？"
    for week, phrase in (
        (1, "小さいのも"),
        (2, "後ろに回られる"),
        (3, "先週と同じ所"),
        (4, "素通り"),
    ):
        office = load_week_office(WorkWeek(8, week))
        assert phrase in office.cases[0].questions[0].visitor_reply

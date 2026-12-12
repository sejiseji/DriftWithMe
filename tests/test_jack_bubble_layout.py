import pytest

from drift_with_me.counter_guide import jack_speech_box
from drift_with_me.render import ScreenRect


@pytest.mark.parametrize(
    "actor",
    [(192, 96, 30, 22), (416, 104, 28, 28), (1, 109, 22, 24), (485, 101, 25, 25)],
)
def test_caption_sits_below_jack_without_covering_hud(actor):
    ui = (ScreenRect(347, 150, 165, 86), ScreenRect(0, 0, 142, 43))
    box = jack_speech_box(actor, 122, 26, 512, 236, ui)
    assert box is not None
    assert box.y >= actor[1] + actor[3] + 3
    assert box.x >= 3 and box.max_x <= 509 and box.max_y <= 233
    assert not any(box.overlaps(rect) for rect in ui)


def test_caption_moves_beside_jack_if_the_viewport_has_no_room_under_his_feet():
    actor = (240, 189, 24, 30)
    panel = ScreenRect(347, 150, 165, 86)
    box = jack_speech_box(actor, 120, 26, 512, 236, (panel,))
    assert box is not None
    assert box.y >= 200
    assert not box.overlaps(ScreenRect(*actor))
    assert not box.overlaps(panel)
    assert box.max_y <= 233

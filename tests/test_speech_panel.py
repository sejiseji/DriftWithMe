import pytest

from drift_with_me.speech_panel import draw_speech_panel


@pytest.mark.parametrize(("width", "height", "fill"), [(124, 22, 7), (82, 22, 6), (64, 14, 15)])
def test_speech_panel_rounds_all_four_corners_without_erasing_scenery(width, height, fill):
    pixels = {}

    class Canvas:
        @staticmethod
        def rect(x, y, w, h, color):
            for row in range(y, y + h):
                for col in range(x, x + w):
                    pixels[col - 11, row - 5] = color

    draw_speech_panel(Canvas, 11, 5, width, height, fill)
    expected = {}
    for y in range(height):
        dy = min(y, height - 1 - y)
        for x in range(width):
            dx = min(x, width - 1 - x)
            if dx + dy < 2 or (min(dx, dy) == 0 and max(dx, dy) < 3):
                continue
            expected[x, y] = 1 if min(dx, dy) == 0 or dx + dy <= 3 else fill
    assert pixels == expected

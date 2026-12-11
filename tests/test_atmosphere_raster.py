from types import SimpleNamespace

import pytest

from drift_with_me.render import Renderer


class BulkImage:
    def __init__(self):
        self.rows = None

    def set(self, x, y, rows):
        assert (x, y) == (0, 0)
        self.rows = rows


class Bank:
    width, height = 13, 17

    def __init__(self, raw):
        self.raw = raw

    def data_ptr(self):
        return self.raw


@pytest.mark.parametrize("is_bank", [False, True])
def test_bulk_fog_preserves_uv_palette_colkey_and_threshold(is_bank):
    bank = Bank(bytes((3 * i + i // 13) % 16 for i in range(13 * 17)))
    renderer = Renderer(SimpleNamespace(images=[bank]))
    frame = SimpleNamespace(image=0 if is_bank else bank, u=2, v=5, width=8, height=9)
    for cells in range(1, 17):
        renderer._active_atmosphere_dither_cells = cells
        renderer._active_atmosphere_dither_fog_color = 13
        for colkey in (0, 2, 8, 15):
            dest = BulkImage()
            assert renderer._fill_atmosphere_dither_image(dest, frame, colkey, cells, 13)
            expected = [
                "".join(
                    format(
                        renderer.atmosphere_dither_color(
                            bank.raw[(frame.v + y) * bank.width + frame.u + x], x, y, colkey
                        ),
                        "x",
                    )
                    for x in range(frame.width)
                )
                for y in range(frame.height)
            ]
            assert dest.rows == expected


def test_bulk_fog_non_palette_or_invalid_extent_uses_legacy_path():
    renderer = Renderer(SimpleNamespace(images=[]))
    frame = SimpleNamespace(image=Bank(bytes([20] * 221)), u=2, v=5, width=8, height=9)
    dest = BulkImage()
    assert not renderer._fill_atmosphere_dither_image(dest, frame, 8, 2, 13)
    frame.image = Bank(bytes(221))
    frame.u = 6
    assert not renderer._fill_atmosphere_dither_image(dest, frame, 8, 2, 13)
    assert dest.rows is None

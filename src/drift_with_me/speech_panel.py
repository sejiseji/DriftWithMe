"""Pixel-art speech panels shared by the battle party and the forest audience."""


def draw_speech_panel(pyxel, x: int, y: int, w: int, h: int, fill: int) -> None:
    """Draw the body only, leaving the three-pixel stepped corners transparent."""
    rect = pyxel.rect
    # Outer silhouette: inset 3, 1, 1, 0 pixels from each end.
    rect(x, y + 3, w, h - 6, 1)
    rect(x + 1, y + 1, w - 2, h - 2, 1)
    rect(x + 3, y, w - 6, 1, 1)
    rect(x + 3, y + h - 1, w - 6, 1, 1)
    # Preserve a one-pixel outline without clearing the backdrop.
    rect(x + 1, y + 3, w - 2, h - 6, fill)
    rect(x + 2, y + 2, w - 4, h - 4, fill)
    rect(x + 3, y + 1, w - 6, 1, fill)
    rect(x + 3, y + h - 2, w - 6, 1, fill)

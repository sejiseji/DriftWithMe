"""Language choice is independent of saved progression and display text."""

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from drift_with_me.language import LANGUAGE_KEY, LanguageStore
from drift_with_me.save_state import SAVE_KEY
from drift_with_me.ui_text import TextResources


class BrowserStorage(dict):
    def getItem(self, key):
        return self.get(key)

    def setItem(self, key, value):
        self[key] = value


def test_separate_browser_and_native_preference(tmp_path):
    browser = BrowserStorage({SAVE_KEY: "progress", SAVE_KEY + ".backup": "backup"})
    store = LanguageStore(browser_storage=browser)
    assert store.load() == "ja"
    assert store.choose("en")
    assert LanguageStore(browser_storage=browser).load() == "en"
    assert browser[SAVE_KEY] == "progress" and browser[SAVE_KEY + ".backup"] == "backup"
    browser[LANGUAGE_KEY] = '{"language":"unsupported"}'
    assert LanguageStore(browser_storage=browser).load() == "ja"
    path = tmp_path / "language.json"
    progress = tmp_path / "progress.json"
    progress.write_text("canonical progress")
    native = LanguageStore(path=path)
    assert native.choose("en") and LanguageStore(path=path).load() == "en"
    assert progress.read_text() == "canonical progress"
    assert not native.choose("xx")
    assert json.loads(path.read_text()) == {"language": "en"}


def test_display_dictionary_and_dynamic_captions():
    ja = TextResources.load("ja")
    en = TextResources.load("en")
    assert ja.display("続きから") == "続きから"
    assert en.display("続きから") == en.display_en["続きから"]
    assert en.display("確認 2/3 鍵あり") == "Checked 2/3, key found"
    assert en.display("案件 1/3  " + "記録") == "Case 1/3  " + en.display_en["記録"]
    assert en.display("次へ →") == en.display_en["次へ →"]
    assert en.display(" 済 本人確認") == " [x] ID check"
    assert en.display("UNTRANSLATED_ID") == "UNTRANSLATED_ID"
    assert en.display("存在しない文章") == "存在しない文章"
    assert "存在しない文章" in en.missing_display
    assert all(value and value.isascii() for value in en.display_en.values())


def test_actual_headless_menu_inputs_do_not_mutate_progress(tmp_path):
    script = r"""
import os
import pyxel
from drift_with_me.app import DriftWithMeApp, AppScreen
from drift_with_me.language import LanguageStore
from drift_with_me.pointer_input import PointerSnapshot
from drift_with_me.save_state import snapshot, encode
pyxel.run = lambda *_: None
app = DriftWithMeApp(headless=True)
app.language_store = LanguageStore(path=os.environ['TEST_LANGUAGE_PATH'])
pyxel.btn = lambda *_: False
pyxel.btnp = lambda *_: False
app.screen = AppScreen.START
baseline = snapshot(app)
before_saved = app.saved_progress
def click(locale):
    rect=dict(app.language_button_rects())[locale]
    assert rect.x >= 0 and rect.y >= 0
    assert rect.x + rect.width <= app.runtime.screen_width
    assert rect.y + rect.height <= app.runtime.screen_height
    app.pointer_snapshot = PointerSnapshot(True, True, rect.x+rect.width/2, rect.y+rect.height/2)
click('en')
app.update_start_screen()
assert app.display_language == 'en' and app.ui_renderer.resources.locale == 'en'
assert app.screen == AppScreen.START
assert app.saved_progress is before_saved and snapshot(app) == baseline
app.new_game_confirmation=True
click('ja'); app.update_start_screen()
assert app.new_game_confirmation and app.display_language=='ja'
assert app.screen==AppScreen.START and snapshot(app)==baseline
app.new_game_confirmation=False
app.screen=AppScreen.PAUSE
before=snapshot(app)
click('en'); app.update_pause_screen()
assert app.screen==AppScreen.PAUSE and snapshot(app)==before
assert LanguageStore(path=os.environ['TEST_LANGUAGE_PATH']).load()=='en'
# Real title/pause draw after every switch; assert actual framebuffer changes.
app.pyxel.cls(1); app.draw_pause()
en_pixels=bytes(pyxel.screen.data_ptr())
click('ja'); app.update_pause_screen(); app.pyxel.cls(1); app.draw_pause()
assert bytes(pyxel.screen.data_ptr())!=en_pixels and snapshot(app)==before
assert LanguageStore(path=os.environ['TEST_LANGUAGE_PATH']).load()=='ja'
# Actual glyph pixels (not font-size estimates) must stay inside compact HUD frames.
app.choose_language('en')
app.current_tooltip_text = lambda: 'Check target'
app.last_denied_reason = ''
width = app.runtime.screen_width
for rect, draw, fill, inner in (
    (app.location_rect(), app.draw_location_label, 1, None),
    (app.tooltip_rect(False), app.draw_tooltip, 0, 5),
):
    pyxel.cls(3)
    app.draw_panel_frame(rect, fill=fill, inner=inner)
    background = bytes(pyxel.screen.data_ptr())
    draw()
    pixels = bytes(pyxel.screen.data_ptr())
    changed = [(i % width, i // width) for i, (a, b) in
               enumerate(zip(background, pixels)) if a != b]
    assert changed
    assert all(rect.x+1 <= x < rect.x+rect.width-1 for x, y in changed)
    assert all(rect.y+1 <= y < rect.y+rect.height-1 for x, y in changed)
print('LANGUAGE_MENU_PASS')
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env={
            **os.environ,
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
            "TEST_LANGUAGE_PATH": str(tmp_path / "language.json"),
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "LANGUAGE_MENU_PASS" in result.stdout


def test_catalog_covers_authored_japanese_strings():
    """All authored source/data values have a key, without translating identity/state."""
    root = Path(__file__).resolve().parents[1] / "src" / "drift_with_me"
    catalog = TextResources.load("en").display_en
    japanese = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
    range_boundaries = {"\u3040", "\u30ff", "\u3400", "\u9fff"}
    missing = []

    def check(value, path):
        if japanese.search(value) and value not in range_boundaries and value not in catalog:
            missing.append((str(path.relative_to(root)), value))

    def values(data):
        if isinstance(data, str):
            yield data
        elif isinstance(data, dict):
            for value in data.values():
                yield from values(value)
        elif isinstance(data, list):
            for value in data:
                yield from values(value)

    for path in root.rglob("*.py"):
        # Generated-language pattern definitions, not authored source literals.
        if path.name == "display_templates.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                check(node.value, path)
    for path in (root / "data").rglob("*.json"):
        for value in values(json.loads(path.read_text(encoding="utf-8"))):
            check(value, path)
    assert not missing, missing

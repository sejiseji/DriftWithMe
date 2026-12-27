"""Use the actual water pause entry point and complete production water assets."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("profile", ["low", "medium", "high"])
def test_water_pause_language_and_world_state(profile, tmp_path):
    script = r"""
import os
from pathlib import Path
from dataclasses import asdict
import pyxel
from drift_with_me.app import DriftWithMeApp,AppScreen
from drift_with_me.language import LanguageStore
from drift_with_me.pointer_input import PointerSnapshot
from drift_with_me.save_state import snapshot,ProgressStore,decode,encode
from test_august_patrol import patrol_app
from test_august_wave1 import dispatch
from test_save_state import Storage
pyxel.run=lambda *_:None
seed,_=patrol_app()
app=DriftWithMeApp(profile=os.environ['PROFILE'],headless=True)
storage=Storage()
app.progress_store=ProgressStore(browser_storage=storage)
app.saved_progress=decode(encode(snapshot(seed)))
app.start_game()
dispatch(app)
app.field_transition=app.week_transition=None
app.field_conversation=app.first_sight_conversation=None
app.debug_enabled=False
pyxel.btn=lambda *_:False
pyxel.btnp=lambda *_:False
pyxel.btnr=lambda *_:False
app.consume_elapsed=lambda:1/60
app.language_store=LanguageStore(path=Path(os.environ['OUT'])/(os.environ['PROFILE']+'-language.json'))
assert app.can_open_water_study()
# Load actual approved production water layers; no proxy visuals.
app.ensure_water_study_planes()
assert app.water_study_asset_cache.ready
def click(rect):
 pt=PointerSnapshot(True,True,rect.x+rect.width/2,rect.y+rect.height/2)
 app.read_pointer_snapshot=lambda:pt
 app.update_game_frame()
 app.read_pointer_snapshot=lambda:PointerSnapshot(False,False,0,0)
def world():
 return (snapshot(app), app.model.world_tick, app.model.player.x,app.model.player.z,
         app.model.buddy.x,app.model.buddy.z,app.camera_controller.current,
         app.model.water,app.model.energy,app.last_checkpoint,app.saved_progress)
app.checkpoint_progress()
before=world()
progress_bytes=dict(storage.items)
assert progress_bytes, "Normal game checkpoint was not written"
click(app.pause_button_rect())
assert app.screen==AppScreen.WATER_STUDY and world()==before
assert app.water_study_clock==0
# One native water update proves its normal animation advances.
app.update_game_frame()
assert app.water_study_clock>0
assert world()==before
clock=app.water_study_clock
floating=asdict(app.ensure_water_study_jack_float())
cache=app.water_study_asset_cache
rects=dict(app.language_button_rects())
close=app.water_study_close_rect()
settings=app.water_study_settings_rect()
assert set(app.active_ui_rects())=={close,settings,*rects.values()}
for rect in (*rects.values(),close,settings):
 assert 0<=rect.x<rect.x+rect.width<=app.runtime.screen_width
 assert 0<=rect.y<rect.y+rect.height<=app.runtime.screen_height
assert rects['ja'].x+rects['ja'].width<rects['en'].x
assert rects['en'].x+rects['en'].width<settings.x
assert settings.x+settings.width<close.x
outside=None
for locale in ('en','ja','en'):
 click(rects[locale])
 assert app.screen==AppScreen.WATER_STUDY
 assert app.display_language==locale and app.ui_renderer.resources.locale==locale
 assert app.language_store.load()==locale
 assert app.water_study_clock==clock
 assert asdict(app.ensure_water_study_jack_float())==floating
 assert app.water_study_asset_cache is cache and world()==before
 app.draw()
 # Only language chips and close label may change when time is held fixed.
 width=app.runtime.screen_width
 pixels=bytes(pyxel.screen.data_ptr())
 controls=(*rects.values(),close,settings)
 masked=bytes(color for i,color in enumerate(pixels)
              if not any(rect.contains(i%width,i//width) for rect in controls))
 if outside is None:
  outside=masked
 else:
  assert outside==masked
 assert app.water_study_last_layer_count==5
# Settings is a modal over the real water pause, not the game world.
click(settings)
assert app.water_settings_visible() and app.screen==AppScreen.WATER_STUDY
menu_rects=dict(app.language_button_rects())
expected={app.resume_button_rect(),app.pause_reset_button_rect(),
          app.pause_audio_button_rect(),app.pause_dev_entry_button_rect(),*menu_rects.values()}
assert set(app.active_ui_rects())==expected
for locale in ('ja','en'):
 click(menu_rects[locale])
 assert app.display_language==locale and app.water_settings_visible()
 app.draw()
 assert app.water_study_clock==clock and world()==before
 # Sound and debug use the existing controls.
 muted=app.audio.muted
 click(app.pause_audio_button_rect())
 assert app.audio.muted!=muted
 click(app.pause_audio_button_rect())
 assert app.audio.muted==muted
 debug=app.debug_enabled
 click(app.pause_dev_entry_button_rect())
 assert app.debug_enabled!=debug
 click(app.pause_dev_entry_button_rect())
 assert app.debug_enabled==debug
 assert world()==before

# First reset tap is non-destructive; cancellation returns to settings.
reset_calls=[]
real_reset=app.reset_scene_for_debug
def reset():
 reset_calls.append(True)
 real_reset()
app.reset_scene_for_debug=reset
click(app.pause_reset_button_rect())
assert app.water_reset_confirmation_visible() and not reset_calls
assert set(app.active_ui_rects())=={app.resume_button_rect(),app.pause_reset_button_rect(),
                                   *menu_rects.values()}
for locale in ('ja','en'):
 click(menu_rects[locale])
 assert app.water_reset_confirmation_visible() and not reset_calls
 assert app.display_language==locale and world()==before
 app.draw()
assert world()==before
click(app.resume_button_rect())
assert app.water_settings_visible() and not app.water_reset_confirmation_visible()
assert not reset_calls and world()==before
click(app.resume_button_rect())
assert app.screen==AppScreen.WATER_STUDY and not app.water_settings_visible()
assert app.water_study_clock==clock
assert asdict(app.ensure_water_study_jack_float())==floating
assert app.water_study_asset_cache is cache and world()==before
click(close)
assert app.screen==AppScreen.PLAY
assert app.water_study_clock==clock and world()==before
assert app.language_store.load()=='en'
assert dict(storage.items)==progress_bytes

# Explicit confirmation alone invokes the actual existing debug reset.
click(app.pause_button_rect())
click(settings)
click(app.pause_reset_button_rect())
assert app.water_reset_confirmation_visible() and not reset_calls
click(app.pause_reset_button_rect())
assert reset_calls==[True] and app.water_settings_visible()
assert not app.water_reset_confirmation_visible()
click(app.resume_button_rect())
click(close)
assert app.screen==AppScreen.PLAY and app.display_language=='en'
print('WATER_LOCALE_PASS',os.environ['PROFILE'],clock,app.water_study_last_layer_count)
"""
    project = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-c", script],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(map(str, (project / "src", project / "tests"))),
            "PROFILE": profile,
            "OUT": str(tmp_path),
        },
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "WATER_LOCALE_PASS" in result.stdout

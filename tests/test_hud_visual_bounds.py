"""Glyph position regression using the real Pyxel framebuffer and bundled fonts."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("profile", ["low", "medium", "high"])
def test_bilingual_hud_glyph_bounds(profile):
    script = r"""
import os,pyxel
from drift_with_me.app import DriftWithMeApp
pyxel.run=lambda *_:None
a=DriftWithMeApp(profile=os.environ.get("PROFILE","medium"),headless=True)
width=a.runtime.screen_width
original=a.draw_ui_text_in_rect
result=[]
def audited(rect,text,color,style_name,align="left"):
    old=bytes(pyxel.screen.data_ptr())
    original(rect,text,color,style_name,align)
    new=bytes(pyxel.screen.data_ptr())
    pixels=[(i%width,i//width) for i,(old,new) in enumerate(zip(old,new)) if old!=new]
    if not pixels:
        return
    bounds=(min(x for x,y in pixels),min(y for x,y in pixels),
            max(x for x,y in pixels),max(y for x,y in pixels))
    cy=(bounds[1]+bounds[3]+1)/2
    delta=abs(cy-(rect.y+rect.height/2))
    ok=all(rect.x-1<=x<rect.x+rect.width+1 and rect.y<=y<rect.y+rect.height for x,y in pixels)
    print(a.runtime.profile.name,a.display_language,repr(text),rect,bounds,
          round(delta,2),ok)
    result.append((text,ok,delta))
a.draw_ui_text_in_rect=audited
for locale in ("ja","en"):
    a.choose_language(locale)
    pyxel.cls(3)
    a.current_tooltip_text=lambda:a.ui("tooltip.check")
    a.last_denied_reason=""
    a.draw_location_label()
    a.draw_tooltip()
    a.draw_action_button(a.interact_button_visual_rect(),"CHECK","context",True)
    a.draw_action_button(a.action_button_visual_rect(),"NONE","primary",False)
    for token in ("GUARD", "BUBBLE", "ZAP", "REFILL", "CHARGE"):
        pyxel.cls(3)
        a.draw_action_button(a.action_button_visual_rect(),token,"primary",True)
    a.draw_resource_panel()
    a.draw_pause()
assert len(result) >= 34
failures=[entry for entry in result if not entry[1] or entry[2]>2]
assert not failures, failures
print('BILINGUAL_HUD_PASS',len(result))
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        env={
            **os.environ,
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
            "PROFILE": profile,
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "BILINGUAL_HUD_PASS" in result.stdout

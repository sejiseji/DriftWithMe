"""Render all Japanese answer references with actual fonts, including long pages."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize("profile", ["low", "medium", "high"])
def test_all_japanese_answer_references_fit(profile):
    script = r"""
import os
import pyxel
from drift_with_me.app import DriftWithMeApp
from drift_with_me.office import OfficePrototype
from drift_with_me.week_cycle import WorkWeek,load_week_office
from types import SimpleNamespace
pyxel.run=lambda *_:None
app=DriftWithMeApp(profile=os.environ["PROFILE"],headless=True)
app.choose_language("ja")
rect=app.office_answer_footer_rect()
questions=[]
for m in (6,7,8):
 for n in (1,2,3,4):
  office=OfficePrototype.load() if (m,n)==(6,1) else load_week_office(WorkWeek(m,n))
  for case in office.cases:
   for i,q in enumerate(case.questions):questions.append((i,q))
assert len(questions) >= 35
# Stress page transitions beyond the actual authored maximum.
questions.append((0, SimpleNamespace(answer_summary="あいうえおかきくけこ。" * 30)))
counts=[0,0,0]
for i,q in questions:
 pages,style,marker=app.office_answer_display_pages(i,q)
 text=f"回答{app.office_question_number(i)}：{q.answer_summary}"
 assert ''.join(line for page in pages for line in page)==text,(q,pages)
 if len(pages)>1:counts[2]+=1
 elif len(pages[0])>1:counts[1]+=1
 else:counts[0]+=1
 app.selected_office_answer=lambda:(i,q)
 for idx,page in enumerate(pages):
  app.office_answer_display_page=idx
  pyxel.cls(0)
  app.draw_office_answer_reference()
  pixels=[(p%app.runtime.screen_width,p//app.runtime.screen_width)
          for p,color in enumerate(pyxel.screen.data_ptr()) if color!=0]
  assert pixels,(q,idx)
  assert all(
      int(rect.x)<=x<rect.x+rect.width and int(rect.y)<=y<rect.y+rect.height
      for x,y in pixels
  ),(q,idx,style,rect,min(y for x,y in pixels),max(y for x,y in pixels))
  assert all(app.ui_renderer.text_width(line,style)<=rect.width-marker for line in page)
# Real answer-cycling function preserves the selected question and saved progress
# while paging a long synthetic display summary, then advances after the last page.
from dataclasses import replace
from drift_with_me.save_state import snapshot
del app.selected_office_answer
app.office=OfficePrototype.load()
case=app.office.current_case
q0,q1=case.questions[:2]
long=replace(q0,answer_summary="あいうえおかきくけこ。" * 30)
app.office.cases=(replace(case,questions=(long,*case.questions[1:])),*app.office.cases[1:])
app.office.current_session.asked_question_ids.update((q0.question_id,q1.question_id))
app.office_dialogue_requires_advance=lambda:False
assert app.select_office_answer_reference(q0.question_id)
before=snapshot(app)
pages,_,_=app.office_answer_display_pages(0,long)
assert len(pages)>1
for page in range(1,len(pages)):
 assert app.cycle_office_answer_reference()
 assert app.office_answer_display_page==page
 assert app.sync_office_answer_reference()==q0.question_id
 assert snapshot(app)==before
assert app.cycle_office_answer_reference()
assert app.sync_office_answer_reference()==q1.question_id
assert app.office_answer_display_page==0
assert snapshot(app)==before
print("JA_FOOTER_PASS",len(questions),counts)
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
    assert "JA_FOOTER_PASS" in result.stdout

"""Read-only goal presentation; visibility never changes field progression."""

from dataclasses import dataclass

from drift_with_me.east_site import SITE_FACTS, SITE_LABELS
from drift_with_me.input import Rect
from drift_with_me.week3 import LABELS
from drift_with_me.week3 import SITE_FACTS as W3_FACTS
from drift_with_me.week3 import TASK_CASE as W3_CASE
from drift_with_me.week4 import TASK_CASE as W4_CASE

AUGUST_SITE_LABELS = (("northwest", "北西"), ("northeast", "北東"), ("southeast", "南東"))
AUGUST_SURVEY_CASES = frozenset(f"OFF-AUG-W{week}-SURVEY" for week in (1, 2, 3))


@dataclass(frozen=True)
class Goal:
    text: str
    done: bool
    optional: bool = False

    def display_text(self):
        status = "済" if self.done else "未"
        if self.optional:
            status = "任意・済" if self.done else "任意"
        return f"{status} {self.text}"


def map_goals(app):
    if getattr(app, "patrol_active", lambda: False)():
        return None, ()
    office = getattr(app, "office", None)
    task = office.active_field_task if office is not None else None
    if task is None or office.current_session is None:
        return None, ()
    session = office.current_session
    if task.case_id in AUGUST_SURVEY_CASES:
        p = office.august_progress
        action = "幼体を目撃" if task.case_id == "OFF-AUG-W1-SURVEY" else "群れを撃退"
        return Goal(task.objective, p.ready), tuple(
            Goal(f"{label}：{action}", site in p.sites) for site, label in AUGUST_SITE_LABELS
        )
    if task.case_id == "OFF-JUL-W4-PARK":
        p = office.week4_progress
        return Goal("公園の整備状況を確認して報告", p.ready), (
            Goal("フジと話す", p.fuji_seen),
            Goal("北東公園を確認", p.park_seen),
        )
    if task.case_id == "OFF-JUL-W3-SURVEY":
        p = office.week3_progress
        fuji = Goal("造園の進み具合を聞く", p.fuji_seen, optional=True)
        if not p.found and not p.parent_seen and not p.parent_recovered:
            leaves = Goal("葉の変色を調べる", False)
            return leaves, (leaves, fuji)
        small = ()
        if p.found or p.recovered:
            count = f" {len(p.recovered)}/2" if len(p.found) == 2 else ""
            small += (Goal(f"小端末を回収{count}", p.found <= p.recovered),)
        if p.parent_seen or p.parent_recovered:
            small += (Goal("大きい装置を停止して回収", p.parent_recovered),)
        if not p.parent_recovered and (len(p.found) < 2 or not p.parent_seen):
            small += (Goal("ほかの装置を探す", False),)
        small += (fuji,)
        done = p.parent_recovered
    elif task.case_id == "OFF-JUL-W2-RESEARCH":
        from drift_with_me.july_week2 import SITES

        p = office.week2_progress
        small = (Goal("花壇を確認", app.flowerbed_visit_state().complete),) + tuple(
            Goal(label, ident in p.checked) for ident, (label, _, _) in SITES.items()
        )
        done = app.week2_ready()
    elif task.case_id == "OFF-JUL-W1-PEST":
        p = office.july_progress
        small = (
            Goal(f"ウミウシを駆除 {len(p.defeated)}/4", p.cleared),
            Goal("研究者を案内", p.researchers_talked),
            Goal("フジの追加資材を確認", p.materials_checked),
            Goal("水源の流入を確認", p.water_checked),
        )
        done = p.complete
    elif task.case_id == W4_CASE:
        p = office.plant_progress
        small = (
            Goal("フジの話を聞く", p.instructed),
            Goal(f"小株を集める {len(p.collected)}/5", len(p.collected) == 5),
            Goal(f"引き渡し {len(p.delivered)}/5", p.complete),
        )
        done = p.complete
    elif task.case_id == W3_CASE:
        progress = office.site_progress
        small = tuple(
            Goal(LABELS[target], fact in progress.facts) for target, fact in W3_FACTS.items()
        )
        if not progress.legacy_complete:
            if progress.key_collected:
                small += (Goal("ウラに鍵の札を見せる", progress.key_consulted),)
            elif "hatch_matched" in progress.facts:
                small += (Goal("鍵の手がかりを探す", False),)
        if not progress.ready and all(row.done for row in small[: len(W3_FACTS)]):
            return Goal(f"三地点を確認済み。{small[-1].text}", False), small
        done = progress.ready
    elif task.case_id == "OFF-JUN-W2-HERO":
        progress = app.east_site_progress
        small = tuple(
            Goal(SITE_LABELS[target], fact in progress.facts) for target, fact in SITE_FACTS.items()
        )
        done = set(SITE_FACTS.values()) <= progress.facts
    else:
        p = session.field_progress
        small = (Goal("記録", p.can_report), Goal("報告", session.field_result is not None))
        done = session.field_result is not None
    return Goal(task.objective, done), small


class MapObjectivesMixin:
    def map_objective_button_rect(self):
        return self.office_rect(432, 60, 72, 54)

    def map_objective_panel_rect(self):
        panel = self.office_rect(254, 60, 250, 124)
        bottom = min(
            panel.y + panel.height,
            self.action_button_rect().y - 4,
            self.interact_button_rect().y - 4,
        )
        return Rect(panel.x, panel.y, panel.width, bottom - panel.y)

    def map_objective_footer_rect(self):
        panel = self.map_objective_panel_rect()
        scale = self.runtime.screen_height / 236.0
        return Rect(
            panel.x + 8 * scale,
            panel.y + panel.height - 16 * scale,
            panel.width - 16 * scale,
            14 * scale,
        )

    def map_objective_content_rect(self):
        base = self.office_rect(262, 118, 234, 1)
        return Rect(
            base.x,
            base.y,
            base.width,
            self.map_objective_footer_rect().y - base.y - 4 * self.runtime.screen_height / 236.0,
        )

    def map_objective_mode_rect(self, mode):
        return self.office_rect(264 + mode * 86, 60, 74, 54)

    def map_objectives_available(self):
        return map_goals(self)[0] is not None

    def map_objectives_blocked(self):
        return bool(
            self.model.combat_session is not None
            or self.model.world_paused
            or getattr(self, "field_conversation", None) is not None
            or getattr(self, "first_sight_conversation", None) is not None
            or getattr(self, "field_transition", None) is not None
            or getattr(self, "week_transition", None) is not None
            or (
                getattr(
                    getattr(getattr(self, "office", None), "july_progress", None), "stage", "patrol"
                )
                != "patrol"
            )
        )

    def map_objective_pages(self):
        major, small = map_goals(self)
        if major is None:
            return (), False
        mode = getattr(self, "map_objective_mode", 0)
        goals = (major,) if mode == 0 else small
        rect = self.map_objective_content_rect()
        style = self.office_text_style(rect)
        height = self.ui_renderer.visual_vertical_metrics(style)[1]
        capacity = max(1, int(rect.height // height))
        lines = tuple(
            line
            for goal in goals
            for line in self.wrap_office_dialogue_text(
                self.display_text(goal.display_text()), int(rect.width), style
            )
        )
        pages = tuple(lines[i : i + capacity] for i in range(0, len(lines), capacity))
        signature = (self.office.active_field_task.task_id, major.text, mode, goals)
        if getattr(self, "display_language", "ja") != "ja":
            signature += (self.display_language,)
        if getattr(self, "map_objective_signature", None) != signature:
            self.map_objective_signature = signature
            self.map_objective_page = 0
        return pages, all(goal.done or goal.optional for goal in goals)

    def sync_map_objective_context(self):
        office = getattr(self, "office", None)
        task = office.active_field_task if office is not None else None
        ident = task.task_id if task is not None else None
        previous = getattr(self, "map_objective_task_id", ident)
        self.map_objective_task_id = ident
        if previous != ident:
            self.map_objective_open = False
            self.map_objective_page = 0

    def update_map_objectives(self):
        self.sync_map_objective_context()
        if not self.map_objectives_available() or self.map_objectives_blocked():
            return False
        consumed = False
        if self.mouse_pressed_in(self.map_objective_button_rect()):
            self.map_objective_open = not getattr(self, "map_objective_open", False)
            consumed = True
        elif getattr(self, "map_objective_open", False):
            for mode in (0, 1):
                if self.mouse_pressed_in(self.map_objective_mode_rect(mode)):
                    self.map_objective_mode = mode
                    self.map_objective_page = 0
                    consumed = True
                    break
            if not consumed and self.mouse_pressed_in(self.map_objective_panel_rect()):
                pages, _ = self.map_objective_pages()
                self.map_objective_page = (getattr(self, "map_objective_page", 0) + 1) % max(
                    1, len(pages)
                )
                consumed = True
        if consumed:
            self.clear_world_input_latches()
            self.model.cancel_auto_move()
        return consumed

    def draw_map_objectives(self):
        self.sync_map_objective_context()
        if not self.map_objectives_available() or self.map_objectives_blocked():
            return
        opened = getattr(self, "map_objective_open", False)
        if opened:
            pages, done = self.map_objective_pages()
            self.draw_panel_frame(self.map_objective_panel_rect(), fill=1 if done else 4, inner=13)
            mode = getattr(self, "map_objective_mode", 0)
            for candidate, label in enumerate(("大目標", "小目標")):
                self.draw_office_button(
                    self.office_rect(264 + candidate * 86, 72, 74, 26),
                    label,
                    12 if mode == candidate else 5,
                )
            if pages:
                page = getattr(self, "map_objective_page", 0) % len(pages)
                self.draw_office_wrapped_lines(self.map_objective_content_rect(), pages[page], 7)
                if len(pages) > 1:
                    self.draw_office_text_in_rect(
                        self.map_objective_footer_rect(), f"{page + 1}/{len(pages)} >", 7
                    )
        self.draw_office_button(
            (self.office_rect(440, 72, 56, 26) if opened else self.office_rect(450, 72, 46, 26)),
            "閉じる" if opened else "目標",
            12,
        )

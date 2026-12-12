"""June week three: a separate confirmation record and ordered office reports."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace

from drift_with_me import config
from drift_with_me.office import (
    CaseSession,
    CaseState,
    OfficePrototype,
    parse_case_definitions,
    parse_counter_script_definitions,
)

HATCH_ID = "jun_w2_old_hatch"
KEY_ID = "jun_w3_old_key"
KEY_POSITION = (954, 170)
KEY_LINES = (
    ("ジャック", "あ、鍵だ。あのふたに合うかな？"),
    ("ヒューズ", "札の番号が同じね。試す前に、ウラさんに見せましょう。"),
)
KEY_FIRST_LINES = (
    ("ジャック", "これ、鍵じゃない？ 札に番号が書いてある。"),
    ("ヒューズ", "ずいぶん古そうね。番号ごと、ウラさんに見せましょう。"),
)

TASK_CASE = "OFF-JUN-W3-SAGAN"
SITE_FACTS = {
    "jun_w2_canal_bank": "route_bank",
    "jun_w2_shade": "route_stone",
    "jun_w2_old_hatch": "hatch_matched",
}
FACTS = frozenset(SITE_FACTS.values())
LABELS = {
    KEY_ID: "点検口そばの草むら",
    "jun_w2_canal_bank": "水源近くの陥没面",
    "jun_w2_shade": "木陰の通路",
    "jun_w2_old_hatch": "点検口",
}
LINES = {
    "jun_w2_canal_bank": (
        ("ジャック", "このへこみかあ。荷物で足元が見えなかったら、つまずきそう。"),
        ("ヒューズ", "荷車だと、車輪を取られそうね。"),
    ),
    "jun_w2_old_hatch": (
        ("ジャック", "水源があっちで、ここにふた。うん、ウラさんの記録と同じだ。"),
        ("ヒューズ", "縁に草がかかってるわ。開けるなら、まず周りを片づけないとね。"),
        ("ジャック", "鍵穴がある。横に管理番号も……控えておこう。"),
        ("ヒューズ", "番号が見えたなら、ふたはそのままでいいね。"),
    ),
    "jun_w2_shade": (
        ("ジャック", "この石、足ならまたげるけど……荷車は止まりそうじゃない？"),
        (
            "ヒューズ",
            "ここで止まると、荷車は向きも変えにくそうね。",
        ),
    ),
}

REVISIT_LINES = {
    "jun_w2_canal_bank": "荷車なら、このへこみは避けたいね。",
    "jun_w2_shade": "ここは石をよけると、道が狭くなるね。",
    "jun_w2_old_hatch": "ふたの番号は控えてあるね。",
}


@dataclass
class Week3Progress:
    facts: set[str] = field(default_factory=set)
    positions: dict[str, int] = field(default_factory=dict)
    reported: set[str] = field(default_factory=set)
    pending_completion: str | None = None

    key_seen: bool = False
    key_collected: bool = False
    key_consulted: bool = False
    legacy_complete: bool = False

    @property
    def ready(self):
        return self.facts == FACTS and (self.key_consulted or self.legacy_complete)

    def lines_for(self, target):
        if target == KEY_ID:
            if self.key_collected:
                return (("ジャック", "ここの鍵なら、もう拾ってあるよ。"),)
            return KEY_LINES if "hatch_matched" in self.facts else KEY_FIRST_LINES
        if SITE_FACTS[target] in self.facts:
            return (("ジャック", REVISIT_LINES[target]),)
        if target == "jun_w2_old_hatch" and self.key_collected:
            return LINES[target][:2] + (
                ("ジャック", "鍵穴の横、拾った鍵の札と同じ番号だ。"),
                (
                    "ヒューズ",
                    "記録どおりね。ふたは開けず、番号が合っていたと伝えましょう。"
                    if self.key_consulted
                    else "ここの鍵かもしれないわ。開ける前にウラさんに確かめましょう。",
                ),
            )
        return LINES[target]

    def cursor_context(self):
        if HATCH_ID in self.positions and self.key_collected:
            return "consulted" if self.key_consulted else "carrying"
        if KEY_ID in self.positions and "hatch_matched" in self.facts:
            return "number_known"
        return None

    def begin(self, target):
        self.pending_completion = None
        if target == KEY_ID:
            self.key_seen = True
        lines = self.lines_for(target)
        return lines, min(self.positions.get(target, 0), len(lines) - 1)

    def complete(self, target):
        if target != self.pending_completion or target not in (set(SITE_FACTS) | {KEY_ID}):
            return False
        if target == KEY_ID:
            if self.key_collected:
                self.pending_completion = None
                return False
            self.key_seen = self.key_collected = True
            self.positions.pop(HATCH_ID, None)
        else:
            self.facts.add(SITE_FACTS[target])
            if target == HATCH_ID:
                self.positions.pop(KEY_ID, None)
        self.positions.pop(target, None)
        self.pending_completion = None
        return True

    def travel_lines(self, direction):
        if direction == "out":
            return (
                ("ジャック", "点検口と資材の道。今日の分は二つだね。"),
                ("ヒューズ", "ええ。ふたは開けず、道は荷車を押して通るつもりで見てみましょう。"),
            )
        if self.key_collected and not self.key_consulted:
            return (
                (
                    "ジャック",
                    "この鍵はウラさんに。道で気になった所も、戻ったら伝えよう。"
                    if self.facts == FACTS
                    else "鍵はウラさんに見せよう。まだ見てない所は、次だね。",
                ),
                ("ヒューズ", "ええ。まず札の番号を見てもらいましょう。"),
            )
        if self.facts == FACTS and not self.key_collected:
            return (
                ("ジャック", "点検口と道は見たね。あのふたの鍵、近くに残ってないかな。"),
                ("ヒューズ", "鍵はまた今度。先に、戻って点検口と道の話をしない？"),
            )
        if self.facts == FACTS:
            return (
                ("ジャック", "点検口は記録どおり。道は、へこみと石だね。"),
                (
                    "ヒューズ",
                    "荷車なら、へこみも石も見過ごせないね。",
                ),
            )
        seen = "、".join(LABELS[t] for t, f in SITE_FACTS.items() if f in self.facts)
        missing = "、".join(LABELS[t] for t, f in SITE_FACTS.items() if f not in self.facts)
        jack = (
            f"{seen}は見られたね。{missing}は、次に来たときだな。"
            if seen
            else "まだ見られてないけど、いったん戻ろうか。"
        )
        return (
            ("ジャック", jack),
            (
                "ヒューズ",
                "うん。無理しなくていいよ。",
            ),
        )


class Week3Office(OfficePrototype):
    def __init__(self):
        raw = config.load_data_json("office_week3.json")
        cases = parse_case_definitions(raw)
        super().__init__(cases, parse_counter_script_definitions(raw["counter_scripts"], cases))
        self.site_progress = Week3Progress()
        self.full_report_cases = self.cases
        self.full_report_scripts = dict(self.counter_scripts)

    def refresh_reports(self):
        facts = self.site_progress.facts
        cases = list(self.full_report_cases)
        progress = self.site_progress
        if progress.key_collected:
            text = (
                "場所は記録どおりで、ふたの縁に草が。拾った鍵の札と、ふたの番号も同じでした。"
                if "hatch_matched" in facts
                else "古い鍵を拾いました。この札の番号、記録で見てもらえますか？"
            )
            reply = (
                "ああ、この番号ですね。続きの記録に点検の控えがあるはずです。そちらも探しておきますね。"
                if "hatch_matched" in facts
                else (
                    "記録では、あの点検口の番号ですね。"
                    "念のため、ふたの番号も現地で見てもらえますか？"
                )
            )
            if progress.key_consulted:
                reply = "はい。この番号の控えは、こちらでも引き続き探しておきますね。"
            cases[4] = replace(
                cases[4],
                questions=(
                    replace(
                        cases[4].questions[0],
                        jack_text=text,
                        visitor_reply=reply,
                        answer_summary="鍵の札の番号を照会",
                    ),
                ),
            )
        if not {"route_bank", "route_stone"} <= facts:
            parts = []
            if "route_bank" in facts:
                parts.append(
                    "水源の近くで地面がへこんでた。荷物を持って通るには、足元が悪そうだよ。"
                )
            if "route_stone" in facts:
                parts.append("木陰までの道に、石が出てる所があったよ。")
            text = "".join(parts) or (
                "点検口は見られたけど、道はまだだよ。"
                if "hatch_matched" in facts
                else "まだ見られてない。改めて見てくるよ。"
            )
            q = replace(
                cases[5].questions[0],
                jack_text=text,
                visitor_reply="了解。見られたところからでいい。残りも分かったら教えてくれ。",
                answer_summary="確認できた内容だけを報告",
            )
            cases[5] = replace(cases[5], questions=(q,))
        if facts != FACTS and {"route_bank", "route_stone"} <= facts:
            q = replace(
                cases[5].questions[0],
                visitor_reply="了解。見られたところからでいい。残りも分かったら教えてくれ。",
            )
            cases[5] = replace(cases[5], questions=(q,))
        script = self.full_report_scripts[cases[5].case_id]
        if not progress.ready:
            script = replace(script, resolution=replace(script.resolution, turns=()))
        self.counter_scripts[cases[5].case_id] = script
        self.cases = tuple(cases)

    def complete_field_task(self, result):
        task = self.active_field_task
        session = self.current_session
        if (
            task is None
            or session is None
            or session.state != CaseState.FIELD_ACTIVE
            or result.case_id != TASK_CASE
            or result.task_id != task.task_id
            or result.result_code != "WEEK3_CONFIRMED"
            or set(result.discovered_fact_ids) != self.site_progress.facts
        ):
            return False
        session.field_result = result
        session.state = CaseState.RESOLVED
        self.active_field_task = None
        for case in self.cases[4:]:
            self.sessions[case.case_id] = CaseSession(case.case_id)
        self.refresh_reports()
        self.current_index = (
            4
            if ("hatch_matched" in self.site_progress.facts or self.site_progress.key_collected)
            else 5
        )
        if self.current_index == 5:
            self.sessions[self.cases[4].case_id].state = CaseState.RESOLVED
        self.begin_current_case()
        return True

    def classify(self, classification):
        if self.current_index in (4, 5):
            if self.sessions[TASK_CASE].field_result is None:
                return False
            if self.current_index == 4 and not (
                "hatch_matched" in self.site_progress.facts or self.site_progress.key_collected
            ):
                return False
        return super().classify(classification)

    def advance_case(self):
        index = self.current_index
        if not super().advance_case():
            return False
        if index == 4:
            if "hatch_matched" in self.site_progress.facts:
                self.site_progress.reported.add("hatch_matched")
            if self.site_progress.key_collected and not self.site_progress.key_consulted:
                self.site_progress.key_consulted = True
                self.site_progress.positions.pop(HATCH_ID, None)
            self.refresh_reports()
        elif index == 5:
            self.site_progress.reported.update(
                self.site_progress.facts & {"route_bank", "route_stone"}
            )
            if not self.site_progress.ready or self.site_progress.reported != FACTS:
                self.current_index = 3
                session = self.current_session
                session.state = CaseState.FIELD_CHECK_REQUIRED
                session.field_result = None
                session.dialogue.clear()
                session.active_dialogue_line_count = 0
                session.pending_dialogue_steps.clear()
                self.prepare_field_task()
        return True


def install_week3_world(app, *, enabled=True):
    """A non-solid inspection target; authored terrain and enemies stay intact."""
    from drift_with_me.world import WorldData

    if not hasattr(app, "world"):
        return
    if not enabled and app.world.object_by_id(KEY_ID) is None:
        return
    access_ready = app.world.east_site_access_ready
    raw = deepcopy(app.world.raw)
    raw["objects"] = [o for o in raw["objects"] if o["id"] != KEY_ID]
    if enabled:
        x, z = KEY_POSITION
        raw["objects"].append(
            {
                "id": KEY_ID,
                "kind": "sprite_prop",
                "position": [x, 0, z],
                "visual": KEY_ID,
                "solid": False,
                "inspectable": True,
                "height": 4,
                "sprite_world_size": [8, 8],
                "text_key": KEY_ID,
            }
        )
        raw["texts"][KEY_ID] = {"title": "点検口そばの草むら", "lines": ["草むらを調べる"]}
    else:
        raw["texts"].pop(KEY_ID, None)
    app.world = WorldData(
        raw,
        app.world.chunk_size,
        app.world.static_visual_max_height,
        app.world.visual_detail_per_chunk,
    )
    app.world.east_site_access_ready = access_ready
    app.model.world = app.world


def draw_week3_key(app, camera):
    """Reuse palette primitives, with a quiet cue only while approaching."""
    from drift_with_me.math3d import Vec3

    if app.work_week != app.map_work_week or app.work_week.month != 6 or app.work_week.number != 3:
        return
    if app.office.site_progress.key_collected:
        return
    x, z = KEY_POSITION
    point = camera.project(Vec3(x, 1, z))
    if point is None:
        return
    pyxel = app.pyxel
    px, py = round(point.x), round(point.y)
    player = app.model.player
    if (player.x - x) ** 2 + (player.z - z) ** 2 <= 72**2:
        pyxel.circb(px, py, 6, 6)
        pyxel.pset(px - 8, py - 2, 7)
    pyxel.circb(px - 2, py, 2, 9)
    pyxel.line(px, py, px + 4, py, 9)
    pyxel.line(px + 3, py, px + 3, py + 2, 9)
    pyxel.rect(px + 4, py - 3, 3, 2, 6)

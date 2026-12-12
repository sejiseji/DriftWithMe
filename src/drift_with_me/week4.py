"""June's fourth week: permitted seedlings, carried separately from handed over."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field

from drift_with_me import config
from drift_with_me.office import (
    CaseState,
    OfficePrototype,
    parse_case_definitions,
    parse_counter_script_definitions,
)
from drift_with_me.world import WorldData

TASK_CASE = "OFF-JUN-W4-FUJI"
FUJI_ID = "jun_w4_fuji"
NPC_SPEAKERS = {FUJI_ID: "フジ"}
FLOWER_LABELS = {
    "jun_w4_north": "北：白い小花の房",
    "jun_w4_east": "東：黄色い丸い花",
    "jun_w4_south": "南：赤橙の星形の花",
    "jun_w4_west": "西：紫の穂状の花",
    "jun_w4_tree": "巨木近く：青い釣鐘形の花",
}
FLOWER_IDS = frozenset(FLOWER_LABELS)
TARGET_IDS = FLOWER_IDS | {FUJI_ID}
FLOWER_LINES = {
    "jun_w4_north": (
        ("ジャック", "小さな花がぎゅっと集まってる。離れて見ると、一輪みたいだ。"),
        ("ヒューズ", "採るのはその隣。印のある小株を、根元からそっとね。"),
    ),
    "jun_w4_east": (
        ("ジャック", "まんまるだなあ。遠くからでも、色で見つけられたよ。"),
        ("ヒューズ", "花壇でも、いい目印になりそうね。"),
    ),
    "jun_w4_south": (
        ("ジャック", "星みたい。……あ、こっちの小さな株にも印がある。"),
        ("ヒューズ", "ええ。その株なら、土をつけたまま運べそうね。"),
    ),
    "jun_w4_west": (
        ("ジャック", "小さな花が、穂の先まで並んでる。"),
        ("ヒューズ", "この紫、緑によく映えるわね。"),
    ),
    "jun_w4_tree": (
        ("ジャック", "木陰にも咲いてる。小さな鐘みたいだね。"),
        ("ヒューズ", "この花、日陰が好きなのかもね。"),
    ),
}
INTRO = (
    ("ジャック", "フジさん、お手伝いに来ました。何をしましょうか？"),
    ("フジ", "助かる。測量の間に、花を集めてもらえるか。"),
    ("ジャック", "花、ですか？ 測る方のお手伝いかと。"),
    ("フジ", "花壇も作るんだ。そこは自由に任されていてね。"),
    ("フジ", "ここの野草を中心に、寄せ植えにしたい。"),
    ("ジャック", "外から持ち込むんじゃなく、ここに咲いている花を使うんですね。"),
    ("フジ", "ああ、5種類。北、東、南、西、それから巨木のそばだ。"),
    ("フジ", "ここは保護区だからな。採っていい株には、許可を受けて印をつけてある。"),
    ("フジ", "印のある中から、小さいのを1種類に1株ずつ。"),
    ("フジ", "根は傷めんように。土は落とさず、そのままな。"),
    ("ジャック", "印のついた小株を1種類に1株、土ごとですね。分かりました。"),
    ("フジ", "集まった分から持ってきてくれ。植えるまではこっちで預かる。"),
)
HANDOFF = (
    ("ジャック", "集めてきました。土はつけたままです。見ていただけますか？"),
    ("フジ", "……うん、根は大丈夫そうだ。"),
)
PARTIAL = (
    ("フジ", "残りも、印のある株を土ごと頼む。"),
    ("ジャック", "はい。では、この分をお願いします。"),
)
FINISH = (
    ("フジ", "これで5種類、そろったな。よし。助かったよ。"),
    ("ジャック", "青い、釣鐘みたいな花は、巨木の木陰に咲いていました。"),
    ("フジ", "……そうか。じゃあ、植える所も日陰にしてやろう。"),
    ("ジャック", "別々の場所で見た花が、今度は隣に咲くんですね。楽しみです。"),
    ("フジ", "ああ。じゃあ、そっとこっちに渡してくれ。"),
)
WORLD_POSITIONS = {
    FUJI_ID: (288, 384),
    "jun_w4_north": (208, 256),
    "jun_w4_east": (576, 480),
    "jun_w4_south": (416, 624),
    "jun_w4_west": (176, 416),
    "jun_w4_tree": (624, 544),
}


@dataclass
class Week4Progress:
    instructed: bool = False
    carried: set[str] = field(default_factory=set)
    delivered: set[str] = field(default_factory=set)
    positions: dict[str, int] = field(default_factory=dict)
    pending_completion: str | None = None
    pending_delivery: frozenset[str] | None = None
    departed: bool = False

    @property
    def collected(self):
        return self.carried | self.delivered

    @property
    def complete(self):
        return self.delivered == FLOWER_IDS

    def lines_for(self, target):
        if target == FUJI_ID:
            if not self.instructed:
                return INTRO
            if self.carried:
                return HANDOFF + (FINISH if self.collected == FLOWER_IDS else PARTIAL)
            if self.complete:
                return (("フジ", "花は預かっている。根づくまでは、こっちで様子を見るよ。"),)
            return (
                ("ジャック", "まだ集めているところです。"),
                ("フジ", "ああ。印のついた小株だけでいいからな。"),
            )
        if not self.instructed:
            return (("ジャック", "先にフジさんだね。話を聞くまでは、採らないでおこう。"),)
        if target in self.collected:
            return (("ジャック", "この花は必要な分を採ったね。あとは、ここに残しておこう。"),)
        return FLOWER_LINES[target] + (("ジャック", "印のついた移植用の小株だ。土ごと、1株だけ。"),)

    def handoff_context(self):
        # Only pages also reachable with a smaller bundle need a save discriminator.
        if self.carried and 0 < self.positions.get(FUJI_ID, 0) < len(HANDOFF) + len(PARTIAL):
            return sorted(self.carried)
        return None

    def begin(self, target):
        self.pending_completion = None
        self.pending_delivery = (
            frozenset(self.carried) if target == FUJI_ID and self.instructed else None
        )
        lines = self.lines_for(target)
        return lines, min(self.positions.get(target, 0), len(lines) - 1)

    def complete_target(self, target):
        if target not in TARGET_IDS or target != self.pending_completion:
            return False
        self.pending_completion = None
        self.positions.pop(target, None)
        if target == FUJI_ID:
            if not self.instructed:
                self.instructed = True
                return True
            if self.pending_delivery is None or self.pending_delivery != self.carried:
                return False
            self.delivered.update(self.pending_delivery)
            self.carried.clear()
            self.pending_delivery = None
            return True
        if not self.instructed or target in self.collected:
            return False
        self.carried.add(target)
        self.positions.pop(FUJI_ID, None)
        return True

    def travel_lines(self, direction):
        if direction == "out":
            if not self.departed:
                return (
                    ("ジャック", "フジさん、もう測量してるね。"),
                    ("ヒューズ", "ええ。何を手伝えばいいか、声をかけてみましょう。"),
                )
            if not self.instructed:
                return (
                    ("ジャック", "今度はフジさんの所へまっすぐ行こう。"),
                    ("ヒューズ", "ええ。何を手伝えばいいか、聞きましょう。"),
                )
            if self.complete:
                return (
                    ("ジャック", "花は全部、フジさんに預けたね。"),
                    ("ヒューズ", "ええ。根づくのが楽しみね。"),
                )
            if self.collected == FLOWER_IDS:
                return (
                    ("ジャック", "あとは、この花をフジさんに渡せばいいね。"),
                    ("ヒューズ", "そっとね。根の土が落ちちゃうから。"),
                )
            if not self.collected:
                return (
                    ("ジャック", "まずは近くで、一株探してみようか。"),
                    ("ヒューズ", "ええ。花を見つけたら、株元の印も見てね。"),
                )
            if not self.carried:
                return (
                    ("ジャック", "預けた花はフジさんに任せて、残りを探そう。"),
                    ("ヒューズ", "うん。今度は少し範囲を広げてみようか。"),
                )
            return (
                ("ジャック", "さて、残りの花だね。次はどっちから行こうか。"),
                ("ヒューズ", "印は小さいから、花が見えても、近くで株元まで見てね。"),
            )
        if self.complete:
            return (
                ("ジャック", "5種類とも渡せたね。今日はここまで。"),
                ("ヒューズ", "ええ。どんな花壇になるか、楽しみが増えたわね。"),
            )
        if not self.instructed:
            return (
                ("ジャック", "フジさんに声をかけそびれたね。"),
                ("ヒューズ", "次に来たら、先に寄りましょう。"),
            )
        if self.collected == FLOWER_IDS:
            return (
                ("ジャック", "花はそろったし、今日はここで引き上げようか。"),
                ("ヒューズ", "ええ。次に来たら、先にフジさんへ届けましょう。"),
            )
        if not self.collected:
            return (
                ("ジャック", "まだ一株も採ってないけど、いったん戻ろうか。"),
                ("ヒューズ", "うん。次は近い所から探してみようね。"),
            )
        if not self.carried:
            return (
                ("ジャック", "採った花はフジさんに預けたし、いったん戻ろうか。"),
                ("ヒューズ", "うん。残りは次に探しましょう。"),
            )
        return (
            ("ジャック", "いったん戻ろう。残りの花は、また来たときに。"),
            ("ヒューズ", "ええ。今ある分、根の土だけは乾かさないようにしましょう。"),
        )


class Week4Office(OfficePrototype):
    def __init__(self):
        raw = config.load_data_json("office_week4.json")
        cases = parse_case_definitions(raw)
        super().__init__(cases, parse_counter_script_definitions(raw["counter_scripts"], cases))
        self.plant_progress = Week4Progress()

    def complete_field_task(self, result):
        task, session = self.active_field_task, self.current_session
        if (
            task is None
            or session is None
            or session.state != CaseState.FIELD_ACTIVE
            or result.task_id != task.task_id
            or result.case_id != TASK_CASE
            or result.result_code != "WEEK4_DELIVERED"
            or set(result.discovered_fact_ids) != FLOWER_IDS
            or not self.plant_progress.complete
        ):
            return False
        session.field_result = result
        session.state = CaseState.RESOLVED
        session.pending_dialogue_steps.clear()
        session.dialogue.clear()
        session.active_dialogue_line_count = 0
        self.active_field_task = None
        self.current_index = len(self.cases)
        return True


def install_week4_world(app, *, enabled=True):
    """Add only non-solid W4 props; keep enemies, collisions and shared world facts."""
    if not enabled and not any(o.id in TARGET_IDS for o in app.world.objects):
        return
    raw = deepcopy(app.world.raw)
    raw["objects"] = [o for o in raw["objects"] if o["id"] not in TARGET_IDS]
    for target, (x, z) in WORLD_POSITIONS.items() if enabled else ():
        raw["objects"].append(
            {
                "id": target,
                "kind": "sprite_prop",
                "position": [x, 0, z],
                "visual": target,
                "solid": False,
                "inspectable": True,
                "height": 16,
                "sprite_world_size": [32, 32] if target == FUJI_ID else [16, 16],
                "text_key": target,
            }
        )
        raw["texts"][target] = {
            "title": "フジ" if target == FUJI_ID else FLOWER_LABELS[target],
            "lines": ["声をかける" if target == FUJI_ID else "印のある小株を確かめる"],
        }
    app.world = WorldData(
        raw,
        app.world.chunk_size,
        app.world.static_visual_max_height,
        app.world.visual_detail_per_chunk,
    )
    app.model.world = app.world

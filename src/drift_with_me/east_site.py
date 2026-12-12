"""Independent, session-only observations for the small eastern site."""

from __future__ import annotations

from dataclasses import dataclass, field

SITE_FACTS = {
    "jun_w2_canal_bank": "bank_unsafe",
    "jun_w2_shade": "shade_no_seat",
    "jun_w2_old_hatch": "hatch_present",
}
SITE_LABELS = {
    "jun_w2_canal_bank": "水源近くの陥没面",
    "jun_w2_shade": "木陰",
    "jun_w2_old_hatch": "古い点検口",
}
# Later visits can still inspect the same scenery without replaying June's
# discovery dialogue or recording a June task fact.
SITE_SCENERY_TEXT = {
    "jun_w2_canal_bank": {
        "ja": ["水路ぎわの地面がへこんでいる。"],
        "ascii": ["The ground dips beside the canal."],
    },
    "jun_w2_shade": {
        "ja": ["枝の下に、涼しそうな木陰が広がっている。"],
        "ascii": ["The branches cast a cool patch of shade."],
    },
    "jun_w2_old_hatch": {
        "ja": ["草の間に、取っ手のついた古い点検口がある。ふたは閉じている。"],
        "ascii": ["An old inspection hatch sits among the grass. Its lid is shut."],
    },
}
SITE_LINES = {
    "jun_w2_canal_bank": (
        ("ジャック", "向こうまで行けそう……あっ、地面がへこんでる。"),
        ("ヒューズ", "そこで止まって。向こうへ抜けられるかは、今は試さなくていいわ。"),
    ),
    "jun_w2_shade": (
        ("ジャック", "涼しい……ね、ここでちょっと休んでかない？"),
        ("ヒューズ", "賛成。あとは腰を下ろせる場所があればね。"),
    ),
    "jun_w2_old_hatch": (
        ("ジャック", "待って、草の下に何かある。……これ、ふた？"),
        ("ヒューズ", "取っ手もあるわ。何につながってるのかしら。"),
    ),
}


@dataclass
class EastSiteProgress:
    facts: set[str] = field(default_factory=set)
    positions: dict[str, int] = field(default_factory=dict)
    pending_completion: str | None = None
    flowerbed_order: tuple[str, ...] = ()
    flowerbed_visit: dict[str, object] = field(default_factory=dict)
    swarm_progress: dict[str, list[str]] = field(default_factory=dict)
    collectibles: set[str] = field(default_factory=set)
    counter_guides: set[str] = field(default_factory=set)

    def begin(self, target_id: str) -> tuple[tuple[tuple[str, str], ...], int]:
        self.pending_completion = None
        if SITE_FACTS[target_id] in self.facts:
            return (("ジャック", "ここはもう見たね。"),), 0
        lines = SITE_LINES[target_id]
        return lines, min(self.positions.get(target_id, 0), len(lines) - 1)

    def complete(self, target_id: str) -> bool:
        if target_id != self.pending_completion or target_id not in SITE_FACTS:
            return False
        self.facts.add(SITE_FACTS[target_id])
        self.positions.pop(target_id, None)
        self.pending_completion = None
        return True

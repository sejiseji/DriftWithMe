"""Authored office acknowledgments using hand-drawn 32px sprite poses."""

from __future__ import annotations

from importlib import resources

# Only beats where the nod reads as hearing, confirming, or accepting a task.
# Keep story text, document gestures, and save identifiers independent of these cues.
SCRIPT_TURNS = {
    "OFF-PROT-001": frozenset({"mina_open_04"}),
    "OFF-PROT-002": frozenset({"grow_close_01"}),
    "OFF-PROT-003": frozenset({"lamel_open_03"}),
    "OFF-PROT-004": frozenset({"hero_close_03"}),
    "OFF-JUN-W2-GROW": frozenset({"grow_w2_received"}),
    "OFF-JUN-W2-CONSTRUCTION": frozenset({"construction_hatch"}),
    "OFF-JUN-W3-YOAKE": frozenset({"yoake_shopping"}),
    "OFF-JUN-W3-URA": frozenset({"ura_close"}),
    "OFF-JUN-W3-SAGAN": frozenset({"sagan_plan"}),
    "OFF-JUN-W4-CLEANER": frozenset({"cleaner_open_3"}),
    "OFF-JUN-W4-SIBLINGS": frozenset({"siblings_talk_6"}),
    "OFF-JUN-W4-FUJI": frozenset({"fuji_talk_1"}),
    "OFF-JUL-W1-PEST": frozenset({"july_open_1"}),
    "OFF-JUL-W2-YOAKE": frozenset({"OFF-JUL-W2-YOAKEopen1"}),
    "OFF-JUL-W2-RESEARCH": frozenset({"OFF-JUL-W2-RESEARCHanswer2"}),
    "OFF-JUL-W4-HANDOFF": frozenset({"OFF-JUL-W4-HANDOFF_close_0"}),
}
QUESTION_TURNS = {
    ("OFF-JUN-W2-HERO", "place"),
    ("OFF-JUN-W3-HALL", "talk"),
    ("OFF-JUL-W2-MERRILL", "talk"),
    ("OFF-JUL-W3-SURVEY", "talk"),
    ("OFF-JUL-W4-PARK", "check"),
    ("OFF-AUG-W1-SURVEY", "check"),
    ("OFF-AUG-W2-SURVEY", "check"),
    ("OFF-AUG-W3-SURVEY", "check"),
    ("OFF-AUG-W4-SURVEY", "check"),
}
# July week 3, Jack accepts Etou's request to pass the devices to Yumesaki.
REPORT_TURNS = {(7, 3, 3)}
ASSETS = ("jack_nod_incline.hex", "jack_nod_dip.hex")
# Incline, hold at the dip, and straighten. At 30 fps each pose is visible.
INCLINE_SEC = 0.08
DIP_END_SEC = 0.185
END_SEC = 0.30


def pose_index(elapsed: float) -> int | None:
    if not 0 <= elapsed < END_SEC:
        return None
    return 1 if INCLINE_SEC <= elapsed < DIP_END_SEC else 0


def load_poses(pyxel):
    asset_root = resources.files("drift_with_me").joinpath("assets")
    poses = []
    for name in ASSETS:
        rows = asset_root.joinpath(name).read_text(encoding="ascii").splitlines()
        image = pyxel.Image(32, 32)
        image.set(0, 0, rows)
        poses.append(image)
    return tuple(poses)

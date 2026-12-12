"""Versioned progress checkpoints, never a suspended scene or battle."""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from functools import lru_cache
from pathlib import Path

from drift_with_me.config import load_data_json
from drift_with_me.counter_guide import GUIDES
from drift_with_me.east_site import SITE_FACTS, EastSiteProgress
from drift_with_me.field_visit import OBSERVATIONS, FieldProgress
from drift_with_me.office import (
    CaseState,
    Classification,
    FieldResult,
    FieldTask,
    OfficePrototype,
)
from drift_with_me.swarm_field import validate_progress
from drift_with_me.week_cycle import WorkWeek, load_week_office

SAVE_VERSION = 2
MAX_SAVE_BYTES = 64 * 1024
SAVE_KEY = "driftwithme.progress.v1"
FACTS = set(SITE_FACTS.values())


@lru_cache(maxsize=1)
def model_save_limits():
    config = load_data_json("game_config.json")["resources"]
    enemies = {e["id"] for e in load_data_json("prototype_world.json")["enemies"]}
    return config, enemies


def resource_number(value, maximum):
    if type(value) not in (int, float) or not 0 <= value <= maximum or not math.isfinite(value):
        raise ValueError("invalid resource")
    return float(value)


def string_set(value, allowed):
    if not isinstance(value, list) or len(value) != len(set(value)):
        raise ValueError("invalid list")
    if any(not isinstance(v, str) or v not in allowed for v in value):
        raise ValueError("unknown progress")
    return set(value)


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid number")
    return value


def office_snapshot(office):
    data = {
        "index": office.current_index,
        "sessions": {
            key: {
                "state": s.state.value,
                "asked": sorted(s.asked_question_ids),
                "classification": s.selected_classification.value
                if s.selected_classification
                else None,
                "result": {
                    "code": s.field_result.result_code,
                    "facts": list(s.field_result.discovered_fact_ids),
                }
                if s.field_result
                else None,
                "field": {
                    "observations": sorted(s.field_progress.observations),
                    "completed": sorted(s.field_progress.conversations_completed),
                    "positions": dict(s.field_progress.conversation_positions),
                    "enemies": sorted(s.field_progress.enemy_ids),
                    "dealt": sorted(s.field_progress.dealt_target_ids),
                    "interrupted": s.field_progress.interrupted,
                },
            }
            for key, s in office.sessions.items()
        },
    }

    if hasattr(office, "site_progress"):
        sites = office.site_progress
        data["site"] = {
            "facts": sorted(sites.facts),
            "positions": dict(sites.positions),
            "reported": sorted(sites.reported),
            "key": {
                "seen": sites.key_seen,
                "collected": sites.key_collected,
                "consulted": sites.key_consulted,
                "legacy_complete": sites.legacy_complete,
            },
        }
        if context := sites.cursor_context():
            data["site"]["cursor_context"] = context
    if hasattr(office, "plant_progress"):
        plants = office.plant_progress
        data["flowers"] = {
            "instructed": plants.instructed,
            "carried": sorted(plants.carried),
            "delivered": sorted(plants.delivered),
            "positions": dict(plants.positions),
            "departed": plants.departed,
        }
        if handoff := plants.handoff_context():
            data["flowers"]["handoff"] = handoff
        session = office.current_session
        data["counter"] = (
            {
                "lines": [
                    [line.speaker, line.text, line.visual_action] for line in session.dialogue
                ],
                "count": session.active_dialogue_line_count,
                "pending": [step.step_id for step in session.pending_dialogue_steps],
                "completed": sorted(session.completed_dialogue_turn_ids),
                "question": session.pending_question_id,
            }
            if session
            else None
        )
    if hasattr(office, "july_progress"):
        data["july"] = office.july_progress.snapshot()
    if hasattr(office, "week2_progress"):
        data["week2"] = office.week2_progress.snapshot()
        s = office.current_session
        data["counter"] = (
            dict(
                lines=[[line.speaker, line.text, line.visual_action] for line in s.dialogue],
                count=s.active_dialogue_line_count,
                pending=[x.step_id for x in s.pending_dialogue_steps],
                completed=sorted(s.completed_dialogue_turn_ids),
                question=s.pending_question_id,
            )
            if s
            else None
        )
    if (
        hasattr(office, "week3_progress")
        or hasattr(office, "week4_progress")
        or hasattr(office, "august_progress")
    ):
        if hasattr(office, "august_progress"):
            data["august"] = office.august_progress.snapshot()
        elif hasattr(office, "week4_progress"):
            data["week4"] = office.week4_progress.snapshot()
        else:
            data["week3"] = office.week3_progress.snapshot()
        s = office.current_session
        data["counter"] = (
            dict(
                lines=[[line.speaker, line.text, line.visual_action] for line in s.dialogue],
                count=s.active_dialogue_line_count,
                pending=[x.step_id for x in s.pending_dialogue_steps],
                completed=sorted(s.completed_dialogue_turn_ids),
                question=s.pending_question_id,
            )
            if s
            else None
        )
    return data


@lru_cache(maxsize=1)
def legacy_counter_dialogue():
    # Counter cursors from the public build saved displayed text, not just turn IDs.
    return {
        case_id: {(speaker, old, action): new for speaker, old, action, new in rows}
        for case_id, rows in load_data_json("office_dialogue_legacy.json").items()
    }


def restore_counter(office, raw):
    from drift_with_me.office import DialogueLine, supervisor_speaker_name

    session = office.current_session
    if session is None:
        if raw is not None:
            raise ValueError("foreign counter cursor")
        return
    if not isinstance(raw, dict) or set(raw) != {
        "lines",
        "count",
        "pending",
        "completed",
        "question",
    }:
        raise ValueError("invalid counter cursor")
    case = office.current_case
    script = office.current_counter_script
    turns = list(script.opening) + list(script.resolution.turns)
    for after in script.after_question.values():
        turns.extend(after)
    steps = {turn.turn_id: office._step_from_turn(turn, case.visitor.name) for turn in turns}
    allowed = {
        (line.speaker, line.text, line.visual_action)
        for step in steps.values()
        for line in step.lines
    }
    for q in case.questions:
        allowed.add((q.jack_speaker, q.jack_text, q.visual_action))
        allowed.add((q.reply_speaker or case.visitor.name, q.visitor_reply, None))
    lines = raw["lines"]
    if isinstance(lines, list):
        lines = [
            [supervisor_speaker_name(line[0]), line[1], line[2]]
            if isinstance(line, list) and len(line) == 3 and line[0] == "上司"
            else line
            for line in lines
        ]
    if case.case_id == "OFF-JUN-W4-CLEANER" and isinstance(lines, list):
        legacy_text = {
            ("おはようございます。エアコン清掃の件で伺いました。作業の予定を確認したくて"): (
                "おはようございます。清掃のミズノです。エアコンの作業予定を、先に確認しておきたくて。"
            ),
            ("ウラさん、エアコン清掃の方がお見えです。作業予定を確認したいとのことです"): (
                "ウラさん、清掃のミズノさんがお見えです。エアコンの作業予定を確認したいそうです。"
            ),
        }
        lines = [
            [
                "ミズノ" if line[0] == "清掃業者" else line[0],
                legacy_text.get(line[1], line[1]) if isinstance(line[1], str) else line[1],
                line[2],
            ]
            if isinstance(line, list) and len(line) == 3
            else line
            for line in lines
        ]
    aliases = legacy_counter_dialogue().get(case.case_id, {})
    if aliases and isinstance(lines, list):
        lines = [
            [line[0], aliases.get(tuple(line), line[1]), line[2]]
            if isinstance(line, list)
            and len(line) == 3
            and all(value is None or isinstance(value, str) for value in line)
            else line
            for line in lines
        ]
    if (
        not isinstance(lines, list)
        or len(lines) > 100
        or any(
            not isinstance(line, list)
            or len(line) != 3
            or not all(value is None or isinstance(value, str) for value in line)
            or tuple(line) not in allowed
            for line in lines
        )
    ):
        raise ValueError("unknown counter dialogue")
    count = integer(raw["count"], 0, len(lines))
    pending = raw["pending"]
    if (
        not isinstance(pending, list)
        or len(pending) != len(set(pending))
        or any(k not in steps for k in pending)
    ):
        raise ValueError("unknown counter step")
    completed = string_set(raw["completed"], set(steps))
    if set(pending) & completed:
        raise ValueError("repeated counter step")
    qid = raw["question"]
    if qid is not None and (
        qid not in {q.question_id for q in case.questions} or qid in session.asked_question_ids
    ):
        raise ValueError("invalid pending question")
    session.dialogue = [DialogueLine(*line) for line in lines]
    session.active_dialogue_line_count = count
    session.pending_dialogue_steps = [steps[k] for k in pending]
    session.completed_dialogue_turn_ids = completed
    session.pending_question_id = qid


def snapshot(app):
    from drift_with_me.collectibles import owned_collectibles

    offices = dict(app.week_office_history)
    offices[app.work_week] = app.office
    return {
        "version": SAVE_VERSION,
        **(
            {"counter_guides": sorted(app.east_site_progress.counter_guides)}
            if getattr(app.east_site_progress, "counter_guides", None)
            else {}
        ),
        **({"collectibles": sorted(owned_collectibles(app))} if owned_collectibles(app) else {}),
        **(
            {"swarm": validate_progress(app.east_site_progress.swarm_progress)}
            if getattr(app.east_site_progress, "swarm_progress", {})
            else {}
        ),
        **(
            {"flowerbed": list(app.east_site_progress.flowerbed_order)}
            if getattr(app.east_site_progress, "flowerbed_order", ())
            else {}
        ),
        **(
            {"flowerbed_visit": dict(app.east_site_progress.flowerbed_visit)}
            if getattr(app.east_site_progress, "flowerbed_visit", {})
            else {}
        ),
        "resources": {"water": app.model.water, "energy": app.model.energy},
        "defeated": sorted(
            {
                e.id
                for e in [*app.model.enemies, *getattr(app.model, "_pre_july_enemies", [])]
                if e.state == "DEFEATED" and e.id in model_save_limits()[1]
            }
            | {
                target
                for office in offices.values()
                for session in office.sessions.values()
                for target in session.field_progress.dealt_target_ids
            }
        ),
        "week": [app.work_week.month, app.work_week.number],
        "offices": {f"{w.month}:{w.number}": office_snapshot(o) for w, o in offices.items()},
        "facts": sorted(app.east_site_progress.facts),
        "positions": dict(app.east_site_progress.positions),
        "reported": app.office.complete and app.work_week == WorkWeek(6, 2),
        "seen": sorted(getattr(app, "first_sight_seen", set())),
    }


def restore_office(raw, week):
    office = OfficePrototype.load() if week == WorkWeek() else load_week_office(week)
    august = week.month == 8 and week.number in (1, 2, 3, 4)
    july4 = week == WorkWeek(7, 4)
    july3 = week == WorkWeek(7, 3)
    week2 = week == WorkWeek(7, 2)
    if week2 and raw == {"index": 0, "sessions": {}}:
        office.begin_current_case()
        return office
    week3 = week == WorkWeek(6, 3)
    week4 = week == WorkWeek(6, 4)
    july = week == WorkWeek(7, 1)
    keys = (
        {"index", "sessions", "flowers", "counter"}
        if week4
        else (
            {"index", "sessions", "site"}
            if week3
            else ({"index", "sessions", "july"} if july else {"index", "sessions"})
        )
    )
    if week2:
        keys = {"index", "sessions", "week2", "counter"}
    if july3:
        keys = {"index", "sessions", "week3", "counter"}
    if july4:
        keys = {"index", "sessions", "week4", "counter"}
    if august:
        keys = {"index", "sessions", "august", "counter"}
    if office is None or not isinstance(raw, dict) or set(raw) != keys:
        raise ValueError("unsupported office")
    if august:
        from drift_with_me.august import AugustProgress

        office.august_progress = AugustProgress.restore(raw["august"], week.number)
    if july:
        from drift_with_me.july_week1 import JulyWeek1Progress

        office.july_progress = JulyWeek1Progress.from_snapshot(raw["july"])
    if week2:
        from drift_with_me.july_week2 import Week2Progress

        office.week2_progress = Week2Progress.restore(raw["week2"])
    if july3:
        from drift_with_me.july_week3 import Week3Progress

        office.week3_progress = Week3Progress.restore(raw["week3"])
    if july4:
        from drift_with_me.july_week4 import Week4Progress

        office.week4_progress = Week4Progress.restore(raw["week4"])
    if week3:
        from drift_with_me.week3 import FACTS as W3_FACTS
        from drift_with_me.week3 import HATCH_ID, KEY_ID, Week3Progress
        from drift_with_me.week3 import SITE_FACTS as W3_SITES

        site = raw["site"]
        if not isinstance(site, dict) or set(site) not in (
            {"facts", "positions", "reported"},
            {"facts", "positions", "reported", "key"},
            {"facts", "positions", "reported", "key", "cursor_context"},
        ):
            raise ValueError("invalid week3 record")
        facts = string_set(site["facts"], W3_FACTS)
        reported = string_set(site["reported"], facts)
        key = site.get(
            "key",
            {
                "seen": False,
                "collected": False,
                "consulted": False,
                "legacy_complete": raw["index"] == 6,
            },
        )
        if (
            not isinstance(key, dict)
            or set(key) != {"seen", "collected", "consulted", "legacy_complete"}
            or any(type(v) is not bool for v in key.values())
            or (key["collected"] and not key["seen"])
            or (key["consulted"] and not key["collected"])
            or (key["legacy_complete"] and raw["index"] != 6)
        ):
            raise ValueError("invalid week3 key")
        progress = Week3Progress(
            facts,
            reported=reported,
            key_seen=key["seen"],
            key_collected=key["collected"],
            key_consulted=key["consulted"],
            legacy_complete=key["legacy_complete"],
        )
        positions = site["positions"]
        if not isinstance(positions, dict) or any(
            k not in (set(W3_SITES) | {KEY_ID})
            or type(v) is not int
            or not 0 <= v < len(progress.lines_for(k))
            or (k == KEY_ID and (progress.key_collected or not progress.key_seen))
            or (k in W3_SITES and W3_SITES[k] in facts)
            for k, v in positions.items()
        ):
            raise ValueError("invalid week3 conversation")
        progress.positions = dict(positions)
        context = progress.cursor_context()
        if "cursor_context" in site:
            if context is None or site["cursor_context"] != context:
                raise ValueError("invalid key dialogue context")
        elif context is not None:
            # Older saves cannot distinguish a cursor from before the number was known.
            progress.positions.pop(HATCH_ID if progress.key_collected else KEY_ID, None)
        office.site_progress = progress
        office.refresh_reports()
    if week4:
        from drift_with_me.week4 import FLOWER_IDS, FUJI_ID, TARGET_IDS, Week4Progress

        flowers = raw["flowers"]
        if (
            not isinstance(flowers, dict)
            or set(flowers) - {"handoff"}
            != {"instructed", "carried", "delivered", "positions", "departed"}
            or type(flowers["instructed"]) is not bool
            or type(flowers["departed"]) is not bool
        ):
            raise ValueError("invalid flower record")
        carried = string_set(flowers["carried"], FLOWER_IDS)
        delivered = string_set(flowers["delivered"], FLOWER_IDS)
        if carried & delivered or ((carried or delivered) and not flowers["instructed"]):
            raise ValueError("invalid flower ownership")
        plants = Week4Progress(
            flowers["instructed"], carried, delivered, departed=flowers["departed"]
        )
        positions = flowers["positions"]
        if not isinstance(positions, dict) or any(
            k not in TARGET_IDS or type(v) is not int or not 0 <= v < len(plants.lines_for(k))
            for k, v in positions.items()
        ):
            raise ValueError("invalid flower conversation")
        plants.positions = dict(positions)
        handoff = plants.handoff_context()
        if "handoff" in flowers:
            if handoff is None or flowers["handoff"] != handoff:
                raise ValueError("invalid flower handoff context")
        elif handoff is not None:
            # A legacy cursor may refer to a smaller bundle, even a different dialogue.
            plants.positions.pop(FUJI_ID, None)
        office.plant_progress = plants
    index = integer(raw["index"], 0, len(office.cases))
    if not isinstance(raw["sessions"], dict) or set(raw["sessions"]) != set(office.sessions):
        raise ValueError("case mismatch")
    for case in office.cases:
        entry = raw["sessions"][case.case_id]
        if not isinstance(entry, dict) or set(entry) != {
            "state",
            "asked",
            "classification",
            "result",
            "field",
        }:
            raise ValueError("invalid case")
        s = office.sessions[case.case_id]
        s.state = CaseState(entry["state"])
        s.asked_question_ids = string_set(entry["asked"], {q.question_id for q in case.questions})
        s.memo_facts = [
            f
            for q in case.questions
            if q.question_id in s.asked_question_ids
            for f in q.memo_updates
        ]
        s.selected_classification = (
            Classification(entry["classification"]) if entry["classification"] is not None else None
        )
        s.pending_dialogue_steps.clear()
        s.pending_question_id = None
        s.dialogue.clear()
        s.active_dialogue_line_count = 0
        s.completed_dialogue_turn_ids.clear()
        f = entry["field"]
        if (
            not isinstance(f, dict)
            or set(f)
            != {"observations", "completed", "positions", "enemies", "dealt", "interrupted"}
            or type(f["interrupted"]) is not bool
        ):
            raise ValueError("invalid field")
        observed = string_set(f["observations"], {v[0] for v in OBSERVATIONS.values()})
        completed = string_set(f["completed"], set(OBSERVATIONS))
        positions = f["positions"]
        if not isinstance(positions, dict) or any(
            k not in OBSERVATIONS or type(v) is not int or not 0 <= v <= 20
            for k, v in positions.items()
        ):
            raise ValueError("invalid conversation")
        enemies = string_set(f["enemies"], {"urchin_abnormal_04"})
        dealt = string_set(f["dealt"], {"urchin_abnormal_04"})
        s.field_progress = FieldProgress(
            observations={k: text for k, text in OBSERVATIONS.values() if k in observed},
            conversations_completed=completed,
            conversation_positions=dict(positions),
            enemy_ids=enemies,
            dealt_target_ids=dealt,
            interrupted=f["interrupted"],
        )
        if case.case_id != "OFF-PROT-003" and s.field_progress.can_report:
            raise ValueError("foreign field facts")
        result = entry["result"]
        if result is not None:
            if (
                case.field_task is None
                or not isinstance(result, dict)
                or set(result) != {"code", "facts"}
            ):
                raise ValueError("invalid report")
            if case.case_id == "OFF-JUL-W1-PEST":
                from drift_with_me.july_week1 import JULY_FACTS

                if (
                    result["code"] != "JULY1_COMPLETED"
                    or string_set(result["facts"], set(JULY_FACTS)) != set(JULY_FACTS)
                    or not office.july_progress.complete
                ):
                    raise ValueError("incomplete July patrol")
                code, facts, lines = "JULY1_COMPLETED", tuple(sorted(JULY_FACTS)), ()
            elif case.case_id == "OFF-JUL-W3-SURVEY":
                from drift_with_me.july_week3 import PARENT, SMALL

                completed = {*SMALL, PARENT}
                if (
                    result["code"] != "JULY3_COMPLETED"
                    or string_set(result["facts"], completed) != completed
                    or office.week3_progress.phase != "done"
                    or not (
                        office.week3_progress.professor_handoff_pending
                        or office.week3_progress.professor_handoff_completed
                    )
                ):
                    raise ValueError("incomplete July W3 report")
                code, facts, lines = "JULY3_COMPLETED", tuple(sorted(completed)), ()
            elif case.case_id.startswith("OFF-AUG-"):
                from drift_with_me.august import SITES

                expected_sites = SITES if week.number != 4 else frozenset()
                if (
                    result["code"] != "AUGUST_COMPLETED"
                    or string_set(result["facts"], expected_sites) != expected_sites
                    or office.august_progress.phase != "done"
                ):
                    raise ValueError("incomplete August report")
                code, facts, lines = "AUGUST_COMPLETED", tuple(sorted(expected_sites)), ()
            elif case.case_id == "OFF-JUL-W4-PARK":
                from drift_with_me.july_week4 import PARK

                if (
                    result["code"] != "JULY4_COMPLETED"
                    or string_set(result["facts"], {"fuji", PARK}) != {"fuji", PARK}
                    or office.week4_progress.phase != "done"
                ):
                    raise ValueError("incomplete July W4 report")
                code, facts, lines = "JULY4_COMPLETED", ("fuji", PARK), ()
            elif case.case_id == "OFF-JUL-W2-RESEARCH":
                from drift_with_me.july_week2 import SITES

                if (
                    result["code"] != "JULY2_COMPLETED"
                    or string_set(result["facts"], set(SITES)) != set(SITES)
                    or office.week2_progress.phase != "done"
                ):
                    raise ValueError("incomplete July W2 report")
                code, facts, lines = "JULY2_COMPLETED", tuple(sorted(SITES)), ()
            elif case.case_id == "OFF-JUN-W4-FUJI":
                if (
                    result["code"] != "WEEK4_DELIVERED"
                    or string_set(result["facts"], FLOWER_IDS) != FLOWER_IDS
                    or not office.plant_progress.complete
                ):
                    raise ValueError("incomplete flower delivery")
                code, facts, lines = "WEEK4_DELIVERED", tuple(sorted(FLOWER_IDS)), ()
            elif case.case_id == "OFF-JUN-W3-SAGAN":
                if (
                    result["code"] != "WEEK3_CONFIRMED"
                    or string_set(result["facts"], W3_FACTS) != office.site_progress.facts
                ):
                    raise ValueError("invalid week3 report")
                code, facts, lines = (
                    "WEEK3_CONFIRMED",
                    tuple(sorted(office.site_progress.facts)),
                    (),
                )
            elif case.case_id == "OFF-JUN-W2-HERO":
                if (
                    result["code"] != "EAST_SITE_CONFIRMED"
                    or string_set(result["facts"], FACTS) != FACTS
                ):
                    raise ValueError("incomplete east report")
                code, facts, lines = "EAST_SITE_CONFIRMED", tuple(sorted(FACTS)), ()
            else:
                code, facts, lines = s.field_progress.report()
                if result["code"] != code or string_set(result["facts"], set(facts)) != set(facts):
                    raise ValueError("report mismatch")
            s.field_result = FieldResult(case.field_task.task_id, case.case_id, code, facts, lines)
        if s.state == CaseState.FIELD_RETURNED and s.field_result is None:
            raise ValueError("missing report")
        if s.state in {CaseState.FIELD_ACTIVE, CaseState.FIELD_CHECK_REQUIRED} and (
            case.field_task is None or s.field_result is not None
        ):
            raise ValueError("invalid task")
    office.current_index = index
    current = office.current_case
    s = office.current_session
    if current and s:
        state = s.state
        if state in {CaseState.NEW, CaseState.HEARING, CaseState.READY_TO_CLASSIFY}:
            s.state = CaseState.NEW
            office.begin_current_case()
            s.state = CaseState.HEARING if not s.asked_question_ids else CaseState.READY_TO_CLASSIFY
        elif state == CaseState.FIELD_ACTIVE:
            definition = current.field_task
            office.active_field_task = FieldTask(
                definition.task_id,
                current.case_id,
                definition.location_id,
                definition.title,
                definition.objective,
                tuple(f.line for f in s.memo_facts),
                definition.completion_condition_id,
            )
            s.field_task_id = definition.task_id
        elif state == CaseState.FIELD_RETURNED:
            definition = current.field_task
            office.active_field_task = FieldTask(
                definition.task_id,
                current.case_id,
                definition.location_id,
                definition.title,
                definition.objective,
                tuple(f.line for f in s.memo_facts),
                definition.completion_condition_id,
            )
            result = s.field_result
            s.state = CaseState.FIELD_ACTIVE
            if not office.complete_field_task(result):
                raise ValueError("invalid returned checkpoint")
        elif state in {CaseState.CLOSED_COUNTER, CaseState.REFERRED, CaseState.WAITING_DOCUMENTS}:
            script = office.current_counter_script
            if script:
                office._start_script_turns(
                    s, current.visitor.name, script.resolution.turns, s.asked_question_ids
                )
    if index == len(office.cases) and any(
        s.state != CaseState.RESOLVED for s in office.sessions.values()
    ):
        raise ValueError("unfinished office")
    if week3:
        sites = office.site_progress
        if any(
            office.sessions[c.case_id].state != CaseState.RESOLVED
            for c in office.cases[: min(index, 3)]
        ):
            raise ValueError("week3 order mismatch")
        if index >= 4 and office.sessions["OFF-JUN-W3-SAGAN"].field_result is None:
            raise ValueError("unconfirmed week3 return")
        if index == 4 and not ("hatch_matched" in sites.facts or sites.key_collected):
            raise ValueError("unconfirmed hatch report")
        if index == 6 and (not sites.ready or sites.reported != W3_FACTS):
            raise ValueError("unfinished week3 reports")
    if week4:
        if any(
            office.sessions[c.case_id].state != CaseState.RESOLVED
            for c in office.cases[: min(index, 2)]
        ):
            raise ValueError("week4 order mismatch")
        if index == len(office.cases) and (
            not office.plant_progress.complete
            or office.sessions["OFF-JUN-W4-FUJI"].field_result is None
        ):
            raise ValueError("unfinished week4 delivery")
        if office.plant_progress.collected and index < 2:
            raise ValueError("premature flower collection")
        restore_counter(office, raw["counter"])
    if (
        july
        and index == len(office.cases)
        and (
            not office.july_progress.complete
            or office.sessions["OFF-JUL-W1-PEST"].field_result is None
        )
    ):
        raise ValueError("unfinished July patrol")
    if week2:
        if (office.week2_progress.phase == "done") != (index == len(office.cases)):
            raise ValueError("unfinished July W2 week")
        if (
            office.week2_progress.phase == "done"
            and office.sessions["OFF-JUL-W2-RESEARCH"].field_result is None
        ):
            raise ValueError("missing July W2 report")
        restore_counter(office, raw["counter"])
    if july3:
        from drift_with_me.july_week3 import TASK

        done = office.week3_progress.phase == "done"
        session = office.sessions[TASK]
        if done != (index == len(office.cases)) or done != (session.field_result is not None):
            raise ValueError("inconsistent July W3 week boundary")
        if office.week3_progress.phase == "report" and session.state != CaseState.FIELD_ACTIVE:
            raise ValueError("July W3 report before field dispatch")
        restore_counter(office, raw["counter"])
    if july4:
        from drift_with_me.july_week4 import SENIOR, TASK

        p = office.week4_progress
        if p.handoff_received != (index >= 1):
            raise ValueError("inconsistent July W4 handoff")
        if (p.phase == "done") != (index == len(office.cases)) or (p.phase == "done") != (
            office.sessions[TASK].field_result is not None
        ):
            raise ValueError("inconsistent July W4 boundary")
        if p.phase != "counter" and index != len(office.cases) and index != 2:
            raise ValueError("premature July W4 field")
        if p.follow_index is not None and (
            index != 1 or office.sessions[SENIOR].state != CaseState.CLOSED_COUNTER
        ):
            raise ValueError("invalid optional follow timing")
        restore_counter(office, raw["counter"])
    if august:
        p = office.august_progress
        session = office.sessions[office.cases[0].case_id]
        done = p.phase == "done"
        if done != (index == len(office.cases)) or done != (session.field_result is not None):
            raise ValueError("inconsistent August boundary")
        if p.phase in {"field", "office", "report"} and session.state != CaseState.FIELD_ACTIVE:
            raise ValueError("August field before dispatch")
        if p.phase == "counter" and session.state == CaseState.FIELD_ACTIVE:
            raise ValueError("August counter after dispatch")
        restore_counter(office, raw["counter"])
    return office


def decode(text, *, debug_entry: WorkWeek | None = None):
    # Only the memory-only debug store supplies an entry week. Normal saves always
    # require the complete authored predecessor chain; a debug jump starts mid-chain.
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_SAVE_BYTES:
        raise ValueError("save too large")
    envelope = json.loads(text)
    if not isinstance(envelope, dict) or set(envelope) != {"payload", "sha256"}:
        raise ValueError("unknown schema")
    payload = envelope["payload"]
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if hashlib.sha256(canonical.encode()).hexdigest() != envelope["sha256"]:
        raise ValueError("damaged save")
    base_keys = {"version", "week", "offices", "facts", "positions", "reported", "seen"}
    if (
        not isinstance(payload, dict)
        or type(payload.get("version")) is not int
        or payload["version"] not in (1, SAVE_VERSION)
    ):
        raise ValueError("unsupported version")
    version = payload["version"]
    expected_keys = base_keys if version == 1 else base_keys | {"resources", "defeated"}
    if not expected_keys <= set(payload) or set(payload) - expected_keys - {
        "flowerbed",
        "flowerbed_visit",
        "swarm",
        "collectibles",
        "counter_guides",
    }:
        raise ValueError("unknown schema")
    w = payload["week"]
    authored_weeks = {WorkWeek(6, n) for n in range(1, 5)} | {
        WorkWeek(7, 1),
        WorkWeek(7, 2),
        WorkWeek(7, 3),
        WorkWeek(7, 4),
        WorkWeek(8, 1),
        WorkWeek(8, 2),
        WorkWeek(8, 3),
        WorkWeek(8, 4),
    }
    if not isinstance(w, list) or len(w) != 2:
        raise ValueError("unsupported week")
    week = WorkWeek(integer(w[0], 6, 8), integer(w[1], 1, 4))
    if week not in authored_weeks:
        raise ValueError("unsupported week")
    if (
        not isinstance(payload["offices"], dict)
        or set(payload["offices"]) - {f"{w.month}:{w.number}" for w in authored_weeks}
        or f"{week.month}:{week.number}" not in payload["offices"]
    ):
        raise ValueError("invalid history")
    offices = {
        WorkWeek(*map(int, k.split(":"))): restore_office(v, WorkWeek(*map(int, k.split(":"))))
        for k, v in payload["offices"].items()
    }
    previous3, next4 = offices.get(WorkWeek(7, 3)), offices.get(WorkWeek(7, 4))
    if next4 is not None and not (debug_entry == WorkWeek(7, 4) and previous3 is None):
        if previous3 is None or previous3.week3_progress.phase != "done":
            raise ValueError("July W4 without completed W3")
        if (
            next4.week4_progress.handoff_received
            != previous3.week3_progress.professor_handoff_completed
        ):
            raise ValueError("handoff history mismatch")
    elif previous3 is not None and previous3.week3_progress.professor_handoff_completed:
        raise ValueError("missing handoff recipient")
    for number in (1, 2, 3, 4):
        current = offices.get(WorkWeek(8, number))
        if current is not None:
            previous = offices.get(WorkWeek(7, 4) if number == 1 else WorkWeek(8, number - 1))
            progress = getattr(
                previous, "week4_progress" if number == 1 else "august_progress", None
            )
            if previous is None and debug_entry == WorkWeek(8, number):
                continue
            if progress is None or progress.phase != "done":
                raise ValueError("August without completed previous week")
    facts = string_set(payload["facts"], FACTS)
    positions = payload["positions"]
    if not isinstance(positions, dict) or any(
        k not in SITE_FACTS or type(v) is not int or v not in (0, 1) or SITE_FACTS[k] in facts
        for k, v in positions.items()
    ):
        raise ValueError("invalid site conversation")
    if type(payload["reported"]) is not bool or payload["reported"] != (
        week == WorkWeek(6, 2) and offices[week].complete
    ):
        raise ValueError("report mismatch")
    hero = offices.get(WorkWeek(6, 2))
    if hero:
        result = hero.sessions["OFF-JUN-W2-HERO"].field_result
        if result and facts != FACTS:
            raise ValueError("lost site facts")
        construction = hero.sessions["OFF-JUN-W2-CONSTRUCTION"]
        if construction.state in {CaseState.CLOSED_COUNTER, CaseState.RESOLVED} and result is None:
            raise ValueError("unconfirmed construction")
    seen = string_set(payload["seen"], {"normal", "abnormal"})
    config, known_enemies = model_save_limits()
    dealt = {
        target
        for office in offices.values()
        for session in office.sessions.values()
        for target in session.field_progress.dealt_target_ids
    }
    if version == 1:
        # Legacy snapshots never contained resources or general enemy state.
        # Preserve every fact and infer permanent resolution only from authored reports.
        resources = {"water": float(config["water_start"]), "energy": float(config["energy_start"])}
        defeated = dealt
    else:
        raw_resources = payload["resources"]
        if not isinstance(raw_resources, dict) or set(raw_resources) != {"water", "energy"}:
            raise ValueError("invalid resources")
        resources = {
            "water": resource_number(raw_resources["water"], config["water_max"]),
            "energy": resource_number(raw_resources["energy"], config["energy_max"]),
        }
        defeated = string_set(payload["defeated"], known_enemies)
        if not dealt <= defeated:
            raise ValueError("resolved enemy returned")
    from drift_with_me.flowerbed import validate_order
    from drift_with_me.flowerbed_visit import FlowerbedVisit

    visit = FlowerbedVisit.restore(payload.get("flowerbed_visit", {}))
    if visit.stage in {"thanks", "complete"} and not payload.get("flowerbed"):
        raise ValueError("unplanted garden completion")
    if (
        week == WorkWeek(7, 2)
        and offices[week].week2_progress.phase in {"report", "done"}
        and not visit.complete
    ):
        raise ValueError("unfinished July W2 flowerbed")
    from drift_with_me.collectibles import legacy_gifts, validate_collectibles

    collected = validate_collectibles(payload.get("collectibles", [])) | legacy_gifts(
        offices.values()
    )
    sites = EastSiteProgress(
        facts,
        dict(positions),
        flowerbed_order=validate_order(payload.get("flowerbed", [])),
        flowerbed_visit=visit.snapshot() if "flowerbed_visit" in payload else {},
        swarm_progress=validate_progress(payload.get("swarm", {})),
        collectibles=collected,
        counter_guides=string_set(payload.get("counter_guides", []), GUIDES),
    )
    return week, offices, sites, seen, resources, defeated


def encode(payload):
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return json.dumps(
        {"payload": payload, "sha256": hashlib.sha256(canonical.encode()).hexdigest()},
        ensure_ascii=False,
    )


class ProgressStore:
    def __init__(self, path=None, browser_storage=None, enabled=True):
        self.enabled = enabled
        self.path = Path(path) if path else Path.home() / ".driftwithme" / "progress-v1.json"
        self.browser = browser_storage
        self.session = None
        self.message = ""
        self.available = True
        self._retryable_write_failure = False
        self.has_record = False
        self.write_protected = False
        self.new_game_authorized = False
        if enabled and browser_storage is None and sys.platform == "emscripten":
            try:
                from js import localStorage

                self.browser = localStorage
            except Exception:
                self.available = False
                self.message = "保存を利用できません。この間だけ続けられます"

    def read_raw(self, backup=False):
        if not self.enabled or not self.available:
            return self.session
        if self.browser is not None:
            value = self.browser.getItem(SAVE_KEY + (".backup" if backup else ""))
            return value if isinstance(value, str) else None
        path = self.path.with_suffix(".backup") if backup else self.path
        if path.exists() and path.stat().st_size > MAX_SAVE_BYTES:
            raise ValueError("save too large")
        return path.read_text(encoding="utf-8") if path.exists() else None

    def authorize_new_game(self):
        # Called only after the title's explicit new-game confirmation.
        self.write_protected = False
        self.new_game_authorized = True

    def load(self):
        if self.write_protected and self.session is not None:
            return decode(self.session)
        try:
            raw = self.read_raw()
            self.has_record = raw is not None
            if raw is None:
                return None
            result = decode(raw)
            if json.loads(raw)["payload"]["version"] == 1:
                self.message = "古い保存を引き継ぎます。水と電力は初期量です"
            return result
        except Exception:
            self.write_protected = True
            self.message = "保存を読み込めません。前の記録を確認します"
            try:
                backup = self.read_raw(backup=True)
                if backup:
                    result = decode(backup)
                    self.message = "前の保存で再開できます。保存はこの間だけです"
                    return result
            except Exception:
                pass
            self.message = "保存を読み込めません。新しく始められます"
            return None

    def write(self, payload):
        result = self._write(payload)
        if not result and self.enabled:
            from drift_with_me.office_header import publish_save_notice

            publish_save_notice(self, "failure")
        return result

    def write_collectible(self, payload: dict, *, retry: bool = False) -> bool:
        return self.write_transaction(payload, retry=retry)

    def reopen_after_write_failure(self) -> None:
        """Re-enable I/O on explicit retry or dismissal, never on initialization failure."""
        if self.enabled and not self.write_protected and self._retryable_write_failure:
            self.available = True
            self._retryable_write_failure = False

    def write_transaction(self, payload: dict, *, retry: bool = False) -> bool:
        """Keep the previous session on failure. Caller rolls back live game state.

        Pass retry=True only for a user-directed retry after a failed write.
        """
        if retry:
            self.reopen_after_write_failure()
        previous_session = self.session
        result = self.write(payload)
        if not result:
            # A failed transaction must not appear in the session fallback either.
            self.session = previous_session
        return result

    def _write(self, payload):
        text = encode(payload)
        try:
            decode(text)
        except Exception:
            self.message = "この進行は保存できません。前の記録を残します"
            return False
        self.session = text
        if not self.enabled:
            return False
        if self.write_protected:
            self.message = "元の保存を残すため、保存できません。この間だけ続けられます"
            return False
        if not self.available:
            self.message = "保存できません。この間だけ続けられます"
            return False
        try:
            try:
                old = self.read_raw()
            except (ValueError, UnicodeError):
                if not self.new_game_authorized:
                    self.write_protected = True
                    self.message = "元の保存を残すため、保存できません。この間だけ続けられます"
                    return False
                old = None
            if old == text:
                return True
            # Preserve the last known valid record before replacing the main slot.
            if old:
                try:
                    decode(old)
                except Exception:
                    if not self.new_game_authorized:
                        self.write_protected = True
                        self.message = "元の保存を残すため、保存できません。この間だけ続けられます"
                        return False
                    old = None
            if self.browser is not None:
                if old:
                    self.browser.setItem(SAVE_KEY + ".backup", old)
                self.browser.setItem(SAVE_KEY, text)
            else:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if old:
                    self.path.with_suffix(".backup").write_text(old, encoding="utf-8")
                temp = self.path.with_suffix(".tmp")
                with temp.open("w", encoding="utf-8") as f:
                    f.write(text)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temp, self.path)
            self.new_game_authorized = False
            self.message = "保存しました"
            from drift_with_me.office_header import publish_save_notice

            publish_save_notice(self, "saved")
            return True
        except Exception:
            self.available = False
            self._retryable_write_failure = True
            self.message = "保存できません。この間だけ続けられます"
            return False

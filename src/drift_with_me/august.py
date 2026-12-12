"""August W1-W3 office/state foundation. Field producers arrive in Wave 2."""

from copy import deepcopy
from dataclasses import dataclass, field

from drift_with_me.field_transition import FieldTransition
from drift_with_me.office import (
    SUPERVISOR_NAME,
    CaseState,
    FieldResult,
    OfficePrototype,
    parse_case_definitions,
    parse_counter_script_definitions,
)
from drift_with_me.week_cycle import WorkWeek

SITES = frozenset({"northwest", "northeast", "southeast"})
OPENING = {
    4: (SUPERVISOR_NAME, "保護区の最終巡回を頼む。今日は何時に戻るかも、お前さんに任せるよ。"),
    1: (
        "フジ",
        "ウニもウミウシも、このごろ妙に荒っぽくてな。小さいのまで増えてきた。現地を見てくれんか。",
    ),
    2: (
        "フジ",
        "例の三か所に、今度は群れが出てる。囲まれると厄介だ。俺も出る。援護は任せろ。",
    ),
    3: (
        SUPERVISOR_NAME,
        "先週の三か所、もう一度頼む。群れがどうなったか、お前さんたちの目で見てきてくれ。",
    ),
}
SURVEY_QUESTIONS = {
    1: (
        "北西・北東・南東の三か所を見ればいいんですね？",
        "ああ。小さいのも、見かけたら場所を覚えといてくれ。",
    ),
    2: (
        "北西・北東・南東ですね。今回も三か所とも確認します。",
        "ああ。一匹に気を取られとる間に、後ろに回られるなよ。",
    ),
    3: (
        "北西・北東・南東ですね。群れの様子を確認してきます。",
        "うむ。雨でも、先週と同じ所に出とるか見てきてくれ。",
    ),
    4: (
        "はい。落ち着いた保護区を、ひと回りしてきます。",
        "うむ。今まで素通りしとった所があれば、今日は寄ってみてもええぞ。",
    ),
}
REPORTS = {
    # Preview wording only; the vacation/ending script is deliberately unauthored.
    4: (
        ("ジャック", "最終巡回、終わりました。"),
        (SUPERVISOR_NAME, "うむ、受け取った。今日はもうええよ。お疲れさんじゃったな。"),
    ),
    1: (
        (
            "ジャック",
            "幼体は三か所にいました。南東ではウニもウミウシも見ました。",
        ),
        (
            SUPERVISOR_NAME,
            "装置は引き上げたんじゃが……幼体がいた場所と、装置があった場所を比べてみようか。",
        ),
        (
            SUPERVISOR_NAME,
            "まだ分からんことが多いけぇ、幼体を見た場所は引き続き見ていこう。",
        ),
    ),
    2: (
        ("ジャック", "三か所とも群れを追い払いました。先週、幼体を見た辺りです。"),
        (
            SUPERVISOR_NAME,
            "ご苦労じゃった。危険はひとまず減った。じゃが原因はまだ分からん。来週も頼むよ。",
        ),
    ),
    3: (
        ("ジャック", "雨でも、三か所とも群れが出ていました。全部、追い払いました。"),
        (
            SUPERVISOR_NAME,
            "雨でも出たか。あの装置と関係あるかは、まだ決めつけられんな。",
        ),
    ),
}


@dataclass
class AugustProgress:
    phase: str = "counter"
    sites: list[str] = field(default_factory=list)
    report_index: int = 0
    pending_sighting: str | None = None
    sighting_index: int = 0
    sighting_cue_complete: bool = False

    @property
    def ready(self):
        return set(self.sites) == SITES

    def snapshot(self):
        return {
            "phase": self.phase,
            "sites": list(self.sites),
            "report_index": self.report_index,
            "pending_sighting": self.pending_sighting,
            "sighting_index": self.sighting_index,
            **(
                {"sighting_cue_complete": True}
                if self.sighting_cue_complete and self.sighting_index == 0
                else {}
            ),
        }

    @classmethod
    def restore(cls, raw, number):
        required = {"phase", "sites", "report_index"}
        optional = {"pending_sighting", "sighting_index", "sighting_cue_complete"}
        if not isinstance(raw, dict) or not required <= set(raw) or set(raw) - required - optional:
            raise ValueError("invalid August progress")
        # Older saves cannot distinguish an unseen crossing from an unread first
        # line. Replay in that case; the second line proves the crossing was seen.
        p = cls(**{"sighting_cue_complete": raw.get("sighting_index") == 1, **raw})
        if (
            type(p.phase) is not str
            or p.phase not in {"counter", "field", "office", "report", "done"}
            or not isinstance(p.sites, list)
            or any(type(x) is not str for x in p.sites)
            or len(p.sites) != len(set(p.sites))
            or set(p.sites) - SITES
            or type(p.report_index) is not int
            or not 0 <= p.report_index < len(REPORTS[number])
        ):
            raise ValueError("invalid August state")
        if (
            p.phase in {"report", "done"}
            and not p.ready
            and number != 4
            or p.phase == "counter"
            and p.sites
            or p.phase not in {"report", "done"}
            and p.report_index
            or p.phase == "done"
            and p.report_index != len(REPORTS[number]) - 1
        ):
            raise ValueError("premature August completion")
        if number == 4 and p.sites:
            raise ValueError("final patrol has no required sites")
        if p.pending_sighting is not None and (
            type(p.pending_sighting) is not str
            or number != 1
            or p.phase != "field"
            or p.pending_sighting not in SITES
            or p.pending_sighting in p.sites
        ):
            raise ValueError("invalid pending sighting")
        if (
            type(p.sighting_index) is not int
            or not 0 <= p.sighting_index < 2
            or p.pending_sighting is None
            and p.sighting_index != 0
        ):
            raise ValueError("invalid sighting dialogue position")
        if (
            type(p.sighting_cue_complete) is not bool
            or p.sighting_cue_complete
            and p.pending_sighting is None
            or p.sighting_index > 0
            and not p.sighting_cue_complete
        ):
            raise ValueError("invalid sighting cue state")
        return p


class AugustOffice(OfficePrototype):
    def __init__(self, number):
        from drift_with_me.july_week4 import TASK, office_data

        raw = deepcopy(office_data())
        case = next(c for c in raw["cases"] if c["case_id"] == TASK)
        script = next(c for c in raw["counter_scripts"]["cases"] if c["case_id"] == TASK)
        ident = f"OFF-AUG-W{number}-SURVEY"
        speaker, text = OPENING[number]
        case.update(case_id=ident, title="保護区の異変確認", initial_purpose="保護区の異変確認")
        case["visitor"].update(
            id="fuji" if number < 3 else "supervisor",
            name=speaker,
            portrait_id="fuji_matte" if number < 3 else "office_supervisor",
        )
        question, reply = SURVEY_QUESTIONS[number]
        case["questions"] = [
            dict(
                id="check",
                label="現地確認の範囲を聞く",
                jack=question,
                reply=reply,
                jack_speaker="ジャック",
                memo=[],
            )
        ]
        case["field_task"].update(
            task_id=f"FIELD-AUG-W{number}-SURVEY",
            title="保護区の異変確認",
            objective="北西・北東・南東の様子を確認",
            completion_condition_id=f"august_{number}_sites",
        )
        if number == 4:
            case.update(title="保護区の最終巡回", initial_purpose="保護区の最終巡回")
            case["field_task"].update(
                title="保護区の最終巡回", objective="自由に巡回し、任意の時点で帰庁"
            )
        script["case_id"] = ident
        script["opening"] = [
            dict(turn_id=f"{ident}_open", jack=text, reply="", jack_speaker=speaker)
        ]
        script["resolution"]["turns"] = []
        raw = dict(cases=[case], counter_scripts=dict(cases=[script]))
        cases = parse_case_definitions(raw)
        super().__init__(cases, parse_counter_script_definitions(raw["counter_scripts"], cases))
        self.august_number = number
        self.august_progress = AugustProgress()

    def finish_august(self):
        p = self.august_progress
        if (
            p.phase != "report"
            or (not p.ready and self.august_number != 4)
            or p.report_index != len(REPORTS[self.august_number]) - 1
        ):
            return False
        c = self.cases[0]
        s = self.sessions[c.case_id]
        s.state = CaseState.RESOLVED
        s.field_result = FieldResult(
            c.field_task.task_id,
            c.case_id,
            "AUGUST_COMPLETED",
            tuple(sorted(SITES)) if self.august_number != 4 else (),
            (),
        )
        self.current_index = 1
        self.active_field_task = None
        p.phase = "done"
        return True


class AugustMixin:
    def august_active(self):
        return getattr(self, "work_week", None) in {
            WorkWeek(8, n) for n in (1, 2, 3, 4)
        } and hasattr(self.office, "august_progress")

    def save_august(self, previous, *, retry=False):
        from drift_with_me.save_state import snapshot

        data = snapshot(self)
        if self.progress_store.write_transaction(data, retry=retry):
            self.last_checkpoint = data
            self.august_error = ""
            return True
        self.office = previous
        self.week_office_history[self.work_week] = previous
        self.august_error = "保存できません。もう一度お試しください"
        return False

    def record_august_site(self, site, source):
        # Only future sighting/combat producers call this; no timer or visit auto-completion.
        if (
            not self.august_active()
            or self.office.august_progress.phase != "field"
            or site not in SITES
            or source != ("sighting" if self.work_week.number == 1 else "swarm")
        ):
            return False
        p = self.office.august_progress
        if site in p.sites:
            return False
        before = deepcopy(self.office)
        p.sites = sorted([*p.sites, site])
        return self.save_august(before)

    def office_story_report_active(self):
        from drift_with_me.app import AppScreen

        if self.august_active():
            return self.screen == AppScreen.OFFICE and self.office.august_progress.phase == "report"
        return super().office_story_report_active()

    def office_story_report(self):
        if self.august_active():
            return REPORTS[self.work_week.number], self.office.august_progress.report_index
        return super().office_story_report()

    def advance_august_report(self):
        if not self.office_story_report_active():
            return False
        before = deepcopy(self.office)
        p = self.office.august_progress
        if p.report_index == len(REPORTS[self.work_week.number]) - 1:
            if not self.office.finish_august():
                return False
        else:
            p.report_index += 1
        if not self.save_august(before):
            return False
        from drift_with_me.app import OfficeDialoguePlayback

        self.office_dialogue_playback = OfficeDialoguePlayback()
        return True

    def return_august(self):
        if (
            not self.august_active()
            or self.office.august_progress.phase != "field"
            or self.field_transition
            or self.model.combat_session
            or self.model.interaction
            or self.model.world_paused
            or self.office.august_progress.pending_sighting is not None
        ):
            return False
        before = deepcopy(self.office)
        p = self.office.august_progress
        p.phase = "office" if self.work_week.number == 4 else "report" if p.ready else "office"
        if not self.save_august(before):
            return False
        if self.work_week.number == 4:
            lines = (
                ("ジャック", "いったん戻ろうか。"),
                ("ヒューズ", "ええ。また歩きたくなったら来ましょう。"),
            )
        elif not p.sites:
            lines = (
                ("ジャック", "いったん戻ろうか。見回りはまた続けよう。"),
                ("ヒューズ", "ええ。今日は無理しなくていいわ。"),
            )
        elif not p.ready:
            lines = (
                ("ジャック", "見た分だけ先にまとめようか。"),
                ("ヒューズ", "ええ。残りはまた来たときにね。"),
            )
        else:
            lines = (
                ("ジャック", "そろそろ戻ろうか。忘れないうちに書いておきたいな。"),
                ("ヒューズ", "ええ。思い出せないところがあったら、私にも聞いてね。"),
            )
        self.field_transition = FieldTransition("back", lines)
        self.clear_world_input_latches()
        self.model.cancel_auto_move()
        return True

    def update_august(self, elapsed):
        from drift_with_me.app import AppScreen

        if getattr(self, "field_transition", None) or getattr(self, "week_transition", None):
            return False
        if (
            self.work_week == WorkWeek(7, 4)
            and self.screen == AppScreen.OFFICE
            and self.office.week4_progress.phase == "done"
        ):
            self.begin_next_week()
            return True
        if not self.august_active():
            return False
        p = self.office.august_progress
        if self.screen != AppScreen.OFFICE:
            return False
        if p.phase == "done":
            if self.work_week.number == 4 and (
                self.key_pressed("KEY_RETURN", "KEY_Z")
                or self.mouse_pressed_in(self.office_footer_action_rect())
            ):
                self.begin_ending()
                return True
            if self.work_week.number < 4 and (
                self.key_pressed("KEY_RETURN", "KEY_Z")
                or self.mouse_pressed_in(self.office_next_week_rect())
            ):
                self.begin_next_week()
            return True
        if p.phase == "office":
            if self.key_pressed("KEY_RETURN", "KEY_Z") or self.mouse_pressed_in(
                self.office_footer_action_rect()
            ):
                self.enter_exploration_from_office()
            return True
        return False

    def draw_august_overlay(self):
        from drift_with_me.app import AppScreen

        if not self.august_active() or self.screen != AppScreen.OFFICE:
            return False
        if self.work_week.number == 4 and self.office.august_progress.phase == "done":
            self.draw_office()
            self.draw_office_button(
                self.office_footer_action_rect(), "エンディングを見る", 11, text_color=0
            )
            return True
        if self.work_week.number == 3 and self.office.august_progress.phase == "done":
            from dataclasses import replace

            from drift_with_me.math3d import Vec3

            self.model.august_rain = False
            self.model.august_recovered = True
            shots = ((160, 200), (150, 680), (244, 382), (816, 256), (868, 848))
            beat = self.presentation_time / 6
            index = int(beat) % len(shots)
            t = (beat % 1) ** 2 * (3 - 2 * (beat % 1))
            a, b = shots[index], shots[(index + 1) % len(shots)]
            camera = replace(
                self.camera(), target=Vec3(a[0] + (b[0] - a[0]) * t, 0, a[1] + (b[1] - a[1]) * t)
            )
            camera = (
                self.affine_scene_camera(camera) if self.projection_mode == "affine" else camera
            )
            self.renderer.draw_scene(
                self.model,
                camera,
                self.presentation_time,
                False,
                self.effects,
                exploration_markers=False,
            )
            if self.can_begin_next_week():
                self.draw_office_button(self.office_next_week_rect(), "次の週へ", 11, text_color=0)
            return True
        if self.office.august_progress.phase == "office":
            self.draw_office()
            self.draw_office_button(
                self.office_footer_action_rect(), "外勤を再開", 11, text_color=0
            )
            if self.work_week.number == 4:
                self.draw_office_button(
                    self.office_next_week_rect(), "巡回を終える", 11, text_color=0
                )
            return True
        return False

    def august_swarm_active(self):
        return (
            self.august_active()
            and self.work_week.number in (2, 3)
            and self.office.august_progress.phase == "field"
        )

    def sync_august_swarm_sites(self):
        if not self.august_swarm_active():
            return
        field = getattr(self.model, "swarm_field", None)
        if field is None:
            return
        self.august_sync_failed = False
        for site in sorted(field.cleared - set(self.office.august_progress.sites)):
            if not self.record_august_site(site, "swarm"):
                self.august_sync_failed = True
                break

    def august_sighting_view(self):
        from drift_with_me.august_sightings import JuvenileSighting

        crossing = getattr(self, "august_crossing", None)
        if not self.august_active() or self.work_week.number != 1 or not crossing:
            return None
        return JuvenileSighting(*crossing)

    def resume_august_sighting(self):
        from drift_with_me.app import AppScreen
        from drift_with_me.config import load_data_json
        from drift_with_me.math3d import Vec3

        self.august_seen_cue = None
        if not self.august_active() or self.work_week.number != 1 or self.screen != AppScreen.PLAY:
            return
        progress = self.office.august_progress
        site = progress.pending_sighting
        if site is None:
            return
        # Exploration saves do not keep player coordinates. Reframe the actual
        # pending site rather than replaying a crossing at the spawn point.
        x, z = load_data_json("swarm_config.json")["sites"][site]
        self.model.player.x, self.model.player.z = x, z
        self.camera_controller.reset(Vec3(x, 0, z))
        self.model.snap_buddy(self.camera())
        if not progress.sighting_cue_complete:
            self.august_crossing = (site, 0.0)

    def august_sighting_dialogue_ready(self):
        progress = self.office.august_progress
        return bool(
            progress.pending_sighting
            and not getattr(self, "august_crossing", None)
            and (
                getattr(progress, "sighting_cue_complete", False)
                or getattr(self, "august_seen_cue", None) == progress.pending_sighting
            )
        )

    def draw_august_sighting_dialogue(self):
        from drift_with_me.august_sightings import LINES
        from drift_with_me.field_visit import FieldConversation

        if self.august_active() and self.work_week.number == 1:
            p = self.office.august_progress
            if getattr(self, "sighting_retry_site", None):
                self.draw_collectible_save_retry()
            elif self.august_sighting_dialogue_ready():
                self.draw_field_conversation(
                    FieldConversation(
                        "august_" + p.pending_sighting, LINES[p.pending_sighting], p.sighting_index
                    )
                )

    def sync_august_sighting_lock(self):
        from drift_with_me.app import AppScreen

        locked = (
            self.august_active()
            and self.work_week.number == 1
            and self.office.august_progress.phase == "field"
            and self.office.august_progress.pending_sighting is not None
            and self.screen in (AppScreen.PLAY, AppScreen.PAUSE)
        ) or (
            getattr(self, "work_week", None) == WorkWeek(8, 4)
            and getattr(self, "patrol_dialogue", None) is not None
            and self.screen in (AppScreen.PLAY, AppScreen.PAUSE)
        )
        model = getattr(self, "model", None)
        if model is not None and (locked or getattr(model, "sighting_locked", False)):
            model.set_sighting_lock(locked)
        return locked

    def begin_sighting(self, site, *, retry=False):
        before = deepcopy(self.office)
        p = self.office.august_progress
        p.pending_sighting = site
        p.sighting_index = 0
        self.august_sighting_wait_release = True
        self.model.cancel_auto_move()
        self.model.reset_manual_velocity()
        self.clear_world_input_latches()
        if not self.save_august(before, retry=retry):
            # UI state only: no sighting, enemy lock or playback until committed.
            self.sighting_retry_site = site
            return
        self.sighting_retry_site = None
        self.sync_august_sighting_lock()
        self.august_seen_cue = None
        self.august_crossing = (site, 0.0)

    def update_sighting_retry(self, site):
        if self.august_sighting_wait_release:
            if not self.travel_input_held():
                self.august_sighting_wait_release = False
        elif self.key_pressed("KEY_ESCAPE", "KEY_X") or self.mouse_pressed_in(
            self.site_cancel_rect()
        ):
            # Leave the radius before triggering again, so Cancel returns control.
            # Allow the next normal save to try the backend, without writing on cancel.
            self.progress_store.reopen_after_write_failure()
            self.sighting_skip_site = site
            self.sighting_retry_site = None
            self.field_input_wait_for_release = True
            self.clear_world_input_latches()
        elif self.key_pressed("KEY_RETURN", "KEY_Z", "KEY_SPACE", "KEY_E") or self.mouse_pressed_in(
            self.collectible_retry_rect()
        ):
            self.begin_sighting(site, retry=True)
        return True

    def update_august_sightings(self, elapsed):
        import math

        from drift_with_me.app import AppScreen
        from drift_with_me.august_sightings import DURATION
        from drift_with_me.config import load_data_json

        if (
            not self.august_active()
            or self.work_week.number != 1
            or self.office.august_progress.phase != "field"
            or self.screen != AppScreen.PLAY
            or self.field_transition
            or self.week_transition
        ):
            return False
        self.sync_august_sighting_lock()
        p = self.office.august_progress
        if p.pending_sighting is None:
            if (
                self.model.combat_session
                or self.model.interaction
                or self.model.world_paused
                or getattr(self, "first_sight_conversation", None)
            ):
                return False
            if retry_site := getattr(self, "sighting_retry_site", None):
                return self.update_sighting_retry(retry_site)
            for site, (x, z) in load_data_json("swarm_config.json")["sites"].items():
                nearby = math.hypot(self.model.player.x - x, self.model.player.z - z) <= 36
                if site == getattr(self, "sighting_skip_site", None):
                    if not nearby:
                        self.sighting_skip_site = None
                    continue
                if nearby and site not in p.sites:
                    self.begin_sighting(site)
                    return True
            return False
        crossing = getattr(self, "august_crossing", None)
        if crossing:
            age = crossing[1] + max(0, min(0.1, elapsed))
            if age < DURATION:
                self.august_crossing = (crossing[0], age)
            else:
                self.august_crossing = None
                self.august_seen_cue = p.pending_sighting
                before = deepcopy(self.office)
                p.sighting_cue_complete = True
                # On failure only live playback knows the cue was shown. Let
                # dialogue open now; a later save can commit cue + page together.
                self.save_august(before)
            return True
        if not self.august_sighting_dialogue_ready():
            return True
        if getattr(self, "august_sighting_wait_release", False):
            if not self.travel_input_held():
                self.august_sighting_wait_release = False
            return True
        if self.key_pressed("KEY_RETURN", "KEY_Z", "KEY_SPACE", "KEY_E") or self.mouse_pressed_in(
            self.office_rect(40, 126, 432, 100)
        ):
            return self.advance_august_sighting()
        return True

    def advance_august_sighting(self):
        if not self.august_active() or self.work_week.number != 1:
            return False
        p = self.office.august_progress
        if not self.august_sighting_dialogue_ready():
            return False
        before = deepcopy(self.office)
        if p.sighting_index == 0:
            p.sighting_cue_complete = True
            p.sighting_index = 1
        else:
            p.sites = sorted([*p.sites, p.pending_sighting])
            p.pending_sighting = None
            p.sighting_index = 0
            p.sighting_cue_complete = False
        if not self.save_august(before, retry=True):
            return False
        if p.pending_sighting is None:
            self.august_seen_cue = None
        self.sync_august_sighting_lock()
        self.august_sighting_wait_release = True
        self.clear_world_input_latches()
        return True

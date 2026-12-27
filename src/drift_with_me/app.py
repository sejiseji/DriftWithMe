from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace
from enum import Enum, auto

from drift_with_me import config, counter_guide, office_jack_nod, wind_life
from drift_with_me.audio import AudioEngine
from drift_with_me.august import AugustMixin
from drift_with_me.august_patrol import PatrolMixin
from drift_with_me.build_info import BUILD_LABEL
from drift_with_me.camera import CameraController
from drift_with_me.collectibles import CollectibleMixin, CollectibleSaveRetry, owned_collectibles
from drift_with_me.dialogue_voice import voice_for_speaker
from drift_with_me.document_reading import reading_pose_pixels
from drift_with_me.east_site import SITE_FACTS, SITE_LABELS, EastSiteProgress
from drift_with_me.effects import EffectSystem
from drift_with_me.exploration_feedback import ExplorationFeedback
from drift_with_me.field_dialogue import FieldDialogueMixin
from drift_with_me.field_transition import FieldTransition, travel_lines
from drift_with_me.field_visit import ANOMALY_ID, FieldConversation, observation_conversation
from drift_with_me.first_sight import FirstSightQueue
from drift_with_me.flowerbed import (
    BED_ID as FLOWERBED_ID,
)
from drift_with_me.flowerbed import (
    FUJI_ID as FLOWERBED_FUJI_ID,
)
from drift_with_me.flowerbed import (
    FlowerbedMixin,
    install_flowerbed_world,
)
from drift_with_me.flowerbed_visit import FlowerbedVisitMixin
from drift_with_me.hex_assets import SpriteAssetLibrary, load_runtime_sprite_library
from drift_with_me.input import DoubleTapMoveRecognizer, PointerInput, Rect
from drift_with_me.july_story import JulyStoryMixin
from drift_with_me.july_week1 import (
    TARGET_IDS as JULY_TARGETS,
)
from drift_with_me.july_week1 import (
    TASK_CASE as JULY_TASK_CASE,
)
from drift_with_me.july_week1 import (
    install_july_world,
)
from drift_with_me.july_week2 import JulyWeek2Mixin
from drift_with_me.july_week3 import JulyWeek3Mixin
from drift_with_me.july_week4 import JulyWeek4Mixin
from drift_with_me.language import LANGUAGES, LanguageStore
from drift_with_me.lifecycle import LifecycleMixin
from drift_with_me.map_objectives import MapObjectivesMixin
from drift_with_me.math3d import (
    AffineCameraState,
    AffineProjectionProfile,
    CameraState,
    Vec3,
    affine_camera_from_perspective,
    normalize2,
    screen_to_ground_affine,
    screen_to_ground_point,
)
from drift_with_me.model import GameModel, InputIntent, merge_intents
from drift_with_me.office import (
    CLASSIFICATION_ORDER,
    SUPERVISOR_NAME,
    CaseDefinition,
    CaseState,
    Classification,
    FieldResult,
    OfficePrototype,
    QuestionDefinition,
    supervisor_speaker_name,
)
from drift_with_me.office_header import OfficeHeaderMixin
from drift_with_me.pixel_font import draw_pixel_text, pixel_text_size
from drift_with_me.pointer_input import PointerInputMixin, PointerSnapshot
from drift_with_me.render import Renderer, jack_blink_closed, jack_idle_hover
from drift_with_me.save_state import ProgressStore, snapshot
from drift_with_me.swarm_app import SwarmAppMixin
from drift_with_me.ui_text import UITextRenderer, load_ui_text_renderer
from drift_with_me.ui_trace import UITraceMixin, trace_action
from drift_with_me.water_study_assets import (
    APPROVED_LOOK04_PLUS_SPARKLE_FPS,
    APPROVED_LOOK04_PLUS_SPARKLE_FRAME_COUNT,
    APPROVED_WATER_IDENTITY_LAYER_IDS,
    WATER_STUDY_PHASE_INITIAL_INDICES,
    WATER_STUDY_PHASE_STEP_FRAMES,
    WATER_STUDY_RUNTIME_LAYER_IDS,
    WaterStudyAssetCache,
    WaterStudyPlane,
    preload_water_study_cache,
    water_study_cache_loader,
)
from drift_with_me.water_study_layout import water_study_visible_chunks
from drift_with_me.week3 import KEY_ID, draw_week3_key, install_week3_world
from drift_with_me.week3 import LABELS as WEEK3_LABELS
from drift_with_me.week3 import TASK_CASE as WEEK3_TASK_CASE
from drift_with_me.week4 import (
    FLOWER_LABELS,
    FUJI_ID,
    NPC_SPEAKERS,
    install_week4_world,
)
from drift_with_me.week4 import (
    TARGET_IDS as W4_TARGETS,
)
from drift_with_me.week4 import (
    TASK_CASE as W4_TASK_CASE,
)
from drift_with_me.week_cycle import WeekTransition, WorkWeek, load_week_office
from drift_with_me.week_debug import WeekDebugMixin, debug_launch_requested
from drift_with_me.world import load_world_data
from drift_with_me.yumesaki_portraits import YUMESAKI_PORTRAITS, yumesaki_office_portrait


class AppScreen(Enum):
    START = auto()
    OFFICE = auto()
    PLAY = auto()
    PAUSE = auto()
    WATER_STUDY = auto()
    COLLECTION_ROOM = auto()
    CREDITS = auto()


@dataclass
class CombatCameraRestore:
    from_camera: CameraState
    elapsed_sec: float
    duration_sec: float


@dataclass(frozen=True)
class WaterStudyProfile:
    name: str
    layer_ids: tuple[str, ...]


@dataclass
class WaterMicroGlintFX:
    active: bool = False
    x: int = 0
    y: int = 0
    age_frames: int = 0
    life_frames: int = 0
    color: int = 5
    length_px: int = 1


@dataclass
class WaterSpecularFlashFX:
    active: bool = False
    x: int = 0
    y: int = 0
    age_frames: int = 0
    life_frames: int = 0
    style: str = "spark"
    size_px: int = 3


@dataclass
class WaterStudyJackFloat:
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    ax: float = 0.0
    ay: float = 0.0
    target_ax: float = 0.0
    target_ay: float = 0.0
    force_remaining_sec: float = 0.0
    accumulator_sec: float = 0.0
    rng_state: int = 0x4A41434B
    simulation_time_sec: float = 0.0
    submerge_px: float = 2.5
    submerge_v: float = 0.0
    bob_px: float = 0.0
    bob_v: float = 0.0
    sink_cooldown_frames: int = 0
    sink_peak_px: float = 2.5
    sink_count: int = 0
    last_sink_phase_checked: int = -1
    angle_deg: float = 0.0
    omega_deg_per_frame: float = 0.0
    direction_index: int = 0
    visual_angle_deg: float = 0.0
    wave_phase: int = 0
    wave_energy: float = 0.0


@dataclass
class OfficeDialoguePlayback:
    signature: tuple[str, tuple[tuple[str, str, str | None], ...], bool] | None = None
    pages: tuple[tuple[OfficeDialogueLine, ...], ...] = ()
    page_index: int = 0
    revealed_chars: float = 0.0
    jack_nod_page: int | None = None
    jack_nod_started_at: float | None = None


@dataclass(frozen=True)
class OfficeDialogueLine:
    text: str
    visitor: bool
    indent_px: int = 0
    speaker: str = ""
    visual_action: str | None = None
    voice_preset: str | None = None


@dataclass(frozen=True)
class OfficeWrappedTextLine:
    text: str
    indent_px: int = 0


WATER_STUDY_PROFILES: tuple[WaterStudyProfile, ...] = (
    WaterStudyProfile(
        "LOOK04_MICRO_GLINT",
        layer_ids=WATER_STUDY_RUNTIME_LAYER_IDS,
    ),
    WaterStudyProfile(
        "LOOK04_MICRO_GLINT",
        layer_ids=WATER_STUDY_RUNTIME_LAYER_IDS,
    ),
    WaterStudyProfile(
        "LOOK04_MICRO_GLINT",
        layer_ids=WATER_STUDY_RUNTIME_LAYER_IDS,
    ),
    WaterStudyProfile(
        "LOOK04_MICRO_GLINT",
        layer_ids=WATER_STUDY_RUNTIME_LAYER_IDS,
    ),
)

WATER_STUDY_LOGICAL_SIZE = (1024, 512)
WATER_STUDY_CHUNK_SIZE = 256
WATER_STUDY_LAYER_MOTION: dict[str, tuple[float, float, float, float, float, float]] = {
    "water_deep_plane_c": (0.28, 0.16, 0.35, 0.55, 0.38, 0.1),
    "water_mid_plane_c": (0.72, 0.48, 1.4, 1.35, 1.05, 1.0),
    "water_surface_plane_c": (0.94, 0.58, 1.2, 1.1, 0.9, 1.8),
    "water_surface_caustics_plane_c": (0.22, 0.14, 0.4, 0.34, 0.28, 2.6),
    "water_upper_lightnet_plane_c": (1.08, 1.85, 2.05, 1.55, 2.35, 3.4),
    "water_highlights_plane_c": (0.18, 0.1, 0.28, 0.24, 0.2, 4.1),
    "water_deep_plane_d": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_mid_plane_d": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_surface_plane_d": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_surface_caustics_plane_d": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_highlights_plane_d": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_deep_plane_e": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_mid_plane_e": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_surface_plane_e": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_surface_caustics_plane_e": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "water_highlights_plane_e": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
}
WATER_MICRO_GLINT_POOL_SIZE = 16
WATER_MICRO_GLINT_MIN_ACTIVE = 8
WATER_MICRO_GLINT_MAX_ACTIVE = 16
WATER_MICRO_GLINT_MIN_LIFE_FRAMES = 6
WATER_MICRO_GLINT_MAX_LIFE_FRAMES = 18
WATER_MICRO_GLINT_MIN_DISTANCE_PX = 12
WATER_SPECULAR_FLASH_INTERVAL_MIN_FRAMES = 96
WATER_SPECULAR_FLASH_INTERVAL_MAX_FRAMES = 210
WATER_SPECULAR_FLASH_MIN_LIFE_FRAMES = 10
WATER_SPECULAR_FLASH_MAX_LIFE_FRAMES = 22
WATER_STUDY_JACK_FIXED_DT = 1.0 / 60.0
WATER_STUDY_JACK_MAX_SPEED_PX_SEC = 12.0
WATER_STUDY_JACK_DAMPING_PER_FRAME = 0.994
WATER_STUDY_JACK_ACCEL_BLEND_PER_FRAME = 0.025
WATER_STUDY_JACK_EDGE_FORCE_PX_SEC2 = 22.0
WATER_STUDY_JACK_WAVE_ENERGY_PROFILE: tuple[float, ...] = (
    0.05,
    0.08,
    0.12,
    0.20,
    0.36,
    0.58,
    0.82,
    1.00,
    0.78,
    0.52,
    0.30,
    0.16,
    0.08,
    0.06,
    0.10,
    0.18,
    0.34,
    0.62,
    0.88,
    0.72,
    0.46,
    0.25,
    0.12,
    0.07,
)
WATER_STUDY_JACK_BASE_SUBMERGE_PX = 3.5
WATER_STUDY_JACK_MIN_SUBMERGE_PX = 0.0
WATER_STUDY_JACK_MAX_SUBMERGE_PX = 7.0
WATER_STUDY_JACK_SUBMERGE_SPRING = 0.045
WATER_STUDY_JACK_SUBMERGE_DAMPING = 0.90
WATER_STUDY_JACK_SINK_THRESHOLD = 0.65
WATER_STUDY_JACK_SINK_PROBABILITY = 0.32
WATER_STUDY_JACK_SINK_IMPULSE = 0.50
WATER_STUDY_JACK_MIN_SINK_COOLDOWN_FRAMES = 45
WATER_STUDY_JACK_MAX_SINK_COOLDOWN_FRAMES = 120
WATER_STUDY_JACK_TORQUE_GAIN = 1.8
WATER_STUDY_JACK_ANGULAR_DRAG = 0.991
WATER_STUDY_JACK_MAX_OMEGA_DEG_PER_FRAME = 0.50
WATER_STUDY_JACK_SINK_SPIN_DEG_PER_FRAME = 0.30
WATER_STUDY_JACK_DIRECTION_HYSTERESIS_DEG = 7.0
WATER_STUDY_JACK_DIRECTION_VIEWS = (
    "front",
    "front_right",
    "right",
    "back_right",
    "back",
    "back_left",
    "left",
    "front_left",
)
OFFICE_DIALOGUE_CHARS_PER_SEC = 72.0
OFFICE_SUPERVISOR_TEXT_COLOR = 10  # Same yellow as visitors; Jack remains white.
OFFICE_DIALOGUE_LINES_PER_PAGE = 5
OFFICE_LINE_START_PROHIBITED = "、。！？）"
OFFICE_QUESTION_NUMBERS = "①②③④⑤"
OFFICE_PORTRAIT_BLINK_HALF_FRAMES = 2
OFFICE_PORTRAIT_BLINK_CLOSED_FRAMES = 3
OFFICE_PORTRAIT_BLINK_DURATION_FRAMES = (
    OFFICE_PORTRAIT_BLINK_HALF_FRAMES * 2 + OFFICE_PORTRAIT_BLINK_CLOSED_FRAMES
)
OFFICE_PORTRAIT_BLINK_INTERVAL_FRAMES = (167, 251, 199, 307, 223)
OFFICE_PORTRAIT_BLINK_OVERLAY_IDS = {
    "succubus_green": {
        "half": "succubus_green_blink_half_overlay",
        "closed": "succubus_green_blink_overlay",
    },
    "tired_gray_oldman": {
        "half": "tired_gray_oldman_blink_half_overlay",
        "closed": "tired_gray_oldman_blink_overlay",
    },
    "nervous_elf_woodsman": {
        "half": "nervous_elf_woodsman_blink_half_overlay",
        "closed": "nervous_elf_woodsman_blink_overlay",
    },
    "smug_blond_hero": {
        "half": "smug_blond_hero_blink_half_overlay",
        "closed": "smug_blond_hero_blink_overlay",
    },
}
# Smile bases are closed-eyed; open/half overlays belong only to their smile expression.
OFFICE_PORTRAIT_SMILE_BLINK_OVERLAY_IDS = {
    "succubus_green": {
        "open": "succubus_green_smile_blink_open_overlay",
        "half": "succubus_green_smile_blink_half_overlay",
    },
    "tired_gray_oldman": {
        "open": "tired_gray_oldman_smile_blink_open_overlay",
        "half": "tired_gray_oldman_smile_blink_half_overlay",
    },
    "smug_blond_hero": {
        "open": "smug_blond_hero_smile_blink_open_overlay",
        "half": "smug_blond_hero_smile_blink_half_overlay",
    },
    "nervous_elf_woodsman": {
        "open": "nervous_elf_woodsman_smile_blink_open_overlay",
        "half": "nervous_elf_woodsman_smile_blink_half_overlay",
    },
}
OFFICE_PORTRAIT_SMILE_IDS = {
    "iwama_bust_normal": "iwama_bust_smug",
    "succubus_green": "succubus_green_smile",
    "tired_gray_oldman": "tired_gray_oldman_smile",
    "nervous_elf_woodsman": "nervous_elf_woodsman_smile",
    "smug_blond_hero": "smug_blond_hero_smile",
}
OFFICE_STATIC_PORTRAIT_IDS = frozenset(
    {
        # Detailed conversation assets share the existing portrait sizing/centering path.
        "w4_iwama_dialogue_normal",
        "w4_iwama_dialogue_smug",
        "w4_merrill_dialogue_normal",
        "w4_morris_dialogue_normal",
        "w4_ruby_dialogue_normal",
        "w4_ramel_dialogue_normal",
        "w4_ramel_dialogue_smile",
        "w4_hero_dialogue_normal",
        "w4_hero_dialogue_smile",
        "w4_mina_dialogue_normal",
        "w4_mina_dialogue_smile",
        "w4_grow_dialogue_normal",
        "w4_grow_dialogue_smile",
        "w4_takanashi_dialogue_normal",
        "w4_yoake_dialogue_normal",
        "w4_sagan_dialogue_normal",
        "w4_ura_dialogue_normal",
        "ura_matte",
        "takanashi_matte",
        "fuji_matte",
        "sagan_matte",
        "yoake_matte",
        "yumesaki_map_knees",
        "miyano_map_knees",
        "miyano_bust_normal",
        "morris_matte",
        "ruby_matte",
        "mizuno_matte",
        "merrill_matte",
    }
)
# Preserve original speaker/expression selection while sharing the detailed conversation art.
COUNTER_REFINED_PORTRAITS = {
    "iwama_bust_normal": "w4_iwama_dialogue_normal",
    "iwama_bust_smug": "w4_iwama_dialogue_smug",
    "merrill_matte": "w4_merrill_dialogue_normal",
    "morris_matte": "w4_morris_dialogue_normal",
    "ruby_matte": "w4_ruby_dialogue_normal",
    "nervous_elf_woodsman": "w4_ramel_dialogue_normal",
    "nervous_elf_woodsman_smile": "w4_ramel_dialogue_smile",
    "smug_blond_hero": "w4_hero_dialogue_normal",
    "smug_blond_hero_smile": "w4_hero_dialogue_smile",
    "succubus_green": "w4_mina_dialogue_normal",
    "succubus_green_smile": "w4_mina_dialogue_smile",
    "tired_gray_oldman": "w4_grow_dialogue_normal",
    "tired_gray_oldman_smile": "w4_grow_dialogue_smile",
    "takanashi_matte": "w4_takanashi_dialogue_normal",
    "yoake_matte": "w4_yoake_dialogue_normal",
    "sagan_matte": "w4_sagan_dialogue_normal",
    "ura_matte": "w4_ura_dialogue_normal",
} | {
    "fuji_matte": "refined_fuji_counter_normal",
    "miyano_bust_normal": "refined_miyano_counter_normal",
    "yumesaki_bust_normal": "refined_yumesaki_counter_normal",
    "yumesaki_bust_smile": "refined_yumesaki_counter_smile",
    "yumesaki_bust_worried": "refined_yumesaki_counter_worried",
    "yumesaki_bust_surprised": "refined_yumesaki_counter_surprised",
    "yumesaki_bust_thinking": "refined_yumesaki_counter_thinking",
}

FUSE_OFFICE_PORTRAIT_IDS = {
    "normal": "fuse_matte",
    "smile": "fuse_matte_smile",
    "care": "fuse_matte_care",
    "surprise": "fuse_matte_surprise",
    "thinking": "fuse_matte_thinking",
}
# Presentation metadata stays separate from dialogue/save data.
FUSE_OFFICE_EXPRESSIONS = {
    "傘探し係、ご指名だったわね。": "thinking",
    "ふふ。タコのお仕事、好評で何より。": "smile",
}
OFFICE_VISITOR_PORTRAIT_IDS = (
    frozenset(OFFICE_PORTRAIT_SMILE_IDS)
    | OFFICE_STATIC_PORTRAIT_IDS
    | frozenset(YUMESAKI_PORTRAITS.values())
    | {"fuse_matte"}
)
OFFICE_PORTRAIT_SMILE_STATES = frozenset(
    {
        CaseState.CLOSED_COUNTER,
        CaseState.REFERRED,
        CaseState.WAITING_DOCUMENTS,
        CaseState.FIELD_RETURNED,
        CaseState.RESOLVED,
    }
)
WATER_STUDY_LAYER_PALETTE_REMAPS: dict[str, tuple[tuple[int, int], ...]] = {
    # LOOK03 highlights should sit on top of fine water motion. The source planes
    # remain unchanged, but their broad bright cells are tempered at draw time.
    "water_surface_plane_c": ((6, 12), (12, 5)),
    "water_surface_caustics_plane_c": ((7, 12), (6, 12)),
    "water_upper_lightnet_plane_c": ((7, 12),),
}


class DriftWithMeApp(
    FieldDialogueMixin,
    OfficeHeaderMixin,
    PointerInputMixin,
    UITraceMixin,
    CollectibleMixin,
    LifecycleMixin,
    PatrolMixin,
    AugustMixin,
    SwarmAppMixin,
    FlowerbedVisitMixin,
    FlowerbedMixin,
    WeekDebugMixin,
    JulyStoryMixin,
    MapObjectivesMixin,
    JulyWeek2Mixin,
    JulyWeek3Mixin,
    JulyWeek4Mixin,
):
    def __init__(
        self,
        profile: str | None = None,
        headless: bool = False,
        smoke_frames: int | None = None,
        week_debug: bool | None = None,
        ui_trace: bool | None = None,
        swarm_field: bool = False,
    ) -> None:
        import pyxel

        self.pyxel = pyxel
        self.swarm_field_enabled = swarm_field
        self.swarm_test_field_active = False
        self.runtime = config.load_runtime_config(profile)
        self.world = load_world_data()
        self.model = GameModel(self.runtime.raw, self.world)
        self.office = OfficePrototype.load()
        self.work_week = WorkWeek()
        self.week_transition: WeekTransition | None = None
        self.week_input_wait_for_release = False
        self.week_office_history = {self.work_week: self.office}
        self.map_work_week = self.work_week
        self.field_transition: FieldTransition | None = None
        self.field_input_wait_for_release = False
        self.east_site_progress = EastSiteProgress()
        self.first_sight_seen = set()
        self.first_sight_queue = FirstSightQueue()
        self.first_sight_conversation = None
        debug_requested = debug_launch_requested() if week_debug is None else week_debug
        self.progress_store = ProgressStore(enabled=not headless)
        self.language_store = LanguageStore(enabled=not headless)
        self.display_language = self.language_store.load(
            str(self.runtime.raw.get("ui", {}).get("locale", "ja"))
        )
        self.saved_progress = None if debug_requested else self.progress_store.load()
        self.initialize_ui_trace(ui_trace)
        self.initialize_week_debug(debug_requested)
        self.session_started = False
        self.new_game_confirmation = False
        self.last_checkpoint = None
        self.field_conversation: FieldConversation | None = None
        self.office_focus = "questions"
        self.office_question_index = 0
        self.office_classification_index = 0
        self.field_dialogue_playback = None
        self.office_dialogue_playback = OfficeDialoguePlayback()
        self.office_consultation: OfficeDialoguePlayback | None = None
        self.office_answer_case_id: str | None = None
        self.office_answer_question_id: str | None = None
        self.audio = AudioEngine(self.runtime.raw)
        self._exploration_feedback = ExplorationFeedback()
        self.model.exploration_feedback = self.exploration_feedback
        self.effects = EffectSystem(self.runtime.raw)
        self.camera_controller = CameraController(
            self.runtime.raw,
            self.world,
            self.runtime.screen_width,
            self.runtime.screen_height,
            Vec3(self.model.player.x, 0.0, self.model.player.z),
        )
        self.model.snap_buddy(self.camera_controller.current)
        self.renderer: Renderer | None = None
        self.sprite_assets: SpriteAssetLibrary | None = None
        self.screen = AppScreen.START
        self.debug_enabled = False
        self.projection_mode = self.initial_projection_mode()
        self.affine_projection_profile = AffineProjectionProfile.from_config(self.runtime.raw)
        self.presentation_time = 0.0
        self.accumulator = 0.0
        self.hitstop_remaining = 0.0
        self._processed_hitstop_event_ids: set[int] = set()
        self.previous_time: float | None = None
        self.frame = 0
        self.smoke_frames = smoke_frames
        input_config = self.runtime.raw["input"]
        auto_move_config = self.runtime.raw.get("auto_move", {})
        ui_scale = self.runtime.screen_height / float(
            self.runtime.raw["display"]["reference_ui_height"]
        )
        drag_threshold_px = float(input_config["drag_threshold_ref_px"]) * ui_scale
        self.pointer = PointerInput(
            hold_sec=float(input_config["hold_sec"]),
            drag_threshold_px=drag_threshold_px,
            deadzone_px=float(input_config["stick_deadzone_ref_px"]) * ui_scale,
            radius_px=float(input_config["stick_radius_ref_px"]) * ui_scale,
        )
        self.double_tap_move = DoubleTapMoveRecognizer(
            short_tap_sec=float(auto_move_config.get("short_tap_sec", 0.18)),
            max_interval_sec=float(auto_move_config.get("max_interval_sec", 0.3)),
            max_distance_px=float(auto_move_config.get("max_distance_ref_px", 20.0)) * ui_scale,
            drag_threshold_px=drag_threshold_px,
        )
        self.pending_action_pressed = False
        self.pending_interact_pressed = False
        self.pending_auto_move_goal: tuple[float, float] | None = None
        self.pending_cancel_auto_move = False
        self.last_denied_reason = ""
        self.last_denied_remaining = 0.0
        self.location_label_remaining = 0.0
        self.pointer_snapshot = PointerSnapshot(False, False, 0.0, 0.0)
        self.browser_pointer_sequence_seen = 0
        # The player launch click must not also activate a title button after reload.
        self.read_browser_pointer_snapshot()
        self.last_combat_scene_camera: CameraState | None = None
        self.combat_camera_restore: CombatCameraRestore | None = None
        self.combat_camera_snapshot_zoom: float | None = None
        self.water_study_clock = 0.0
        self.water_study_profile_index = 0
        self.water_study_last_draw_ms = 0.0
        self.water_study_last_layer_count = 0
        self.water_study_last_wrap_calls = 0
        self.water_study_open_latency_ms = 0.0
        self.water_study_asset_cache: WaterStudyAssetCache | None = None
        self.water_study_planes: dict[str, WaterStudyPlane] = {}
        self.water_study_phase_planes: dict[str, tuple[WaterStudyPlane, ...]] = {}
        self.water_micro_glint_frame = 0
        self.water_micro_glint_spawn_cursor = 0
        self.water_micro_glint_last_spawn: tuple[int, int] | None = None
        self.water_micro_glints = [WaterMicroGlintFX() for _ in range(WATER_MICRO_GLINT_POOL_SIZE)]
        self.water_specular_flash = WaterSpecularFlashFX()
        self.water_specular_flash_frame = 0
        self.water_specular_flash_next_spawn_frame = 90
        self.water_specular_flash_rng_state = 0x4C454E53
        self.water_study_jack_float = self.new_water_study_jack_float()

        pyxel.init(
            self.runtime.screen_width,
            self.runtime.screen_height,
            title=config.APP_TITLE,
            fps=self.runtime.target_fps,
            quit_key=pyxel.KEY_NONE,
            display_scale=self.runtime.desktop_scale,
            headless=headless,
            capture_sec=20 if swarm_field else 10,
        )
        self._pyxel_input_ready = True
        pyxel.mouse(True)
        self.ui_text = load_ui_text_renderer(pyxel, self.runtime, self.display_language)
        self.sprite_assets = load_runtime_sprite_library(pyxel, self.runtime.raw)
        for error in self.sprite_assets.errors:
            print(f"asset_error: {error}")
        self.audio.setup(pyxel)
        self.renderer = Renderer(pyxel, self.sprite_assets)
        self.renderer.display_text = self.display_text
        self.renderer.wide_grass_lod = True
        pyxel.run(self.update, self.draw)

    def camera(self) -> CameraState:
        return self.camera_controller.current

    def selection_camera(self, camera=None):
        """Visibility-only camera: normal affine actions, HUD and scene agree.

        Simulation/buddy axes keep their model camera; combat retains its authored
        camera path. HOST/UI coordinates and world interaction distances are unchanged.
        """
        camera = self.camera() if camera is None else camera
        if getattr(self, "projection_mode", None) == "affine" and self.model.combat_session is None:
            return self.scene_camera(camera)
        return camera

    def camera_stop_eligible(self) -> bool:
        from drift_with_me.screen_flow import resolve_state

        state = resolve_state(self)
        return (
            self.projection_mode == "affine"
            and state.screen == "PLAY"
            and state.modal is None
            and state.transition is None
            and not self.model.world_paused
            and self.model.combat_session is None
            and self.combat_camera_restore is None
            and not any(
                getattr(self, name, None)
                for name in (
                    "field_conversation",
                    "first_sight_conversation",
                    "patrol_dialogue",
                    "august_sighting_dialogue",
                    "august_crossing",
                )
            )
            and not getattr(self.model, "august_sighting_view", None)
        )

    def update_camera_controller(self, elapsed: float) -> CameraState:
        self.camera_controller.stop_settle_mode = (
            getattr(self, "prototype_camera_stop_mode", "finite")
            if self.camera_stop_eligible()
            else "off"
        )
        lookahead_x, lookahead_z = self.camera_lookahead_direction()
        return self.camera_controller.update(
            elapsed,
            self.model.player.x,
            self.model.player.z,
            lookahead_x,
            lookahead_z,
        )

    def camera_lookahead_direction(self) -> tuple[float | None, float | None]:
        if (
            self.camera_controller.focus is not None
            or self.camera_controller.sequence is not None
            or self.camera_controller.active_zone_id is not None
        ):
            return None, None

        min_length = float(self.runtime.raw["camera"].get("lookahead_min_direction", 0.05))
        for target_x, target_z in self.model.auto_move_path:
            dx = target_x - self.model.player.x
            dz = target_z - self.model.player.z
            if math.hypot(dx, dz) > min_length:
                return dx, dz

        dx = self.model.player.last_move_x
        dz = self.model.player.last_move_z
        if math.hypot(dx, dz) > min_length:
            return dx, dz
        return None, None

    def initial_projection_mode(self) -> str:
        mode = str(self.runtime.raw.get("projection", {}).get("mode", "perspective"))
        return mode if mode in {"perspective", "affine"} else "perspective"

    def handle_projection_mode_shortcut(self) -> None:
        toggle_key = getattr(self.pyxel, "KEY_V", None)
        if toggle_key is None or not self.pyxel.btnp(toggle_key):
            return
        self.projection_mode = "affine" if self.projection_mode == "perspective" else "perspective"

    @property
    def exploration_feedback(self):
        feedback = getattr(self, "_exploration_feedback", None)
        if feedback is None:
            feedback = self._exploration_feedback = ExplorationFeedback()
        if not hasattr(self, "model"):
            return feedback
        if getattr(self, "_feedback_model", None) is not self.model:
            feedback.reset()
            self._feedback_model = self.model
            if hasattr(getattr(self, "audio", None), "reset_event_history"):
                self.audio.reset_event_history()
        self.model.exploration_feedback = feedback
        return feedback

    def update(self) -> None:
        self.ui_trace_begin_frame()
        feedback_time = getattr(self, "presentation_time", 0.0)
        try:
            self.update_game_frame()
        finally:
            if hasattr(self, "projection_mode") and not (
                self.camera_stop_eligible() and wind_life.normal_context(self)
            ):
                renderer = getattr(self, "renderer", None)
                if renderer is not None:
                    renderer.pixel_stability_context = False
                    renderer._pixel_stability_active = False
                    if hasattr(renderer, "_stable_nearest"):
                        renderer._stable_nearest.reset()
                    renderer._pixel_previous_mode = "BASE"
            if hasattr(self, "projection_mode") and not self.camera_stop_eligible():
                self.camera_controller.stop_settle = None
            elapsed = getattr(self, "presentation_time", 0.0) - feedback_time
            if elapsed > 0 and self.screen == AppScreen.PLAY:
                self.exploration_feedback.update(
                    elapsed,
                    self.model,
                    self.scene_camera(self.camera())
                    if hasattr(self, "projection_mode")
                    else self.camera(),
                    active=not self.model.world_paused,
                )
                contacts_active = (
                    not self.model.world_paused
                    and self.model.combat_session is None
                    and getattr(self, "hitstop_remaining", 0.0) <= 0
                    and not any(
                        getattr(self, name, None)
                        for name in (
                            "field_conversation",
                            "first_sight_conversation",
                            "patrol_dialogue",
                            "field_transition",
                            "week_transition",
                            "combat_camera_restore",
                            "august_crossing",
                            "august_sighting_dialogue",
                        )
                    )
                )
                motion_active = (
                    contacts_active
                    and getattr(self.camera_controller, "base_blend", None) is None
                    and getattr(self.camera_controller, "mode_name", "FOLLOW") == "FOLLOW"
                )
                motion = self.exploration_feedback.motion
                motion.update(
                    elapsed,
                    self.model,
                    self.scene_camera(self.camera())
                    if hasattr(self, "projection_mode")
                    else self.camera(),
                    self.effects,
                    active=motion_active,
                    contacts_active=contacts_active,
                )
                motion.consume_contact()
            if elapsed > 0 and self.screen != AppScreen.PLAY:
                self.exploration_feedback.reset()
            if hasattr(getattr(self, "audio", None), "update_music"):
                self.audio.update_music(self, elapsed)
            self.ui_trace_end_frame()

    def update_game_frame(self) -> None:
        if self.lifecycle_update_blocked():
            return
        pyxel = self.pyxel
        elapsed = self.consume_elapsed()
        self.frame += 1
        self.pointer_snapshot = self.read_pointer_snapshot()
        if (
            self.screen in (AppScreen.START, AppScreen.PAUSE, AppScreen.WATER_STUDY)
            and self.handle_language_pointer_controls()
        ):
            return
        if self.screen == AppScreen.PLAY and counter_guide.wait_for_action(self):
            return
        self.presentation_time += elapsed
        self.sync_office_save_notice()
        from drift_with_me.screen_flow import dispatch_early

        if self.update_field_dialogue_playback(elapsed):
            return
        if dispatch_early(self, elapsed):
            return
        if self.screen in (AppScreen.START, AppScreen.PLAY):
            self.prepare_water_study_assets()
        if self.update_field_transition(elapsed):
            return
        if self.update_week_transition(elapsed):
            return
        self.update_denied_feedback(elapsed)
        self.update_location_label(elapsed)
        if self.screen == AppScreen.PLAY:
            self.update_combat_camera_restore(elapsed)

        f1_key = getattr(pyxel, "KEY_F1", None)
        if f1_key is not None and pyxel.btnp(f1_key):
            self.debug_enabled = not self.debug_enabled
        self.handle_projection_mode_shortcut()
        if self.handle_water_study_shortcut():
            if self.smoke_frames is not None and self.frame >= self.smoke_frames:
                pyxel.quit()
            return
        if pyxel.btnp(pyxel.KEY_M):
            self.audio.toggle_mute()

        if self.screen == AppScreen.PLAY and self.update_flowerbed_entry():
            return
        if self.screen == AppScreen.PLAY and self.update_map_objectives():
            return
        if self.screen == AppScreen.PLAY and self.update_july_story(elapsed):
            return
        if self.screen == AppScreen.PLAY and self.update_first_sight(elapsed):
            return
        if self.screen == AppScreen.START:
            self.update_start_screen()
        elif self.screen == AppScreen.OFFICE:
            self.update_office_screen(elapsed)
        elif self.screen == AppScreen.PAUSE:
            self.update_pause_screen()
        elif self.screen == AppScreen.WATER_STUDY:
            self.update_water_study_screen(elapsed)
        else:
            self.update_play_screen(elapsed)

        self.checkpoint_progress()
        if self.smoke_frames is not None and self.frame >= self.smoke_frames:
            pyxel.quit()

    def checkpoint_progress(self) -> bool:
        if getattr(self, "week_debug_active", False):
            return False
        store = getattr(self, "progress_store", None)
        if (
            store is None
            or not getattr(self, "session_started", False)
            or self.screen == AppScreen.START
            or self.field_transition is not None
            or self.week_transition is not None
            or (
                self.model.world_paused
                and not (
                    self.work_week in {WorkWeek(6, 3), WorkWeek(6, 4), WorkWeek(7, 1)}
                    and self.model.interaction is not None
                    and self.model.interaction.kind == "inspect"
                )
            )
            or self.model.combat_session is not None
            or (
                getattr(self.model, "swarm_field", None) is not None
                and self.model.swarm_field.battle is not None
            )
            or getattr(self, "first_sight_conversation", None) is not None
        ):
            return False
        if getattr(self, "august_sync_failed", False) or getattr(self, "sighting_retry_site", None):
            return False
        self.sync_july_progress()
        data = snapshot(self)
        if data == self.last_checkpoint:
            return False
        if not store.write(data):
            return False
        self.last_checkpoint = data
        return True

    def consume_elapsed(self) -> float:
        now = time.monotonic()
        if self.previous_time is None:
            self.previous_time = now
            return self.runtime.fixed_dt
        elapsed = now - self.previous_time
        self.previous_time = now
        max_elapsed = float(self.runtime.raw["simulation"]["max_elapsed_sec"])
        if elapsed > max_elapsed:
            self.model.debug.discarded_elapsed_count += 1
            return max_elapsed
        return max(0.0, elapsed)

    def continue_button_rect(self) -> Rect:
        return self.office_rect(156, 82, 200, 23)

    def new_game_button_rect(self) -> Rect:
        return self.office_rect(156, 110, 200, 23)

    def language_button_rects(self) -> tuple[tuple[str, Rect], ...]:
        if self.screen == AppScreen.START:
            return (
                ("ja", self.office_rect(154, 214, 100, 20)),
                ("en", self.office_rect(258, 214, 100, 20)),
            )
        if self.screen == AppScreen.WATER_STUDY and not self.water_settings_visible():
            close = self.water_study_close_rect()
            # Keep the central PAUSE title and drifting Jack unobstructed.
            width = 92.0 if self.runtime.profile.name == "high" else 80.0
            return (
                ("ja", Rect(8.0, close.y, width, close.height)),
                ("en", Rect(12.0 + width, close.y, width, close.height)),
            )
        panel = self.pause_panel_rect()
        gap = 4.0
        y = panel.y + panel.height + gap
        h = min(26.0, self.runtime.screen_height - y - 3)
        w = min(108.0, panel.width / 2 - 6)
        center = panel.x + panel.width / 2
        return (("ja", Rect(center - w - 2, y, w, h)), ("en", Rect(center + 2, y, w, h)))

    def choose_language(self, language: str) -> bool:
        if language not in LANGUAGES:
            return False
        if language == getattr(self, "display_language", "ja"):
            return True
        self.display_language = language
        self.office_answer_display_page = 0
        self.ui_renderer.resources.locale = language
        store = getattr(self, "language_store", None)
        if store is not None:
            self.language_saved = store.choose(language)
        return True

    def handle_language_pointer_controls(self) -> bool:
        # One accepted menu action; no input leaks to start/resume/reset.
        if self.screen not in (AppScreen.START, AppScreen.PAUSE, AppScreen.WATER_STUDY):
            return False
        for locale, rect in self.language_button_rects():
            if self.mouse_pressed_in(rect):
                self.choose_language(locale)
                return True
        return False

    def draw_language_buttons(self) -> None:
        selected = getattr(self, "display_language", "ja")
        for locale, rect in self.language_button_rects():
            self.draw_office_button(
                rect,
                "日本語" if locale == "ja" else "English",
                10 if locale == selected else 5,
                text_color=0 if locale == selected else 7,
                translate=False,
            )

    def update_start_screen(self) -> None:
        if self.handle_language_pointer_controls():
            return
        if self.new_game_confirmation:
            if self.key_pressed("KEY_ESCAPE", "KEY_X") or self.mouse_pressed_in(
                self.new_game_button_rect()
            ):
                self.new_game_confirmation = False
            elif self.key_pressed("KEY_RETURN", "KEY_Z") or self.mouse_pressed_in(
                self.continue_button_rect()
            ):
                self.start_game(new_game=True)
            return
        if self.saved_progress is not None and (
            self.key_pressed("KEY_RETURN", "KEY_Z")
            or self.mouse_pressed_in(self.continue_button_rect())
        ):
            self.start_game()
            return
        if self.mouse_pressed_in(self.new_game_button_rect()) or (
            self.saved_progress is None and self.key_pressed("KEY_RETURN")
        ):
            # Broken or unsupported records are preserved until explicit consent too.
            if self.saved_progress is not None or self.progress_store.has_record:
                self.new_game_confirmation = True
            else:
                self.start_game(new_game=True)
            return
        if self.mouse_pressed_in(self.sound_button_rect()):
            self.audio.toggle_mute()

    def start_game(self, *, new_game: bool = False) -> None:
        if hasattr(getattr(self, "audio", None), "reset_event_history"):
            self.audio.reset_event_history()
        self.august_crossing = None
        self.sighting_retry_site = None
        self.sighting_skip_site = None
        self.august_sync_failed = False
        self.august_sighting_wait_release = True
        if getattr(self, "ring_preview", None) is not None:
            self.restore_ring_grid_palette()
        self.ring_preview = None
        self.story_ring_active = False
        self.flowerbed_dialogue = None
        self.flowerbed_visit_editing = False
        self.flowerbed_editor = None
        self.model.flowerbed_draft = None
        self.flowerbed_input_wait_release = False
        self.map_objective_open = False
        if getattr(self, "saved_progress", None) is not None and not new_game:
            week, offices, sites, seen, resources, defeated = self.saved_progress
            self.work_week = self.map_work_week = week
            self.week_office_history = offices
            self.office = offices[week]
            self.east_site_progress = sites
            self.first_sight_seen = seen
            self.field_transition = self.week_transition = self.field_conversation = None
            install_week3_world(self, enabled=self.work_week == WorkWeek(6, 3))
            install_week4_world(self, enabled=self.work_week == WorkWeek(6, 4))
            self.model.reset_scene()
            if hasattr(self.audio, "reset_event_history"):
                self.audio.reset_event_history()
            self.model.water = resources["water"]
            self.model.energy = resources["energy"]
            for enemy in self.model.enemies:
                if enemy.id in defeated:
                    enemy.state = "DEFEATED"
            self.camera_controller.reset(Vec3(self.model.player.x, 0.0, self.model.player.z))
        elif new_game:
            from drift_with_me.july_combat import clear_july_enemies

            clear_july_enemies(self.model)
            self.progress_store.authorize_new_game()
            self.office = OfficePrototype.load()
            self.work_week = self.map_work_week = WorkWeek()
            self.week_office_history = {self.work_week: self.office}
            self.east_site_progress = EastSiteProgress()
            self.first_sight_seen = set()
            self.saved_progress = None
            install_week3_world(self, enabled=False)
            install_week4_world(self, enabled=False)
            self.model.reset_scene()
            if hasattr(self.audio, "reset_event_history"):
                self.audio.reset_event_history()
            self.field_transition = self.week_transition = self.field_conversation = None
        install_july_world(self, enabled=self.july_active(), combat=self.july_active())
        install_flowerbed_world(self)
        self.july_wait_release = True
        self.july_fade_elapsed = 0.0
        self.first_sight_queue = FirstSightQueue()
        self.first_sight_conversation = None
        self.session_started = True
        self.new_game_confirmation = False
        self.last_checkpoint = None
        self.field_dialogue_playback = None
        self.office_dialogue_playback = OfficeDialoguePlayback()
        self.office_answer_case_id = self.office_answer_question_id = None
        self.end_office_consultation()
        self.pointer.cancel()
        self.cancel_double_tap_move_gesture()
        self.model.cancel_auto_move()
        self.previous_time = None
        self.accumulator = 0.0
        self.hitstop_remaining = 0.0
        self.pending_auto_move_goal = None
        self.pending_cancel_auto_move = False
        self.last_combat_scene_camera = None
        self.combat_camera_restore = None
        self.screen = (
            AppScreen.PLAY
            if getattr(self, "work_week", WorkWeek()) == WorkWeek(7, 2)
            else AppScreen.OFFICE
        )
        if getattr(self, "work_week", WorkWeek()) == WorkWeek(7, 2) and (
            not self.week2_active() or self.office.week2_progress.phase == "field"
        ):
            self.model.player.x, self.model.player.z = 184, 424
            self.model.player.last_move_x, self.model.player.last_move_z = 0, -1
            self.camera_controller.reset(Vec3(184, 0, 424))
            self.model.snap_buddy(self.camera())
            self.resume_flowerbed_visit()
        elif self.week2_active():
            self.screen = AppScreen.OFFICE
        self.week2_dialogue = None
        self.week2_wait_release = False
        self.week4_dialogue = None
        self.week4_wait_release = False
        self.week3_error = self.week4_error = ""
        self.week3_dialogue = None
        self.week3_wait_release = False
        self.week3_scene_elapsed = 0.0
        if self.week3_active():
            self.screen = (
                AppScreen.PLAY if self.office.week3_progress.phase == "field" else AppScreen.OFFICE
            )
            if self.screen == AppScreen.PLAY:
                self.model.player.x, self.model.player.z = 330, 424
                self.camera_controller.reset(Vec3(330, 0, 424))
                self.model.snap_buddy(self.camera())

        if self.august_active():
            self.screen = (
                AppScreen.PLAY if self.office.august_progress.phase == "field" else AppScreen.OFFICE
            )
        if self.week4_active():
            self.screen = (
                AppScreen.PLAY if self.office.week4_progress.phase == "field" else AppScreen.OFFICE
            )

        self.install_patrol()
        self.install_collectibles()
        self.collection_announced = owned_collectibles(self)
        self.collection_notice = None
        self.resume_august_sighting()
        self.sync_august_sighting_lock()

    def update_office_shared_controls(self, elapsed: float) -> bool:
        from drift_with_me.screen_flow import office_toolbar_visible

        if not office_toolbar_visible(self) or self.office_story_report_active():
            return False
        if getattr(self, "office_consultation", None) is not None:
            self.clear_world_input_latches()
            self.update_office_dialogue_playback(elapsed)
            if self.key_pressed("KEY_ESCAPE", "KEY_X") or self.mouse_pressed_in(
                self.office_consultation_button_rect()
            ):
                self.end_office_consultation()
            elif self.key_pressed("KEY_RETURN", "KEY_Z") or self.mouse_pressed_in(
                self.office_dialog_rect()
            ):
                self.advance_office_dialogue_page()
            return True
        if self.office_consultation_available() and self.mouse_pressed_in(
            self.office_consultation_button_rect()
        ):
            self.clear_world_input_latches()
            self.begin_office_consultation()
            return True
        return False

    def update_office_screen(self, elapsed: float) -> None:
        if self.update_office_shared_controls(elapsed):
            return
        if self.week2_active() and self.office.week2_progress.phase == "done":
            if self.can_begin_next_week() and (
                self.mouse_pressed_in(self.office_next_week_rect())
                or self.key_pressed("KEY_RETURN", "KEY_Z")
            ):
                self.begin_next_week()
            return
        self.clear_world_input_latches()
        if self.mouse_pressed_in(self.office_field_debug_rect()):
            self.activate_office_field_debug()
            return
        session = self.office.current_session
        case = self.office.current_case
        if session is None or case is None:
            if self.mouse_pressed_in(self.office_next_week_rect()):
                self.begin_next_week()
                return
            if self.key_pressed("KEY_RETURN", "KEY_Z") or self.mouse_pressed_in(
                self.office_footer_action_rect()
            ):
                self.enter_exploration_from_office()
            return

        self.update_office_dialogue_playback(elapsed)
        if not getattr(self.office, "requires_classification", True):
            if not self.office_dialogue_requires_advance():
                self.office.complete_pending_question()
            self.office_focus = "questions"
        confirm_pressed = self.key_pressed("KEY_RETURN", "KEY_Z")
        if self.mouse_pressed_in(self.office_dialog_rect()):
            self.advance_office_dialogue_page()
            return
        if confirm_pressed and self.office_dialogue_requires_advance():
            self.advance_office_dialogue_page()
            return
        if self.office_dialogue_requires_advance():
            return

        if (
            self.mouse_pressed_in(self.office_answer_footer_rect())
            and self.cycle_office_answer_reference()
        ):
            return

        if session.state in {
            CaseState.CLOSED_COUNTER,
            CaseState.REFERRED,
            CaseState.WAITING_DOCUMENTS,
            CaseState.FIELD_CHECK_REQUIRED,
            CaseState.FIELD_ACTIVE,
            CaseState.FIELD_RETURNED,
        }:
            if confirm_pressed or self.mouse_pressed_in(self.office_footer_action_rect()):
                self.activate_office_footer_action()
            return

        if self.key_pressed("KEY_LEFT", "KEY_A"):
            self.office_focus = "questions"
        elif self.key_pressed("KEY_RIGHT", "KEY_D") and self.office_classification_choices():
            self.office_focus = "classifications"

        visible_question_count = self.office_visible_question_count()
        direction = int(self.key_pressed("KEY_DOWN", "KEY_S")) - int(
            self.key_pressed("KEY_UP", "KEY_W")
        )
        if direction:
            if self.office_focus == "questions":
                if visible_question_count:
                    self.office_question_index = (
                        self.office_question_index + direction
                    ) % visible_question_count
            else:
                count = len(CLASSIFICATION_ORDER)
                self.office_classification_index = (
                    self.office_classification_index + direction
                ) % count

        if self.key_pressed("KEY_ESCAPE", "KEY_X"):
            self.office_focus = "questions"

        if confirm_pressed:
            if self.office_focus == "questions":
                if visible_question_count:
                    question = case.questions[self.office_question_index % visible_question_count]
                    self.ask_or_select_office_question(question)
            else:
                classification = CLASSIFICATION_ORDER[
                    self.office_classification_index % len(CLASSIFICATION_ORDER)
                ]
                self.classify_office_case(classification)
            return

        for index, question in enumerate(case.questions[:visible_question_count]):
            rect = self.office_question_rect(index, len(case.questions))
            if (
                self.mouse_pressed_in(rect)
                and self.pointer_snapshot.x < rect.x + rect.width
                and self.pointer_snapshot.y < rect.y + rect.height
            ):
                self.office_focus = "questions"
                self.office_question_index = index
                self.ask_or_select_office_question(question)
                return
        for index, classification in enumerate(self.office_classification_choices()):
            if self.mouse_pressed_in(self.office_classification_rect(index)):
                self.office_focus = "classifications"
                self.office_classification_index = index
                self.classify_office_case(classification)
                return

    def office_classification_choices(self):
        return CLASSIFICATION_ORDER if getattr(self.office, "requires_classification", True) else ()

    def office_visible_question_count(self) -> int:
        if getattr(self, "office_consultation", None) is not None:
            return self.office_consultation_visible_questions
        case = self.office.current_case
        session = self.office.current_session
        if case is None or session is None:
            return 0
        visible_count = len(session.asked_question_ids)
        if session.pending_question_id is not None or not self.office_dialogue_requires_advance():
            visible_count += 1
        return min(len(case.questions), visible_count)

    @trace_action("question")
    def ask_or_select_office_question(self, question: QuestionDefinition) -> bool:
        session = self.office.current_session
        if session is None:
            return False
        if question.question_id in session.asked_question_ids:
            accepted = self.select_office_answer_reference(question.question_id)
        else:
            accepted = self.office.ask_question(question.question_id)
            cue = (session.case_id, question.question_id)
            if accepted and cue in office_jack_nod.QUESTION_TURNS:
                self.arm_office_jack_nod()
        feedback = getattr(getattr(self, "audio", None), "play_office_feedback", None)
        if accepted and feedback is not None:
            feedback("question")
        return accepted

    def classify_office_case(self, classification: Classification) -> bool:
        self.office.last_classification_result = None
        case = self.office.current_case
        session = self.office.current_session
        cues = office_jack_nod.SCRIPT_TURNS.get(case.case_id, ()) if case else ()
        unseen_cues = set(cues) - session.completed_dialogue_turn_ids if session else set()
        accepted = self.office.classify(classification)
        if accepted and session and unseen_cues & session.completed_dialogue_turn_ids:
            self.arm_office_jack_nod()
        verdict = self.office.last_classification_result
        feedback = getattr(getattr(self, "audio", None), "play_office_feedback", None)
        if verdict is not None and feedback is not None:
            feedback("correct" if verdict else "incorrect")
        return accepted

    def sync_office_answer_reference(self) -> str | None:
        if getattr(self, "office_consultation", None) is not None:
            return getattr(self, "office_answer_question_id", None)
        case = self.office.current_case
        session = self.office.current_session
        if case is None or session is None:
            self.office_answer_case_id = None
            self.office_answer_question_id = None
            return None
        if getattr(self, "office_answer_case_id", None) != case.case_id:
            self.office_answer_case_id = case.case_id
            self.office_answer_question_id = None
        selected = getattr(self, "office_answer_question_id", None)
        if selected not in session.asked_question_ids:
            self.office_answer_question_id = None
        return self.office_answer_question_id

    def select_office_answer_reference(self, question_id: str) -> bool:
        case = self.office.current_case
        session = self.office.current_session
        if case is None or session is None or question_id not in session.asked_question_ids:
            return False
        if not any(question.question_id == question_id for question in case.questions):
            return False
        self.office_answer_case_id = case.case_id
        self.office_answer_question_id = question_id
        self.office_answer_display_page = 0
        return True

    def cycle_office_answer_reference(self) -> bool:
        case = self.office.current_case
        session = self.office.current_session
        if case is None or session is None:
            return False
        answered = tuple(
            question.question_id
            for question in case.questions
            if question.question_id in session.asked_question_ids
        )
        if not answered:
            return False
        selected = self.sync_office_answer_reference()
        if selected in answered:
            current = self.selected_office_answer()
            if current is not None:
                pages, _style, _marker = self.office_answer_display_pages(*current)
                index = getattr(self, "office_answer_display_page", 0)
                if index + 1 < len(pages):
                    self.office_answer_display_page = index + 1
                    return True
        self.office_answer_display_page = 0
        next_index = (
            0 if selected not in answered else (answered.index(selected) + 1) % len(answered)
        )
        return self.select_office_answer_reference(answered[next_index])

    def selected_office_answer(self) -> tuple[int, QuestionDefinition] | None:
        case = self.office.current_case
        selected = self.sync_office_answer_reference()
        if case is None or selected is None or self.office_dialogue_requires_advance():
            return None
        for index, question in enumerate(case.questions):
            if question.question_id == selected:
                return (index, question)
        return None

    def current_office_dialogue_playback(self) -> OfficeDialoguePlayback:
        playback = getattr(self, "office_dialogue_playback", None)
        if playback is None:
            playback = OfficeDialoguePlayback()
            self.office_dialogue_playback = playback
        return playback

    def sync_office_dialogue_playback(self) -> OfficeDialoguePlayback:
        consultation = getattr(self, "office_consultation", None)
        if consultation is not None:
            return consultation
        playback = self.current_office_dialogue_playback()
        case = self.office.current_case
        session = self.office.current_session
        if case is None or session is None:
            playback.signature = None
            playback.pages = ()
            playback.page_index = 0
            playback.revealed_chars = 0.0
            playback.jack_nod_page = None
            playback.jack_nod_started_at = None
            return playback

        reporting = self.office_story_report_active()
        if reporting:
            lines, index = self.office_story_report()
            speaker, text = lines[index]
            recent = ((speaker, text, None),)
        else:
            active_lines = self.office.active_dialogue_lines()
            recent = tuple(
                (supervisor_speaker_name(line.speaker), line.text, line.visual_action)
                for line in active_lines
            )
        signature = (case.case_id, recent, reporting)
        if getattr(self, "display_language", "ja") != "ja":
            signature += (self.display_language,)
        if playback.signature == signature:
            return playback

        content_rect = self.office_dialogue_content_rect()
        style_name = "office_japanese"
        pages: list[tuple[OfficeDialogueLine, ...]] = []
        for speaker, text, visual_action in recent:
            wrapped_lines = tuple(
                OfficeDialogueLine(
                    text=line.text,
                    visitor=not reporting and speaker == case.visitor.name,
                    indent_px=line.indent_px,
                    speaker=speaker,
                    visual_action=visual_action,
                    voice_preset=voice_for_speaker(speaker),
                )
                for line in self.wrap_office_hanging_text(
                    f"{self.display_text(speaker)}: {self.display_text(text)}",
                    max(1, int(content_rect.width)),
                    style_name,
                )
            )
            pages.extend(
                tuple(wrapped_lines[index : index + OFFICE_DIALOGUE_LINES_PER_PAGE])
                for index in range(0, len(wrapped_lines), OFFICE_DIALOGUE_LINES_PER_PAGE)
            )
        playback.signature = signature
        playback.pages = tuple(pages)
        playback.page_index = 0
        playback.revealed_chars = 0.0
        playback.jack_nod_page = None
        playback.jack_nod_started_at = None
        return playback

    def begin_office_consultation(self) -> bool:
        if getattr(self, "office_consultation", None) is not None:
            return False
        if self.office_dialogue_requires_advance():
            return False
        if self.week4_follow_available():
            return self.begin_week4_follow()
        advice = self.office.supervisor_advice()
        if advice is None:
            return False
        self.office_consultation_visible_questions = self.office_visible_question_count()
        content = self.office_dialogue_content_rect()
        lines = tuple(
            OfficeDialogueLine(line.text, False, line.indent_px, speaker=SUPERVISOR_NAME)
            for line in self.wrap_office_hanging_text(
                f"{self.display_text(SUPERVISOR_NAME)}: {self.display_text(advice)}",
                int(content.width),
                "office_japanese",
            )
        )
        self.office_consultation_started_at = float(getattr(self, "presentation_time", 0.0))
        self.office_consultation = OfficeDialoguePlayback(
            pages=tuple(
                lines[i : i + OFFICE_DIALOGUE_LINES_PER_PAGE]
                for i in range(0, len(lines), OFFICE_DIALOGUE_LINES_PER_PAGE)
            )
        )
        return True

    def office_supervisor_blink_frame(self) -> str:
        if getattr(self, "office_consultation", None) is None:
            return "normal"
        timing = getattr(self, "_office_supervisor_blink", None)
        if timing is None:
            timing = config.load_data_json("office_supervisor_blink.json")
            self._office_supervisor_blink = timing
        elapsed = max(
            0.0,
            float(getattr(self, "presentation_time", 0.0)) - self.office_consultation_started_at,
        )
        phase_ms = (round(elapsed * 1_000_000) / 1000) % sum(timing["durations_ms"])
        for state_index, duration in zip(timing["sequence"], timing["durations_ms"], strict=True):
            if phase_ms < duration:
                return str(timing["states"][state_index])
            phase_ms -= duration
        return "normal"

    def end_office_consultation(self) -> None:
        if (
            self.week4_active()
            and self.office.week4_progress.follow_index is not None
            and getattr(self, "office_consultation", None) is not None
        ):
            self.advance_week4_follow(close=True)
            return
        self.office_consultation = None

    def wrap_english_display(
        self, text: str, width: int, style: str, indent: int = 0
    ) -> tuple[str, ...]:
        """Word-first wrapping of display text; only split overlong individual words."""
        result = []
        current = ""
        for word in text.split():
            available = max(1, width - (indent if result else 0))
            candidate = f"{current} {word}" if current else word
            if current and self.ui_renderer.text_width(candidate, style) > available:
                result.append(current)
                current = ""
            for char in word if not current else " " + word:
                available = max(1, width - (indent if result else 0))
                if current and self.ui_renderer.text_width(current + char, style) > available:
                    result.append(current)
                    current = ""
                current += char
        if current:
            result.append(current)
        return tuple(result) or ("",)

    def wrap_office_dialogue_text(
        self,
        text: str,
        max_width: int,
        style_name: str = "office_japanese",
    ) -> tuple[str, ...]:
        if not text:
            return ("",)
        if getattr(self, "display_language", "ja") == "en" and not self.ui_text_has_japanese(text):
            return self.wrap_english_display(text, max_width, style_name)
        lines: list[str] = []
        current = ""
        for char in text:
            candidate = current + char
            if current and self.ui_renderer.text_width(candidate, style_name) > max_width:
                if char in OFFICE_LINE_START_PROHIBITED and len(current) > 1:
                    lines.append(current[:-1])
                    current = current[-1] + char
                else:
                    lines.append(current)
                    current = char
            else:
                current = candidate
        if current:
            lines.append(current)
        return tuple(lines)

    def wrap_office_hanging_text(
        self,
        text: str,
        max_width: int,
        style_name: str = "office_japanese",
    ) -> tuple[OfficeWrappedTextLine, ...]:
        if not text:
            return (OfficeWrappedTextLine(""),)

        separator_end = -1
        for separator in (": ", "："):
            separator_index = text.find(separator)
            if separator_index >= 0:
                separator_end = separator_index + len(separator)
                break
        indent_px = (
            self.ui_renderer.text_width(text[:separator_end], style_name)
            if separator_end > 0
            else 0
        )
        if indent_px >= max_width:
            indent_px = 0
        if getattr(self, "display_language", "ja") == "en" and not self.ui_text_has_japanese(text):
            return tuple(
                OfficeWrappedTextLine(line, 0 if index == 0 else indent_px)
                for index, line in enumerate(
                    self.wrap_english_display(text, max_width, style_name, indent_px)
                )
            )

        lines: list[str] = []
        current = ""
        for char in text:
            continuation_indent = indent_px if lines else 0
            line_width = max(1, max_width - continuation_indent)
            candidate = current + char
            if current and self.ui_renderer.text_width(candidate, style_name) > line_width:
                if char in OFFICE_LINE_START_PROHIBITED and len(current) > 1:
                    lines.append(current[:-1])
                    current = current[-1] + char
                else:
                    lines.append(current)
                    current = char
            else:
                current = candidate
        if current:
            lines.append(current)
        return tuple(
            OfficeWrappedTextLine(line, 0 if index == 0 else indent_px)
            for index, line in enumerate(lines)
        )

    def arm_office_jack_nod(self) -> None:
        playback = self.sync_office_dialogue_playback()
        # Cue at the end of Jack's own line, even if the visitor speaks next.
        # A document or other authored gesture keeps its own animation.
        for index, page in enumerate(playback.pages):
            if not page or page[0].speaker not in {"Jack", "ジャック"}:
                continue
            if any(line.visual_action for line in page):
                return
            next_page = playback.pages[index + 1 : index + 2]
            if next_page and next_page[0][0].speaker == page[0].speaker:
                continue
            playback.jack_nod_page = index
            playback.jack_nod_started_at = None
            return

    def maybe_start_office_jack_nod(
        self, playback: OfficeDialoguePlayback, character_count: int
    ) -> None:
        if (
            playback.page_index == playback.jack_nod_page
            and playback.jack_nod_started_at is None
            and int(playback.revealed_chars) >= character_count
        ):
            playback.jack_nod_started_at = float(getattr(self, "presentation_time", 0.0))

    def update_office_dialogue_playback(self, elapsed: float) -> None:
        if getattr(self, "screen", None) == AppScreen.PAUSE:
            return
        playback = self.sync_office_dialogue_playback()
        page = self.office_dialogue_current_page(playback)
        if not page:
            return
        character_count = sum(len(line.text) for line in page)
        previously_revealed = int(playback.revealed_chars)
        playback.revealed_chars = min(
            float(character_count),
            playback.revealed_chars + max(0.0, elapsed) * OFFICE_DIALOGUE_CHARS_PER_SEC,
        )
        self.maybe_start_office_jack_nod(playback, character_count)
        reveal_audio = getattr(getattr(self, "audio", None), "play_dialogue_reveal", None)
        if reveal_audio is not None:
            reveal_audio(page, previously_revealed, int(playback.revealed_chars), elapsed)
        if (
            getattr(self, "office_consultation", None) is not None
            or self.office_story_report_active()
        ):
            return
        if (
            int(playback.revealed_chars) >= character_count
            and playback.page_index + 1 >= len(playback.pages)
            and not self.office.has_pending_dialogue_step()
        ):
            completed_question_id = self.office.complete_pending_question()
            if completed_question_id is not None:
                self.select_office_answer_reference(completed_question_id)
                case = self.office.current_case
                if case is not None:
                    completed_index = next(
                        (
                            index
                            for index, question in enumerate(case.questions)
                            if question.question_id == completed_question_id
                        ),
                        0,
                    )
                    self.office_question_index = min(
                        completed_index + 1,
                        len(case.questions) - 1,
                    )

    @trace_action("dialogue")
    def advance_office_dialogue_page(self) -> bool:
        playback = self.sync_office_dialogue_playback()
        page = self.office_dialogue_current_page(playback)
        if not page:
            return False
        character_count = sum(len(line.text) for line in page)
        if int(playback.revealed_chars) < character_count:
            playback.revealed_chars = float(character_count)
            self.maybe_start_office_jack_nod(playback, character_count)
            return True
        if playback.page_index + 1 >= len(playback.pages):
            if self.office_story_report_active():
                if self.august_active():
                    advanced = self.advance_august_report()
                elif self.week4_active():
                    advanced = self.advance_week4_dialogue()
                else:
                    advanced = self.advance_week3_dialogue()
                if advanced and self.office_story_report_active():
                    _lines, index = self.office_story_report()
                    week = self.work_week
                    if (week.month, week.number, index) in office_jack_nod.REPORT_TURNS:
                        self.arm_office_jack_nod()
                return advanced
            if self.week4_active() and self.office.week4_progress.follow_index is not None:
                return self.advance_week4_follow()
            if getattr(self, "office_consultation", None) is not None:
                self.end_office_consultation()
                return True
            # Arm only on live entry to the authored turn, not on a resumed save,
            # a redisplay of a page, or opening the answer reference.
            session = self.office.current_session
            nod = False
            if session is not None and session.pending_dialogue_steps:
                step_id = session.pending_dialogue_steps[0].step_id
                nod = (
                    step_id in office_jack_nod.SCRIPT_TURNS.get(session.case_id, ())
                    and step_id not in session.completed_dialogue_turn_ids
                )
            if not self.office.advance_dialogue_step():
                return False
            if nod:
                self.arm_office_jack_nod()
            else:
                self.sync_office_dialogue_playback()
            return True
        if self.week4_active() and self.office.week4_progress.follow_index is not None:
            return self.advance_week4_follow()
        playback.page_index += 1
        playback.revealed_chars = 0.0
        return True

    def office_dialogue_requires_advance(self) -> bool:
        playback = self.sync_office_dialogue_playback()
        page = self.office_dialogue_current_page(playback)
        if not page:
            return False
        character_count = sum(len(line.text) for line in page)
        return (
            self.office_story_report_active()
            or int(playback.revealed_chars) < character_count
            or playback.page_index + 1 < len(playback.pages)
            or (
                getattr(self, "office_consultation", None) is None
                and self.office.has_pending_dialogue_step()
            )
        )

    @staticmethod
    def office_dialogue_current_page(
        playback: OfficeDialoguePlayback,
    ) -> tuple[OfficeDialogueLine, ...]:
        if not playback.pages:
            return ()
        index = min(max(0, playback.page_index), len(playback.pages) - 1)
        return playback.pages[index]

    def key_pressed(self, *names: str) -> bool:
        for name in names:
            key = getattr(self.pyxel, name, None)
            if key is not None and self.pyxel.btnp(key):
                return True
        return False

    def activate_office_footer_action(self) -> None:
        session = self.office.current_session
        if session is None:
            self.enter_exploration_from_office()
            return
        if self.week4_active() and session.state == CaseState.CLOSED_COUNTER:
            self.advance_week4_case()
            return
        if session.state == CaseState.FIELD_ACTIVE:
            self.enter_exploration_from_office()
            return
        if session.state == CaseState.FIELD_CHECK_REQUIRED:
            if self.office.prepare_field_task() is not None:
                self.enter_exploration_from_office()
            return
        if self.office.advance_case():
            self.office_focus = "questions"
            self.office_question_index = 0
            self.office_classification_index = 0

    def activate_office_field_debug(self) -> bool:
        if getattr(self, "field_transition", None) is not None:
            return False
        if self.week2_active() and not getattr(self, "week_debug_active", False):
            session = self.office.current_session
            if (
                self.office.current_index != 2
                or session is None
                or session.state not in {CaseState.FIELD_CHECK_REQUIRED, CaseState.FIELD_ACTIVE}
            ):
                return False
            if session.state == CaseState.FIELD_CHECK_REQUIRED:
                self.office.prepare_field_task()
            self.enter_exploration_from_office()
            return True
        if self.office.prepare_debug_field_task() is None:
            return False
        self.office_focus = "questions"
        self.office_question_index = 0
        self.office_classification_index = 0
        self.office_dialogue_playback = OfficeDialoguePlayback()
        self.office_answer_case_id = None
        self.office_answer_question_id = None
        self.enter_exploration_from_office()
        return True

    def travel_input_held(self) -> bool:
        return self.pointer_snapshot.down or any(
            self.pyxel.btn(getattr(self.pyxel, name))
            for name in (
                "KEY_RETURN",
                "KEY_Z",
                "KEY_ESCAPE",
                "KEY_X",
                "KEY_UP",
                "KEY_DOWN",
                "KEY_LEFT",
                "KEY_RIGHT",
                "KEY_W",
                "KEY_A",
                "KEY_S",
                "KEY_D",
                "KEY_E",
                "KEY_SPACE",
            )
        )

    def enter_exploration_from_office(self) -> None:
        if self.august_active():
            self.office.august_progress.phase = "field"
        if self.july_active():
            install_july_world(self, combat=True)
        from drift_with_me.northeast_park import install_park_world

        install_park_world(self)
        self.install_patrol()
        self.install_collectibles()
        if self.week4_active():
            self.office.week4_progress.phase = "field"
        if self.week3_active():
            self.office.week3_progress.phase = "field"
        if self.week2_active():
            self.office.week2_progress.phase = "field"
        if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 3):
            install_week3_world(self)
        if getattr(self, "field_transition", None) is not None:
            return
        self.end_office_consultation()
        self.clear_world_input_latches()
        self.model.cancel_auto_move()
        self.camera_controller.cancel_focus()
        session = self.office.current_session
        progress = session.field_progress if session and self.office.active_field_task else None
        self.field_transition = FieldTransition(
            "out",
            travel_lines(
                "out",
                progress,
                case_id=self.office.active_field_task.case_id
                if self.office.active_field_task
                else None,
            ),
        )
        if (
            self.office.active_field_task
            and self.office.active_field_task.case_id == "OFF-JUN-W2-HERO"
        ):
            self.field_transition.lines = (
                ("ジャック", "東側の水路だね。三か所、見てこよう。"),
                ("ヒューズ", "ええ。足元を確かめながらね。"),
            )

        if (
            self.office.active_field_task
            and self.office.active_field_task.case_id == WEEK3_TASK_CASE
        ):
            self.field_transition.lines = self.office.site_progress.travel_lines("out")

        if self.office.active_field_task and self.office.active_field_task.case_id == W4_TASK_CASE:
            self.field_transition.lines = self.office.plant_progress.travel_lines("out")
        if self.july_active() and self.office.active_field_task:
            self.field_transition.lines = self.office.july_progress.travel_lines("out")
        if self.week2_active() and self.office.active_field_task:
            self.field_transition.lines = self.week2_outbound_lines()

    def complete_office_field_task(self) -> bool:
        if self.august_active():
            return self.return_august()
        if self.week4_active():
            return self.return_week4()
        if self.week3_active():
            return self.return_week3()
        if self.week2_active():
            return self.return_week2()
        if getattr(self, "field_transition", None) is not None:
            return False
        task = self.office.active_field_task
        session = self.office.current_session
        if (
            task is None
            or session is None
            or self.model.combat_session is not None
            or self.model.interaction is not None
        ):
            return False
        progress = session.field_progress
        interrupted = self.model.danger_blocks_interaction()
        # Snapshot the existing facts, but commit only at full black.
        result = None
        if progress.can_report or interrupted:
            from copy import deepcopy

            reported = deepcopy(progress)
            reported.interrupted |= interrupted
            code, facts, lines = reported.report()
            result = FieldResult(task.task_id, task.case_id, code, facts, lines)
        lines = travel_lines("back", progress, interrupted=interrupted, case_id=task.case_id)
        if task.case_id == "OFF-JUN-W2-HERO":
            complete = self.east_site_progress.facts == set(SITE_FACTS.values())
            result = (
                FieldResult(
                    task.task_id,
                    task.case_id,
                    "EAST_SITE_CONFIRMED",
                    tuple(sorted(self.east_site_progress.facts)),
                    (),
                )
                if complete
                else None
            )
            lines = (
                (
                    "ジャック",
                    "三か所見られたね。戻って建設課に伝えよう。"
                    if complete
                    else "まだ見てない所もあるけど、一度戻ろう。",
                ),
                (
                    "ヒューズ",
                    "ええ。見たことから話しましょう。"
                    if complete
                    else "いいわよ。続きは、また来ましょう。",
                ),
            )
        if task.case_id == WEEK3_TASK_CASE:
            sites = self.office.site_progress
            lines = sites.travel_lines("back")
            result = FieldResult(
                task.task_id, task.case_id, "WEEK3_CONFIRMED", tuple(sorted(sites.facts)), ()
            )
        if task.case_id == W4_TASK_CASE:
            plants = self.office.plant_progress
            lines = plants.travel_lines("back")
            result = (
                FieldResult(
                    task.task_id,
                    task.case_id,
                    "WEEK4_DELIVERED",
                    tuple(sorted(plants.delivered)),
                    (),
                )
                if plants.complete
                else None
            )
        if task.case_id == JULY_TASK_CASE:
            self.sync_july_progress()
            lines = self.office.july_progress.travel_lines("back")
            result = self.july_field_result()
        self.field_transition = FieldTransition("back", lines, report=result)
        self.clear_world_input_latches()
        self.model.cancel_auto_move()
        self.camera_controller.cancel_focus()
        return True

    def apply_field_scene_at_black(self, transition: FieldTransition) -> None:
        if transition.applied:
            return
        if transition.direction == "out":
            self.screen = AppScreen.PLAY
            if self.july_active():
                self.office.july_progress.departed = True
            if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 4):
                self.office.plant_progress.departed = True
            session = self.office.current_session
            if (
                self.office.active_field_task
                and session
                and session.field_progress.event_floor == 0
            ):
                session.field_progress.event_floor = self.model.event_queue.next_event_id
            self.show_location_label()
        else:
            if transition.report is not None:
                self.office.complete_field_task(transition.report)
            self.screen = AppScreen.OFFICE
            self.office_focus = "questions"
            self.office_question_index = self.office_classification_index = 0
            self.office_dialogue_playback = OfficeDialoguePlayback()
            self.office_answer_case_id = self.office_answer_question_id = None
        self.install_patrol()
        self.install_collectibles()
        transition.applied = True
        self.previous_time = None

    def field_travel_cancel_rect(self) -> Rect:
        return self.office_rect(112, 202, 96, 20)

    def update_field_transition(self, elapsed: float) -> bool:
        transition = getattr(self, "field_transition", None)
        if transition is None:
            if getattr(self, "field_input_wait_for_release", False):
                if not self.travel_input_held():
                    self.field_input_wait_for_release = False
                return True
            return False
        self.clear_world_input_latches()
        if transition.phase == "black":
            self.apply_field_scene_at_black(transition)
            transition.phase, transition.elapsed = "fade_in", 0.0
            return True
        if transition.phase == "dialogue":
            if transition.wait_release:
                if not self.travel_input_held():
                    transition.wait_release = False
                return True
            if transition.direction == "back" and (
                self.key_pressed("KEY_ESCAPE", "KEY_X")
                or self.mouse_pressed_in(self.field_travel_cancel_rect())
            ):
                if self.august_active():
                    from copy import deepcopy

                    before = deepcopy(self.office)
                    self.office.august_progress.phase = "field"
                    if not self.save_august(before):
                        return True
                if self.week4_active() and not self.cancel_week4_return():
                    return True
                if self.week3_active() and not self.cancel_week3_return():
                    return True
                if self.week2_active() and not self.cancel_week2_return():
                    return True
                self.field_transition = None
                self.field_input_wait_for_release = True
                return True
            if self.key_pressed("KEY_RETURN", "KEY_Z") or self.mouse_pressed_in(
                self.office_rect(40, 126, 432, 100)
            ):
                transition.advance()
        else:
            transition.tick(elapsed)
        if transition.phase == "done":
            self.field_transition = None
            self.field_input_wait_for_release = True
            self.previous_time = None
        return True

    def draw_field_transition(self) -> None:
        transition = getattr(self, "field_transition", None)
        if transition is None:
            return
        if transition.phase == "dialogue":
            panel = self.office_rect(40, 126, 432, 100)
            self.draw_panel_frame(panel, fill=0, inner=12)
            speaker, text = transition.lines[transition.index]
            self.draw_office_text_in_rect(self.office_rect(50, 133, 400, 18), speaker, 12)
            self.draw_field_dialogue_text(self.office_rect(50, 154, 400, 48), transition, 7)
            self.draw_office_text_in_rect(
                self.office_rect(50, 204, 50, 16), f"{transition.index + 1}/2", 13
            )
            label = (
                "次へ"
                if transition.index == 0
                else "出発"
                if transition.direction == "out"
                else "帰庁"
            )
            if self.field_dialogue_is_revealing(transition):
                label = "全文表示"
            self.draw_office_text_in_rect(self.office_rect(356, 204, 96, 16), label + " →", 10)
            if transition.direction == "back":
                self.draw_office_text_in_rect(self.field_travel_cancel_rect(), "やめる", 13)
        self.pyxel.dither(transition.darkness)
        try:
            self.pyxel.rect(0, 0, self.runtime.screen_width, self.runtime.screen_height, 0)
        finally:
            self.pyxel.dither(1.0)

    def update_pause_screen(self) -> None:
        if self.handle_language_pointer_controls():
            return
        pyxel = self.pyxel
        if self.water_reset_confirmation_visible():
            if pyxel.btnp(pyxel.KEY_ESCAPE) or self.mouse_pressed_in(self.resume_button_rect()):
                self.water_study_reset_confirmation = False
            elif self.mouse_pressed_in(self.pause_reset_button_rect()):
                self.water_study_reset_confirmation = False
                self.reset_scene_for_debug()
            return
        self.pointer.cancel()
        self.cancel_double_tap_move_gesture()
        self.model.cancel_auto_move()
        self.pending_auto_move_goal = None
        self.pending_cancel_auto_move = False
        if pyxel.btnp(pyxel.KEY_ESCAPE) or pyxel.btnp(pyxel.KEY_RETURN):
            self.resume_from_pause()
            return
        if pyxel.btnp(pyxel.KEY_R):
            if self.water_settings_visible():
                self.water_study_reset_confirmation = True
                return
            self.reset_scene_for_debug()
        if pyxel.btnp(pyxel.KEY_F):
            self.fill_resources_for_debug()
        if pyxel.btnp(pyxel.KEY_Z):
            self.zero_resources_for_debug()
        if pyxel.btnp(pyxel.KEY_C):
            self.toggle_culling_for_debug()
        if pyxel.btnp(pyxel.KEY_D):
            self.debug_enabled = not self.debug_enabled
        if pyxel.btnp(pyxel.KEY_Q):
            pyxel.quit()
        if self.handle_pause_pointer_controls():
            return
        if self.pointer_snapshot.pressed:
            return

    def water_settings_visible(self) -> bool:
        return getattr(self, "screen", None) == AppScreen.WATER_STUDY and getattr(
            self, "water_study_settings_open", False
        )

    def water_reset_confirmation_visible(self) -> bool:
        return self.water_settings_visible() and getattr(
            self, "water_study_reset_confirmation", False
        )

    def resume_from_pause(self) -> None:
        if self.water_reset_confirmation_visible():
            self.water_study_reset_confirmation = False
        elif self.water_settings_visible():
            self.water_study_settings_open = False
        else:
            self.screen = AppScreen.PLAY
        self.cancel_double_tap_move_gesture()
        self.previous_time = None

    def can_open_water_study(self) -> bool:
        return (
            self.screen == AppScreen.PLAY
            and self.model.combat_session is None
            and not self.model.world_paused
            and not self.camera_controller.freezes_world
        )

    def clear_world_input_latches(self) -> None:
        self.pointer.cancel()
        self.cancel_double_tap_move_gesture()
        self.pending_action_pressed = False
        self.pending_interact_pressed = False
        self.pending_auto_move_goal = None
        self.pending_cancel_auto_move = False
        self.accumulator = 0.0

    def enter_water_study(self) -> bool:
        if not self.can_open_water_study():
            return False
        started_at = time.perf_counter()
        cache = getattr(self, "water_study_asset_cache", None)
        if cache is not None and cache.ready:
            self.water_study_planes = cache.static_layers
            self.water_study_phase_planes = cache.phase_layers
        else:
            self.water_study_loader = water_study_cache_loader(self.pyxel)
            self.water_study_asset_cache = (
                self.water_study_loader.cache or self.water_study_loader.preview_cache
            )
        self.clear_world_input_latches()
        self.water_study_clock = 0.0
        self.water_study_settings_open = False
        self.water_study_reset_confirmation = False
        self.reset_water_specular_flash()
        self.reset_water_study_jack_float()
        self.screen = AppScreen.WATER_STUDY
        self.water_study_open_latency_ms = (time.perf_counter() - started_at) * 1000.0
        return True

    def prepare_water_study_assets(self) -> None:
        cache = getattr(self, "water_study_asset_cache", None)
        if cache is not None and cache.ready:
            return
        self.water_study_loader = water_study_cache_loader(self.pyxel)
        self.water_study_asset_cache = (
            self.water_study_loader.advance() or self.water_study_loader.preview_cache
        )

    def ensure_water_study_planes(self) -> None:
        cache = getattr(self, "water_study_asset_cache", None)
        if cache is not None and cache.ready:
            self.water_study_planes = cache.static_layers
            self.water_study_phase_planes = cache.phase_layers
            return
        cache = preload_water_study_cache(self.pyxel)
        self.water_study_asset_cache = cache
        self.water_study_planes = cache.static_layers
        self.water_study_phase_planes = cache.phase_layers

    def exit_water_study(self) -> bool:
        if self.screen != AppScreen.WATER_STUDY:
            return False
        self.clear_world_input_latches()
        self.previous_time = None
        self.water_study_settings_open = False
        self.water_study_reset_confirmation = False
        self.screen = AppScreen.PLAY
        return True

    def enter_pause_from_play(self) -> None:
        if self.can_open_water_study():
            self.enter_water_study()
            return
        if self.model.world_paused:
            self.process_events(self.model.cancel_interaction())
            self.camera_controller.cancel_focus()
        self.screen = AppScreen.PAUSE
        self.clear_world_input_latches()
        self.model.cancel_auto_move()

    def handle_water_study_shortcut(self) -> bool:
        pyxel = self.pyxel
        menu_key = getattr(pyxel, "KEY_M", None)
        if menu_key is None or not pyxel.btnp(menu_key):
            return False
        if self.screen == AppScreen.WATER_STUDY:
            if self.water_settings_visible():
                self.resume_from_pause()
            else:
                self.exit_water_study()
            return True
        if self.can_open_water_study():
            self.enter_water_study()
            return True
        return False

    def update_water_study_screen(self, elapsed: float) -> None:
        if self.water_settings_visible():
            # Reuse the existing pause controls; water and world remain stopped
            # behind the settings modal.
            self.update_pause_screen()
            return
        if self.mouse_pressed_in(self.water_study_close_rect()):
            self.exit_water_study()
            return
        if self.mouse_pressed_in(self.water_study_settings_rect()):
            self.water_study_settings_open = True
            self.clear_world_input_latches()
            return
        if self.handle_language_pointer_controls():
            return
        loader = getattr(self, "water_study_loader", None)
        if loader is not None and (
            self.water_study_asset_cache is None or not self.water_study_asset_cache.ready
        ):
            # The world is stopped here. Use most of one frame for preparation,
            # while keeping CLOSE ahead of the work and a bounded input delay.
            foreground_budget = min(0.014, 0.8 / self.runtime.target_fps)
            self.water_study_asset_cache = loader.advance(foreground_budget) or loader.preview_cache
            if self.water_study_asset_cache is None or not self.water_study_asset_cache.ready:
                self.clear_world_input_latches()
                return
            # Start the complete sequence at frame zero, without carrying a
            # preparation frame's elapsed time into the animation.
            elapsed = 0.0
        self.water_study_clock += max(0.0, elapsed)
        self.clear_world_input_latches()
        self.handle_water_study_profile_shortcuts()
        self.update_water_micro_glints(elapsed)
        self.update_water_specular_flash(elapsed)
        self.update_water_study_jack_float(elapsed)
        if self.mouse_pressed_in(self.water_study_close_rect()):
            self.exit_water_study()

    def new_water_study_jack_float(self) -> WaterStudyJackFloat:
        immersion = self.water_study_jack_config().get("immersion", {})
        base_submerge = float(immersion.get("base_submerge_px", WATER_STUDY_JACK_BASE_SUBMERGE_PX))
        return WaterStudyJackFloat(
            x=float(self.runtime.screen_width) * 0.5,
            y=float(self.runtime.screen_height) * 0.66,
            submerge_px=base_submerge,
            sink_peak_px=base_submerge,
        )

    def reset_water_study_jack_float(self) -> None:
        self.water_study_jack_float = self.new_water_study_jack_float()

    def ensure_water_study_jack_float(self) -> WaterStudyJackFloat:
        state = getattr(self, "water_study_jack_float", None)
        if state is None:
            state = self.new_water_study_jack_float()
            self.water_study_jack_float = state
        return state

    def water_study_jack_config(self) -> dict:
        water_study = self.runtime.raw.get("water_study", {})
        raw = water_study.get("jack_immersion_float", {}) if isinstance(water_study, dict) else {}
        return raw if isinstance(raw, dict) else {}

    def water_study_jack_immersion_enabled(self) -> bool:
        water_study = self.runtime.raw.get("water_study", {})
        return bool(
            isinstance(water_study, dict) and water_study.get("jack_immersion_float_enabled", True)
        )

    def water_study_jack_rest_eyes_closed(
        self,
        state: WaterStudyJackFloat | None = None,
    ) -> bool:
        visual = self.water_study_jack_config().get("visual", {})
        if not isinstance(visual, dict) or not bool(visual.get("rest_eye_close_enabled", True)):
            return False
        raw_intervals = visual.get("rest_eye_close_interval_pattern_sec", ())
        raw_durations = visual.get("rest_eye_close_duration_pattern_sec", ())
        if not isinstance(raw_intervals, (list, tuple)) or not raw_intervals:
            return False
        if not isinstance(raw_durations, (list, tuple)) or not raw_durations:
            return False
        intervals = tuple(max(0.0, float(value)) for value in raw_intervals)
        durations = tuple(max(0.0, float(value)) for value in raw_durations)
        cycle_sec = sum(intervals)
        if cycle_sec <= 0.0:
            return False

        elapsed = max(
            0.0,
            float((state or self.ensure_water_study_jack_float()).simulation_time_sec),
        )
        phase = elapsed % cycle_sec
        interval_end = 0.0
        for index, interval_sec in enumerate(intervals):
            interval_end += interval_sec
            duration_sec = min(interval_sec, durations[index % len(durations)])
            if interval_end - duration_sec <= phase < interval_end:
                return True
        return False

    @staticmethod
    def water_study_jack_random(state: WaterStudyJackFloat) -> float:
        state.rng_state = (1664525 * state.rng_state + 1013904223) & 0xFFFFFFFF
        return state.rng_state / 4294967296.0

    def choose_water_study_jack_force(self, state: WaterStudyJackFloat) -> None:
        horizontal = self.water_study_jack_config().get("horizontal", {})
        accel_min = float(horizontal.get("accel_min", 0.002)) * 3600.0
        accel_max = float(horizontal.get("accel_max", 0.006)) * 3600.0
        force_magnitude = accel_min + self.water_study_jack_random(state) * (accel_max - accel_min)
        random_x = (self.water_study_jack_random(state) * 2.0 - 1.0) * force_magnitude
        random_y = (self.water_study_jack_random(state) * 2.0 - 1.0) * force_magnitude
        state.target_ax = state.target_ax * 0.65 + random_x * 0.35
        state.target_ay = state.target_ay * 0.65 + random_y * 0.35
        minimum_frames = int(horizontal.get("force_change_frames_min", 45))
        maximum_frames = int(horizontal.get("force_change_frames_max", 120))
        interval_frames = minimum_frames + int(
            self.water_study_jack_random(state) * (maximum_frames - minimum_frames + 1)
        )
        state.force_remaining_sec = interval_frames / 60.0

    def water_study_jack_bounds(self) -> tuple[float, float, float, float]:
        width = float(self.runtime.screen_width)
        height = float(self.runtime.screen_height)
        horizontal = self.water_study_jack_config().get("horizontal", {})
        soft_bounds = horizontal.get("soft_bounds", {})
        x_ratio = soft_bounds.get("x_ratio", (0.15, 0.85))
        y_ratio = soft_bounds.get("y_ratio", (0.2, 0.8))
        return (
            width * float(x_ratio[0]),
            width * float(x_ratio[1]),
            height * float(y_ratio[0]),
            height * float(y_ratio[1]),
        )

    @staticmethod
    def water_study_jack_edge_force(
        position: float,
        lower: float,
        upper: float,
        soft_range: float,
    ) -> float:
        if position < lower + soft_range:
            proximity = (lower + soft_range - position) / max(soft_range, 1.0)
            return WATER_STUDY_JACK_EDGE_FORCE_PX_SEC2 * min(2.5, proximity)
        if position > upper - soft_range:
            proximity = (position - (upper - soft_range)) / max(soft_range, 1.0)
            return -WATER_STUDY_JACK_EDGE_FORCE_PX_SEC2 * min(2.5, proximity)
        return 0.0

    def step_water_study_jack_float(self, state: WaterStudyJackFloat, dt: float) -> None:
        config = self.water_study_jack_config()
        horizontal = config.get("horizontal", {})
        state.force_remaining_sec -= dt
        if state.force_remaining_sec <= 0.0:
            self.choose_water_study_jack_force(state)

        frame_amount = dt * 60.0
        force_follow = float(horizontal.get("force_follow", WATER_STUDY_JACK_ACCEL_BLEND_PER_FRAME))
        accel_blend = 1.0 - (1.0 - force_follow) ** frame_amount
        state.ax += (state.target_ax - state.ax) * accel_blend
        state.ay += (state.target_ay - state.ay) * accel_blend

        lower_x, upper_x, lower_y, upper_y = self.water_study_jack_bounds()
        edge_x = self.water_study_jack_edge_force(state.x, lower_x, upper_x, 38.0)
        edge_y = self.water_study_jack_edge_force(state.y, lower_y, upper_y, 28.0)
        total_ax = state.ax + edge_x
        total_ay = state.ay + edge_y
        state.vx += total_ax * dt
        state.vy += total_ay * dt

        linear_drag = float(horizontal.get("velocity_drag", WATER_STUDY_JACK_DAMPING_PER_FRAME))
        damping = linear_drag**frame_amount
        state.vx *= damping
        state.vy *= damping
        speed = math.hypot(state.vx, state.vy)
        max_speed = float(horizontal.get("max_speed_px_per_frame", 0.2)) * 60.0
        if speed > max_speed:
            speed_scale = max_speed / speed
            state.vx *= speed_scale
            state.vy *= speed_scale
        state.x += state.vx * dt
        state.y += state.vy * dt
        state.simulation_time_sec += dt
        state.wave_phase = self.water_study_jack_wave_phase(state.simulation_time_sec)
        state.wave_energy = self.water_study_jack_wave_energy(state.wave_phase)
        self.step_water_study_jack_immersion(state, frame_amount)
        self.step_water_study_jack_rotation(state, total_ax, total_ay, frame_amount)

    @staticmethod
    def water_study_jack_wave_phase(elapsed_sec: float) -> int:
        frame = int(max(0.0, elapsed_sec) * APPROVED_LOOK04_PLUS_SPARKLE_FPS)
        return frame % APPROVED_LOOK04_PLUS_SPARKLE_FRAME_COUNT

    def water_study_jack_wave_energy(self, phase: int) -> float:
        profile = self.water_study_jack_config().get(
            "wave_energy_profile", WATER_STUDY_JACK_WAVE_ENERGY_PROFILE
        )
        if len(profile) != APPROVED_LOOK04_PLUS_SPARKLE_FRAME_COUNT:
            profile = WATER_STUDY_JACK_WAVE_ENERGY_PROFILE
        return float(profile[phase % len(profile)])

    def try_water_study_jack_sink(self, state: WaterStudyJackFloat) -> bool:
        if state.wave_phase == state.last_sink_phase_checked:
            return False
        state.last_sink_phase_checked = state.wave_phase
        immersion = self.water_study_jack_config().get("immersion", {})
        threshold = float(immersion.get("sink_threshold", WATER_STUDY_JACK_SINK_THRESHOLD))
        if state.sink_cooldown_frames > 0 or state.wave_energy < threshold:
            return False
        probability = float(immersion.get("sink_probability", WATER_STUDY_JACK_SINK_PROBABILITY))
        if self.water_study_jack_random(state) >= probability * state.wave_energy:
            return False

        impulse = float(immersion.get("sink_impulse", WATER_STUDY_JACK_SINK_IMPULSE))
        state.submerge_v += impulse * state.wave_energy
        minimum = int(
            immersion.get("sink_cooldown_frames_min", WATER_STUDY_JACK_MIN_SINK_COOLDOWN_FRAMES)
        )
        maximum = int(
            immersion.get("sink_cooldown_frames_max", WATER_STUDY_JACK_MAX_SINK_COOLDOWN_FRAMES)
        )
        state.sink_cooldown_frames = minimum + int(
            self.water_study_jack_random(state) * (maximum - minimum + 1)
        )
        rotation = self.water_study_jack_config().get("rotation", {})
        sink_spin = (
            float(
                rotation.get(
                    "sink_spin_deg_per_sec_max",
                    WATER_STUDY_JACK_SINK_SPIN_DEG_PER_FRAME * 60.0,
                )
            )
            / 60.0
        )
        state.omega_deg_per_frame += (
            (self.water_study_jack_random(state) * 2.0 - 1.0) * sink_spin * state.wave_energy
        )
        state.sink_count += 1
        return True

    def step_water_study_jack_immersion(
        self,
        state: WaterStudyJackFloat,
        frame_amount: float,
    ) -> None:
        immersion = self.water_study_jack_config().get("immersion", {})
        if state.sink_cooldown_frames > 0:
            state.sink_cooldown_frames = max(
                0, state.sink_cooldown_frames - max(1, round(frame_amount))
            )
        self.try_water_study_jack_sink(state)

        base = float(immersion.get("base_submerge_px", WATER_STUDY_JACK_BASE_SUBMERGE_PX))
        minimum = float(immersion.get("min_submerge_px", WATER_STUDY_JACK_MIN_SUBMERGE_PX))
        maximum = float(immersion.get("max_submerge_px", WATER_STUDY_JACK_MAX_SUBMERGE_PX))
        spring = float(immersion.get("spring", WATER_STUDY_JACK_SUBMERGE_SPRING))
        damping = float(immersion.get("damping", WATER_STUDY_JACK_SUBMERGE_DAMPING))
        previous_submerge = state.submerge_px
        state.submerge_v += (base - state.submerge_px) * spring * frame_amount
        state.submerge_v *= damping**frame_amount
        state.submerge_px += state.submerge_v * frame_amount
        state.submerge_px = max(minimum, min(maximum, state.submerge_px))
        if state.submerge_px >= maximum and state.submerge_v > 0.0:
            state.submerge_v = 0.0
        if previous_submerge >= base and state.submerge_px < base:
            state.submerge_px = base
            state.submerge_v = 0.0
            state.sink_peak_px = base
        else:
            state.sink_peak_px = max(state.sink_peak_px, state.submerge_px)

    def step_water_study_jack_rotation(
        self,
        state: WaterStudyJackFloat,
        total_ax: float,
        total_ay: float,
        frame_amount: float,
    ) -> None:
        rotation = self.water_study_jack_config().get("rotation", {})
        vx_per_frame = state.vx / 60.0
        vy_per_frame = state.vy / 60.0
        fx_per_frame2 = total_ax / 3600.0
        fy_per_frame2 = total_ay / 3600.0
        torque = vx_per_frame * fy_per_frame2 - vy_per_frame * fx_per_frame2
        torque_gain = float(rotation.get("torque_gain", WATER_STUDY_JACK_TORQUE_GAIN))
        state.omega_deg_per_frame += torque * torque_gain * frame_amount
        angular_drag = float(rotation.get("angular_drag", WATER_STUDY_JACK_ANGULAR_DRAG))
        state.omega_deg_per_frame *= angular_drag**frame_amount
        max_omega = float(rotation.get("max_angular_speed_deg_per_sec", 30.0)) / 60.0
        state.omega_deg_per_frame = max(-max_omega, min(max_omega, state.omega_deg_per_frame))
        state.angle_deg = (state.angle_deg + state.omega_deg_per_frame * frame_amount) % 360.0
        self.update_water_study_jack_direction(state)

    def update_water_study_jack_direction(self, state: WaterStudyJackFloat) -> None:
        rotation = self.water_study_jack_config().get("rotation", {})
        hysteresis = float(
            rotation.get("direction_hysteresis_deg", WATER_STUDY_JACK_DIRECTION_HYSTERESIS_DEG)
        )
        current_center = state.direction_index * 45.0
        delta = (state.angle_deg - current_center + 180.0) % 360.0 - 180.0
        if abs(delta) > 22.5 + hysteresis:
            state.direction_index = round(state.angle_deg / 45.0) % 8
        state.visual_angle_deg = state.direction_index * 45.0

    def update_water_study_jack_float(self, elapsed: float) -> None:
        state = self.ensure_water_study_jack_float()
        if not self.water_study_jack_immersion_enabled():
            return
        state.accumulator_sec += min(0.25, max(0.0, elapsed))
        steps = 0
        while state.accumulator_sec >= WATER_STUDY_JACK_FIXED_DT and steps < 15:
            self.step_water_study_jack_float(state, WATER_STUDY_JACK_FIXED_DT)
            state.accumulator_sec -= WATER_STUDY_JACK_FIXED_DT
            steps += 1

    def handle_water_study_profile_shortcuts(self) -> None:
        pyxel = self.pyxel
        for index, key_name in enumerate(("KEY_1", "KEY_2", "KEY_3", "KEY_4")):
            key = getattr(pyxel, key_name, None)
            if key is not None and pyxel.btnp(key):
                self.water_study_profile_index = index
                return

    def water_study_profile(self) -> WaterStudyProfile:
        index = int(getattr(self, "water_study_profile_index", 1))
        return WATER_STUDY_PROFILES[index % len(WATER_STUDY_PROFILES)]

    def water_study_motion_weights(self, elapsed_sec: float) -> tuple[float, float, float]:
        phase_length = 8.0
        blend_length = 2.0
        phase = max(0.0, elapsed_sec) % (phase_length * 3.0)
        mode = int(phase // phase_length)
        local = phase - mode * phase_length
        weights = [0.0, 0.0, 0.0]
        if local < phase_length - blend_length:
            weights[mode] = 1.0
            return weights[0], weights[1], weights[2]
        blend_t = (local - (phase_length - blend_length)) / blend_length
        smooth = blend_t * blend_t * (3.0 - 2.0 * blend_t)
        weights[mode] = 1.0 - smooth
        weights[(mode + 1) % 3] = smooth
        return weights[0], weights[1], weights[2]

    def water_study_layer_offset(
        self,
        elapsed_sec: float,
        *,
        speed_x: float,
        speed_y: float,
        sine_amp: float,
        orbit_x: float,
        orbit_y: float,
        phase: float,
    ) -> tuple[float, float]:
        calm, wide, circular = self.water_study_motion_weights(elapsed_sec)
        amp = sine_amp * (0.35 * calm + 1.0 * wide + 0.7 * circular)
        orbit_scale = 0.2 * calm + 0.45 * wide + 1.0 * circular
        x = elapsed_sec * speed_x
        x += amp * math.sin(elapsed_sec * 0.55 + phase)
        x += orbit_x * orbit_scale * math.cos(elapsed_sec * 0.42 + phase * 1.7)
        y = elapsed_sec * speed_y
        y += amp * 0.65 * math.sin(elapsed_sec * 0.38 + phase * 0.7)
        y += orbit_y * orbit_scale * math.sin(elapsed_sec * 0.46 + phase * 1.3)
        return x, y

    def ensure_water_micro_glint_state(self) -> None:
        if not hasattr(self, "water_micro_glints"):
            self.water_micro_glints = [
                WaterMicroGlintFX() for _ in range(WATER_MICRO_GLINT_POOL_SIZE)
            ]
        if not hasattr(self, "water_micro_glint_frame"):
            self.water_micro_glint_frame = 0
        if not hasattr(self, "water_micro_glint_spawn_cursor"):
            self.water_micro_glint_spawn_cursor = 0
        if not hasattr(self, "water_micro_glint_last_spawn"):
            self.water_micro_glint_last_spawn = None

    def water_micro_glint_hash(self, salt: int) -> int:
        self.ensure_water_micro_glint_state()
        value = (
            int(self.water_micro_glint_frame) * 1103515245
            + int(self.water_micro_glint_spawn_cursor) * 12345
            + int(salt) * 2654435761
        )
        return value & 0x7FFFFFFF

    def active_water_micro_glint_count(self) -> int:
        self.ensure_water_micro_glint_state()
        return sum(1 for glint in self.water_micro_glints if glint.active)

    def water_micro_glint_can_place(self, x: int, y: int) -> bool:
        min_distance_sq = WATER_MICRO_GLINT_MIN_DISTANCE_PX**2
        last_spawn = self.water_micro_glint_last_spawn
        if last_spawn is not None and (
            (x - last_spawn[0]) ** 2 + (y - last_spawn[1]) ** 2 < min_distance_sq
        ):
            return False
        return all(
            not glint.active or (x - glint.x) ** 2 + (y - glint.y) ** 2 >= min_distance_sq
            for glint in self.water_micro_glints
        )

    def try_spawn_water_micro_glint(self) -> bool:
        self.ensure_water_micro_glint_state()
        free_slot = next((glint for glint in self.water_micro_glints if not glint.active), None)
        if free_slot is None:
            return False
        margin = 4
        x_span = max(1, self.runtime.screen_width - margin * 2)
        y_span = max(1, self.runtime.screen_height - margin * 2)
        for attempt in range(24):
            x = margin + self.water_micro_glint_hash(37 + attempt * 2) % x_span
            y = margin + self.water_micro_glint_hash(71 + attempt * 2) % y_span
            if not self.water_micro_glint_can_place(x, y):
                continue
            life_span = WATER_MICRO_GLINT_MAX_LIFE_FRAMES - WATER_MICRO_GLINT_MIN_LIFE_FRAMES + 1
            colors = (12, 6, 12, 6, 12, 6, 12, 6, 12, 6, 12, 6, 5, 5, 5, 7)
            free_slot.active = True
            free_slot.x = x
            free_slot.y = y
            free_slot.age_frames = 0
            free_slot.life_frames = (
                WATER_MICRO_GLINT_MIN_LIFE_FRAMES
                + self.water_micro_glint_hash(113 + attempt) % life_span
            )
            free_slot.color = colors[self.water_micro_glint_hash(149 + attempt) % len(colors)]
            free_slot.length_px = 2 if self.water_micro_glint_hash(181 + attempt) % 5 == 0 else 1
            self.water_micro_glint_last_spawn = (x, y)
            self.water_micro_glint_spawn_cursor += attempt + 1
            return True
        self.water_micro_glint_spawn_cursor += 1
        return False

    def update_water_micro_glints(self, elapsed: float) -> None:
        self.ensure_water_micro_glint_state()
        steps = max(1, int(round(max(0.0, elapsed) * float(self.runtime.target_fps))))
        for _ in range(min(4, steps)):
            self.water_micro_glint_frame += 1
            for glint in self.water_micro_glints:
                if not glint.active:
                    continue
                glint.age_frames += 1
                if glint.age_frames >= glint.life_frames:
                    glint.active = False
            target = WATER_MICRO_GLINT_MIN_ACTIVE + (
                (self.water_micro_glint_frame // 30) * 7 + 3
            ) % (WATER_MICRO_GLINT_MAX_ACTIVE - WATER_MICRO_GLINT_MIN_ACTIVE + 1)
            while self.active_water_micro_glint_count() < target:
                if not self.try_spawn_water_micro_glint():
                    break

    def ensure_water_specular_flash_state(self) -> WaterSpecularFlashFX:
        state = getattr(self, "water_specular_flash", None)
        if state is None:
            state = WaterSpecularFlashFX()
            self.water_specular_flash = state
        if not hasattr(self, "water_specular_flash_frame"):
            self.water_specular_flash_frame = 0
        if not hasattr(self, "water_specular_flash_next_spawn_frame"):
            self.water_specular_flash_next_spawn_frame = 90
        if not hasattr(self, "water_specular_flash_rng_state"):
            self.water_specular_flash_rng_state = 0x4C454E53
        return state

    def reset_water_specular_flash(self) -> None:
        self.water_specular_flash = WaterSpecularFlashFX()
        self.water_specular_flash_frame = 0
        self.water_specular_flash_next_spawn_frame = 90
        self.water_specular_flash_rng_state = 0x4C454E53

    def water_specular_flash_random(self) -> float:
        self.ensure_water_specular_flash_state()
        self.water_specular_flash_rng_state = (
            1664525 * self.water_specular_flash_rng_state + 1013904223
        ) & 0xFFFFFFFF
        return self.water_specular_flash_rng_state / 4294967296.0

    def water_specular_flash_can_place(self, x: int, y: int) -> bool:
        center_x = self.runtime.screen_width // 2
        center_y = self.runtime.screen_height // 2
        if abs(x - center_x) < 70 and abs(y - center_y) < 18:
            return False
        close = self.water_study_close_rect()
        if x >= close.x - 12 and y <= close.y + close.height + 10:
            return False
        jack = self.ensure_water_study_jack_float()
        return (x - jack.x) ** 2 + (y - jack.y) ** 2 >= 36**2

    def try_spawn_water_specular_flash(self) -> bool:
        state = self.ensure_water_specular_flash_state()
        if state.active:
            return False
        margin_x = 18
        margin_y = 14
        x_span = max(1, self.runtime.screen_width - margin_x * 2)
        y_span = max(1, self.runtime.screen_height - margin_y * 2)
        for _ in range(20):
            x = margin_x + int(self.water_specular_flash_random() * x_span)
            y = margin_y + int(self.water_specular_flash_random() * y_span)
            if not self.water_specular_flash_can_place(x, y):
                continue
            life_span = (
                WATER_SPECULAR_FLASH_MAX_LIFE_FRAMES - WATER_SPECULAR_FLASH_MIN_LIFE_FRAMES + 1
            )
            state.active = True
            state.x = x
            state.y = y
            state.age_frames = 0
            state.life_frames = WATER_SPECULAR_FLASH_MIN_LIFE_FRAMES + int(
                self.water_specular_flash_random() * life_span
            )
            state.style = "lens" if self.water_specular_flash_random() < 0.34 else "spark"
            state.size_px = 4 if self.water_specular_flash_random() < 0.25 else 3
            return True
        return False

    def schedule_next_water_specular_flash(self) -> None:
        span = (
            WATER_SPECULAR_FLASH_INTERVAL_MAX_FRAMES - WATER_SPECULAR_FLASH_INTERVAL_MIN_FRAMES + 1
        )
        self.water_specular_flash_next_spawn_frame = (
            self.water_specular_flash_frame
            + WATER_SPECULAR_FLASH_INTERVAL_MIN_FRAMES
            + int(self.water_specular_flash_random() * span)
        )

    def update_water_specular_flash(self, elapsed: float) -> None:
        state = self.ensure_water_specular_flash_state()
        steps = max(1, int(round(max(0.0, elapsed) * float(self.runtime.target_fps))))
        for _ in range(min(4, steps)):
            self.water_specular_flash_frame += 1
            if state.active:
                state.age_frames += 1
                if state.age_frames >= state.life_frames:
                    state.active = False
                continue
            if self.water_specular_flash_frame < self.water_specular_flash_next_spawn_frame:
                continue
            if self.try_spawn_water_specular_flash():
                self.schedule_next_water_specular_flash()

    def reset_scene_for_debug(self) -> None:
        self.east_site_progress = EastSiteProgress()
        self.model.reset_scene()
        self.field_conversation = None
        office = getattr(self, "office", None)
        session = office.current_session if office is not None else None
        if office is not None and office.active_field_task is not None and session is not None:
            session.field_progress = type(session.field_progress)()
            session.field_progress.event_floor = self.model.event_queue.next_event_id
        self.audio.reset_event_history()
        self.effects.reset()
        self.camera_controller.reset(Vec3(self.model.player.x, 0.0, self.model.player.z))
        self.model.snap_buddy(self.camera())
        self.pointer.cancel()
        self.cancel_double_tap_move_gesture()
        self.pending_action_pressed = False
        self.pending_interact_pressed = False
        self.pending_auto_move_goal = None
        self.pending_cancel_auto_move = False
        self.last_denied_reason = ""
        self.last_denied_remaining = 0.0
        self.show_location_label()
        self.previous_time = None
        self.accumulator = 0.0
        self.hitstop_remaining = 0.0
        self._processed_hitstop_event_ids.clear()
        self.last_combat_scene_camera = None
        self.combat_camera_restore = None

    def fill_resources_for_debug(self) -> None:
        self.model.water = self.model.water_max
        self.model.energy = self.model.energy_max
        self.last_denied_reason = ""
        self.last_denied_remaining = 0.0

    def zero_resources_for_debug(self) -> None:
        self.model.water = 0.0
        self.model.energy = 0.0
        self.model.player.barrier_active = False
        self.last_denied_reason = ""
        self.last_denied_remaining = 0.0

    def toggle_culling_for_debug(self) -> None:
        self.model.culling_enabled = not self.model.culling_enabled
        self.model.refresh_active_enemies()

    def handle_pause_pointer_controls(self) -> bool:
        if self.mouse_pressed_in(self.resume_button_rect()):
            self.resume_from_pause()
            return True
        if self.mouse_pressed_in(self.pause_reset_button_rect()):
            if self.water_settings_visible():
                self.water_study_reset_confirmation = True
            else:
                self.reset_scene_for_debug()
            return True
        if self.mouse_pressed_in(self.pause_audio_button_rect()):
            self.audio.toggle_mute()
            return True
        if self.mouse_pressed_in(self.pause_dev_entry_button_rect()):
            self.debug_enabled = not self.debug_enabled
            return True
        return False

    def cancel_double_tap_move_gesture(self) -> None:
        recognizer = getattr(self, "double_tap_move", None)
        if recognizer is not None:
            recognizer.cancel()

    def first_sight_visible_targets(self) -> dict[str, str]:
        camera = self.scene_camera(self.camera())
        visible = {}
        for enemy in self.model.enemies:
            if (
                enemy.kind not in {"normal", "abnormal"}
                or enemy.state not in {"IDLE", "APPROACH", "WINDUP", "DASH"}
                or not self.model.enemy_in_approach_range(enemy)
            ):
                continue
            placement = (
                self.renderer.enemy_sprite_placement(self.model, enemy, camera)
                if self.renderer
                else None
            )
            if placement is None:
                is_visible = self.model.enemy_visible(enemy, camera)
            else:
                x, y, w, h = placement.rect
                is_visible = (
                    x < camera.viewport_width
                    and x + w > 0
                    and y < camera.viewport_height
                    and y + h > 0
                )
            if is_visible:
                visible.setdefault(enemy.kind, enemy.id)
        return visible

    def first_sight_subject_clear(self, target_id: str) -> bool:
        enemy = self.model.enemy_by_id(target_id)
        if enemy is None or self.renderer is None:
            return False
        camera = self.scene_camera(self.camera())
        placement = self.renderer.enemy_sprite_placement(self.model, enemy, camera)
        if placement is None:
            return False
        x, y, w, h = placement.rect
        panel = self.office_rect(40, 126, 432, 100)
        return y >= self.office_rect(0, 48, 0, 0).y and y + h < panel.y

    def update_first_sight(self, elapsed: float) -> bool:
        if getattr(self, "swarm_test_field_active", False):
            return False
        if self.july_active():
            self.first_sight_conversation = None
            return False
        queue = getattr(self, "first_sight_queue", None)
        if queue is None:
            return False
        visible = self.first_sight_visible_targets()
        queue.observe(visible, self.first_sight_seen, elapsed)
        conversation = self.first_sight_conversation
        safe = (
            not self.model.world_paused
            and self.model.combat_session is None
            and self.field_conversation is None
            and self.field_transition is None
            and self.week_transition is None
            and not self.camera_controller.freezes_world
        )
        if conversation is not None:
            # Do not continue pointing at a target that has left the frame.
            if not safe or visible.get(conversation.kind) != conversation.target_id:
                self.first_sight_conversation = None
                queue.finish()
                return False
            self.clear_world_input_latches()
            self.model.cancel_auto_move()
            if conversation.wait_release:
                if not self.travel_input_held():
                    conversation.wait_release = False
                return True
            if self.key_pressed("KEY_ESCAPE", "KEY_X") or self.mouse_pressed_in(
                self.site_cancel_rect()
            ):
                self.first_sight_conversation = None
                queue.finish()
                return True
            if self.key_pressed("KEY_RETURN", "KEY_Z") or self.mouse_pressed_in(
                self.office_rect(40, 126, 432, 100)
            ):
                if conversation.index + 1 < len(conversation.lines):
                    conversation.index += 1
                    conversation.wait_release = True
                else:
                    self.first_sight_seen.add(conversation.kind)
                    self.first_sight_conversation = None
                    queue.finish()
                    self.checkpoint_progress()
                return True
            return True
        eligible = set(visible.values())
        conversation = queue.begin(self.first_sight_seen, safe, eligible)
        if conversation is not None:
            self.first_sight_conversation = conversation
            enemy = self.model.enemy_by_id(conversation.target_id)
            if enemy.state == "IDLE":
                enemy.state = "APPROACH"
            self.clear_world_input_latches()
            self.model.cancel_auto_move()
            return True
        return False

    def update_play_screen(self, elapsed: float) -> None:
        pyxel = self.pyxel
        if pyxel.btnp(pyxel.KEY_ESCAPE):
            if self.model.world_paused:
                self.process_events(self.model.cancel_interaction())
                self.camera_controller.cancel_focus()
            self.screen = AppScreen.PAUSE
            self.pointer.cancel()
            self.cancel_double_tap_move_gesture()
            self.pending_auto_move_goal = None
            self.pending_cancel_auto_move = False
            self.model.cancel_auto_move()
            return
        if self.mouse_pressed_in(self.pause_button_rect()):
            self.enter_pause_from_play()
            return
        if self.mouse_pressed_in(self.sound_button_rect()):
            self.audio.toggle_mute()
            return

        self.handle_debug_camera_shortcuts()
        if (
            self.model.interaction is None
            and self.model.combat_session is None
            and self.office.active_field_task is not None
            and self.mouse_pressed_in(self.field_return_button_rect())
            and self.complete_office_field_task()
        ):
            return
        if self.model.world_paused:
            self.pointer.cancel()
            self.cancel_double_tap_move_gesture()
            self.pending_auto_move_goal = None
            self.pending_cancel_auto_move = False
            interaction = self.model.interaction
            if interaction is not None and interaction.kind in {"water_refill", "energy_refill"}:
                if self.mouse_pressed_in(self.interact_button_rect()):
                    self.process_events(self.model.cancel_interaction())
                    self.camera_controller.cancel_focus()
                    self.update_camera_controller(elapsed)
                    return
                if pyxel.btnp(pyxel.KEY_RETURN):
                    self.process_events(self.model.complete_interaction())
                    self.update_camera_controller(elapsed)
                    return
            elif interaction is not None and interaction.kind == "inspect":
                if isinstance(getattr(self, "field_conversation", None), CollectibleSaveRetry):
                    if self.key_pressed("KEY_X") or self.mouse_pressed_in(self.site_cancel_rect()):
                        self.process_events(self.model.cancel_interaction())
                        self.camera_controller.cancel_focus()
                    elif pyxel.btnp(pyxel.KEY_RETURN) or self.mouse_pressed_in(
                        self.collectible_retry_rect()
                    ):
                        self.advance_field_conversation()
                    self.update_camera_controller(elapsed)
                    return
                if getattr(self, "field_conversation", None) is not None:
                    if self.field_conversation.target_id in (
                        set(SITE_FACTS) | W4_TARGETS | JULY_TARGETS | {KEY_ID}
                    ) and (
                        self.key_pressed("KEY_X") or self.mouse_pressed_in(self.site_cancel_rect())
                    ):
                        self.process_events(self.model.cancel_interaction())
                        self.camera_controller.cancel_focus()
                    elif self.inspect_completion_requested():
                        self.advance_field_conversation()
                    self.update_camera_controller(elapsed)
                    return
                if not self.inspect_completion_requested():
                    paused_events = self.model.update_paused(elapsed)
                    self.update_camera_controller(elapsed)
                    self.process_events(paused_events)
                    self.effects.update(elapsed, self.model)
                    return
                self.process_events(self.model.complete_interaction())
                self.camera_controller.cancel_focus()
                self.update_camera_controller(elapsed)
                return
            paused_events = self.model.update_paused(elapsed)
            self.update_camera_controller(elapsed)
            self.process_events(paused_events)
            self.effects.update(elapsed, self.model)
            return

        input_camera = self.camera()
        if self.camera_controller.freezes_world:
            self.pointer.cancel()
            self.cancel_double_tap_move_gesture()
            self.pending_auto_move_goal = None
            self.pending_cancel_auto_move = False
            self.model.cancel_auto_move()
            self.update_camera_controller(elapsed)
            self.effects.update(elapsed, self.model)
            return

        keyboard_intent = self.keyboard_intent()
        pointer_intent = self.pointer_intent(elapsed)
        ui_button_intent = self.ui_button_intent()
        ground_pointer_cancel_intent = self.ground_pointer_cancel_intent()
        double_tap_intent = self.double_tap_move_intent(elapsed, self.scene_camera(input_camera))
        if keyboard_intent.action_pressed or ui_button_intent.action_pressed:
            self.pending_action_pressed = True
        if keyboard_intent.interact_pressed or ui_button_intent.interact_pressed:
            self.pending_interact_pressed = True
        base_intent = merge_intents(
            keyboard_intent,
            pointer_intent,
            ui_button_intent,
            ground_pointer_cancel_intent,
            double_tap_intent,
        )
        if base_intent.auto_move_goal_x is not None and base_intent.auto_move_goal_z is not None:
            self.pending_auto_move_goal = (
                base_intent.auto_move_goal_x,
                base_intent.auto_move_goal_z,
            )
            self.pending_cancel_auto_move = False
        elif base_intent.cancel_auto_move:
            self.pending_cancel_auto_move = True
        if self.update_hitstop(elapsed, base_intent):
            return

        self.accumulator += elapsed
        fixed_dt = self.runtime.fixed_dt
        max_steps = int(self.runtime.raw["simulation"]["max_steps_per_callback"])
        steps = 0
        all_events = []
        while self.accumulator >= fixed_dt and steps < max_steps:
            first_step = steps == 0
            pending_auto_move_goal = self.pending_auto_move_goal if first_step else None
            one_shot_auto_goal_x = (
                pending_auto_move_goal[0] if pending_auto_move_goal is not None else None
            )
            one_shot_auto_goal_z = (
                pending_auto_move_goal[1] if pending_auto_move_goal is not None else None
            )
            one_shot_cancel_auto_move = self.pending_cancel_auto_move if first_step else False
            step_intent = InputIntent(
                screen_x=base_intent.screen_x,
                screen_y=base_intent.screen_y,
                strength=base_intent.strength,
                barrier=base_intent.barrier,
                action_pressed=self.pending_action_pressed,
                interact_pressed=self.pending_interact_pressed,
                auto_move_goal_x=one_shot_auto_goal_x,
                auto_move_goal_z=one_shot_auto_goal_z,
                cancel_auto_move=one_shot_cancel_auto_move,
            )
            self.pending_action_pressed = False
            self.pending_interact_pressed = False
            model_camera = (
                self.scene_camera(input_camera)
                if self.model.combat_session is not None
                else input_camera
            )
            events = self.model.step(
                step_intent,
                model_camera,
                fixed_dt,
                movement_camera=self.scene_camera(input_camera),
                # Screen visibility/selection must match the displayed scene.
                # Keep simulation, buddy axes and authored combat camera separate.
                selection_camera=self.selection_camera(input_camera),
                before_enemy_update=lambda: (
                    self.update_august_sightings(0.0) or self.update_first_sight(0.0)
                ),
            )
            if self.renderer is not None and not self.model.sighting_locked:
                self.renderer.update_abnormal_urchin_arms(
                    self.model,
                    model_camera,
                    fixed_dt,
                )
            if first_step:
                self.pending_auto_move_goal = None
                self.pending_cancel_auto_move = False
            all_events.extend(events)
            self.accumulator -= fixed_dt
            steps += 1
            if (
                self.model.world_paused
                or getattr(self, "sighting_retry_site", None) is not None
                or (
                    (
                        self.model.combat_session is not None
                        or getattr(self.model, "swarm_field", None) is not None
                    )
                    and counter_guide.unseen(self, counter_guide.current(self.model))
                )
                or getattr(self, "first_sight_conversation", None) is not None
            ):
                self.accumulator = 0.0
                break

        self.update_camera_controller(elapsed)

        if steps >= max_steps and self.accumulator >= fixed_dt:
            self.accumulator = 0.0
            self.model.debug.discarded_elapsed_count += 1
        self.model.debug.fixed_steps_last_callback = steps
        self.process_events(all_events)
        self.effects.update(elapsed, self.model)

    def process_events(self, events) -> None:
        if not events:
            return
        for event in events:
            if event.kind.startswith("swarm_"):
                self.process_swarm_event(event)
            if event.kind == "combat_started":
                self.combat_camera_restore = None
                self.combat_camera_snapshot_zoom = self.camera_zoom(self.camera())
            elif event.kind == "combat_restored":
                self.start_combat_camera_restore()
                if self.office_field_event_matches(event.actor_id):
                    self.record_office_field_event(event)
            elif event.kind == "discharge_succeeded":
                if not bool(
                    event.payload.get("combat_counter")
                ) and self.office_field_event_matches(event.target_id):
                    self.record_office_field_event(event)
            elif event.kind == "action_denied":
                self.set_denied_reason(str(event.payload.get("reason", "denied")))
            elif event.kind == "inspection_completed":
                if (event.target_id or "").startswith("collectible_"):
                    self.field_conversation = None
                    continue
                if event.target_id in W4_TARGETS and getattr(
                    self, "work_week", WorkWeek()
                ) == WorkWeek(6, 4):
                    self.office.plant_progress.complete_target(event.target_id)
                elif self.july_active() and event.target_id in JULY_TARGETS:
                    self.office.july_progress.complete_target(event.target_id)
                elif self.is_site_target(event.target_id):
                    self.current_east_site_progress().complete(event.target_id)
                else:
                    self.record_office_field_event(event)
                self.field_conversation = None
            elif event.kind == "interaction_cancelled":
                if event.target_id in W4_TARGETS and getattr(
                    self, "work_week", WorkWeek()
                ) == WorkWeek(6, 4):
                    self.office.plant_progress.pending_completion = None
                    self.office.plant_progress.pending_delivery = None
                if self.july_active() and event.target_id in JULY_TARGETS:
                    self.office.july_progress.pending_completion = None
                if self.is_site_target(event.target_id):
                    self.current_east_site_progress().pending_completion = None
                self.field_conversation = None
            elif event.kind == "interaction_started" and event.target_id is not None:
                from drift_with_me.july_week2 import SITES

                if self.begin_patrol_target(event.target_id):
                    continue

                if self.week4_active() and event.target_id in {
                    "jul_w4_park_check",
                    FLOWERBED_FUJI_ID,
                    FLOWERBED_ID,
                }:
                    self.process_events(self.model.cancel_interaction())
                    self.begin_week4_target(
                        "fuji" if event.target_id == FLOWERBED_FUJI_ID else event.target_id
                    )
                    continue
                if self.week3_active() and event.target_id in {
                    "jul_w3_small_fuji",
                    "jul_w3_small_nw",
                    "jul_w3_parent",
                    FLOWERBED_FUJI_ID,
                    FLOWERBED_ID,
                }:
                    self.process_events(self.model.cancel_interaction())
                    self.begin_week3_target(
                        "fuji" if event.target_id == FLOWERBED_FUJI_ID else event.target_id
                    )
                    continue
                if self.week2_active() and event.target_id in SITES:
                    self.process_events(self.model.cancel_interaction())
                    self.begin_week2_observation(event.target_id)
                    continue
                if event.target_id in {FLOWERBED_ID, FLOWERBED_FUJI_ID} and getattr(
                    self.model, "flowerbed_visible", False
                ):
                    self.process_events(self.model.cancel_interaction())
                    self.start_flowerbed_visit(event.target_id)
                    continue
                target = self.world.object_by_id(event.target_id)
                if target is not None:
                    target = self.model.presentation_object(target)
                self.begin_field_conversation(event.target_id)
                interaction_kind = str(event.payload.get("interaction_kind", ""))
                hold_sec = (
                    math.inf
                    if interaction_kind == "inspect"
                    else float(event.payload.get("duration_sec", 0.8)) + 0.15
                )
                if interaction_kind == "water_refill":
                    self.camera_controller.start_focus_point(
                        self.player_focus_point(), hold_sec=hold_sec
                    )
                elif interaction_kind == "energy_refill":
                    self.camera_controller.start_focus_point(
                        self.buddy_focus_point(), hold_sec=hold_sec
                    )
                elif target is not None:
                    self.camera_controller.start_focus_demo(target, hold_sec=hold_sec)
                else:
                    enemy = self.model.enemy_by_id(event.target_id)
                    if enemy is not None:
                        self.camera_controller.start_focus_point(
                            self.enemy_focus_point(enemy), hold_sec=hold_sec
                        )
        camera_reaction_delay = self.request_hitstop_from_events(events)
        self.exploration_feedback.process(events, self.model)
        self.effects.process_events(
            [
                e
                for e in events
                if not (self.exploration_feedback.enabled and e.kind == "resource_refilled")
            ],
            self.model,
            camera_reaction_delay=camera_reaction_delay,
            camera_reactions_allowed=self.combat_camera_reactions_allowed(),
        )
        self.audio.play_events(
            [
                e
                for e in events
                if self.exploration_feedback.enabled
                or e.kind not in {"collectible_claimed", "resource_refilled", "interaction_started"}
            ]
        )

    def is_site_target(self, target):
        week = getattr(self, "work_week", WorkWeek())
        if target == KEY_ID:
            return week == WorkWeek(6, 3)
        return week.month == 6 and week.number <= 3 and target in SITE_FACTS

    def current_east_site_progress(self):
        if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 3):
            return self.office.site_progress
        return self.east_site_progress

    def begin_field_conversation(self, target_id: str) -> None:
        self.field_conversation = None
        if self.begin_collectible_conversation(target_id):
            return
        interaction = self.model.interaction
        if self.july_active() and target_id in JULY_TARGETS and interaction is not None:
            lines, index = self.office.july_progress.begin(target_id)
            self.field_conversation = FieldConversation(
                target_id, lines, index, target_speaker=self.july_target_speaker(target_id)
            )
            return
        if (
            target_id in W4_TARGETS
            and getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 4)
            and interaction is not None
            and interaction.kind == "inspect"
            and interaction.object_id == target_id
        ):
            lines, index = self.office.plant_progress.begin(target_id)
            self.field_conversation = FieldConversation(
                target_id, lines, index, target_speaker=NPC_SPEAKERS.get(target_id)
            )
            return
        if (
            self.is_site_target(target_id)
            and interaction is not None
            and interaction.kind == "inspect"
            and interaction.object_id == target_id
        ):
            if not hasattr(self, "east_site_progress"):
                self.east_site_progress = EastSiteProgress()
            lines, index = self.current_east_site_progress().begin(target_id)
            self.field_conversation = FieldConversation(target_id, lines, index)
            return
        office = getattr(self, "office", None)
        if office is None:
            return
        task = office.active_field_task
        session = self.office.current_session
        interaction = self.model.interaction
        if (
            task is None
            or session is None
            or interaction is None
            or interaction.kind != "inspect"
            or task.case_id != "OFF-PROT-003"
        ):
            return
        progress = session.field_progress
        repeated = target_id in progress.conversations_completed
        lines = observation_conversation(
            target_id,
            session.asked_question_ids,
            repeated,
            self.model.config["simulation"]["day_phase"] == "day",
        )
        if lines:
            index = (
                0
                if repeated
                else min(progress.conversation_positions.get(target_id, 0), len(lines) - 1)
            )
            self.field_conversation = FieldConversation(target_id, lines, index)

    def advance_field_conversation(self) -> bool:
        conversation = getattr(self, "field_conversation", None)
        session = self.office.current_session
        if conversation is None or self.model.interaction is None:
            return False
        if conversation.target_id.startswith("collectible_"):
            return self.advance_collectible_conversation()
        if self.july_active() and conversation.target_id in JULY_TARGETS:
            if self.model.interaction.object_id != conversation.target_id:
                return False
            progress = self.office.july_progress
            if conversation.index + 1 < len(conversation.lines):
                conversation.index += 1
                progress.positions[conversation.target_id] = conversation.index
            else:
                progress.pending_completion = conversation.target_id
                self.process_events(self.model.complete_interaction())
                self.camera_controller.cancel_focus()
                self.field_conversation = None
            return True
        if conversation.target_id in W4_TARGETS and getattr(
            self, "work_week", WorkWeek()
        ) == WorkWeek(6, 4):
            if self.model.interaction.object_id != conversation.target_id:
                return False
            progress = self.office.plant_progress
            if conversation.index + 1 < len(conversation.lines):
                conversation.index += 1
                progress.positions[conversation.target_id] = conversation.index
            else:
                progress.pending_completion = conversation.target_id
                self.process_events(self.model.complete_interaction())
                self.camera_controller.cancel_focus()
                self.field_conversation = None
            return True
        if self.is_site_target(conversation.target_id):
            if self.model.interaction.object_id != conversation.target_id:
                return False
            progress = self.current_east_site_progress()
            if conversation.index + 1 < len(conversation.lines):
                conversation.index += 1
                progress.positions[conversation.target_id] = conversation.index
            else:
                progress.pending_completion = conversation.target_id
                self.process_events(self.model.complete_interaction())
                self.camera_controller.cancel_focus()
                self.field_conversation = None
            return True
        if session is None:
            return False
        if conversation.index + 1 < len(conversation.lines):
            conversation.index += 1
            session.field_progress.conversation_positions[conversation.target_id] = (
                conversation.index
            )
            return True
        session.field_progress.conversations_completed.add(conversation.target_id)
        session.field_progress.conversation_positions.pop(conversation.target_id, None)
        self.process_events(self.model.complete_interaction())
        self.camera_controller.cancel_focus()
        self.field_conversation = None
        return True

    def record_office_field_event(self, event) -> None:
        office = getattr(self, "office", None)
        if office is None:
            return
        if self.is_site_target(event.target_id):
            return
        session = office.current_session
        if (
            self.office.active_field_task is None
            or session is None
            or self.office.active_field_task.case_id != "OFF-PROT-003"
        ):
            return
        progress = session.field_progress
        if event.event_id < progress.event_floor or event.event_id <= progress.last_event_id:
            return
        progress.last_event_id = event.event_id
        if event.kind == "inspection_completed":
            progress.observe(event.target_id)
        elif event.kind in {"combat_restored", "discharge_succeeded"}:
            target_id = event.actor_id if event.kind == "combat_restored" else event.target_id
            if target_id != ANOMALY_ID:
                return
            enemy = self.model.enemy_by_id(target_id)
            progress.enemy_ids.add(target_id)
            if enemy is not None and enemy.state == "DEFEATED":
                progress.dealt_target_ids.add(target_id)
            elif event.kind == "combat_restored":
                outcome = event.payload.get("combat_outcome")
                if outcome == "player_knockback":
                    progress.interrupted = True
                elif outcome == "deflect":
                    progress.observations["anomaly_repelled"] = (
                        "異常個体を押し返し、距離を取りました。"
                    )
                elif outcome == "capture":
                    progress.observations["anomaly_temporarily_captured"] = (
                        "異常個体を一時的に泡で止めました。"
                    )

    def office_field_event_matches(self, target_id: str | None) -> bool:
        office = getattr(self, "office", None)
        task = None if office is None else office.active_field_task
        return (
            task is not None
            and task.completion_condition_id == "inspect_anomaly_source"
            and target_id == "urchin_abnormal_04"
        )

    def update_hitstop(self, elapsed: float, intent: InputIntent) -> bool:
        if self.hitstop_remaining <= 0.0:
            return False
        if not intent.barrier:
            self.model.player.barrier_active = False
        self.hitstop_remaining = max(0.0, self.hitstop_remaining - max(0.0, elapsed))
        self.accumulator = 0.0
        self.model.debug.fixed_steps_last_callback = 0
        self.effects.update(elapsed, self.model)
        return True

    def request_hitstop_from_events(self, events) -> float:
        effects_config = self.runtime.raw["effects"]
        if not bool(effects_config.get("hitstop_enabled", False)):
            return 0.0
        event_durations = effects_config.get("hitstop_event_ms", {})
        cap_sec = float(effects_config.get("hitstop_hard_cap_ms", 66.6666666667)) / 1000.0
        requested = 0.0
        for event in events:
            if event.event_id in self._processed_hitstop_event_ids:
                continue
            duration_ms = float(event_durations.get(event.kind, 0.0))
            if duration_ms <= 0.0:
                continue
            self._processed_hitstop_event_ids.add(event.event_id)
            requested = max(requested, min(duration_ms / 1000.0, cap_sec))
        if requested > 0.0:
            self.hitstop_remaining = max(self.hitstop_remaining, requested)
            self.accumulator = 0.0
            return self.hitstop_remaining
        return 0.0

    def player_focus_point(self) -> Vec3:
        return Vec3(
            self.model.player.x,
            self.model.player_cube_size * 0.5,
            self.model.player.z,
        )

    def buddy_focus_point(self) -> Vec3:
        return Vec3(
            self.model.buddy.x,
            max(0.0, self.model.buddy.y - self.model.buddy_cube_size),
            self.model.buddy.z,
        )

    def enemy_focus_point(self, enemy) -> Vec3:
        return Vec3(enemy.x, max(6.0, self.model.enemy_radius(enemy)), enemy.z)

    def combat_camera_reactions_allowed(self) -> bool:
        return (
            self.camera_controller.mode_name in {"FOLLOW", "OVERVIEW"}
            and self.camera_controller.base_blend is None
        )

    def handle_debug_camera_shortcuts(self) -> None:
        pyxel = self.pyxel
        focus_key = getattr(pyxel, "KEY_F", None)
        pan_key = getattr(pyxel, "KEY_P", None)
        if focus_key is not None and pyxel.btnp(focus_key):
            focus_target = self.nearest_focus_object()
            if focus_target is not None:
                self.camera_controller.start_focus_demo(focus_target)
        if pan_key is not None and pyxel.btnp(pan_key):
            self.camera_controller.start_pan_demo()

    def nearest_focus_object(self):
        inspectables = [obj for obj in self.world.objects if obj.inspectable]
        if not inspectables:
            return None
        return min(
            inspectables,
            key=lambda obj: (
                (obj.x - self.model.player.x) ** 2 + (obj.z - self.model.player.z) ** 2,
                obj.id,
            ),
        )

    def keyboard_intent(self) -> InputIntent:
        pyxel = self.pyxel
        action_mode = self.action_button_mode()
        screen_x = float(pyxel.btn(pyxel.KEY_RIGHT) or pyxel.btn(pyxel.KEY_D))
        screen_x -= float(pyxel.btn(pyxel.KEY_LEFT) or pyxel.btn(pyxel.KEY_A))
        screen_y = float(pyxel.btn(pyxel.KEY_DOWN) or pyxel.btn(pyxel.KEY_S))
        screen_y -= float(pyxel.btn(pyxel.KEY_UP) or pyxel.btn(pyxel.KEY_W))
        direction = normalize2(screen_x, screen_y)
        strength = 1.0 if abs(screen_x) > 0.0 or abs(screen_y) > 0.0 else 0.0
        action_down = pyxel.btn(pyxel.KEY_X)
        return InputIntent(
            screen_x=direction.x,
            screen_y=direction.y,
            strength=strength,
            barrier=pyxel.btn(pyxel.KEY_SPACE) or (action_mode == "GUARD" and action_down),
            action_pressed=False if action_mode == "GUARD" else pyxel.btnp(pyxel.KEY_X),
            interact_pressed=pyxel.btnp(pyxel.KEY_E),
        )

    def clamp_pointer_position(self, x: float, y: float) -> tuple[float, float]:
        max_x = float(self.runtime.screen_width - 1)
        max_y = float(self.runtime.screen_height - 1)
        return max(0.0, min(max_x, x)), max(0.0, min(max_y, y))

    def pointer_intent(self, elapsed: float) -> InputIntent:
        pointer = self.pointer_snapshot
        return self.pointer.update(
            down=pointer.down,
            x=pointer.x,
            y=pointer.y,
            dt=elapsed,
            ui_rects=self.active_ui_rects(),
            pressed=pointer.pressed,
        )

    def ground_pointer_cancel_intent(self) -> InputIntent:
        pointer = self.pointer_snapshot
        if not pointer.pressed:
            return InputIntent()
        if any(rect.contains(pointer.x, pointer.y) for rect in self.active_ui_rects()):
            return InputIntent()
        return InputIntent(cancel_auto_move=True)

    def double_tap_move_intent(
        self, elapsed: float, camera: CameraState | AffineCameraState
    ) -> InputIntent:
        if not bool(self.runtime.raw.get("auto_move", {}).get("enabled", False)):
            return InputIntent()
        pointer = self.pointer_snapshot
        request = self.double_tap_move.update(
            down=pointer.down,
            x=pointer.x,
            y=pointer.y,
            dt=elapsed,
            ui_rects=self.active_ui_rects(),
            camera=camera,
            accepting_world_input=self.hitstop_remaining <= 0.0,
            pressed=pointer.pressed,
        )
        if request is None:
            return InputIntent()

        point = self.screen_to_ground(request.camera, request.screen_x, request.screen_y)
        if point is None or not self.world.walkable_rect.contains_point(point.x, point.y):
            self.reject_auto_move_goal("auto_move_blocked")
            return InputIntent()
        if self.foreground_object_blocks_ground_pick(
            request.camera, request.screen_x, request.screen_y, point.x, point.y
        ) and not self.world.collides_player(
            point.x, point.y, self.model.player_solid_half_x, self.model.player_solid_half_z
        ):
            self.reject_auto_move_goal("auto_move_blocked")
            return InputIntent()
        return InputIntent(auto_move_goal_x=point.x, auto_move_goal_z=point.y)

    def screen_to_ground(
        self, camera: CameraState | AffineCameraState, screen_x: float, screen_y: float
    ):
        if isinstance(camera, AffineCameraState):
            return screen_to_ground_affine(camera, screen_x, screen_y)
        return screen_to_ground_point(camera, screen_x, screen_y)

    def foreground_object_blocks_ground_pick(
        self,
        camera: CameraState | AffineCameraState,
        screen_x: float,
        screen_y: float,
        ground_x: float,
        ground_z: float,
    ) -> bool:
        auto_move = self.runtime.raw.get("auto_move", {})
        if not bool(auto_move.get("foreground_pick_block_enabled", True)):
            return False
        renderer = self.renderer
        if renderer is None:
            return False
        ground_projection = camera.project(Vec3(ground_x, 0.0, ground_z))
        if ground_projection is None:
            return False
        margin = self.foreground_pick_margin_px()
        for obj in self.world.objects:
            if obj.kind == "construction_collision":
                continue
            if not (obj.solid or obj.occludes_player or obj.inspectable):
                continue
            obj_depth = renderer.object_occlusion_depth(obj, camera)
            if obj_depth is None or obj_depth > ground_projection.depth + 1e-6:
                continue
            bounds = renderer.object_ground_pick_block_bounds(obj, camera)
            if bounds is not None and bounds.contains(screen_x, screen_y, margin):
                return True
        return False

    def foreground_pick_margin_px(self) -> float:
        auto_move = self.runtime.raw.get("auto_move", {})
        ui_scale = self.runtime.screen_height / float(
            self.runtime.raw["display"]["reference_ui_height"]
        )
        return float(auto_move.get("foreground_pick_margin_ref_px", 2.0)) * ui_scale

    def reject_auto_move_goal(self, reason: str) -> None:
        self.model.cancel_auto_move()
        self.pending_auto_move_goal = None
        self.set_denied_reason(reason)
        self.audio.play_preview("action_denied")

    def set_denied_reason(self, reason: str) -> None:
        self.last_denied_reason = reason
        self.last_denied_remaining = self.denied_feedback_duration()

    def update_denied_feedback(self, elapsed: float) -> None:
        if not self.last_denied_reason:
            self.last_denied_remaining = 0.0
            return
        remaining = getattr(self, "last_denied_remaining", 0.0)
        if remaining <= 0.0:
            self.last_denied_reason = ""
            self.last_denied_remaining = 0.0
            return
        self.last_denied_remaining = max(0.0, remaining - max(0.0, elapsed))
        if self.last_denied_remaining <= 0.0:
            self.last_denied_reason = ""

    def denied_feedback_duration(self) -> float:
        return max(0.0, float(self.runtime.raw.get("ui", {}).get("denied_feedback_sec", 1.2)))

    def location_label_duration(self) -> float:
        return max(0.0, float(self.runtime.raw.get("ui", {}).get("location_label_sec", 2.4)))

    def show_location_label(self) -> None:
        self.location_label_remaining = self.location_label_duration()

    def update_location_label(self, elapsed: float) -> None:
        remaining = getattr(self, "location_label_remaining", 0.0)
        if remaining <= 0.0:
            self.location_label_remaining = 0.0
            return
        self.location_label_remaining = max(0.0, remaining - max(0.0, elapsed))

    def location_label_visible(self) -> bool:
        return (
            bool(getattr(self, "debug_enabled", False))
            or getattr(self, "location_label_remaining", 0.0) > 0.0
        )

    def ui_button_intent(self) -> InputIntent:
        action_mode = self.action_button_mode()
        if action_mode == "GUARD":
            return InputIntent(barrier=self.mouse_down_in(self.action_button_rect()))
        return InputIntent(
            action_pressed=self.mouse_pressed_in(self.action_button_rect()),
            interact_pressed=self.mouse_pressed_in(self.interact_button_rect()),
        )

    def mouse_pressed_in(self, rect: Rect) -> bool:
        pointer = self.pointer_snapshot
        return pointer.pressed and rect.contains(pointer.x, pointer.y)

    def mouse_down_in(self, rect: Rect) -> bool:
        pointer = self.pointer_snapshot
        return pointer.down and rect.contains(pointer.x, pointer.y)

    def inspect_completion_requested(self) -> bool:
        pyxel = self.pyxel
        if pyxel.btnp(pyxel.KEY_RETURN):
            return True
        pointer = self.pointer_snapshot
        if not pointer.pressed:
            return False
        if getattr(self, "field_conversation", None) is not None:
            return self.office_rect(40, 126, 432, 100).contains(pointer.x, pointer.y)
        if self.interaction_done_button_rect().contains(pointer.x, pointer.y):
            return True
        return not self.inspect_panel_rect().contains(pointer.x, pointer.y)

    def active_ui_rects(self) -> tuple[Rect, ...]:
        screen = getattr(self, "screen", AppScreen.PLAY)
        if screen == AppScreen.START:
            return (
                self.continue_button_rect(),
                self.new_game_button_rect(),
                self.sound_button_rect(),
                *(rect for _, rect in self.language_button_rects()),
            )
        if self.water_reset_confirmation_visible():
            return (
                self.resume_button_rect(),
                self.pause_reset_button_rect(),
                *(rect for _, rect in self.language_button_rects()),
            )
        if screen == AppScreen.PAUSE or self.water_settings_visible():
            return (
                self.resume_button_rect(),
                self.pause_reset_button_rect(),
                self.pause_audio_button_rect(),
                self.pause_dev_entry_button_rect(),
                *(rect for _, rect in self.language_button_rects()),
            )
        if screen == AppScreen.WATER_STUDY:
            return (
                self.water_study_close_rect(),
                self.water_study_settings_rect(),
                *(rect for _, rect in self.language_button_rects()),
            )
        if screen == AppScreen.OFFICE:
            from drift_with_me.screen_flow import resolve_state

            state = resolve_state(self)
            if not state.office_visible or state.transition is not None:
                return (
                    (self.office_next_week_rect(),)
                    if state.surface == "recovered_landscape"
                    else ()
                )
            if getattr(self, "office_consultation", None) is not None:
                return (self.office_consultation_button_rect(), self.office_dialog_rect())
            office = getattr(self, "office", None)
            case = None if office is None else office.current_case
            session = None if office is None else office.current_session
            rects: list[Rect] = [
                self.office_consultation_button_rect(),
                self.office_field_debug_rect(),
                self.office_dialog_rect(),
            ]
            if self.office_dialogue_requires_advance():
                return tuple(rects)
            if case is not None and session is not None:
                if session.asked_question_ids:
                    rects.append(self.office_answer_footer_rect())
                if session.state in {CaseState.HEARING, CaseState.READY_TO_CLASSIFY}:
                    visible_question_count = self.office_visible_question_count()
                    rects.extend(
                        self.office_question_rect(index, len(case.questions))
                        for index in range(visible_question_count)
                    )
                    rects.extend(
                        self.office_classification_rect(index)
                        for index in range(len(self.office_classification_choices()))
                    )
                else:
                    rects.append(self.office_footer_action_rect())
            else:
                rects.append(self.office_footer_action_rect())
            return tuple(rects)
        interaction = self.model.interaction
        if interaction is not None and interaction.kind == "inspect":
            if getattr(self, "field_conversation", None) is not None:
                return (
                    self.pause_button_rect(),
                    self.sound_button_rect(),
                    self.office_rect(40, 126, 432, 100),
                )
            return (
                self.pause_button_rect(),
                self.sound_button_rect(),
                self.inspect_panel_rect(),
                self.interaction_done_button_rect(),
            )
        rects = [
            self.action_button_rect(),
            self.interact_button_rect(),
            self.pause_button_rect(),
            self.sound_button_rect(),
        ]
        if interaction is not None and interaction.kind in {"water_refill", "energy_refill"}:
            rects.append(self.interaction_chip_rect())
        elif self.last_denied_reason:
            rects.append(self.tooltip_rect(two_lines=False))
        if getattr(self, "office", None) is not None and self.office.active_field_task is not None:
            rects.append(self.field_return_button_rect())
        if self.map_objectives_available() and not self.map_objectives_blocked():
            rects.append(self.map_objective_button_rect())
            if getattr(self, "map_objective_open", False):
                rects.append(self.map_objective_panel_rect())
        return tuple(rects)

    def office_rect(self, x: float, y: float, width: float, height: float) -> Rect:
        scale_x = self.runtime.screen_width / 512.0
        scale_y = self.runtime.screen_height / 236.0
        return Rect(x * scale_x, y * scale_y, width * scale_x, height * scale_y)

    def office_header_rect(self) -> Rect:
        return self.office_rect(0, 0, 512, 27)

    def office_field_debug_rect(self) -> Rect:
        return self.office_rect(330, 3, 92, 21)

    def office_consultation_button_rect(self) -> Rect:
        return self.office_rect(432, 0, 36, 27)

    def office_supervisor_portrait_rect(self) -> Rect:
        panel = self.office_visitor_rect()
        title_height = self.office_rect(0, 0, 0, 20).height
        _, font_height = self.ui_renderer.visual_vertical_metrics("office_japanese")
        title_bottom = round(panel.y + 2 + max(0, (title_height - font_height) / 2)) + font_height
        inset = 4 if self.runtime.profile.name == "high" else 3
        x = int(panel.x) + inset + 1
        y = max(int(panel.y + self.office_rect(0, 19, 0, 0).y), title_bottom + 2)
        right = int(panel.x) + int(panel.width) - inset - 1
        bottom = int(panel.y) + int(panel.height) - inset - 1
        return Rect(x, y, right - x, bottom - y)

    def office_visitor_rect(self) -> Rect:
        return self.office_rect(6, 31, 124, 173)

    def office_visitor_info_rect(self) -> Rect:
        area = self.office_supervisor_portrait_rect()
        _, height = self.ui_renderer.visual_vertical_metrics("office_japanese")
        return Rect(area.x, area.y + area.height - height, area.width, height)

    def office_visitor_portrait_rect(self) -> Rect:
        area = self.office_supervisor_portrait_rect()
        name = self.office_visitor_info_rect()
        return Rect(area.x, area.y, area.width, name.y - area.y - 4)

    @staticmethod
    def office_visitor_portrait_scale(width: int, height: int, rect: Rect) -> float:
        available = min(int(rect.width) / width, int(rect.height) / height)
        return float(math.floor(available)) if available >= 2.0 else available

    def office_dialog_rect(self) -> Rect:
        return self.office_rect(132, 31, 240, 96)

    def office_dialogue_content_rect(self) -> Rect:
        panel = self.office_dialog_rect()
        left_inset = self.office_rect(4, 0, 0, 0).x
        right_inset = self.office_rect(12, 0, 0, 0).x
        top_inset = self.office_rect(0, 18, 0, 0).y
        bottom_inset = self.office_rect(0, 0, 0, 3).height
        return Rect(
            panel.x + left_inset,
            panel.y + top_inset,
            panel.width - left_inset - right_inset,
            panel.height - top_inset - bottom_inset,
        )

    def office_questions_panel_rect(self) -> Rect:
        if self.runtime.profile.name == "low":
            return self.office_rect(132, 128, 240, 79)
        return self.office_rect(132, 131, 240, 73)

    def office_classification_panel_rect(self) -> Rect:
        return self.office_rect(376, 31, 130, 173)

    def office_footer_rect(self) -> Rect:
        return self.office_rect(0, 208, 512, 28)

    def office_answer_footer_rect(self) -> Rect:
        return self.office_rect(8, 210, 356, 23)

    def office_question_rect(self, index: int, count: int) -> Rect:
        panel = self.office_questions_panel_rect()
        heading_height = round(self.office_rect(0, 0, 0, 20).height)
        # Match the rendered frame and leave one pixel inside its inner border.
        inset = 5 if self.runtime.profile.name == "high" else 4
        gap_x = max(1, round(self.office_rect(3, 0, 0, 0).x))
        gap_y = max(1, round(self.office_rect(0, 0, 0, 1).height))
        columns = 1 if count == 1 else 2
        rows = max(1, (count + columns - 1) // columns)
        available_width = int(panel.width) - inset * 2 - gap_x * (columns - 1)
        available_height = int(panel.height) - heading_height - inset - gap_y * (rows - 1)
        column = index % columns
        row = index // columns
        left = available_width * column // columns
        right = available_width * (column + 1) // columns
        top = available_height * row // rows
        bottom = available_height * (row + 1) // rows
        return Rect(
            int(panel.x) + inset + left + column * gap_x,
            int(panel.y) + heading_height + top + row * gap_y,
            right - left,
            bottom - top,
        )

    def office_classification_rect(self, index: int) -> Rect:
        panel = self.office_classification_panel_rect()
        inset_x = self.office_rect(4, 0, 0, 0).x
        gap_x = self.office_rect(3, 0, 0, 0).x
        gap_y = self.office_rect(0, 0, 0, 3).height
        columns = 2
        column_width = (panel.width - inset_x * 2 - gap_x) / columns
        column = index % columns
        row = index // columns
        return Rect(
            panel.x + inset_x + column * (column_width + gap_x),
            panel.y
            + self.office_rect(0, 24, 0, 0).y
            + row * (self.office_rect(0, 0, 0, 27).height + gap_y),
            column_width,
            self.office_rect(0, 0, 0, 27).height,
        )

    def office_classification_feedback_rect(self) -> Rect:
        panel = self.office_classification_panel_rect()
        inset_x = self.office_rect(4, 0, 0, 0).x
        top_inset = self.office_rect(0, 88, 0, 0).y
        bottom_inset = self.office_rect(0, 0, 0, 4).height
        return Rect(
            panel.x + inset_x,
            panel.y + top_inset,
            panel.width - inset_x * 2,
            panel.height - top_inset - bottom_inset,
        )

    def office_footer_action_rect(self) -> Rect:
        return self.office_rect(376, 210, 130, 23)

    def ui_numeric_layout(self) -> dict:
        layout = getattr(self, "_ui_numeric_layout", None)
        if layout is None:
            layout = config.load_data_json("ui_numeric_layout.json")
            self._ui_numeric_layout = layout
        return layout

    def ui_profile_layout(self) -> dict:
        profiles = self.ui_numeric_layout()["profiles"]
        return profiles.get(self.runtime.profile.name, profiles["medium"])

    def ui_theme(self) -> dict:
        return self.ui_numeric_layout()["theme"]

    def ui_rect(self, name: str) -> Rect:
        rect = self.ui_profile_layout()["rects"][name]
        return Rect(float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))

    def optional_ui_rect(self, name: str, fallback: str) -> Rect:
        rects = self.ui_profile_layout()["rects"]
        rect = rects.get(name, rects[fallback])
        return Rect(float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))

    def action_button_rect(self) -> Rect:
        return self.ui_rect("primary_action")

    def action_button_visual_rect(self) -> Rect:
        return self.optional_ui_rect("primary_action_visual", "primary_action")

    def interact_button_rect(self) -> Rect:
        return self.ui_rect("context_action")

    def interact_button_visual_rect(self) -> Rect:
        return self.optional_ui_rect("context_action_visual", "context_action")

    def pause_button_rect(self) -> Rect:
        return self.ui_rect("pause_hit")

    def sound_button_rect(self) -> Rect:
        return self.ui_rect("sound_hit")

    def pause_visual_rect(self) -> Rect:
        return self.ui_rect("pause_visual")

    def sound_visual_rect(self) -> Rect:
        return self.ui_rect("sound_visual")

    def resource_panel_rect(self) -> Rect:
        return self.ui_rect("resource")

    def location_rect(self) -> Rect:
        return self.ui_rect("location")

    def wordmark_rect(self) -> Rect:
        return self.ui_rect("wordmark")

    def tooltip_rect(self, two_lines: bool) -> Rect:
        return self.ui_rect("tooltip_two" if two_lines else "tooltip_one")

    def start_button_rect(self) -> Rect:
        return Rect(self.runtime.screen_width / 2 - 70, 88, 140, 46)

    def pause_panel_rect(self) -> Rect:
        return self.ui_rect("pause_panel")

    def pause_control_rect(self, column: int, row: int) -> Rect:
        ids = (("resume", "reset"), ("pause_audio", "dev_entry"))
        return self.ui_rect(ids[row][column])

    def resume_button_rect(self) -> Rect:
        return self.ui_rect("resume")

    def pause_reset_button_rect(self) -> Rect:
        return self.ui_rect("reset")

    def pause_audio_button_rect(self) -> Rect:
        return self.ui_rect("pause_audio")

    def pause_dev_entry_button_rect(self) -> Rect:
        return self.ui_rect("dev_entry")

    def pause_fill_button_rect(self) -> Rect:
        return self.pause_audio_button_rect()

    def pause_zero_button_rect(self) -> Rect:
        return self.pause_dev_entry_button_rect()

    def pause_culling_button_rect(self) -> Rect:
        return self.pause_audio_button_rect()

    def pause_debug_button_rect(self) -> Rect:
        return self.pause_dev_entry_button_rect()

    def interaction_done_button_rect(self) -> Rect:
        return self.ui_rect("inspect_done")

    def inspect_panel_rect(self) -> Rect:
        return self.ui_rect("inspect_panel")

    def inspect_title_rect(self) -> Rect:
        return self.ui_rect("inspect_title")

    def inspect_text_rect(self) -> Rect:
        return self.ui_rect("inspect_text")

    def inspect_page_rect(self) -> Rect:
        return self.ui_rect("inspect_page")

    def interaction_chip_rect(self) -> Rect:
        profile = self.ui_profile_layout()
        rects = profile.get("rects", {})
        if "progress_chip" in rects:
            return self.ui_rect("progress_chip")
        progress_w, progress_h = profile.get("progress", [160, 64])
        width = float(progress_w)
        height = float(progress_h)
        interaction = getattr(self.model, "interaction", None)
        if interaction is None:
            return self.fallback_progress_rect(width, height)
        target_rect = self.progress_target_screen_rect(interaction)
        if target_rect is None:
            return self.fallback_progress_rect(width, height)

        gap = 12.0 if self.runtime.profile.name != "high" else 15.0
        center_x = target_rect.x + target_rect.width / 2
        center_y = target_rect.y + target_rect.height / 2
        candidates = (
            Rect(center_x - width / 2, target_rect.y - height - gap, width, height),
            Rect(target_rect.x + target_rect.width + gap, center_y - height / 2, width, height),
            Rect(target_rect.x - width - gap, center_y - height / 2, width, height),
            Rect(center_x - width / 2, target_rect.y + target_rect.height + gap, width, height),
        )
        blockers = self.progress_popup_blockers(target_rect)
        for candidate in candidates:
            rect = self.clamp_ui_rect(candidate, margin=4.0)
            if not any(self.rects_overlap(rect, blocker) for blocker in blockers):
                return rect
        return self.fallback_progress_rect(width, height)

    def fallback_progress_rect(self, width: float, height: float) -> Rect:
        x = self.runtime.screen_width / 2 - width / 2
        y = self.runtime.screen_height - height - 8.0
        return self.clamp_ui_rect(Rect(x, y, width, height), margin=4.0)

    def water_study_close_rect(self) -> Rect:
        width = 64.0 if self.runtime.profile.name != "high" else 78.0
        height = 24.0 if self.runtime.profile.name != "high" else 28.0
        return Rect(float(self.runtime.screen_width) - width - 8.0, 10.0, width, height)

    def water_study_settings_rect(self) -> Rect:
        close = self.water_study_close_rect()
        width = 100.0 if self.runtime.profile.name == "high" else 84.0
        return Rect(close.x - width - 4.0, close.y, width, close.height)

    def progress_target_screen_rect(self, interaction) -> Rect | None:
        camera = self.scene_camera(self.camera())
        if interaction.kind == "energy_refill":
            point = camera.project(self.buddy_focus_point())
            half_w = 14.0
            half_h = 18.0
        else:
            point = camera.project(self.player_focus_point())
            half_w = 16.0
            half_h = 18.0
        if point is None:
            return None
        return Rect(point.x - half_w, point.y - half_h, half_w * 2.0, half_h * 2.0)

    def progress_popup_blockers(self, target_rect: Rect) -> tuple[Rect, ...]:
        return (
            self.expand_rect(target_rect, 6.0),
            self.resource_panel_rect(),
            self.pause_button_rect(),
            self.sound_button_rect(),
            self.interact_button_rect(),
            self.action_button_rect(),
            self.location_rect(),
        )

    def clamp_ui_rect(self, rect: Rect, margin: float) -> Rect:
        x = max(margin, min(float(self.runtime.screen_width) - rect.width - margin, rect.x))
        y = max(margin, min(float(self.runtime.screen_height) - rect.height - margin, rect.y))
        return Rect(x, y, rect.width, rect.height)

    def expand_rect(self, rect: Rect, amount: float) -> Rect:
        return Rect(
            rect.x - amount,
            rect.y - amount,
            rect.width + amount * 2.0,
            rect.height + amount * 2.0,
        )

    def rects_overlap(self, a: Rect, b: Rect) -> bool:
        return (
            a.x < b.x + b.width
            and a.x + a.width > b.x
            and a.y < b.y + b.height
            and a.y + a.height > b.y
        )

    def preview_button_rects(self) -> tuple[tuple[str, Rect], ...]:
        names = self.audio.preview_events
        start_x = self.runtime.screen_width / 2 - 132
        y = 150
        return tuple(
            (name, Rect(start_x + index * 54, y, 48, 36)) for index, name in enumerate(names)
        )

    def draw(self) -> None:
        if not self.lifecycle_draw_allowed():
            return
        try:
            trace = getattr(self, "ui_trace", None)
            field_transition = getattr(self, "field_transition", None)
            draw_overlays = trace is None or not trace.sheet
            # The field transition overlays an entirely opaque rectangle here.
            # Skip only invisible base rendering; the transition and update
            # handlers, release gates, notice and trace still run normally.
            covered = draw_overlays and getattr(field_transition, "darkness", 0.0) >= 1.0
            if not covered:
                self.draw_active_scene()
            if draw_overlays:
                self.draw_week_transition()
                self.draw_field_transition()
                self.draw_collectible_notice()
            self.ui_trace_did_draw()
        finally:
            self.lifecycle_did_draw()

    def draw_active_scene(self) -> None:
        if self.screen == AppScreen.CREDITS:
            self.draw_ending()
            return
        if self.screen == AppScreen.COLLECTION_ROOM:
            self.draw_collection_room()
            return
        if getattr(self, "week_debug_menu_open", False):
            self.draw_week_debug_menu()
            return
        from drift_with_me.screen_flow import resolve_state

        state = resolve_state(self)
        if state.modal == "flowerbed_dialogue":
            self.draw_flowerbed_visit_dialogue()
            return
        if state.modal == "flowerbed_editor":
            self.draw_flowerbed_editor()
            return
        if state.office_visible and getattr(self, "office_consultation", None) is not None:
            self.draw_office()
            return
        if self.draw_august_overlay():
            return
        if getattr(self, "swarm_test_field_active", False) and self.screen in (
            AppScreen.PLAY,
            AppScreen.PAUSE,
        ):
            self.draw_play()
            if self.screen == AppScreen.PAUSE:
                self.draw_pause()
            return
        if self.draw_week4_overlay():
            return
        if self.week3_active():
            if self.office_story_report_active():
                self.draw_office()
                return
            if self.screen == AppScreen.OFFICE and self.office.week3_progress.phase == "office":
                self.draw_office()
                rect = self.office_dialog_rect()
                self.draw_panel_frame(rect, fill=0, inner=5)
                self.draw_office_section_title(rect, "調査は継続中")
                self.draw_office_wrapped_lines(
                    self.office_rect(144, 61, 216, 60),
                    (self.week3_return_guidance(),),
                    7,
                )
                self.draw_office_button(
                    self.office_footer_action_rect(), "外勤を再開", 11, text_color=0
                )
                return
            if self.screen == AppScreen.PLAY and self.office.week3_progress.active_scene:
                self.draw_week3_scene()
                if getattr(self, "week3_error", ""):
                    self.draw_week3_save_failure()
                return
            if getattr(self, "week3_dialogue", None) is not None:
                if self.screen == AppScreen.OFFICE:
                    self.draw_office()
                else:
                    self.draw_play()
                self.draw_field_conversation(self.week3_dialogue)
                if getattr(self, "week3_error", ""):
                    self.draw_office_text_in_rect(
                        self.office_rect(48, 106, 416, 18), self.week3_error, 8
                    )
                if self.week3_dialogue.target_id == "week3_return_choice":
                    go, stay = self.week2_return_choice_rects()
                    self.draw_office_button(go, "帰庁する", 11)
                    self.draw_office_button(stay, "もう少し見る", 5, text_color=7)
                elif self.week3_dialogue.target_id != "week3_report":
                    self.draw_office_text_in_rect(self.site_cancel_rect(), "やめる", 13)
                return
        if getattr(self, "week2_dialogue", None) is not None:
            if self.screen == AppScreen.OFFICE:
                self.draw_office()
            else:
                self.draw_play()
            self.draw_field_conversation(self.week2_dialogue)
            if getattr(self, "week2_save_error", ""):
                self.draw_office_text_in_rect(
                    self.office_rect(48, 106, 416, 18), self.week2_save_error, 8
                )
            if self.week2_dialogue.target_id == "week2_return_choice":
                go, stay = self.week2_return_choice_rects()
                self.draw_office_button(go, "帰庁する", 11)
                self.draw_office_button(stay, "もう少し見る", 5, text_color=7)
            elif self.week2_dialogue.target_id != "week2_report":
                self.draw_office_text_in_rect(self.site_cancel_rect(), "やめる", 13)
            return
        if getattr(self, "park_preview_week", None) is not None:
            self.draw_park_preview()
            return
        if getattr(self, "flowerbed_dialogue", None) is not None:
            self.draw_flowerbed_visit_dialogue()
            return
        if getattr(self, "flowerbed_editor", None) is not None:
            self.draw_flowerbed_editor()
            return
        if getattr(self, "ring_preview", None) is not None:
            self.draw_ring_preview()
            return
        if getattr(self, "portrait_preview", None) is not None:
            self.draw_portrait_preview()
            return
        if getattr(self, "garden_props_preview", None) is not None:
            self.draw_garden_props_preview()
            return
        if getattr(self, "nudibranch_preview", None) is not None:
            self.draw_nudibranch_preview()
            return
        if self.screen != AppScreen.OFFICE or self.office.complete:
            self._office_reading_key = None
        if self.screen == AppScreen.START:
            self.draw_start()
        elif self.screen == AppScreen.OFFICE:
            self.draw_office()
        elif self.screen == AppScreen.PAUSE:
            self.draw_play()
            self.draw_pause()
        elif self.screen == AppScreen.WATER_STUDY:
            self.draw_water_study()
        else:
            self.draw_play()
        store = getattr(self, "progress_store", None)
        if (
            self.screen != AppScreen.OFFICE
            and store is not None
            and (
                not store.available or "できません" in store.message or "前の保存" in store.message
            )
        ):
            self.draw_office_text_in_rect(self.office_rect(8, 32, 496, 15), store.message, 10)
        if self.build_label_visible():
            self.draw_build_label()
        if self.week_debug_badge_visible():
            self.draw_week_debug_button(self.week_debug_badge_rect(), "週選択・保存なし")

    def build_label_visible(self) -> bool:
        if getattr(self, "screen", AppScreen.PLAY) == AppScreen.OFFICE:
            return False
        conversation = getattr(self, "field_conversation", None)
        if conversation is not None and conversation.target_id == FUJI_ID:
            return False
        mode = str(self.runtime.raw.get("ui", {}).get("build_label_mode", "always"))
        if mode == "hidden":
            return False
        if mode == "debug":
            return bool(getattr(self, "debug_enabled", False))
        return True

    def build_label_rect(self) -> Rect:
        text = BUILD_LABEL.upper()
        scale = 1
        text_width, text_height = pixel_text_size(text, scale)
        box_width = text_width + 6
        box_height = text_height + 5
        x = self.runtime.screen_width - box_width - 4
        y = 42
        return Rect(float(x), float(y), float(box_width), float(box_height))

    def draw_build_label(self) -> None:
        text = BUILD_LABEL.upper()
        scale = 1
        rect = self.build_label_rect()
        x = int(rect.x)
        y = int(rect.y)
        box_width = int(rect.width)
        box_height = int(rect.height)
        self.pyxel.rect(x, y, box_width, box_height, 0)
        self.pyxel.rectb(x, y, box_width, box_height, 13)
        draw_pixel_text(self.pyxel, x + 3, y + 2, text, 7, scale=scale)

    def draw_combat_chance_cues(self) -> None:
        counter_guide.draw(self)

    def draw_start(self) -> None:
        self.pyxel.cls(1)
        self.draw_text_center(self.runtime.screen_width // 2, 28, "DriftWithMe", 7, scale=3)
        if self.new_game_confirmation:
            self.draw_office_text_in_rect(
                self.office_rect(56, 58, 400, 20),
                "保存していた続きは、新しい記録に替わります",
                7,
                align="center",
            )
            self.draw_office_button(self.continue_button_rect(), "新しく始める", 11, text_color=0)
            self.draw_office_button(self.new_game_button_rect(), "戻る", 5)
        else:
            if self.saved_progress is not None:
                self.draw_office_button(self.continue_button_rect(), "続きから", 11, text_color=0)
            self.draw_office_button(self.new_game_button_rect(), "はじめから", 5)
        self.draw_office_text_in_rect(
            self.office_rect(32, 149, 448, 28),
            "窓口から再開します。途中の戦闘は戻ります",
            13,
            align="center",
        )
        self.draw_office_text_in_rect(
            self.office_rect(32, 180, 448, 34), self.progress_store.message, 10, align="center"
        )
        self.draw_system_button(self.sound_button_rect(), self.sound_visual_rect(), "sound")
        self.draw_language_buttons()
        if getattr(self, "swarm_field_enabled", False):
            self.pyxel.text(8, self.runtime.screen_height - 10, "F5: SWARM FIELD TEST", 10)

    def draw_office(self) -> None:
        pyxel = self.pyxel
        pyxel.cls(1)
        header = self.office_header_rect()
        footer = self.office_footer_rect()
        pyxel.rect(0, 0, self.runtime.screen_width, int(header.height), 5)
        header_bottom = int(header.y + header.height)
        pyxel.line(0, header_bottom, self.runtime.screen_width, header_bottom, 12)
        pyxel.rect(0, int(footer.y), self.runtime.screen_width, int(footer.height), 0)
        pyxel.line(0, int(footer.y), self.runtime.screen_width, int(footer.y), 12)
        if self.office_calendar_visible():
            self.draw_office_calendar()

        debug_rect = self.office_field_debug_rect()
        field_enabled = self.week2_field_header_enabled()
        reporting = self.office_story_report_active()
        if not reporting and not (
            (self.week3_active() and self.office.week3_progress.phase == "done")
            or (self.week4_active() and self.office.week4_progress.phase == "done")
        ):
            self.draw_office_button(
                debug_rect,
                "現地確認へ",
                10 if field_enabled else 5,
                text_color=0 if field_enabled else 13,
                horizontal_padding=2,
            )

        office = self.office
        case = office.current_case
        session = office.current_session
        if case is None or session is None:
            self.draw_office_save_notice()
            self.draw_office_complete()
            return

        consulting = getattr(self, "office_consultation", None) is not None
        if not reporting:
            self.draw_office_consultation_icon()
        self.draw_office_save_notice()

        visitor_rect = self.office_visitor_rect()
        dialog_rect = self.office_dialog_rect()
        questions_rect = self.office_questions_panel_rect()
        classification_rect = self.office_classification_panel_rect()
        visible_question_count = self.office_visible_question_count()
        for rect in (visitor_rect, questions_rect, dialog_rect, classification_rect):
            self.draw_panel_frame(rect, fill=0, inner=5)

        if consulting or reporting:
            self.draw_office_section_title(visitor_rect, SUPERVISOR_NAME)
            self.draw_office_portrait(self.office_supervisor_portrait_rect(), "office_supervisor")
        else:
            self.draw_office_section_title(visitor_rect, "来訪者")
            portrait = self.office_visitor_portrait_rect()
            portrait_id, displayed_name = self.office_current_visitor_identity(case)
            self.draw_office_portrait(
                portrait,
                portrait_id,
                smile=session.state in OFFICE_PORTRAIT_SMILE_STATES
                and not (
                    session.field_result is not None
                    and session.field_result.result_code == "INTERRUPTED"
                ),
            )
            visitor_lines = (
                (displayed_name,)
                if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 4)
                or (self.week2_active() and case.case_id == "OFF-JUL-W2-RESEARCH")
                else self.office_visitor_info_lines(case)
            )
            self.draw_office_wrapped_lines(
                self.office_visitor_info_rect(),
                visitor_lines,
                color=10,
                align="center",
            )

        self.draw_office_section_title(
            dialog_rect, "外勤報告" if reporting else "上司に相談" if consulting else case.title
        )
        self.draw_office_dialogue(dialog_rect)

        if reporting:
            patrol = self.patrol_active()
            self.draw_office_section_title(questions_rect, "最終巡回" if patrol else "調査の成果")
            self.draw_office_wrapped_lines(
                self.office_rect(144, 160, 216, 42),
                ("最終巡回を終えました",)
                if patrol
                else ("北西・北東・南東の確認を記録",)
                if self.august_active()
                else ("フジと公園を確認", "花の保存済みの並びを保持")
                if self.week4_active()
                else ("装置3台を停止・回収", "原因や葉への影響は未確認"),
                7,
            )
            self.draw_office_section_title(
                classification_rect, "記録" if self.august_active() else "次週への引継ぎ"
            )
            self.draw_office_wrapped_lines(
                self.office_rect(386, 62, 112, 114),
                (
                    (
                        "巡回の記録を保管します"
                        if patrol
                        else "確認した異変の記録を保管します"
                        if self.august_active()
                        else "ユメサキ先生へ引渡し済み。機械の構造や影響は未解明です"
                        if self.week4_active()
                        else "ユメサキ先生に回収した実物を渡す予定です"
                    ),
                ),
                7,
            )
            if getattr(self, "week3_error", ""):
                self.draw_office_text_in_rect(
                    self.office_rect(144, 187, 216, 16), self.week3_error, 8
                )
            report_lines, report_index = self.office_story_report()
            label = "勤務を終える" if report_index + 1 == len(report_lines) else "次へ"
            self.draw_office_button(self.office_footer_action_rect(), label, 11, text_color=0)
            return

        self.draw_office_section_title(questions_rect, "質問")
        selected_answer = self.selected_office_answer()
        selected_answer_id = None if selected_answer is None else selected_answer[1].question_id
        for index, question in enumerate(case.questions[:visible_question_count]):
            rect = self.office_question_rect(index, len(case.questions))
            asked = question.question_id in session.asked_question_ids
            selected = self.office_focus == "questions" and index == self.office_question_index
            fill = 1 if asked else (5 if selected else 0)
            border = 13 if selected else (6 if asked else 7)
            pyxel.rect(int(rect.x), int(rect.y), int(rect.width), int(rect.height), fill)
            pyxel.rectb(int(rect.x), int(rect.y), int(rect.width), int(rect.height), border)
            self.draw_office_question_label(
                rect,
                index,
                question.button_label,
                asked,
                question.question_id == selected_answer_id,
            )

        self.draw_office_section_title(
            classification_rect,
            "処理区分" if self.office_classification_choices() else "会話で対応",
        )
        for index, classification in enumerate(self.office_classification_choices()):
            rect = self.office_classification_rect(index)
            selected = (
                self.office_focus == "classifications" and index == self.office_classification_index
            )
            chosen = session.selected_classification == classification
            classified = session.state not in {
                CaseState.HEARING,
                CaseState.READY_TO_CLASSIFY,
            }
            fill = 11 if chosen and classified else (5 if selected else 1)
            text_color = 0 if fill == 11 else 7
            self.draw_office_button(
                rect,
                self.office_classification_label(classification),
                fill,
                text_color=text_color,
                horizontal_padding=0,
            )
        if session.feedback:
            self.draw_office_wrapped_lines(
                self.office_classification_feedback_rect(),
                (session.feedback,),
                color=10,
                align="center",
            )

        self.draw_office_answer_reference()
        if session.state not in {CaseState.HEARING, CaseState.READY_TO_CLASSIFY}:
            self.draw_office_button(
                self.office_footer_action_rect(),
                self.office_footer_action_label(session.state),
                11,
                text_color=0,
            )

    @staticmethod
    def office_question_number(index: int) -> str:
        if 0 <= index < len(OFFICE_QUESTION_NUMBERS):
            return OFFICE_QUESTION_NUMBERS[index]
        return f"{index + 1}."

    def draw_office_question_label(
        self,
        rect: Rect,
        index: int,
        label: str,
        asked: bool,
        answer_selected: bool,
    ) -> None:
        base_color = 13 if asked else 7
        if getattr(self, "display_language", "ja") == "en":
            label = self.display_text(label)
            number = f"{index + 1}."
            prefix = " [x] " if asked else " "
            inner = Rect(rect.x + 3, rect.y, max(1, rect.width - 6), rect.height)
            styles = ("office_japanese_button", "office_english_small", "office_english_tiny")
            style = next(
                (
                    name
                    for name in styles
                    if self.ui_renderer.text_width(number + prefix + label, name) <= inner.width
                    and self.ui_renderer.visual_vertical_metrics(name)[1] <= inner.height
                ),
                styles[-1],
            )
            label = self.ui_renderer.fit_text(
                label,
                max(1, int(inner.width) - self.ui_renderer.text_width(number + prefix, style)),
                style,
            )
            self.draw_office_colored_text_in_rect(
                inner,
                ((number, 10 if answer_selected else base_color), (prefix + label, base_color)),
                preferred_styles=(style,),
                align="center",
            )
            return
        self.draw_office_colored_text_in_rect(
            Rect(rect.x + 3, rect.y, rect.width - 6, rect.height),
            (
                (self.office_question_number(index), 10 if answer_selected else base_color),
                (f" {'済 ' if asked else ''}{label}", base_color),
            ),
            preferred_styles=("office_japanese", "office_japanese_button"),
            align="center",
        )

    def office_answer_display_pages(self, index: int, question):
        """Keep every answer reference readable in the footer, in either locale."""
        rect = self.office_answer_footer_rect()
        english = getattr(self, "display_language", "ja") == "en"
        if english:
            text = f"Answer {index + 1}: {self.display_text(question.answer_summary)}"
        else:
            text = f"回答{self.office_question_number(index)}：{question.answer_summary}"
        wrap = self.wrap_english_display if english else self.wrap_office_dialogue_text
        styles = ("office_japanese", "office_english_small", "office_english_tiny")
        if not english:
            legacy = self.office_text_style(rect)
            if self.ui_renderer.text_width(text, legacy) <= rect.width:
                return ((text,),), legacy, 0
        for style in styles:
            _, height = self.ui_renderer.visual_vertical_metrics(style)
            capacity = max(1, int(rect.height // height))
            lines = wrap(text, int(rect.width), style)
            if len(lines) <= capacity:
                return (lines,), style, 0
        style = styles[-1]
        _, height = self.ui_renderer.visual_vertical_metrics(style)
        capacity = max(1, int(rect.height // height))
        marker = self.ui_renderer.text_width("99/99", style) + 4
        lines = wrap(text, max(1, int(rect.width - marker)), style)
        return tuple(lines[i : i + capacity] for i in range(0, len(lines), capacity)), style, marker

    def draw_office_answer_reference(self) -> None:
        selected = self.selected_office_answer()
        if selected is None:
            return
        index, question = selected
        english = getattr(self, "display_language", "ja") == "en"
        pages, style, marker = self.office_answer_display_pages(index, question)
        rect = self.office_answer_footer_rect()
        number = self.office_question_number(index)
        if not english and len(pages) == 1 and len(pages[0]) == 1:
            # Preserve the original short Japanese layout and yellow number.
            self.draw_office_colored_text_in_rect(
                rect,
                (("回答", 13), (number, 10), (f"：{question.answer_summary}", 13)),
                preferred_styles=(style,),
            )
            return
        page = min(getattr(self, "office_answer_display_page", 0), len(pages) - 1)
        lines = pages[page]
        _, height = self.ui_renderer.visual_vertical_metrics(style)
        top = rect.y + (rect.height - height * len(lines)) / 2
        for i, line in enumerate(lines):
            line_rect = Rect(rect.x, top + i * height, rect.width - marker, height)
            if not english and page == 0 and i == 0 and line.startswith(f"回答{number}"):
                self.draw_office_colored_text_in_rect(
                    line_rect,
                    (("回答", 13), (number, 10), (line[len("回答" + number) :], 13)),
                    preferred_styles=(style,),
                )
            else:
                self.draw_office_text_in_rect(
                    line_rect,
                    line,
                    13,
                    preferred_styles=(style,),
                    translate=False,
                )
        if len(pages) > 1:
            self.draw_office_text_in_rect(
                Rect(rect.x + rect.width - marker, top, marker, height),
                f"{page + 1}/{len(pages)}",
                10,
                preferred_styles=(style,),
                align="right",
                translate=False,
            )

    @staticmethod
    def office_visitor_info_lines(case: CaseDefinition) -> tuple[str, ...]:
        return (case.visitor.name,)

    def draw_office_complete(self) -> None:
        panel = self.office_rect(106, 68, 300, 96)
        self.draw_panel_frame(panel, fill=0, inner=11)
        partial_week = getattr(self, "work_week", WorkWeek()) != WorkWeek()
        self.draw_office_text_in_rect(
            self.office_rect(116, 78, 280, 34),
            "7月第4週の勤務終了"
            if self.week4_active()
            else "7月第3週の勤務終了"
            if self.week3_active()
            else "7月第2週の勤務終了"
            if self.week2_active()
            else "今週の用件はここまでです"
            if partial_week or self.august_active()
            else "本日の試行案件は完了しました",
            7,
            preferred_styles=("office_japanese", "office_japanese_button"),
            align="center",
        )
        self.draw_office_text_in_rect(
            self.office_rect(116, 116, 280, 24),
            "今週の確認を終えました"
            if partial_week or self.august_active()
            else f"{len(self.office.cases)}件の処理結果を記録しました",
            13,
            preferred_styles=("office_japanese_button", "office_japanese"),
            align="center",
        )
        self.draw_office_button(
            self.office_footer_action_rect(),
            "勤務終了・記録済み"
            if self.week2_active()
            or self.week3_active()
            or self.week4_active()
            or self.august_active()
            else "探索へ",
            11,
            text_color=0,
        )

        if self.week3_active():
            self.draw_office_wrapped_lines(
                self.office_rect(80, 168, 352, 36),
                ("次週、ユメサキ先生へ回収した実物を渡す予定です", "引継ぎは記録済みです"),
                7,
            )

        self.draw_office_text_in_rect(
            self.office_rect(8, 210, 180, 23),
            getattr(self, "work_week", WorkWeek()).label,
            13,
        )
        if self.can_begin_next_week():
            self.draw_office_button(self.office_next_week_rect(), "次の週へ", 11, text_color=0)

    def office_next_week_rect(self) -> Rect:
        return self.office_rect(232, 210, 132, 23)

    def can_begin_next_week(self) -> bool:
        week = getattr(self, "work_week", WorkWeek())
        return (
            self.screen == AppScreen.OFFICE
            and week
            in {
                WorkWeek(),
                WorkWeek(6, 2),
                WorkWeek(6, 3),
                WorkWeek(6, 4),
                WorkWeek(7, 1),
                WorkWeek(7, 2),
                WorkWeek(7, 3),
                WorkWeek(7, 4),
                WorkWeek(8, 1),
                WorkWeek(8, 2),
                WorkWeek(8, 3),
            }
            and getattr(self, "week_transition", None) is None
            and not getattr(self, "week_input_wait_for_release", False)
            and getattr(self, "office_consultation", None) is None
            and self.office.complete
            and self.office.active_field_task is None
            and all(s.state == CaseState.RESOLVED for s in self.office.sessions.values())
        )

    def begin_next_week(self) -> bool:
        if not self.can_begin_next_week():
            return False
        target = self.work_week.following()
        if target is None:
            return False
        next_office = load_week_office(target)
        if next_office is None:
            return False
        self.pending_week_office = next_office
        timing = self.runtime.raw.get("week_transition", {})
        self.week_transition = WeekTransition(
            target,
            fade_out=float(timing.get("fade_out_sec", 0.55)),
            title_hold=float(timing.get("title_hold_sec", 1.25)),
            fade_in=float(timing.get("fade_in_sec", 0.65)),
        )
        self.pointer.cancel()
        self.clear_world_input_latches()
        return True

    def apply_next_week_at_black(self) -> None:
        transition = self.week_transition
        assert transition is not None and transition.darkness == 1.0
        # Prepare first, then bind office, calendar and shared-map week together.
        # Preserve shared progress/resources while installing the next authored map.
        self.work_week, self.office, self.map_work_week = (
            transition.target,
            self.pending_week_office,
            transition.target,
        )
        install_week3_world(self, enabled=self.work_week == WorkWeek(6, 3))
        if hasattr(self, "world"):
            install_week4_world(self, enabled=self.work_week == WorkWeek(6, 4))
            install_july_world(self, enabled=self.july_active())
            if self.work_week.month >= 7:
                install_flowerbed_world(self)
        self.install_patrol()
        self.install_collectibles()
        player = getattr(getattr(self, "model", None), "player", None)
        if player is not None and self.world.collides_player(
            player.x, player.z, self.model.player_solid_half_x, self.model.player_solid_half_z
        ):
            # New fences can occupy a previously walkable tile. Do not reset inventory/resources.
            player.x, player.z = self.world.spawn_x, self.world.spawn_z
            self.model.cancel_auto_move()
            self.model.reset_manual_velocity()
            self.camera_controller.reset(Vec3(player.x, 0, player.z))
            self.model.snap_buddy(self.camera_controller.current)
        self.week_office_history[self.work_week] = self.office
        self.pending_week_office = None
        self.end_office_consultation()
        self.office_dialogue_playback = OfficeDialoguePlayback()
        self.office_answer_case_id = None
        self.office_answer_question_id = None
        self.office_focus = "questions"
        self.office_question_index = self.office_classification_index = 0
        self.screen = AppScreen.OFFICE

    def update_week_transition(self, elapsed: float) -> bool:
        transition = getattr(self, "week_transition", None)
        if transition is not None:
            transition.advance(elapsed, self.apply_next_week_at_black)
            if transition.complete:
                self.week_transition = None
                self.week_input_wait_for_release = True
                self.checkpoint_progress()
                self.pointer.cancel()
                self.clear_world_input_latches()
            return True
        if getattr(self, "week_input_wait_for_release", False):
            held = self.pointer_snapshot.down or any(
                self.pyxel.btn(getattr(self.pyxel, name))
                for name in ("KEY_RETURN", "KEY_Z", "KEY_ESCAPE", "KEY_X")
            )
            if not held:
                self.week_input_wait_for_release = False
            return True
        return False

    def draw_week_transition(self) -> None:
        transition = getattr(self, "week_transition", None)
        if transition is None:
            return
        pyxel = self.pyxel
        pyxel.dither(transition.darkness)
        try:
            pyxel.rect(0, 0, self.runtime.screen_width, self.runtime.screen_height, 0)
        finally:
            pyxel.dither(1.0)
        if transition.showing_title:
            self.draw_office_text_in_rect(
                Rect(0, self.runtime.screen_height / 2 - 18, self.runtime.screen_width, 36),
                transition.target.label,
                7,
                align="center",
            )

    def draw_office_dialogue(self, rect: Rect) -> None:
        playback = self.sync_office_dialogue_playback()
        page = self.office_dialogue_current_page(playback)
        if not page:
            self._office_reading_key = None
            return

        self.draw_office_jack(page)
        remaining = max(0, int(playback.revealed_chars))
        content_rect = self.office_dialogue_content_rect()
        line_height = content_rect.height / OFFICE_DIALOGUE_LINES_PER_PAGE
        for index, line in enumerate(page):
            visible_count = min(len(line.text), remaining)
            remaining -= visible_count
            if visible_count <= 0:
                continue
            self.draw_office_text_in_rect(
                Rect(
                    content_rect.x + line.indent_px,
                    content_rect.y + index * line_height,
                    content_rect.width - line.indent_px,
                    line_height,
                ),
                line.text[:visible_count],
                self.office_dialogue_line_color(line),
                preferred_styles=("office_japanese", "office_japanese_button"),
                translate=False,
            )

        character_count = sum(len(line.text) for line in page)
        has_next_page = (
            self.office_story_report_active()
            or playback.page_index + 1 < len(playback.pages)
            or self.office.has_pending_dialogue_step()
            or getattr(self, "office_consultation", None) is not None
        )
        if (
            int(playback.revealed_chars) >= character_count
            and has_next_page
            and getattr(self, "frame", 0) % 48 < 36
        ):
            self.draw_office_dialogue_advance_prompt(rect)

    @staticmethod
    def office_dialogue_line_color(line: OfficeDialogueLine) -> int:
        if supervisor_speaker_name(line.speaker) == SUPERVISOR_NAME:
            return OFFICE_SUPERVISOR_TEXT_COLOR
        return 10 if line.visitor else 7

    def office_jack_portrait_rect(
        self, *, reading: bool = False, portrait_time: float | None = None
    ) -> Rect | None:
        content = self.office_dialogue_content_rect()
        line_height = content.height / OFFICE_DIALOGUE_LINES_PER_PAGE
        style = self.office_text_style(
            Rect(content.x, content.y, content.width, line_height),
            ("office_japanese", "office_japanese_button"),
        )
        _, label_height = self.ui_renderer.visual_vertical_metrics(style)
        label_y = round(content.y + max(0.0, (line_height - label_height) / 2.0))
        min_top = label_y + label_height + 2
        height = 44 if reading else 32
        max_top = math.floor(content.y + content.height) - height
        if max_top < min_top:
            return None
        if reading:
            return Rect(int(content.x), min_top, 32, height)
        player = self.runtime.raw["player"]
        world_amplitude = abs(float(player["visual_hover_amplitude"])) / 2.0
        amplitude = min(world_amplitude, 1.0, max(0.0, (max_top - min_top - 1) / 2.0))
        now = (
            float(getattr(self, "presentation_time", 0.0))
            if portrait_time is None
            else portrait_time
        )
        hover = jack_idle_hover(player, now)
        mean_hover = (
            float(player["visual_hover_base"]) * float(player["visual_hover_amplitude"]) / 2.0
        )
        offset = -(hover - mean_hover) * amplitude / world_amplitude if world_amplitude else 0.0
        return Rect(int(content.x), min_top + math.ceil(amplitude) + offset, 32, 32)

    def draw_office_jack(self, page: tuple[OfficeDialogueLine, ...]) -> None:
        reading = self.office_document_reading_active(page)
        if not reading:
            self._office_reading_key = None
        if not page or page[0].speaker not in {"Jack", "ジャック"}:
            return
        assets = getattr(self, "sprite_assets", None)
        if assets is None:
            return
        configured_assets = self.runtime.raw["assets"]
        asset = assets.get(str(configured_assets["player_front_asset"]))
        if jack_blink_closed(
            self.runtime.raw["player"].get("blink", {}),
            float(getattr(self, "presentation_time", 0.0)),
        ):
            asset = assets.get(str(configured_assets["player_front_blink_asset"])) or asset
        if asset is None:
            return
        playback = getattr(self, "office_dialogue_playback", None)
        nod_at = playback.jack_nod_started_at if playback is not None else None
        pose = None
        if (
            not reading
            and nod_at is not None
            and playback.page_index == playback.jack_nod_page
            and getattr(self, "office_consultation", None) is None
            and page is self.office_dialogue_current_page(playback)
        ):
            now = float(getattr(self, "presentation_time", 0.0))
            pose = office_jack_nod.pose_index(now - nod_at)
        rect = self.office_jack_portrait_rect(
            reading=reading, portrait_time=nod_at if pose is not None else None
        )
        if rect is None:
            return
        if pose is not None:
            poses = getattr(self, "_office_jack_nod_poses", None)
            if poses is None:
                poses = self._office_jack_nod_poses = office_jack_nod.load_poses(self.pyxel)
            self.pyxel.blt(int(rect.x), round(rect.y), poses[pose], 0, 0, 32, 32, colkey=0)
            return
        frame = asset.frame()
        if reading:
            self.draw_office_document_reading(rect, frame)
            return
        self.pyxel.blt(
            int(rect.x),
            round(rect.y),
            frame.image,
            frame.u,
            frame.v,
            frame.width,
            frame.height,
            colkey=asset.definition.colkey,
        )

    def office_document_reading_active(self, page: tuple[OfficeDialogueLine, ...]) -> bool:
        case = self.office.current_case
        return bool(
            page
            and any(
                line.speaker in {"Jack", "ジャック"} and line.visual_action == "read_document"
                for line in page
            )
            and case is not None
            and case.case_id
            in {"OFF-JUN-W2-GROW", "OFF-JUN-W2-RECEIPT", "OFF-JUN-W3-YOAKE", W4_TASK_CASE}
            and getattr(self, "office_consultation", None) is None
        )

    def draw_office_document_reading(self, rect: Rect, frame) -> None:
        now = float(getattr(self, "presentation_time", 0.0))
        playback = self.current_office_dialogue_playback()
        key = (playback.signature, playback.page_index)
        if getattr(self, "_office_reading_key", None) != key:
            self._office_reading_key = key
            self._office_reading_started_at = now
        elapsed = max(0.0, now - self._office_reading_started_at)
        phase = int(elapsed / 0.35) % 4
        nod = 1.9 <= elapsed % 2.8 < 2.15
        blink = jack_blink_closed(self.runtime.raw["player"].get("blink", {}), now)
        cache = getattr(self, "_office_reading_frames", None)
        if cache is None:
            self._office_reading_frames = cache = {}
        cache_key = (frame.source_hash, phase, nod, blink)
        if cache_key not in cache:
            source = self.pyxel.images[frame.image] if isinstance(frame.image, int) else frame.image
            base = tuple(
                tuple(source.pget(frame.u + x, frame.v + y) for x in range(32)) for y in range(32)
            )
            pixels = reading_pose_pixels(base, phase, nod=nod, blink=blink)
            image = self.pyxel.Image(32, 44)
            image.set(0, 0, ["".join(format(c, "X") for c in row) for row in pixels])
            cache[cache_key] = image
        self.pyxel.blt(int(rect.x), int(rect.y), cache[cache_key], 0, 0, 32, 44, colkey=0)

    def draw_office_dialogue_advance_prompt(self, rect: Rect) -> None:
        pattern = (
            ".......77...",
            "......7AA7..",
            "777777AAAA7.",
            "7AAAAAAAAAA7",
            "77777AAAAAA7",
            ".....7AAAA7.",
            ".....7AAA7..",
            "......777...",
        )
        scale_x = self.runtime.screen_width / 512.0
        scale_y = self.runtime.screen_height / 236.0
        pixel_size = max(1, int(round(min(scale_x, scale_y))))
        icon_width = len(pattern[0]) * pixel_size
        icon_height = len(pattern) * pixel_size
        inset_x = max(1, int(round(3 * scale_x)))
        inset_y = max(1, int(round(3 * scale_y)))
        x = int(rect.x + rect.width - icon_width - inset_x)
        y = int(rect.y + rect.height - icon_height - inset_y)
        for row, pixels in enumerate(pattern):
            for column, value in enumerate(pixels):
                if value == ".":
                    continue
                self.pyxel.rect(
                    x + column * pixel_size,
                    y + row * pixel_size,
                    pixel_size,
                    pixel_size,
                    int(value, 16),
                )

    def draw_office_section_title(self, rect: Rect, title: str) -> None:
        title_height = self.office_rect(0, 0, 0, 20).height
        title_rect = Rect(rect.x + 5, rect.y + 2, rect.width - 10, title_height)
        self.draw_office_text_in_rect(
            title_rect,
            title,
            12,
            preferred_styles=("office_japanese", "office_japanese_button"),
        )

    def office_text_style(
        self,
        rect: Rect,
        preferred_styles: tuple[str, ...] = ("office_japanese", "office_japanese_button"),
    ) -> str:
        available_height = max(1, int(rect.height))
        for style_name in preferred_styles:
            _, visible_height = self.ui_renderer.visual_vertical_metrics(style_name)
            if visible_height + 2 <= available_height:
                return style_name
        return preferred_styles[-1]

    def draw_office_text_in_rect(
        self,
        rect: Rect,
        text: str,
        color: int,
        preferred_styles: tuple[str, ...] = ("office_japanese", "office_japanese_button"),
        align: str = "left",
        translate: bool = True,
    ) -> None:
        if translate:
            text = self.display_text(text)
        style_name = self.office_text_style(rect, preferred_styles)
        if translate and getattr(self, "display_language", "ja") == "en" and text.isascii():
            for smaller in ("office_english_small", "office_english_tiny"):
                if (
                    self.ui_renderer.text_width(text, style_name) <= rect.width
                    and self.ui_renderer.visual_vertical_metrics(style_name)[1] <= rect.height
                ):
                    break
                if (
                    self.ui_renderer.text_width(text, smaller)
                    < self.ui_renderer.text_width(text, style_name)
                    or self.ui_renderer.visual_vertical_metrics(smaller)[1]
                    < self.ui_renderer.visual_vertical_metrics(style_name)[1]
                ):
                    style_name = smaller
        fitted = self.ui_renderer.fit_text(text, max(1, int(rect.width)), style_name)
        text_width = self.ui_renderer.text_width(fitted, style_name)
        top_offset, visible_height = self.ui_renderer.visual_vertical_metrics(style_name)
        if align == "right":
            x = int(rect.x + rect.width - text_width)
        elif align == "center":
            x = int(rect.x + rect.width / 2 - text_width / 2)
        else:
            x = int(rect.x)
        visible_y = rect.y + max(0.0, (rect.height - visible_height) / 2.0)
        y = round(visible_y - top_offset)
        self.ui_renderer.draw(self.pyxel, x, y, fitted, color, style_name)

    def draw_office_colored_text_in_rect(
        self,
        rect: Rect,
        segments: tuple[tuple[str, int], ...],
        preferred_styles: tuple[str, ...] = ("office_japanese", "office_japanese_button"),
        align: str = "left",
    ) -> None:
        segments = tuple((self.display_text(t), c) for t, c in segments)
        style_name = self.office_text_style(rect, preferred_styles)
        total_width = sum(
            self.ui_renderer.text_width(text, style_name) for text, _color in segments
        )
        top_offset, visible_height = self.ui_renderer.visual_vertical_metrics(style_name)
        if align == "right":
            x = int(rect.x + rect.width - total_width)
        elif align == "center":
            x = int(rect.x + rect.width / 2 - total_width / 2)
        else:
            x = int(rect.x)
        visible_y = rect.y + max(0.0, (rect.height - visible_height) / 2.0)
        y = round(visible_y - top_offset)
        for text, color in segments:
            self.ui_renderer.draw(self.pyxel, x, y, text, color, style_name)
            x += self.ui_renderer.text_width(text, style_name)

    def draw_office_button(
        self,
        rect: Rect,
        label: str,
        color: int,
        text_color: int = 0,
        horizontal_padding: float = 4,
        translate: bool = True,
    ) -> None:
        self.pyxel.rect(int(rect.x), int(rect.y), int(rect.width), int(rect.height), color)
        self.pyxel.rectb(int(rect.x), int(rect.y), int(rect.width), int(rect.height), 7)
        if translate and getattr(self, "display_language", "ja") == "en":
            label = self.display_text(label)
            inner = Rect(
                rect.x + horizontal_padding,
                rect.y,
                max(1.0, rect.width - horizontal_padding * 2),
                rect.height,
            )
            # A short Latin label (or two readable lines) before any ellipsis.
            for style in ("office_japanese_button", "office_english_small", "office_english_tiny"):
                lines = self.wrap_english_display(label, int(inner.width), style)
                _, height = self.ui_renderer.visual_vertical_metrics(style)
                if len(lines) * height <= inner.height and all(
                    self.ui_renderer.text_width(line, style) <= inner.width for line in lines
                ):
                    y = inner.y + (inner.height - len(lines) * height) / 2
                    for i, line in enumerate(lines):
                        self.draw_office_text_in_rect(
                            Rect(inner.x, y + i * height, inner.width, height),
                            line,
                            text_color,
                            preferred_styles=(style,),
                            align="center",
                            translate=False,
                        )
                    return
        self.draw_office_text_in_rect(
            Rect(
                rect.x + horizontal_padding,
                rect.y,
                max(1.0, rect.width - horizontal_padding * 2),
                rect.height,
            ),
            label,
            text_color,
            preferred_styles=("office_japanese_button", "office_japanese"),
            align="center",
            translate=translate,
        )

    def draw_office_wrapped_lines(
        self,
        rect: Rect,
        lines: tuple[str, ...],
        color: int,
        align: str = "left",
        hanging_indent: bool = False,
        translate: bool = True,
    ) -> None:
        if translate:
            lines = tuple(self.display_text(line) for line in lines)
        style_name = self.office_text_style(rect)
        wrapped = tuple(
            wrapped_line
            for line in lines
            for wrapped_line in (
                self.wrap_office_hanging_text(
                    line,
                    max(1, int(rect.width)),
                    style_name,
                )
                if hanging_indent
                else tuple(
                    OfficeWrappedTextLine(text)
                    for text in self.wrap_office_dialogue_text(
                        line,
                        max(1, int(rect.width)),
                        style_name,
                    )
                )
            )
        )
        if not wrapped:
            return
        _, visible_height = self.ui_renderer.visual_vertical_metrics(style_name)
        line_height = float(visible_height)
        for index, line in enumerate(wrapped):
            self.draw_office_text_in_rect(
                Rect(
                    rect.x + line.indent_px,
                    rect.y + index * line_height,
                    rect.width - line.indent_px,
                    line_height,
                ),
                line.text,
                color,
                preferred_styles=(style_name,),
                align=align,
                translate=False,
            )

    def office_current_visitor_identity(self, case):
        if self.week2_active() and case.case_id == "OFF-JUL-W2-RESEARCH":
            page = self.office_dialogue_current_page(self.sync_office_dialogue_playback())
            for line in reversed(page):
                if line.speaker in {"ユメサキ", "ミヤノ"}:
                    if line.speaker == "ミヤノ":
                        return "miyano_bust_normal", line.speaker
                    # Resolve from the active authored turn, not the wrapped page or history.
                    text = "".join(
                        item.text
                        for item in self.office.active_dialogue_lines()
                        if item.speaker == "ユメサキ"
                    )
                    return yumesaki_office_portrait(text), line.speaker
            # Jack's page and legacy saves begin with a fresh neutral visitor portrait.
            return YUMESAKI_PORTRAITS["normal"], case.visitor.name
        if getattr(self, "work_week", WorkWeek()) != WorkWeek(6, 4):
            return case.visitor.portrait_id, case.visitor.name
        portraits = {
            "ミズノ": "mizuno_matte",
            "モリス": "morris_matte",
            "ルビィ": "ruby_matte",
            "フジ": "fuji_matte",
            "ウラ": "ura_matte",
            "サガン": "sagan_matte",
            "ヒューズ": "fuse_matte",
        }
        session = self.office.current_session
        for line in reversed(session.dialogue if session else ()):
            if line.speaker in portraits:
                return portraits[line.speaker], line.speaker
            if line.speaker == "清掃業者":
                return "mizuno_matte", "ミズノ"
        return case.visitor.portrait_id, case.visitor.name

    def office_fuse_portrait_expression(self) -> str:
        office = getattr(self, "office", None)
        session = None if office is None else office.current_session
        for line in reversed(session.dialogue if session else ()):
            if line.speaker == "ヒューズ":
                return FUSE_OFFICE_EXPRESSIONS.get(line.text, "normal")
            if line.speaker not in {"ジャック", "Jack"}:
                break
        return "normal"

    def office_fuse_portrait_hover(self) -> int:
        seconds = float(getattr(self, "presentation_time", 0.0))
        return round(2 * math.sin(math.tau * seconds / 4.8))

    def draw_office_portrait(
        self, rect: Rect, portrait_id: str, *, smile: bool = False, frame_id: str | None = None
    ) -> None:
        if not portrait_id:
            return
        pyxel = self.pyxel
        x = int(rect.x)
        y = int(rect.y)
        width = max(16, int(rect.width))
        height = max(18, int(rect.height))
        pyxel.rect(x, y, width, height, 1)

        sprite_assets = getattr(self, "sprite_assets", None)
        smile_asset_id = OFFICE_PORTRAIT_SMILE_IDS.get(portrait_id)
        using_smile = smile and smile_asset_id is not None
        asset_id = smile_asset_id if using_smile else portrait_id
        if portrait_id == "fuse_matte":
            asset_id = FUSE_OFFICE_PORTRAIT_IDS[self.office_fuse_portrait_expression()]
        refined_counter = asset_id in COUNTER_REFINED_PORTRAITS
        asset_id = COUNTER_REFINED_PORTRAITS.get(asset_id, asset_id)
        if refined_counter and portrait_id in OFFICE_PORTRAIT_BLINK_OVERLAY_IDS:
            intervals = (
                self.runtime.raw.get("ui", {})
                .get("office_portrait_blink_interval_frames", {})
                .get(portrait_id, OFFICE_PORTRAIT_BLINK_INTERVAL_FRAMES)
            )
            pose = self.office_portrait_blink_pose(
                getattr(self, "frame", 0), portrait_id, intervals=tuple(intervals)
            )
            frame_id = (
                {None: "open", "half": "half", "closed": "normal"}[pose]
                if using_smile
                else ("normal" if pose is None else pose)
            )
        asset = sprite_assets.get(asset_id) if sprite_assets is not None else None
        if (
            asset is None
            and (using_smile or portrait_id == "fuse_matte")
            and sprite_assets is not None
        ):
            asset = sprite_assets.get(portrait_id)
            using_smile = False
        if asset is not None:
            if (
                portrait_id == "office_supervisor"
                and getattr(self, "office_consultation", None) is not None
            ):
                frame = asset.frame(self.office_supervisor_blink_frame())
            else:
                frame = asset.frame(frame_id) if frame_id is not None else asset.frame()
            scale = min(width / frame.width, height / frame.height)
            if portrait_id in OFFICE_VISITOR_PORTRAIT_IDS:
                scale = self.office_visitor_portrait_scale(frame.width, frame.height, rect)
            draw_width = frame.width * scale
            draw_height = frame.height * scale
            draw_x = round(x + (width - draw_width) / 2)
            draw_y = round(y + (height - draw_height) / 2)
            if portrait_id == "office_supervisor" or portrait_id in OFFICE_VISITOR_PORTRAIT_IDS:
                # Pyxel scales around the unscaled source center.
                draw_x = round(x + (width - frame.width) / 2)
                draw_y = round(y + (height - frame.height) / 2)
                if portrait_id in OFFICE_VISITOR_PORTRAIT_IDS:
                    draw_x = math.floor(x + (width - frame.width) / 2)
                    draw_y = math.floor(y + (height - frame.height) / 2)
            if portrait_id == "fuse_matte":
                draw_y += self.office_fuse_portrait_hover()
            pyxel.blt(
                draw_x,
                draw_y,
                frame.image,
                frame.u,
                frame.v,
                frame.width,
                frame.height,
                colkey=asset.definition.colkey,
                scale=scale,
            )
            runtime = getattr(self, "runtime", None)
            raw_config = getattr(runtime, "raw", {})
            configured_intervals = raw_config.get("ui", {}).get(
                "office_portrait_blink_interval_frames", {}
            )
            intervals = configured_intervals.get(portrait_id, OFFICE_PORTRAIT_BLINK_INTERVAL_FRAMES)
            blink_pose = self.office_portrait_blink_pose(
                getattr(self, "frame", 0), portrait_id, intervals=tuple(intervals)
            )
            if using_smile:
                blink_overlays = OFFICE_PORTRAIT_SMILE_BLINK_OVERLAY_IDS.get(portrait_id, {})
                overlay_id = blink_overlays.get(blink_pose or "open")
            else:
                blink_overlays = OFFICE_PORTRAIT_BLINK_OVERLAY_IDS.get(portrait_id, {})
                overlay_id = blink_overlays.get(blink_pose)
            if overlay_id is not None and not refined_counter:
                overlay = sprite_assets.get(overlay_id)
                if overlay is not None:
                    overlay_frame = overlay.frame()
                    pyxel.blt(
                        draw_x,
                        draw_y,
                        overlay_frame.image,
                        overlay_frame.u,
                        overlay_frame.v,
                        overlay_frame.width,
                        overlay_frame.height,
                        colkey=overlay.definition.colkey,
                        scale=scale,
                    )
            pyxel.rectb(x, y, width, height, 5)
            return

        accent = 13
        cx = x + width // 2
        head_y = y + max(7, height // 3)
        pyxel.circ(cx, head_y, max(4, width // 8), accent)
        pyxel.rect(cx - width // 6, head_y + 4, max(7, width // 3), max(7, height // 3), accent)
        pyxel.pset(cx - 2, head_y, 7)
        pyxel.pset(cx + 2, head_y, 7)
        pyxel.rectb(x, y, width, height, 5)

    @staticmethod
    def office_portrait_blink_pose(
        frame: int,
        portrait_id: str,
        *,
        intervals: tuple[int, ...] = OFFICE_PORTRAIT_BLINK_INTERVAL_FRAMES,
    ) -> str | None:
        if portrait_id not in OFFICE_PORTRAIT_BLINK_OVERLAY_IDS:
            return None
        if not intervals or any(type(value) is not int or value <= 0 for value in intervals):
            intervals = OFFICE_PORTRAIT_BLINK_INTERVAL_FRAMES
        duration = OFFICE_PORTRAIT_BLINK_DURATION_FRAMES
        period = sum(intervals) + duration * len(intervals)
        seed = sum((index + 1) * ord(char) for index, char in enumerate(portrait_id))
        phase = (max(0, int(frame)) + seed) % period
        for interval in intervals:
            if phase < interval:
                return None
            phase -= interval
            if phase < duration:
                if phase < OFFICE_PORTRAIT_BLINK_HALF_FRAMES:
                    return "half"
                if phase < OFFICE_PORTRAIT_BLINK_HALF_FRAMES + OFFICE_PORTRAIT_BLINK_CLOSED_FRAMES:
                    return "closed"
                return "half"
            phase -= duration
        return None

    @staticmethod
    def office_classification_label(classification: Classification) -> str:
        return {
            Classification.COUNTER_COMPLETE: "窓口完結",
            Classification.REFER_OTHER: "他部署へ",
            Classification.MISSING_DOCUMENTS: "書類不足",
            Classification.FIELD_CHECK: "現地確認",
        }[classification]

    @staticmethod
    def office_state_label(state: CaseState) -> str:
        return {
            CaseState.NEW: "受付",
            CaseState.HEARING: "聞き取り中",
            CaseState.READY_TO_CLASSIFY: "処理判断",
            CaseState.CLASSIFIED: "処理判断",
            CaseState.CLOSED_COUNTER: "窓口完了",
            CaseState.REFERRED: "案内済み",
            CaseState.WAITING_DOCUMENTS: "書類待ち",
            CaseState.FIELD_CHECK_REQUIRED: "現地確認",
            CaseState.FIELD_ACTIVE: "外勤中",
            CaseState.FIELD_RETURNED: "確認済み",
            CaseState.RESOLVED: "完了",
        }[state]

    @staticmethod
    def office_footer_action_label(state: CaseState) -> str:
        if state in {CaseState.FIELD_CHECK_REQUIRED, CaseState.FIELD_ACTIVE}:
            return "現地へ"
        if state == CaseState.FIELD_RETURNED:
            return "案件完了"
        return "次の案件"

    def draw_water_study(self) -> None:
        pyxel = self.pyxel
        started_at = time.perf_counter()
        t = self.water_study_clock
        profile = self.water_study_profile()
        layer_count = 0
        wrap_calls = 0
        preparing = getattr(self, "water_study_asset_cache", None) is None
        for layer_id in () if preparing else profile.layer_ids:
            calls = self.draw_water_study_plane(layer_id, t)
            if calls > 0:
                layer_count += 1
                wrap_calls += calls
        if profile.name == "FULL_SIX_OBSERVE":
            self.draw_water_study_simple_bubbles(t, 10)
            layer_count += 1
        if not preparing:
            self.draw_water_specular_flash()
            self.draw_water_study_jack(profile)
            self.draw_water_micro_glints()
        self.water_study_last_draw_ms = (time.perf_counter() - started_at) * 1000.0
        self.water_study_last_layer_count = layer_count
        self.water_study_last_wrap_calls = wrap_calls

        title = "PAUSE"
        title_scale = 3
        width, height = pixel_text_size(title, title_scale)
        draw_pixel_text(
            pyxel,
            int(self.runtime.screen_width / 2 - width / 2),
            int(self.runtime.screen_height / 2 - height / 2),
            title,
            7,
            scale=title_scale,
        )
        if self.debug_enabled:
            self.draw_water_study_debug_overlay(profile)
        if self.water_settings_visible():
            self.draw_pause()
            return
        self.draw_button(
            self.water_study_settings_rect(),
            self.ui("ui.settings"),
            5,
            text_color=7,
            style_name="label",
        )
        self.draw_button(
            self.water_study_close_rect(),
            "閉じる" if getattr(self, "display_language", "ja") == "ja" else "CLOSE",
            5,
            text_color=7,
            style_name="label",
            text_offset_y=-2,
        )
        self.draw_language_buttons()

    def draw_water_study_jack(self, profile: WaterStudyProfile | None = None) -> bool:
        sprite_assets = getattr(self, "sprite_assets", None)
        if sprite_assets is None:
            return False
        state = self.ensure_water_study_jack_float()
        view = WATER_STUDY_JACK_DIRECTION_VIEWS[state.direction_index % 8]
        asset_config = self.model.config.get("assets", {})
        asset_id = str(asset_config.get(f"player_{view}_asset", ""))
        asset = sprite_assets.get(asset_id)
        if jack_blink_closed(
            self.model.config.get("player", {}).get("blink", {}),
            float(getattr(self, "presentation_time", 0.0)),
        ) or self.water_study_jack_rest_eyes_closed(state):
            blink_asset_id = str(asset_config.get(f"player_{view}_blink_asset", ""))
            asset = sprite_assets.get(blink_asset_id) or asset
        if asset is None:
            asset_id = str(asset_config.get("player_idle_asset", ""))
            asset = sprite_assets.get(asset_id)
        if asset is None:
            return False
        frame = asset.frame()
        anchor_x, anchor_y = asset.definition.anchor_px
        lag_x = max(-1.5, min(1.5, -state.vx * 0.09))
        lag_y = max(-1.0, min(1.0, -state.vy * 0.07))
        draw_x = round(state.x - anchor_x + lag_x)
        draw_y = round(state.y + state.submerge_px + state.bob_px - anchor_y + lag_y)
        self.pyxel.blt(
            draw_x,
            draw_y,
            frame.image,
            frame.u,
            frame.v,
            frame.width,
            frame.height,
            colkey=asset.definition.colkey,
        )
        self.draw_water_study_jack_front_water(
            state,
            profile or self.water_study_profile(),
            draw_x,
            draw_y,
            frame.width,
            frame.height,
        )
        return True

    def draw_water_study_jack_front_water(
        self,
        state: WaterStudyJackFloat,
        profile: WaterStudyProfile,
        draw_x: int,
        draw_y: int,
        sprite_width: int,
        sprite_height: int,
    ) -> int:
        mask_height = max(
            0,
            min(sprite_height, int(math.floor(state.submerge_px + 0.5))),
        )
        if mask_height <= 0:
            return 0
        visual = self.water_study_jack_config().get("visual", {})
        requested_roles = visual.get(
            "front_water_pass",
            ("surface", "surface_caustics"),
        )
        role_prefixes = {
            "surface": "water_surface_plane_",
            "surface_caustics": "water_surface_caustics_plane_",
            "highlights": "water_highlights_plane_",
        }
        if not bool(visual.get("front_highlights_enabled", False)):
            requested_roles = tuple(role for role in requested_roles if role != "highlights")
        layer_ids: list[str] = []
        for role in requested_roles:
            prefix = role_prefixes.get(str(role))
            if prefix is None:
                continue
            layer_id = next(
                (candidate for candidate in profile.layer_ids if candidate.startswith(prefix)),
                None,
            )
            if layer_id is not None:
                layer_ids.append(layer_id)
        if not layer_ids:
            return 0

        mask_y = draw_y + sprite_height - mask_height
        cull_rect = (draw_x, mask_y, sprite_width, mask_height)
        self.pyxel.clip(*cull_rect)
        try:
            return sum(
                self.draw_water_study_plane(layer_id, self.water_study_clock, cull_rect)
                for layer_id in layer_ids
            )
        finally:
            self.pyxel.clip()

    def draw_water_study_plane(
        self,
        layer_id: str,
        t: float,
        cull_rect: tuple[int, int, int, int] | None = None,
    ) -> int:
        pyxel = self.pyxel
        plane = self.water_study_plane_for_frame(layer_id, t)
        if plane is None:
            return 0
        is_approved_production_layer = layer_id in APPROVED_WATER_IDENTITY_LAYER_IDS
        if is_approved_production_layer:
            offset_x, offset_y = 0.0, 0.0
        else:
            speed_x, speed_y, sine_amp, orbit_x, orbit_y, phase = WATER_STUDY_LAYER_MOTION[layer_id]
            offset_x, offset_y = self.water_study_layer_offset(
                t,
                speed_x=speed_x,
                speed_y=speed_y,
                sine_amp=sine_amp,
                orbit_x=orbit_x,
                orbit_y=orbit_y,
                phase=phase,
            )
        start_x = -int(offset_x) % plane.logical_width - plane.logical_width
        start_y = -int(offset_y) % plane.logical_height - plane.logical_height
        if is_approved_production_layer:
            palette_remaps = ()
        else:
            palette_remaps = WATER_STUDY_LAYER_PALETTE_REMAPS.get(layer_id, ())
        if is_approved_production_layer:
            pyxel.pal()
        if palette_remaps:
            for source_color, target_color in palette_remaps:
                pyxel.pal(source_color, target_color)
        try:
            placements = water_study_visible_chunks(
                self.runtime.screen_width,
                self.runtime.screen_height,
                plane.logical_width,
                plane.logical_height,
                start_x,
                start_y,
                tuple((c.origin_x, c.origin_y, c.width, c.height) for c in plane.chunks),
                cull_rect,
            )
            for x, y, index in placements:
                chunk = plane.chunks[index]
                if plane.colkey is None:
                    pyxel.blt(x, y, chunk.image, 0, 0, chunk.width, chunk.height)
                else:
                    pyxel.blt(
                        x, y, chunk.image, 0, 0, chunk.width, chunk.height, colkey=plane.colkey
                    )
            return len(placements)
        finally:
            if is_approved_production_layer or palette_remaps:
                pyxel.pal()

    def water_study_plane_for_frame(self, layer_id: str, t: float) -> WaterStudyPlane | None:
        cache = getattr(self, "water_study_asset_cache", None)
        if cache is not None:
            return cache.plane_for_frame(layer_id, t, self.runtime.target_fps)
        phases = self.water_study_phase_planes.get(layer_id)
        if not phases:
            return self.water_study_planes.get(layer_id)
        step_frames = WATER_STUDY_PHASE_STEP_FRAMES[layer_id]
        initial_phase = WATER_STUDY_PHASE_INITIAL_INDICES[layer_id]
        elapsed_frames = int(max(0.0, t) * float(self.runtime.target_fps))
        phase_index = (initial_phase + elapsed_frames // step_frames) % len(phases)
        return phases[phase_index]

    def draw_water_study_simple_bubbles(self, t: float, bubble_count: int) -> None:
        pyxel = self.pyxel
        width = self.runtime.screen_width
        height = self.runtime.screen_height
        for index in range(bubble_count):
            lifetime = 5.0 + (index % 5) * 0.75
            u = ((t + index * 0.47) % lifetime) / lifetime
            base_x = (index * 41 + (index % 4) * 19) % max(1, width)
            x = int(base_x + math.sin(t * 0.9 + index) * (1.0 + u * 4.0))
            y = int(height + 8 - u * (height + 24))
            radius = 1 + int(u * 2.0)
            color = 5 if u < 0.35 else (12 if u < 0.78 else 6)
            pyxel.circb(x, y, radius, color)

    def draw_water_micro_glints(self) -> int:
        pyxel = self.pyxel
        self.ensure_water_micro_glint_state()
        calls = 0
        for glint in self.water_micro_glints:
            if not glint.active:
                continue
            if glint.length_px == 1 or not hasattr(pyxel, "line"):
                pyxel.pset(glint.x, glint.y, glint.color)
            else:
                pyxel.line(glint.x, glint.y, glint.x + 1, glint.y, glint.color)
            calls += 1
        return calls

    def draw_water_specular_flash(self) -> int:
        pyxel = self.pyxel
        state = self.ensure_water_specular_flash_state()
        if not state.active or state.life_frames <= 0:
            return 0
        progress = state.age_frames / max(1, state.life_frames - 1)
        strength = min(1.0, progress / 0.18, (1.0 - progress) / 0.42)
        if strength <= 0.0:
            return 0
        x = state.x
        y = state.y
        calls = 0
        if strength < 0.36:
            pyxel.pset(x, y, 12)
            return 1

        arm = max(2, state.size_px - (1 if strength < 0.72 else 0))
        pyxel.line(x - arm, y, x + arm, y, 6)
        pyxel.line(x, y - arm + 1, x, y + arm - 1, 12)
        pyxel.pset(x, y, 7)
        calls += 3
        if strength >= 0.72:
            pyxel.pset(x - 1, y, 7)
            pyxel.pset(x + 1, y, 7)
            calls += 2
            if state.style == "lens":
                flare_arm = arm + 3
                pyxel.line(x - flare_arm, y, x + flare_arm, y, 12)
                pyxel.pset(x - flare_arm - 3, y, 5)
                pyxel.pset(x + flare_arm + 3, y, 5)
                pyxel.pset(x, y, 7)
                calls += 4
        return calls

    def draw_water_study_debug_overlay(self, profile: WaterStudyProfile) -> None:
        pyxel = self.pyxel
        lines = (
            f"WTR PROFILE: {profile.name}",
            f"DRAW: {self.water_study_last_draw_ms:.2f} ms",
            f"WRAP BLT: {self.water_study_last_wrap_calls}",
            f"LAYERS: {self.water_study_last_layer_count}/{len(profile.layer_ids)}",
            f"OPEN: {self.water_study_open_latency_ms:.2f} ms",
            f"PLANE: {WATER_STUDY_LOGICAL_SIZE[0]}x{WATER_STUDY_LOGICAL_SIZE[1]}",
            f"CHUNK: {WATER_STUDY_CHUNK_SIZE}x{WATER_STUDY_CHUNK_SIZE}",
            "1/2/3/4 PROFILE",
        )
        x = 8
        y = self.runtime.screen_height - 55
        pyxel.rect(x - 3, y - 3, 126, 53, 0)
        pyxel.rectb(x - 3, y - 3, 126, 53, 13)
        for index, line in enumerate(lines):
            pyxel.text(x, y + index * 8, line, 7)

    def draw_play(self) -> None:
        from drift_with_me.august_scenery import environment

        self.model.august_rain, self.model.august_recovered = environment(self)
        if self.draw_swarm_battle():
            return
        assert self.renderer is not None
        scene_camera = self.scene_camera(self.camera())
        self.model.august_sighting_view = self.august_sighting_view()
        from drift_with_me.august_sightings import sighting_camera

        scene_camera = sighting_camera(self.model, scene_camera, self.model.august_sighting_view)
        self.renderer.pixel_stability_context = (
            getattr(self, "projection_mode", None) == "affine"
            and self.camera_stop_eligible()
            and wind_life.normal_context(self)
        )
        music = getattr(getattr(self, "audio", None), "music", None)
        beat_phase = getattr(music, "battle_beat_phase", None)
        self.renderer.forest_beat_phase = (
            beat_phase(self.model.combat_session) if beat_phase is not None else None
        )
        self.renderer.wind_life_context = wind_life.normal_context(self)
        counter_guide.prepare(self, self.model, scene_camera)
        self.renderer.draw_scene(
            self.model,
            scene_camera,
            self.presentation_time,
            self.debug_enabled,
            self.effects,
            exploration_markers=self.model.combat_session is None
            and self.combat_camera_restore is None,
        )
        self.exploration_feedback.draw(getattr(self, "pyxel", None), scene_camera)
        draw_week3_key(self, scene_camera)
        self.draw_july_markers()
        self.draw_week3_devices(scene_camera)
        self.draw_week4_marker(scene_camera)
        if not (self.patrol_active() and getattr(self, "patrol_dialogue", None)):
            self.draw_hud()
            self.draw_map_objectives()
        if self.model.interaction is not None:
            self.draw_interaction_chip()
        self.draw_combat_chance_cues()
        if getattr(self, "first_sight_conversation", None) is not None:
            self.draw_field_conversation(self.first_sight_conversation)
        self.draw_july_story()
        self.draw_flowerbed_entry()
        self.draw_swarm_sites(scene_camera)
        self.draw_swarm_return_fade()
        self.draw_august_sighting_dialogue()
        self.draw_patrol_dialogue()

    def scene_camera(self, camera: CameraState) -> CameraState | AffineCameraState:
        camera = self.combat_scene_camera(camera)
        camera = self.combat_restore_scene_camera(camera)
        if self.projection_mode != "affine":
            return self.presentation_camera(camera)
        return self.affine_scene_camera(camera)

    def combat_scene_camera(self, camera: CameraState) -> CameraState:
        session = self.model.combat_session
        if session is None:
            return camera
        enemy = self.model.enemy_by_id(session.enemy_id)
        if enemy is None:
            enemy_x, enemy_z = session.snapshot.enemy.x, session.snapshot.enemy.z
        else:
            enemy_x, enemy_z = self.model.enemy_presentation_position(enemy)
        target = Vec3(
            (self.model.player.x + enemy_x) * 0.5, 0, (self.model.player.z + enemy_z) * 0.5
        )
        return self.combat_camera_for_session(camera, session, target)

    def combat_camera_for_session(self, camera, session, target):
        """Shared individual/swarm combat push, hold, pulse and restore framing."""
        combat = self.runtime.raw.get("combat_v1", {})
        entry = combat.get("entry", {}) if isinstance(combat, dict) else {}
        multiplier = self.combat_camera_zoom_multiplier(session)
        if multiplier <= 0:
            return camera
        transition = max(
            1e-6,
            float(
                entry.get(
                    "camera_transition_sec",
                    self.combat_dynamic_camera_duration("enter_push", 0.14)
                    + self.combat_dynamic_camera_duration("enter_settle", 0.12),
                )
            ),
        )
        progress = _smoothstep(min(1, max(session.elapsed_sec, 1 / 60) / transition))
        snapshot_zoom = self.combat_snapshot_zoom(camera)
        zoom = self.clamp_combat_zoom(snapshot_zoom * multiplier, snapshot_zoom)
        result = CameraState(
            target=_lerp_vec3(camera.target, target, progress),
            yaw_deg=camera.yaw_deg,
            pitch_deg=camera.pitch_deg,
            horizontal_fov_deg=camera.horizontal_fov_deg,
            distance=float(self.runtime.raw["camera"]["base_distance"]) / zoom,
            near=camera.near,
            far=camera.far,
            anchor_x=camera.anchor_x,
            anchor_y=self.combat_camera_anchor_y(camera.anchor_y),
            viewport_width=camera.viewport_width,
            viewport_height=camera.viewport_height,
        )
        self.last_combat_scene_camera = result
        return result

    def camera_zoom(self, camera: CameraState) -> float:
        base_distance = float(self.runtime.raw["camera"]["base_distance"])
        return base_distance / camera.distance

    def combat_snapshot_zoom(self, camera: CameraState) -> float:
        if self.combat_camera_snapshot_zoom is None:
            self.combat_camera_snapshot_zoom = self.camera_zoom(camera)
        return self.combat_camera_snapshot_zoom

    def combat_dynamic_camera_config(self) -> dict:
        combat = self.runtime.raw.get("combat_v1", {})
        if not isinstance(combat, dict):
            return {}
        dynamic = combat.get("dynamic_camera", {})
        return dynamic if isinstance(dynamic, dict) else {}

    def combat_dynamic_camera_multipliers(self) -> dict:
        dynamic = self.combat_dynamic_camera_config()
        values = dynamic.get("multipliers", {})
        return values if isinstance(values, dict) else {}

    def combat_dynamic_camera_durations(self) -> dict:
        dynamic = self.combat_dynamic_camera_config()
        values = dynamic.get("durations_sec", {})
        return values if isinstance(values, dict) else {}

    def combat_dynamic_camera_multiplier(self, key: str, default: float) -> float:
        return float(self.combat_dynamic_camera_multipliers().get(key, default))

    def combat_dynamic_camera_duration(self, key: str, default: float) -> float:
        return max(0.0, float(self.combat_dynamic_camera_durations().get(key, default)))

    def clamp_combat_zoom(self, zoom: float, snapshot_zoom: float) -> float:
        dynamic = self.combat_dynamic_camera_config()
        min_multiplier = float(dynamic.get("min_multiplier", 0.9))
        max_multiplier = float(dynamic.get("max_multiplier", 1.85))
        return max(snapshot_zoom * min_multiplier, min(snapshot_zoom * max_multiplier, zoom))

    def combat_camera_anchor_y(self, fallback: float) -> float:
        dynamic = self.combat_dynamic_camera_config()
        try:
            value = float(dynamic.get("screen_anchor_y", fallback))
        except (TypeError, ValueError):
            value = fallback
        if not math.isfinite(value):
            value = fallback
        return max(0.0, min(1.0, value))

    def combat_camera_zoom_multiplier(self, session) -> float:
        hold = self.combat_dynamic_camera_multiplier("combat_hold", 1.45)
        preimpact = self.combat_dynamic_camera_multiplier("preimpact", 1.6)
        phase = session.phase
        elapsed = max(0.0, session.phase_elapsed_sec)
        if phase == "COMBAT_ENTRY":
            return self.combat_entry_zoom_multiplier(elapsed)
        if phase in {"COMBAT_READY", "ENEMY_WINDUP", "ENEMY_CHARGE"}:
            return hold
        if phase == "PREIMPACT_SLOW":
            duration = self.combat_dynamic_camera_duration("preimpact_push", 0.18)
            return _smooth_lerp(hold, preimpact, elapsed / max(1e-6, duration))
        if phase == "PARRY_TIMING":
            return preimpact
        if phase == "PARRY_RESOLVE":
            return self.combat_result_zoom_multiplier(session, elapsed)
        if phase in {"PERFECT_FREEZE", "PERFECT_BUBBLE_WINDOW"}:
            return self.combat_dynamic_camera_multiplier("perfect_hold", 1.62)
        if phase == "PERFECT_ZAP_WINDOW":
            return self.combat_bubble_settle_zoom_multiplier(elapsed)
        if phase == "COMBAT_EXIT_COUNTER":
            return self.combat_counter_exit_zoom_multiplier(session, elapsed)
        if phase == "COMBAT_EXIT_DEFLECT":
            duration = self.combat_dynamic_camera_duration("deflect_pullback", 0.22)
            target = self.combat_dynamic_camera_multiplier("deflect_pullback", 1.32)
            return _smooth_lerp(hold, target, elapsed / max(1e-6, duration))
        if phase == "COMBAT_EXIT_PLAYER_KNOCKBACK":
            duration = self.combat_dynamic_camera_duration("failure_recover", 0.13)
            target = self.combat_dynamic_camera_multiplier("failure_pullback", 1.39)
            return _smooth_lerp(hold, target, elapsed / max(1e-6, duration))
        if phase == "VICTORY_CUE":
            return self.combat_victory_zoom_multiplier(elapsed)
        if phase == "COMBAT_RESTORE_JUMP":
            return self.combat_dynamic_camera_multiplier("restore", 1.0)
        return hold

    def combat_entry_zoom_multiplier(self, elapsed: float) -> float:
        peak = self.combat_dynamic_camera_multiplier("enter_peak", 1.52)
        hold = self.combat_dynamic_camera_multiplier("combat_hold", 1.45)
        push = self.combat_dynamic_camera_duration("enter_push", 0.14)
        settle = self.combat_dynamic_camera_duration("enter_settle", 0.12)
        if elapsed < push:
            return _smooth_lerp(1.0, peak, elapsed / max(1e-6, push))
        if elapsed < push + settle:
            return _smooth_lerp(peak, hold, (elapsed - push) / max(1e-6, settle))
        return hold

    def combat_result_zoom_multiplier(self, session, elapsed: float) -> float:
        preimpact = self.combat_dynamic_camera_multiplier("preimpact", 1.6)
        hold = self.combat_dynamic_camera_multiplier("combat_hold", 1.45)
        result = session.result
        if result == "failure":
            pullback = self.combat_dynamic_camera_multiplier("failure_pullback", 1.39)
            down = self.combat_dynamic_camera_duration("failure_pullback", 0.07)
            recover = self.combat_dynamic_camera_duration("failure_recover", 0.13)
            return _two_segment_smooth_lerp(preimpact, pullback, hold, down, recover, elapsed)
        if result == "perfect":
            peak = self.combat_dynamic_camera_multiplier("perfect_peak", 1.8)
            settle = self.combat_dynamic_camera_multiplier("perfect_hold", 1.62)
            up = self.combat_dynamic_camera_duration("perfect_push", 0.08)
            down = self.combat_dynamic_camera_duration("perfect_settle", 0.18)
            return _two_segment_smooth_lerp(preimpact, peak, settle, up, down, elapsed)
        pulse = self.combat_dynamic_camera_multiplier("success_pulse", 1.66)
        up = self.combat_dynamic_camera_duration("success_pulse_up", 0.05)
        down = self.combat_dynamic_camera_duration("success_recover", 0.12)
        return _two_segment_smooth_lerp(preimpact, pulse, hold, up, down, elapsed)

    def combat_bubble_settle_zoom_multiplier(self, elapsed: float) -> float:
        start = self.combat_dynamic_camera_multiplier("perfect_hold", 1.62)
        target = self.combat_dynamic_camera_multiplier("counter_hold", 1.56)
        duration = self.combat_dynamic_camera_duration("bubble_settle", 0.1)
        return _smooth_lerp(start, target, elapsed / max(1e-6, duration))

    def combat_counter_exit_zoom_multiplier(self, session, elapsed: float) -> float:
        hold = self.combat_dynamic_camera_multiplier("counter_hold", 1.56)
        if session.outcome != "defeat":
            return hold
        peak = self.combat_dynamic_camera_multiplier("zap_pulse", 1.68)
        up = self.combat_dynamic_camera_duration("zap_pulse_up", 0.04)
        down = self.combat_dynamic_camera_duration("zap_pulse_down", 0.1)
        return _two_segment_smooth_lerp(hold, peak, hold, up, down, elapsed)

    def combat_victory_zoom_multiplier(self, elapsed: float) -> float:
        hold = self.combat_dynamic_camera_multiplier("victory_hold", 1.36)
        restore = self.combat_dynamic_camera_multiplier("restore", 1.0)
        delay = self.combat_dynamic_camera_duration("victory_restore_delay", 0.4)
        duration = self.combat_dynamic_camera_duration("victory_restore", 0.32)
        if elapsed < delay:
            return hold
        return _smooth_lerp(hold, restore, (elapsed - delay) / max(1e-6, duration))

    def start_combat_camera_restore(self) -> None:
        from_camera = self.last_combat_scene_camera
        if from_camera is None:
            return
        combat = self.runtime.raw.get("combat_v1", {})
        exit_config = combat.get("exit", {}) if isinstance(combat, dict) else {}
        duration = max(0.0, float(exit_config.get("camera_restore_sec", 0.35)))
        if duration <= 0.0:
            self.combat_camera_restore = None
            self.last_combat_scene_camera = None
            self.combat_camera_snapshot_zoom = None
            return
        self.combat_camera_restore = CombatCameraRestore(
            from_camera=from_camera,
            elapsed_sec=0.0,
            duration_sec=duration,
        )

    def update_combat_camera_restore(self, elapsed: float) -> None:
        restore = self.combat_camera_restore
        if restore is None:
            return
        restore.elapsed_sec += max(0.0, elapsed)
        if restore.elapsed_sec >= restore.duration_sec:
            self.combat_camera_restore = None
            self.last_combat_scene_camera = None
            self.combat_camera_snapshot_zoom = None

    def combat_restore_scene_camera(self, camera: CameraState) -> CameraState:
        restore = self.combat_camera_restore
        if restore is None:
            return camera
        progress = _smoothstep(restore.elapsed_sec / max(1e-6, restore.duration_sec))
        from_camera = restore.from_camera
        distance = from_camera.distance + (camera.distance - from_camera.distance) * progress
        return CameraState(
            target=_lerp_vec3(from_camera.target, camera.target, progress),
            yaw_deg=camera.yaw_deg,
            pitch_deg=camera.pitch_deg,
            horizontal_fov_deg=camera.horizontal_fov_deg,
            distance=distance,
            near=camera.near,
            far=camera.far,
            anchor_x=camera.anchor_x,
            anchor_y=from_camera.anchor_y + (camera.anchor_y - from_camera.anchor_y) * progress,
            viewport_width=camera.viewport_width,
            viewport_height=camera.viewport_height,
        )

    def affine_scene_camera(self, camera: CameraState) -> AffineCameraState:
        transform = self.effects.camera_transform(camera.viewport_width, camera.viewport_height)
        if not self.combat_camera_reactions_allowed():
            transform = type(transform)()
        camera_config = self.runtime.raw["camera"]
        base_distance = float(camera_config["base_distance"])
        current_zoom = base_distance / camera.distance
        target_zoom = current_zoom * transform.zoom_multiplier
        if self.model.combat_session is not None or self.combat_camera_restore is not None:
            target_zoom = self.clamp_combat_zoom(
                target_zoom, self.combat_camera_snapshot_zoom or current_zoom
            )
        else:
            target_zoom = min(
                float(camera_config["zoom_max"]),
                max(float(camera_config["zoom_min"]), target_zoom),
            )
        affine_camera = affine_camera_from_perspective(
            camera,
            self.affine_projection_profile,
            base_distance=base_distance,
            fx_offset_x=transform.offset_x,
            fx_offset_y=transform.offset_y,
        )
        return replace(
            affine_camera,
            zoom=target_zoom,
            distance=base_distance / target_zoom,
        )

    def presentation_camera(self, camera: CameraState) -> CameraState:
        if not self.combat_camera_reactions_allowed():
            return camera
        transform = self.effects.camera_transform(camera.viewport_width, camera.viewport_height)
        if (
            abs(transform.offset_x) <= 1e-6
            and abs(transform.offset_y) <= 1e-6
            and abs(transform.zoom_multiplier - 1.0) <= 1e-6
        ):
            return camera
        camera_config = self.runtime.raw["camera"]
        base_distance = float(camera_config["base_distance"])
        current_zoom = base_distance / camera.distance
        target_zoom = current_zoom * transform.zoom_multiplier
        if self.model.combat_session is not None or self.combat_camera_restore is not None:
            target_zoom = self.clamp_combat_zoom(
                target_zoom, self.combat_camera_snapshot_zoom or current_zoom
            )
        else:
            target_zoom = min(
                float(camera_config["zoom_max"]),
                max(float(camera_config["zoom_min"]), target_zoom),
            )
        return CameraState(
            target=camera.target,
            yaw_deg=camera.yaw_deg,
            pitch_deg=camera.pitch_deg,
            horizontal_fov_deg=camera.horizontal_fov_deg,
            distance=base_distance / target_zoom,
            near=camera.near,
            far=camera.far,
            anchor_x=camera.anchor_x + transform.offset_x / camera.viewport_width,
            anchor_y=camera.anchor_y + transform.offset_y / camera.viewport_height,
            viewport_width=camera.viewport_width,
            viewport_height=camera.viewport_height,
        )

    def draw_pause(self) -> None:
        pyxel = self.pyxel
        panel = self.pause_panel_rect()
        pyxel.dither(0.5)
        pyxel.rect(0, 0, self.runtime.screen_width, self.runtime.screen_height, 0)
        pyxel.dither(1.0)
        self.draw_panel_frame(panel, fill=0, inner=5)
        title_rect = self.ui_rect("pause_title")
        settings = self.water_settings_visible()
        if self.water_reset_confirmation_visible():
            self.draw_ui_text_in_rect(
                title_rect,
                self.ui("ui.reset_confirm"),
                7,
                "label",
                align="center",
            )
            self.draw_button(
                self.resume_button_rect(),
                self.ui("ui.cancel"),
                5,
                text_color=7,
                style_name="button",
            )
            self.draw_button(
                self.pause_reset_button_rect(),
                self.ui("ui.reset"),
                8,
                style_name="button",
            )
            self.draw_language_buttons()
            return
        self.draw_ui_text_in_rect(
            title_rect,
            self.ui("ui.settings" if settings else "ui.pause"),
            7,
            "title",
            align="center",
        )
        culling_status = "ON" if self.model.culling_enabled else "OFF"
        status = f"{self.runtime.profile.name.upper()} CULL {culling_status}"
        self.draw_button(
            self.resume_button_rect(),
            self.ui("ui.back" if settings else "ui.resume"),
            10,
            text_color=0,
            style_name="button",
        )
        self.draw_button(
            self.pause_reset_button_rect(), self.ui("ui.reset"), 8, style_name="button"
        )
        self.draw_button(
            self.pause_audio_button_rect(),
            self.ui("ui.sound_off") if self.audio.muted else self.ui("ui.sound_on"),
            5,
            style_name="button",
        )
        self.draw_button(
            self.pause_dev_entry_button_rect(),
            self.ui("ui.debug"),
            1,
            text_color=13 if self.debug_enabled else 7,
            style_name="button",
        )
        self.draw_ui_text_in_rect(
            Rect(panel.x + 4, panel.y + panel.height - 17, panel.width - 8, 15),
            status,
            13,
            "auxiliary",
            align="center",
        )
        self.draw_language_buttons()

    def draw_hud(self) -> None:
        pyxel = self.pyxel
        self.draw_resource_panel()
        self.draw_system_button(self.sound_button_rect(), self.sound_visual_rect(), "sound")
        self.draw_system_button(self.pause_button_rect(), self.pause_visual_rect(), "pause")

        interaction = self.model.interaction
        inspect_modal = interaction is not None and interaction.kind == "inspect"
        resource_modal = interaction is not None and interaction.kind in {
            "water_refill",
            "energy_refill",
        }
        if not inspect_modal:
            office = getattr(self, "office", None)
            field_task = None if office is None else office.active_field_task
            if field_task is not None and self.model.combat_session is None:
                self.draw_field_task_hud()
            if self.location_label_visible():
                self.draw_location_label()
            self.draw_action_button(
                self.interact_button_visual_rect(),
                self.interact_button_token(),
                slot="context",
                enabled=True,
            )
            primary_enabled = not resource_modal and self.action_button_mode() != "NONE"
            self.draw_action_button(
                self.action_button_visual_rect(),
                self.action_button_mode(),
                slot="primary",
                enabled=primary_enabled,
            )
            self.draw_tooltip()
            self.draw_combat_timing_bar()
        if self.debug_enabled:
            render_stats = self.renderer.last_stats if self.renderer is not None else None
            pyxel.text(8, 48, f"pos={self.model.player.x:.1f},{self.model.player.z:.1f}", 7)
            pyxel.text(8, 58, f"steps={self.model.debug.fixed_steps_last_callback}", 7)
            pyxel.text(8, 68, f"input={self.pointer.state.name}", 7)
            pyxel.text(8, 78, f"discard={self.model.debug.discarded_elapsed_count}", 7)
            pyxel.text(8, 88, f"camera={self.camera_controller.mode_name}", 7)
            pyxel.text(8, 98, f"repel={self.model.debug.barrier_repels}", 7)
            pyxel.text(8, 108, f"contact={self.model.debug.player_contacts}", 7)
            pyxel.text(
                8,
                118,
                f"bubble={self.model.debug.bubbles_fired}/{self.model.debug.enemies_captured}",
                7,
            )
            pyxel.text(8, 128, f"zap={self.model.debug.discharges}", 7)
            pyxel.text(8, 138, f"inspect={self.model.debug.inspected_count}", 7)
            pyxel.text(
                8,
                148,
                f"fx={len(self.effects.particles)}/{len(self.effects.emotes)}",
                7,
            )
            if render_stats is not None:
                chunks_text = (
                    f"chunks={render_stats.candidate_chunks}/64 "
                    f"detail={render_stats.visible_ground_details} "
                    f"baked={render_stats.visible_baked_ground_patches}"
                )
                pyxel.text(
                    184,
                    48,
                    "vis="
                    f"{render_stats.visible_static_objects}/"
                    f"{render_stats.candidate_static_objects}/"
                    f"{render_stats.total_static_objects}",
                    7,
                )
                pyxel.text(184, 58, chunks_text, 7)
                pyxel.text(
                    184,
                    68,
                    f"active={self.model.debug.active_enemies}/{len(self.model.enemies)}",
                    7,
                )
            pyxel.text(8, 158, "F focus / P pan", 7)
            pyxel.text(8, 168, f"proj={self.projection_mode} / V toggle", 7)

    def field_task_hud_rect(self) -> Rect:
        return self.office_rect(148, 7, 164, 42)

    def field_return_button_rect(self) -> Rect:
        return self.office_rect(8, 60, 56, 54)

    def can_return_from_field(self) -> bool:
        return bool(self.office.active_field_task and self.office.current_session)

    def draw_field_task_hud(self) -> None:
        task = self.office.active_field_task
        if task is None:
            return
        ready = self.can_return_from_field()
        self.draw_office_button(self.office_rect(12, 72, 48, 26), "帰庁", 10 if ready else 5)

    def draw_meter(
        self, x: int, y: int, width: int, height: int, value: float, maximum: float, color: int
    ) -> None:
        filled = 0 if maximum <= 0.0 else int(width * max(0.0, min(value / maximum, 1.0)))
        self.pyxel.rect(x, y, width, height, 1)
        self.pyxel.rect(x, y, filled, height, color)
        self.pyxel.rectb(x, y, width, height, 7)

    def interact_button_label(self) -> str:
        return self.ui_token(self.interact_button_token())

    def interact_button_token(self) -> str:
        if self.model.interaction is not None:
            if self.model.interaction.kind == "water_refill":
                return "CANCEL_REFILL"
            if self.model.interaction.kind == "energy_refill":
                return "CANCEL_CHARGE"
            return "DONE"
        target = (
            None
            if self.model.world_paused
            else self.model.interaction_candidate(self.selection_camera())
        )
        if target is None:
            return "CHECK"
        if target.kind == "water_station" and target.supply == "working":
            return "REFILL"
        if target.kind == "solar_station":
            return "CHARGE"
        return "CHECK"

    def action_button_label(self) -> str:
        return self.ui_token(self.action_button_mode())

    def action_button_mode(self) -> str:
        swarm = getattr(self.model, "swarm_field", None)
        if swarm is not None and swarm.battle is not None:
            return swarm.action_mode
        session = self.model.combat_session
        if session is not None:
            counter_mode = self.model.combat_counter_action_mode()
            if counter_mode != "NONE":
                return counter_mode
            if session.phase in {
                "COMBAT_ENTRY",
                "COMBAT_READY",
                "PARRY_RESOLVE",
                "PERFECT_FREEZE",
                "FOCUS_LASER",
                "COMBAT_EXIT_DEFLECT",
                "COMBAT_EXIT_PLAYER_KNOCKBACK",
                "COMBAT_EXIT_COUNTER",
                "VICTORY_CUE",
                "COMBAT_RESTORE_JUMP",
            }:
                return "NONE"
            return "GUARD"
        if self.model.world_paused:
            return "NONE"
        camera = self.selection_camera()
        if self.model.captured_enemy(camera) is not None:
            return "ZAP"
        if self.model.bubble is not None:
            return "NONE"
        if self.model.guard_threat() is not None:
            return "GUARD"
        if self.model.bubble_target(camera) is not None:
            return "BUBBLE"
        return "NONE"

    def combat_timing_bar_rect(self, session=None) -> Rect:
        raw_rect = self.model.combat_parry_timing_bar_rect_ref(session=session)
        scale_x = self.runtime.screen_width / 512.0
        scale_y = self.runtime.screen_height / 236.0
        return Rect(
            float(raw_rect[0]) * scale_x,
            float(raw_rect[1]) * scale_y,
            float(raw_rect[2]) * scale_x,
            float(raw_rect[3]) * scale_y,
        )

    def draw_combat_timing_bar(self, session=None) -> None:
        session = self.model.combat_session if session is None else session
        if session is None or session.phase not in {
            "COMBAT_READY",
            "PARRY_TIMING",
            "PARRY_RESOLVE",
        }:
            return
        pyxel = self.pyxel
        rect = self.combat_timing_bar_rect(session)
        self.draw_panel_frame(rect, fill=0, inner=5)
        scale_y = self.runtime.screen_height / 236.0
        padding = float(self.model.combat_parry_value("track_padding_px", 12, session=session)) * (
            self.runtime.screen_width / 512.0
        )
        track_x = int(rect.x + padding)
        track_w = max(8, int(rect.width - padding * 2))
        track_h = max(6, int(8 * scale_y))
        track_y = int(rect.y + rect.height - max(17, round(18 * scale_y)))
        slider = self.model.combat_timing_slider_position(session)
        progress_w = int(track_w * slider) if slider is not None else 0
        pyxel.rect(track_x - 1, track_y - 1, track_w + 2, track_h + 2, 0)
        pyxel.rect(track_x, track_y, track_w, track_h, 1)
        if progress_w > 0:
            pyxel.rect(track_x, track_y, progress_w, track_h, 5)
            pyxel.rect(track_x, track_y, max(1, progress_w), max(1, track_h // 2), 6)
        pyxel.rectb(track_x, track_y, track_w, track_h, 7)
        for index, marker in enumerate(session.marker_positions):
            judgement = (
                session.marker_judgements[index] if index < len(session.marker_judgements) else None
            )
            color = 11 if judgement == "HIT" else 8 if judgement == "MISS" else 7
            marker_x = int(track_x + marker * track_w)
            marker_y = int(track_y + track_h / 2)
            if judgement == "HIT":
                pyxel.circ(marker_x, marker_y, 4, 11)
                pyxel.circb(marker_x, marker_y, 5, 7)
            elif judgement == "MISS":
                pyxel.circb(marker_x, marker_y, 5, 8)
                pyxel.line(marker_x - 3, marker_y - 3, marker_x + 3, marker_y + 3, 8)
                pyxel.line(marker_x - 3, marker_y + 3, marker_x + 3, marker_y - 3, 8)
            else:
                pyxel.circb(marker_x, marker_y, 5, color)
                pyxel.circb(marker_x, marker_y, 3, 13)
        if slider is not None:
            slider_x = int(track_x + slider * track_w)
            slider_y = int(track_y + track_h / 2)
            pyxel.line(slider_x, track_y - 4, slider_x, track_y + track_h + 4, 0)
            pyxel.circ(slider_x, slider_y, 4, 10)
            pyxel.circb(slider_x, slider_y, 6, 7)
        label = "PERFECT" if session.result == "perfect" else "GOOD" if session.result else "PARRY"
        label_scale = 2
        self.draw_spaced_pixel_text_center(
            int(rect.x + rect.width / 2),
            int(rect.y + max(5, round(6 * scale_y))),
            label,
            10 if session.result == "perfect" else 7,
            scale=label_scale,
            gap=1,
        )
        self.draw_combat_countdown_cue(session)

    def draw_combat_countdown_cue(self, session) -> None:
        cue = self.combat_countdown_cue_text(session)
        if cue is None:
            return
        cue_scale = 3
        cue_gap = 2
        cue_width = self.spaced_pixel_text_width(cue, cue_scale, cue_gap)
        _, cue_h = pixel_text_size(cue, cue_scale)
        width = max(92, cue_width + 28)
        height = max(44, cue_h + 24)
        x = int((self.runtime.screen_width - width) / 2)
        y = int(self.runtime.screen_height * 0.38 - height / 2)
        rect = Rect(float(x), float(y), float(width), float(height))
        self.draw_panel_frame(rect, fill=0, inner=5)
        self.draw_spaced_pixel_text_center(
            int(rect.x + rect.width / 2),
            int(rect.y + rect.height / 2 - cue_h / 2),
            cue,
            10 if cue == "GO!" else 7,
            scale=cue_scale,
            gap=cue_gap,
        )

    def combat_countdown_cue_text(self, session) -> str | None:
        combat = self.runtime.raw.get("combat_v1", {})
        ready = combat.get("ready_sequence", {}) if isinstance(combat, dict) else {}
        if not isinstance(ready, dict):
            ready = {}
        ready_sec = max(0.0, float(ready.get("ready_sec", 0.45)))
        step_sec = max(1.0 / 60.0, float(ready.get("count_step_sec", 0.38)))
        go_sec = max(0.0, float(ready.get("go_sec", 0.22)))
        if session.phase == "COMBAT_READY":
            elapsed = max(0.0, session.phase_elapsed_sec)
            if elapsed < ready_sec:
                return "READY!"
            index = int((elapsed - ready_sec) / step_sec)
            if 0 <= index < 3:
                return str(3 - index)
            return None
        if session.phase == "PARRY_TIMING" and session.timing_elapsed_sec < go_sec:
            return "GO!"
        return None

    def draw_interaction_chip(self) -> None:
        interaction = self.model.interaction
        if interaction is None:
            return
        if interaction.kind == "inspect":
            self.draw_inspect_panel(interaction)
            return
        self.draw_progress_popup(interaction)

    def draw_progress_popup(self, interaction) -> None:
        pyxel = self.pyxel
        rect = self.interaction_chip_rect()
        accent = 10 if interaction.kind == "energy_refill" else 12
        self.draw_panel_frame(rect, fill=0, inner=5)
        if rect.height <= 32:
            self.draw_compact_progress_slot(rect, interaction, accent)
            return
        profile = self.runtime.profile.name
        scale = 1.25 if profile == "high" else 1.0
        compact = rect.height <= 50
        pad_x = int(round(8 * scale))
        title_x = int(rect.x + pad_x)
        title_y = int(rect.y + round(5 * scale))
        pct_w = int(round(42 * scale))
        title_w = max(24, int(rect.width - pad_x * 2 - pct_w))
        pct_text = f"{int(round(interaction.progress * 100)):03d}%"
        self.draw_ui_text(
            pyxel,
            title_x,
            title_y,
            self.fit_ui_text_to_width(self.interaction_title(interaction), title_w, "body"),
            7,
            "body",
        )
        self.draw_text_right(
            int(rect.x + rect.width - round(8 * scale)),
            title_y,
            pct_text,
            13,
            "numeric",
        )
        meter_x = title_x
        meter_y = int(rect.y + rect.height - round((12 if compact else 28) * scale))
        meter_w = int(rect.width - round(16 * scale))
        meter_h = max(4, int(round((5 if compact else 6) * scale)))
        self.draw_meter(
            meter_x,
            meter_y,
            meter_w,
            meter_h,
            interaction.progress,
            1.0,
            accent,
        )
        lines = self.interaction_lines(interaction)
        if lines and not compact:
            line = self.fit_ui_text_to_width(lines[0], meter_w, "body")
            self.draw_ui_text(
                pyxel,
                meter_x,
                int(rect.y + round(42 * scale)),
                line,
                13,
                "body",
            )

    def draw_compact_progress_slot(self, rect: Rect, interaction, accent: int) -> None:
        icon_size = 12 if self.runtime.profile.name != "high" else 14
        icon_x = int(rect.x + 7)
        icon_y = int(rect.y + rect.height / 2 - icon_size / 2)
        icon_token = "CHARGE" if interaction.kind == "energy_refill" else "REFILL"
        self.draw_button_icon_at(icon_token, icon_x, icon_y, icon_size, accent)

        label_x = icon_x + icon_size + 5
        meter_x = int(rect.x + 74)
        meter_w = max(24, int(rect.x + rect.width - meter_x - 8))
        label_w = max(12, meter_x - label_x - 5)
        title = self.interaction_title(interaction)
        self.draw_ui_text_in_rect(
            Rect(label_x, rect.y + 2, label_w, rect.height - 4),
            title,
            7,
            "button",
        )
        self.draw_meter(
            meter_x,
            int(rect.y + rect.height / 2 - 3),
            meter_w,
            6,
            interaction.progress,
            1.0,
            accent,
        )

    def site_cancel_rect(self) -> Rect:
        return self.office_rect(112, 202, 96, 20)

    def draw_east_site_hint(self) -> None:
        if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 4):
            p = self.office.plant_progress
            if not self.model.world_paused:
                target = self.model.interaction_candidate(self.scene_camera(self.camera()))
                label = (
                    FLOWER_LABELS.get(
                        target.id,
                        "フジに声をかける"
                        if target and target.id == FUJI_ID
                        else "印のある小株を探す",
                    )
                    if target
                    else "印のある小株を探す"
                )
                self.draw_panel_frame(self.office_rect(148, 57, 210, 48), 0, 12)
                self.draw_office_text_in_rect(self.office_rect(154, 59, 198, 18), label, 7)
                self.draw_office_text_in_rect(
                    self.office_rect(154, 80, 198, 18),
                    f"手元 {len(p.carried)}  引き渡し {len(p.delivered)}/5",
                    12,
                )
            return
        if (
            self.model.world_paused
            or math.hypot(self.model.player.x - 928, self.model.player.z - 144) > 200
        ):
            return
        target = self.model.interaction_candidate(self.scene_camera(self.camera()))
        labels = (
            WEEK3_LABELS
            if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 3)
            else SITE_LABELS
        )
        label = labels.get(target.id, "東側の水路") if target else "東側の水路"
        panel = self.office_rect(148, 57, 164, 34)
        self.draw_panel_frame(panel, 0, 12)
        self.draw_office_text_in_rect(self.office_rect(154, 59, 150, 14), label, 7)
        self.draw_office_text_in_rect(
            self.office_rect(154, 74, 150, 14),
            f"確認 {len(self.current_east_site_progress().facts)}/3"
            + (" 鍵あり" if self.office.site_progress.key_collected else "")
            if getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 3)
            else f"見た場所 {len(self.east_site_progress.facts)}/3",
            12,
        )

    def draw_field_conversation(self, conversation=None) -> None:
        conversation = conversation or self.field_conversation
        if conversation is None:
            return
        panel = self.office_rect(40, 126, 432, 100)
        fuji_portrait = conversation.target_id == FUJI_ID and getattr(
            self, "work_week", WorkWeek()
        ) == WorkWeek(6, 4)
        speaker, text = conversation.lines[conversation.index]
        portrait_id = {
            "ユメサキ": "yumesaki_map_knees",
            "ミヤノ": "miyano_map_knees",
        }.get(speaker) or self.july_portrait_id(conversation)
        if conversation.target_id == FLOWERBED_FUJI_ID and speaker == "フジ":
            portrait_id = "fuji_map_knees"
        if fuji_portrait:
            self.draw_field_fuji_portrait()
        elif portrait_id is not None:
            self.draw_field_character_portrait(portrait_id)
        self.draw_panel_frame(panel, fill=0, inner=12)
        speaker, text = conversation.lines[conversation.index]
        self.draw_office_text_in_rect(self.office_rect(50, 133, 400, 18), speaker, 12)
        text_width = 306 if fuji_portrait or portrait_id is not None else 400
        target_speaker = getattr(conversation, "target_speaker", None)
        color = 10 if target_speaker and speaker == target_speaker else 7
        self.draw_field_dialogue_text(
            self.office_rect(50, 154, text_width, 48), conversation, color
        )
        self.draw_office_text_in_rect(
            self.office_rect(50, 204, 50, 16),
            f"{conversation.index + 1}/{len(conversation.lines)}",
            13,
        )
        if conversation.target_id in (
            set(SITE_FACTS) | W4_TARGETS | JULY_TARGETS | {KEY_ID}
        ) or hasattr(conversation, "kind"):
            self.draw_office_text_in_rect(self.site_cancel_rect(), "やめる", 13)
        label = (
            "次へ"
            if conversation.index + 1 < len(conversation.lines)
            else (
                "閉じる"
                if hasattr(conversation, "kind")
                or conversation.target_id in {"portrait_preview", "july_story"}
                or conversation.target_id in JULY_TARGETS
                else "記録する"
            )
        )
        if (
            conversation.target_id in W4_TARGETS
            and getattr(self, "work_week", WorkWeek()) == WorkWeek(6, 4)
            and conversation.target_id != FUJI_ID
            and conversation.index + 1 == len(conversation.lines)
        ):
            progress = self.office.plant_progress
            label = (
                "小株を採る"
                if progress.instructed and conversation.target_id not in progress.collected
                else "閉じる"
            )
        if conversation.target_id == KEY_ID and conversation.index + 1 == len(conversation.lines):
            label = "閉じる" if self.office.site_progress.key_collected else "拾う"
        if (
            conversation.target_id == FLOWERBED_FUJI_ID
            and hasattr(conversation, "kind")
            and conversation.index + 1 == len(conversation.lines)
        ):
            label = "花を並べる" if conversation.action in {"request", "edit"} else "閉じる"
        if self.field_dialogue_is_revealing(conversation):
            label = "全文表示"
        self.draw_office_text_in_rect(self.office_rect(356, 204, 96, 16), label + " →", 10)

    def draw_field_fuji_portrait(self) -> None:
        self.draw_field_character_portrait("fuji_map_knees")

    def draw_field_character_portrait(self, asset_id: str) -> None:
        assets = getattr(self, "sprite_assets", None)
        asset = assets.get(asset_id) if assets is not None else None
        if asset is None:
            return
        frame = asset.frame()
        rect = self.office_rect(360, 6, 132, 196)
        scale = min(rect.width / frame.width, rect.height / frame.height)
        # Pyxel scales about the unscaled source center, on both axes equally.
        self.pyxel.blt(
            round(rect.x + (rect.width - frame.width) / 2),
            round(rect.y + (rect.height - frame.height) / 2),
            frame.image,
            frame.u,
            frame.v,
            frame.width,
            frame.height,
            colkey=asset.definition.colkey,
            scale=scale,
        )

    def draw_inspect_panel(self, interaction) -> None:
        if isinstance(getattr(self, "field_conversation", None), CollectibleSaveRetry):
            self.draw_collectible_save_retry()
            return
        if getattr(self, "field_conversation", None) is not None:
            self.draw_field_conversation()
            return
        panel = self.inspect_panel_rect()
        title_rect = self.inspect_title_rect()
        text_rect = self.inspect_text_rect()
        page_rect = self.inspect_page_rect()
        done_rect = self.interaction_done_button_rect()
        self.draw_panel_frame(panel, fill=0, inner=5)
        title = self.fit_ui_text_to_width(
            self.interaction_title(interaction),
            int(title_rect.width),
            "title",
        )
        self.draw_ui_text(self.pyxel, int(title_rect.x), int(title_rect.y), title, 7, "title")
        lines = self.interaction_lines(interaction)
        line_height = 25 if self.runtime.profile.name == "high" else 20
        max_lines = max(1, int(text_rect.height // line_height))
        wrapped = self.wrap_ui_lines(lines, int(text_rect.width), "body")
        for index, line in enumerate(wrapped[:max_lines]):
            self.draw_ui_text(
                self.pyxel,
                int(text_rect.x),
                int(text_rect.y + index * line_height),
                line,
                13,
                "body",
            )
        if len(wrapped) > max_lines:
            self.draw_ui_text_center(
                int(page_rect.x + page_rect.width / 2),
                int(page_rect.y),
                "1/2",
                13,
                "auxiliary",
            )
        self.draw_button(done_rect, self.ui_token("DONE"), 5, style_name="button")

    def draw_button(
        self,
        rect: Rect,
        label: str,
        color: int,
        text_color: int = 0,
        style_name: str = "label",
        text_offset_y: int = 0,
    ) -> None:
        pyxel = self.pyxel
        pyxel.rect(int(rect.x), int(rect.y), int(rect.width), int(rect.height), color)
        pyxel.rectb(int(rect.x), int(rect.y), int(rect.width), int(rect.height), 7)
        text_rect = Rect(rect.x + 4, rect.y + 2 + text_offset_y, rect.width - 8, rect.height - 4)
        self.draw_ui_text_in_rect(text_rect, label, text_color, style_name, align="center")

    def draw_panel_frame(self, rect: Rect, fill: int, inner: int | None = None) -> None:
        pyxel = self.pyxel
        x = int(rect.x)
        y = int(rect.y)
        width = int(rect.width)
        height = int(rect.height)
        pyxel.rect(x, y, width, height, fill)
        pyxel.rectb(x, y, width, height, 7)
        chamfer = 5 if self.runtime.profile.name == "high" else 4
        pyxel.line(x, y + chamfer, x + chamfer, y, 6)
        pyxel.line(x + width - 1 - chamfer, y, x + width - 1, y + chamfer, 6)
        pyxel.line(
            x + width - 1,
            y + height - 1 - chamfer,
            x + width - 1 - chamfer,
            y + height - 1,
            6,
        )
        pyxel.line(x + chamfer, y + height - 1, x, y + height - 1 - chamfer, 6)
        if inner is not None and width > 10 and height > 10:
            inset = 3 if self.runtime.profile.name != "high" else 4
            pyxel.rectb(x + inset, y + inset, width - inset * 2, height - inset * 2, inner)

    def draw_action_button(self, rect: Rect, token: str, slot: str, enabled: bool) -> None:
        theme = self.ui_theme()
        fill = theme["context_fill"] if slot == "context" else theme["primary_fill"]
        text_color = theme["context_text"] if slot == "context" else theme["primary_text"]
        if not enabled:
            fill = theme["disabled_fill"]
            text_color = theme["disabled_text"]
        inner_key = "context_light" if slot == "context" else "primary_light"
        self.draw_panel_frame(rect, fill=fill, inner=theme[inner_key])
        if (
            enabled
            and slot == "primary"
            and token in {"BUBBLE", "ZAP"}
            and self.model.combat_counter_action_mode() == token
            and (self.frame // 8) % 2 == 0
        ):
            self.pyxel.rectb(
                int(rect.x) + 2,
                int(rect.y) + 2,
                max(1, int(rect.width) - 4),
                max(1, int(rect.height) - 4),
                10,
            )
        if rect.height <= 30:
            self.draw_compact_action_button_content(rect, token, text_color)
            return
        self.draw_button_icon(token, rect, text_color)
        label_rect = self.action_button_label_rect(rect)
        self.draw_ui_text_in_rect(
            label_rect,
            self.ui_token(token),
            text_color,
            "button",
            align="center",
        )

    def draw_compact_action_button_content(self, rect: Rect, token: str, color: int) -> None:
        icon_size = 12 if self.runtime.profile.name != "high" else 14
        pad_x = 6
        gap = 4
        icon_x = int(rect.x + pad_x)
        icon_y = int(rect.y + rect.height / 2 - icon_size / 2)
        self.draw_button_icon_at(token, icon_x, icon_y, icon_size, color)
        label_x = icon_x + icon_size + gap
        label_w = max(8, int(rect.x + rect.width - label_x - 4))
        label_text = self.ui_token(token)
        self.draw_ui_text_in_rect(
            Rect(label_x, rect.y + 2, label_w, rect.height - 4),
            label_text,
            color,
            "button",
            align="center",
        )

    def action_button_label_rect(self, rect: Rect) -> Rect:
        if rect.height <= 30:
            icon_size = 12 if self.runtime.profile.name != "high" else 14
            pad_x = 6
            gap = 4
            label_x = rect.x + pad_x + icon_size + gap
            return Rect(label_x, rect.y, rect.x + rect.width - label_x - 4, rect.height)
        pad_x = 8 if self.runtime.profile.name == "high" else 6
        label_h = 20 if self.runtime.profile.name == "high" else 16
        bottom_pad = 8 if self.runtime.profile.name == "high" else 6
        return Rect(
            rect.x + pad_x,
            rect.y + rect.height - label_h - bottom_pad,
            rect.width - pad_x * 2,
            label_h,
        )

    def draw_button_icon(self, token: str, rect: Rect, color: int) -> None:
        if self.runtime.profile.name == "high":
            icon_size = 16
            y_offset = 5
        elif self.runtime.profile.name == "low":
            icon_size = 12
            y_offset = 4
        else:
            icon_size = 14
            y_offset = 4
        x = int(rect.x + rect.width / 2 - icon_size / 2)
        y = int(rect.y + y_offset)
        self.draw_button_icon_at(token, x, y, icon_size, color)

    def draw_button_icon_at(self, token: str, x: int, y: int, icon_size: int, color: int) -> None:
        pyxel = self.pyxel
        cx = x + icon_size // 2
        cy = y + icon_size // 2
        if token in {"CHECK", "DONE", "NEXT"}:
            pyxel.circb(cx - 2, cy - 2, max(4, icon_size // 4), color)
            pyxel.line(cx + 2, cy + 2, cx + icon_size // 2 - 1, cy + icon_size // 2 - 1, color)
        elif token in {"GUARD", "CANCEL_REFILL", "CANCEL_CHARGE"}:
            pyxel.line(cx, y, x + icon_size - 3, y + 4, color)
            pyxel.line(x + icon_size - 3, y + 4, x + icon_size - 5, y + icon_size - 3, color)
            pyxel.line(x + icon_size - 5, y + icon_size - 3, cx, y + icon_size - 1, color)
            pyxel.line(cx, y + icon_size - 1, x + 3, y + icon_size - 3, color)
            pyxel.line(x + 3, y + icon_size - 3, x + 2, y + 4, color)
            pyxel.line(x + 2, y + 4, cx, y, color)
        elif token == "BUBBLE":
            pyxel.circb(cx - 3, cy, 4, color)
            pyxel.circb(cx + 4, cy - 4, 3, color)
        elif token == "ZAP" and self.finisher_ui_key() != "zap":
            # A target rather than a lightning bolt: no implied electricity cost.
            pyxel.circb(cx, cy, icon_size // 2 - 2, color)
            pyxel.circ(cx, cy, 1, color)
        elif token in {"ZAP", "CHARGE"}:
            pyxel.line(cx, y, x + 3, cy, color)
            pyxel.line(x + 3, cy, cx, cy, color)
            pyxel.line(cx, cy, x + 6, y + icon_size - 1, color)
        elif token == "REFILL":
            pyxel.circ(cx, cy + 2, max(4, icon_size // 4), color)
            pyxel.line(cx, y + 1, cx - 4, cy, color)
            pyxel.line(cx, y + 1, cx + 4, cy, color)
        else:
            pyxel.rect(cx - 1, y + 2, 3, icon_size - 4, color)

    def draw_system_button(self, hit_rect: Rect, visual_rect: Rect, icon: str) -> None:
        theme = self.ui_theme()
        self.draw_panel_frame(visual_rect, fill=theme["system_fill"], inner=theme["system_hover"])
        x = int(visual_rect.x)
        y = int(visual_rect.y)
        width = int(visual_rect.width)
        height = int(visual_rect.height)
        cx = x + width // 2
        cy = y + height // 2
        if icon == "pause":
            bar_w = max(3, width // 7)
            pyxel = self.pyxel
            pyxel.rect(cx - bar_w - 2, y + height // 4, bar_w, height // 2, 7)
            pyxel.rect(cx + 2, y + height // 4, bar_w, height // 2, 7)
        else:
            self.pyxel.rect(x + width // 4, cy - 4, 4, 8, 7)
            self.pyxel.line(x + width // 4 + 4, cy - 4, cx + 2, cy - 8, 7)
            self.pyxel.line(x + width // 4 + 4, cy + 4, cx + 2, cy + 8, 7)
            if not self.audio.muted:
                self.pyxel.circb(cx + 6, cy, 5, 7)

    def draw_text_right(self, right_x: int, y: int, text: str, color: int, style_name: str) -> None:
        text = self.display_text(text)
        style_name = self.ui_text_style_name(text, style_name)
        self.draw_ui_text(
            self.pyxel,
            right_x - self.ui_renderer.text_width(text, style_name),
            y,
            text,
            color,
            style_name,
        )

    def draw_ui_text_in_rect(
        self,
        rect: Rect,
        text: str,
        color: int,
        style_name: str,
        align: str = "left",
    ) -> None:
        text = self.display_text(text)
        style_name = self.ui_text_style_name(text, style_name)
        for smaller in ("office_english_small", "office_english_tiny"):
            visual_height = self.ui_renderer.visual_vertical_metrics(style_name)[1]
            if (
                self.ui_renderer.text_width(text, style_name) <= rect.width
                and visual_height <= rect.height
            ):
                break
            if (
                self.ui_renderer.text_width(text, smaller)
                < self.ui_renderer.text_width(text, style_name)
                or self.ui_renderer.visual_vertical_metrics(smaller)[1] < visual_height
            ):
                style_name = smaller
        fitted = self.ui_renderer.fit_text(text, max(1, int(rect.width)), style_name)
        width = self.ui_renderer.text_width(fitted, style_name)
        top, height = self.ui_renderer.visual_vertical_metrics(style_name)
        if align == "right":
            x = round(rect.x + rect.width - width)
        elif align == "center":
            x = round(rect.x + (rect.width - width) / 2)
        else:
            x = round(rect.x)
        y = round(rect.y + max(0.0, (rect.height - height) / 2) - top)
        self.ui_renderer.draw(self.pyxel, x, y, fitted, color, style_name)

    def ui_text_vertical_offset(self, style_name: str) -> int:
        if style_name == "button":
            return -2
        if style_name in {"tooltip", "resource", "numeric"}:
            return -1
        return 0

    def draw_resource_panel(self) -> None:
        rect = self.resource_panel_rect()
        self.draw_panel_frame(rect, fill=0, inner=5)
        profile = self.runtime.profile.name
        compact = rect.width <= 170
        if compact:
            rows = (
                (6, 5, 24, 3, 28, 56, 8, 68),
                (6, 22, 24, 20, 28, 56, 25, 68),
            )
        elif profile == "high":
            rows = (
                (10, 10, 30, 8, 42, 75, 8, 35, 120, 15, 80),
                (10, 35, 30, 33, 42, 75, 33, 35, 120, 40, 80),
            )
        elif profile == "low":
            rows = (
                (8, 6, 24, 4, 34, 60, 4, 28, 96, 10, 52),
                (8, 26, 24, 24, 34, 60, 24, 28, 96, 30, 52),
            )
        else:
            rows = (
                (8, 8, 24, 6, 34, 60, 6, 28, 96, 12, 64),
                (8, 28, 24, 26, 34, 60, 26, 28, 96, 32, 64),
            )
        resources = (
            (self.ui("hud.water"), int(self.model.water), self.model.water_max, 12, "water"),
            (self.ui("hud.energy"), int(self.model.energy), self.model.energy_max, 10, "energy"),
        )
        row_text_height = 22 if profile == "high" else 18
        for index, (label, value, maximum, color, icon) in enumerate(resources):
            if self.exploration_feedback.enabled and self.exploration_feedback.flashes[icon] > 0:
                color = 7
            x = int(rect.x)
            y = int(rect.y)
            if compact:
                icon_x, icon_y, value_x, value_y, value_w, meter_x, meter_y, meter_w = rows[index]
                self.draw_resource_icon(x + icon_x, y + icon_y, icon, color)
                self.draw_ui_text_in_rect(
                    Rect(x + value_x, y + value_y, value_w, row_text_height),
                    f"{value:03d}",
                    7,
                    "numeric",
                    align="right",
                )
                self.draw_meter(x + meter_x, y + meter_y, meter_w, 6, value, maximum, color)
            else:
                (
                    icon_x,
                    icon_y,
                    label_x,
                    label_y,
                    label_w,
                    value_x,
                    value_y,
                    value_w,
                    meter_x,
                    meter_y,
                    meter_w,
                ) = rows[index]
                self.draw_resource_icon(x + icon_x, y + icon_y, icon, color)
                self.draw_ui_text_in_rect(
                    Rect(x + label_x, y + label_y, label_w, row_text_height),
                    label,
                    color,
                    "resource",
                    align="left",
                )
                self.draw_ui_text_in_rect(
                    Rect(x + value_x, y + value_y, value_w, row_text_height),
                    f"{value:03d}",
                    7,
                    "numeric",
                    align="right",
                )
                self.draw_meter(x + meter_x, y + meter_y, meter_w, 7, value, maximum, color)

    def draw_resource_icon(self, x: int, y: int, icon: str, color: int) -> None:
        if icon == "water":
            self.pyxel.circ(x + 6, y + 7, 5, color)
            self.pyxel.tri(x + 6, y, x + 2, y + 8, x + 10, y + 8, color)
        else:
            self.pyxel.line(x + 7, y, x + 2, y + 7, color)
            self.pyxel.line(x + 2, y + 7, x + 7, y + 7, color)
            self.pyxel.line(x + 7, y + 7, x + 4, y + 13, color)

    def draw_location_label(self) -> None:
        rect = self.location_rect()
        self.draw_panel_frame(rect, fill=1, inner=None)
        self.draw_ui_text_in_rect(
            Rect(rect.x + 4, rect.y + 1, rect.width - 8, rect.height - 2),
            self.ui("hud.location"),
            7,
            "auxiliary",
            align="center",
        )

    def draw_tooltip(self) -> None:
        text = self.current_tooltip_text()
        if not text:
            return
        rect = self.tooltip_rect(two_lines=False)
        self.draw_panel_frame(rect, fill=0, inner=5)
        self.draw_ui_text_in_rect(
            Rect(rect.x + 8, rect.y + 2, rect.width - 16, rect.height - 4),
            text,
            8 if self.last_denied_reason else 7,
            "tooltip",
            align="center",
        )

    def current_tooltip_text(self) -> str:
        if self.model.world_paused:
            return ""
        cue = counter_guide.current(self.model)
        if cue is not None:
            return self.tooltip_for_token(self.action_button_mode()) if cue.action else ""
        if self.last_denied_reason:
            return self.denied_reason_text(self.last_denied_reason)
        if self.model.player.barrier_active:
            return self.ui("hint.guard_hold")
        token = self.action_button_mode()
        if token == "NONE":
            token = self.interact_button_token()
            if (
                token == "CHECK"
                and self.model.interaction_candidate(self.selection_camera()) is None
            ):
                return ""
        return self.tooltip_for_token(token)

    def tooltip_for_token(self, token: str) -> str:
        if token == "ZAP":
            return self.ui(f"tooltip.{self.finisher_ui_key()}")
        mapping = {
            "CHECK": "tooltip.check",
            "REFILL": "tooltip.refill",
            "CHARGE": "tooltip.charge",
            "GUARD": "tooltip.guard",
            "BUBBLE": "tooltip.bubble",
            "NONE": "tooltip.none",
        }
        key = mapping.get(token)
        return self.ui(key) if key is not None else ""

    def wrap_ui_lines(self, lines: tuple[str, ...], max_width: int, style_name: str) -> list[str]:
        wrapped: list[str] = []
        for line in lines:
            line = self.display_text(line)
            line_style = self.ui_text_style_name(line, style_name)
            if getattr(self, "display_language", "ja") == "en" and not self.ui_text_has_japanese(
                line
            ):
                wrapped.extend(self.wrap_english_display(line, max_width, line_style))
                continue
            current = ""
            for char in line:
                candidate = current + char
                if current and self.ui_renderer.text_width(candidate, line_style) > max_width:
                    wrapped.append(current)
                    current = char
                else:
                    current = candidate
            if current:
                wrapped.append(current)
        return wrapped

    def draw_text_center(self, x: int, y: int, text: str, color: int, scale: int = 2) -> None:
        text = text.upper()
        text_width, _ = pixel_text_size(text, scale)
        draw_pixel_text(self.pyxel, x - text_width // 2, y, text, color, scale=scale)

    def draw_spaced_pixel_text_center(
        self, x: int, y: int, text: str, color: int, scale: int = 1, gap: int = 1
    ) -> None:
        text = text.upper()
        glyphs = tuple(text)
        if not glyphs:
            return
        widths = tuple(pixel_text_size(char, scale)[0] for char in glyphs)
        total_width = sum(widths) + gap * max(0, len(glyphs) - 1)
        cursor_x = x - total_width // 2
        for char, width in zip(glyphs, widths, strict=True):
            draw_pixel_text(self.pyxel, cursor_x, y, char, color, scale=scale)
            cursor_x += width + gap

    def spaced_pixel_text_width(self, text: str, scale: int = 1, gap: int = 1) -> int:
        glyphs = tuple(text.upper())
        if not glyphs:
            return 0
        return sum(pixel_text_size(char, scale)[0] for char in glyphs) + gap * (len(glyphs) - 1)

    def fit_text_to_width(self, text: str, max_width: int, scale: int) -> str:
        text = text.upper()
        if pixel_text_size(text, scale)[0] <= max_width:
            return text
        suffix = ".."
        while text and pixel_text_size(text + suffix, scale)[0] > max_width:
            text = text[:-1]
        return text + suffix if text else suffix

    @property
    def ui_renderer(self) -> UITextRenderer:
        renderer = getattr(self, "ui_text", None)
        if renderer is None:
            renderer = load_ui_text_renderer(
                self.pyxel, self.runtime, getattr(self, "display_language", None)
            )
            self.ui_text = renderer
        return renderer

    def display_text(self, source: str) -> str:
        translator = getattr(getattr(self.ui_renderer, "resources", None), "display", None)
        return translator(source) if translator is not None else source

    def ui(self, key: str) -> str:
        return self.ui_renderer.resources.text(key)

    def finisher_ui_key(self) -> str:
        """Keep the input token ZAP; describe the actual move on all HUD surfaces."""
        swarm = getattr(self.model, "swarm_field", None)
        if swarm is not None and swarm.battle is not None:
            return "finish"
        enemy = self.model.combat_counter_enemy()
        if enemy is not None:
            route, _ = self.model.combat_counter_finisher(enemy)
            return "focus" if route == "focus" else "zap"
        return "focus" if self.july_active() else "zap"

    def ui_token(self, token: str) -> str:
        if token == "ZAP":
            return self.ui(f"action.{self.finisher_ui_key()}")
        return self.ui_renderer.resources.token(token)

    def denied_reason_text(self, reason: str) -> str:
        return self.ui_renderer.resources.reason(reason)

    def draw_ui_text(self, pyxel, x: int, y: int, text: str, color: int, style_name: str) -> None:
        text = self.display_text(text)
        style_name = self.ui_text_style_name(text, style_name)
        y = self.ui_text_language_y(y, text)
        self.ui_renderer.draw(pyxel, x, y, text, color, style_name)

    def draw_ui_text_center(self, x: int, y: int, text: str, color: int, style_name: str) -> None:
        text = self.display_text(text)
        style_name = self.ui_text_style_name(text, style_name)
        y = self.ui_text_language_y(y, text)
        self.ui_renderer.draw_centered(self.pyxel, x, y, text, color, style_name)

    def fit_ui_text_to_width(self, text: str, max_width: int, style_name: str) -> str:
        text = self.display_text(text)
        style_name = self.ui_text_style_name(text, style_name)
        return self.ui_renderer.fit_text(text, max_width, style_name)

    def ui_text_style_name(self, text: str, style_name: str) -> str:
        if not self.ui_text_has_japanese(text):
            return style_name
        if style_name == "button":
            return "japanese_button"
        if style_name in {"label", "body", "title", "tooltip", "resource"}:
            return "japanese"
        return style_name

    def ui_text_language_y(self, y: int, text: str) -> int:
        return y - 8 if self.ui_text_has_japanese(text) else y

    @staticmethod
    def ui_text_has_japanese(text: str) -> bool:
        return any("\u3040" <= char <= "\u30ff" or "\u3400" <= char <= "\u9fff" for char in text)

    def interaction_title(self, interaction) -> str:
        if interaction.kind == "water_refill":
            return self.ui("interaction.water_refill.title")
        if interaction.kind == "energy_refill":
            return self.ui("interaction.energy_charge.title")
        if interaction.kind == "inspect" and interaction.title == "NO WATER":
            return self.ui("interaction.no_water.title")
        return self.ui_renderer.resources.raw_text(interaction.title)

    def interaction_lines(self, interaction) -> tuple[str, ...]:
        if interaction.kind == "water_refill":
            return (self.ui("interaction.water_refill.line"),)
        if interaction.kind == "energy_refill":
            return (self.ui("interaction.energy_charge.line"),)
        if interaction.kind == "inspect" and interaction.title == "NO WATER":
            return (self.ui("interaction.no_water.line"),)
        if interaction.kind == "inspect":
            obj = self.world.object_by_id(interaction.object_id)
            if obj is not None and obj.text_key is not None:
                text = self.world.texts.get(obj.text_key, {})
                lines = tuple(str(line) for line in text.get(self.ui_renderer.resources.locale, ()))
                if lines:
                    return lines
        return tuple(self.ui_renderer.resources.raw_text(line) for line in interaction.lines)


def _smoothstep(value: float) -> float:
    amount = max(0.0, min(1.0, value))
    return amount * amount * (3.0 - 2.0 * amount)


def _smooth_lerp(origin: float, target: float, amount: float) -> float:
    eased = _smoothstep(amount)
    return origin + (target - origin) * eased


def _two_segment_smooth_lerp(
    origin: float,
    peak: float,
    target: float,
    first_duration: float,
    second_duration: float,
    elapsed: float,
) -> float:
    if elapsed < first_duration:
        return _smooth_lerp(origin, peak, elapsed / max(1e-6, first_duration))
    return _smooth_lerp(
        peak,
        target,
        (elapsed - first_duration) / max(1e-6, second_duration),
    )


def _lerp_vec3(origin: Vec3, target: Vec3, amount: float) -> Vec3:
    return Vec3(
        origin.x + (target.x - origin.x) * amount,
        origin.y + (target.y - origin.y) * amount,
        origin.z + (target.z - origin.z) * amount,
    )


def main() -> None:
    import sys

    DriftWithMeApp(
        week_debug=True if "--week-debug" in sys.argv else None,
        swarm_field="--swarm-field" in sys.argv,
    )


if __name__ == "__main__":
    main()

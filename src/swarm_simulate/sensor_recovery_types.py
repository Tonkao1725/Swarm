"""Versioned simulation value contracts; no simulator or mechanism imports."""
from dataclasses import dataclass
from enum import Enum

CLEARANCE_MODEL_V1 = "LOCAL_SWEPT_OR_SEPARATING_CONTACT_V1"
TEMPORAL_MODEL_V1 = "LOCAL_TIME_BOUNDED_CLEARANCE_V1"


@dataclass(frozen=True, slots=True)
class Command:
    linear_mps: float = 0.0
    angular_radps: float = 0.0


@dataclass(frozen=True, slots=True)
class BodyMotion:
    forward_m: float
    lateral_m: float
    yaw_rad: float
    valid: bool = True


@dataclass(frozen=True, slots=True)
class WheelMotion:
    left_ticks: int
    right_ticks: int
    center_m: float
    yaw_rad: float


@dataclass(frozen=True, slots=True)
class LocalObservation:
    sequence: int
    dt_s: float
    body: BodyMotion
    contact: bool
    contact_valid: bool
    # Index 0 forward; 2 left; 4 rear; 6 right. None means unavailable.
    clearances_m: tuple[float | None, ...]
    # Deprecated fixture field; the guard ignores it. Never certification.
    clearance_coverage_valid: bool = False
    # Legacy boolean above is ignored by the guard; command-bound evidence replaces it.
    clearance_assessments: tuple["ClearanceAssessment", ...] = ()
    captured_at_s: float | None = None


@dataclass(frozen=True, slots=True)
class RecoveryDecision:
    command: Command
    state: str
    reason: str


class RecoveryStatus(str, Enum):
    PASS_THROUGH = "PASS_THROUGH"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class NavigationRecoveryResult:
    command: Command
    status: RecoveryStatus
    episode_id: int
    reason: str
    task_progress_allowed: bool = False
    authorization_id: int = 0
    observation_sequence: int = -1


class CellObservation(str, Enum):
    FREE = "FREE"
    OCCUPIED = "OCCUPIED"
    UNKNOWN = "UNKNOWN"


class ClearanceVerdict(str, Enum):
    SAFE = "SAFE"
    OCCUPIED = "OCCUPIED"
    UNKNOWN = "UNKNOWN"
    INVALID = "INVALID"


@dataclass(frozen=True, slots=True)
class LocalCoverageGrid:
    sequence: int
    origin_x_m: float
    origin_y_m: float
    cell_size_m: float
    width: int
    height: int
    cells: tuple[CellObservation, ...]
    valid: bool = True
    model: str = "LOCAL_AREA_OCCUPANCY_V1"
    static_scene_declared: bool = False
    captured_at_s: float | None = None
    static_valid_until_s: float | None = None
    max_obstacle_speed_mps: float | None = None
    motion_model_valid_until_s: float | None = None


@dataclass(frozen=True, slots=True)
class ClearanceAssessment:
    sequence: int
    command: Command
    dt_s: float
    footprint_radius_m: float
    margin_m: float
    required_cells: int
    free_cells: int
    occupied_cells: int
    unknown_cells: int
    verdict: ClearanceVerdict
    model: str = CLEARANCE_MODEL_V1
    temporal: "TemporalAuthorization | None" = None
    contact_departure: str = "NONE"
    footprint_id: str = "CIRCULAR_FOOTPRINT_V1"


@dataclass(frozen=True, slots=True)
class TemporalAuthorization:
    captured_at_s: float
    assessed_at_s: float
    expected_delay_s: float
    horizon_s: float
    valid_until_s: float
    uncertainty_m: float
    max_age_s: float = .050
    max_delay_s: float = .020
    model: str = TEMPORAL_MODEL_V1
    authorized: bool = True
    source_model: str = "STATIC_FIXTURE_V1"
    max_obstacle_speed_mps: float = 0.


@dataclass(frozen=True, slots=True)
class LocalContactPlane:
    normal_x: float
    normal_y: float
    offset_m: float
    point_x_m: float
    point_y_m: float
    tangent_extent_m: float = .6
    valid: bool = True


@dataclass(frozen=True, slots=True)
class LocalContactCoverage:
    sequence: int
    residual_grid: LocalCoverageGrid
    planes: tuple[LocalContactPlane, ...]
    attribution_valid: bool = False
    geometry_uncertainty_m: float = 0.

"""Gate 1 task observations. Independent of frozen Gate 2 recovery contracts."""
from dataclasses import dataclass
import math
from home_observation import HomeObservation


@dataclass(frozen=True, slots=True)
class LocalTaskRanges:
    front_m: float
    left_m: float
    right_m: float
    front_valid: bool
    left_valid: bool
    right_valid: bool
    # Existing historical +/-45 degree observations, not extra hardware claims.
    corner_rays: tuple[tuple[float, float, bool, bool], ...]

    def ray_distance(self, angle):
        if angle == -math.pi / 4:
            return self.corner_rays[0]
        if angle == math.pi / 4:
            return self.corner_rays[1]
        return (0., math.inf, False, False)


@dataclass(frozen=True, slots=True)
class LocalTaskLight:
    detected: bool
    endpoint_id: str | None
    guidance_active: bool
    strongest_direction: str
    solar_max: float  # Preserved solely for current logging.


@dataclass(frozen=True, slots=True)
class TaskObservation:
    sequence: int
    captured_at_s: float
    ranges: LocalTaskRanges
    light: LocalTaskLight
    home: HomeObservation
    valid: bool = True


@dataclass(frozen=True, slots=True)
class TaskObservationAcceptance:
    usable: bool
    home_confirmed: bool
    reason: str

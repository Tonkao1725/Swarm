"""Stage 5 value-only interval certification; no simulator/validator capability."""
from dataclasses import dataclass
import math
from sensor_recovery_types import BodyMotion


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass(frozen=True, slots=True)
class MotionInterval:
    scout_id: int
    cycle_id: int | None
    generation: int
    interval_id: int
    sequence: int
    start_s: float
    end_s: float
    owner: str


@dataclass(frozen=True, slots=True)
class MotionSample:
    interval: MotionInterval
    body: BodyMotion


class WorkingMemoryMotionBoundary:
    def __init__(self):
        self._consumed = {}

    def consume(self, memory, expected, sample, *, record_breadcrumb):
        if expected.interval_id <= self._consumed.get(expected.scout_id, -1):
            return 'WM_DUPLICATE_IGNORED'
        self._consumed[expected.scout_id] = expected.interval_id
        if expected.owner != 'TASK' or memory is None or not memory.enabled or memory.cycle_id is None:
            return 'WM_QUARANTINED'
        reason = None
        if memory.cycle_id != expected.cycle_id:
            reason = 'CYCLE_MISMATCH'
        elif type(sample) is not MotionSample:
            reason = 'MISSING_SAMPLE'
        elif type(sample.interval) is not MotionInterval or sample.interval != expected:
            reason = 'INTERVAL_MISMATCH'
        elif type(sample.body) is not BodyMotion or sample.body.valid is not True:
            reason = 'INVALID_BODY_MOTION'
        elif not all(finite(v) for v in (sample.body.forward_m, sample.body.lateral_m,
                                        sample.body.yaw_rad, expected.start_s, expected.end_s)):
            reason = 'NONFINITE_SAMPLE'
        elif (expected.end_s <= expected.start_s or
              math.hypot(sample.body.forward_m, sample.body.lateral_m) > expected.end_s - expected.start_s + 1e-9 or
              abs(sample.body.yaw_rad) > 2 * (expected.end_s - expected.start_s) + 1e-9):
            reason = 'BODY_MODEL_BOUND'
        if reason:
            return memory.mark_uncertain(reason)
        return memory.update_local_motion(sample.body, cycle_id=expected.cycle_id,
                                           record_breadcrumb=record_breadcrumb)

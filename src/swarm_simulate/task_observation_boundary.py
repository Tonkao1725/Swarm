"""Pure Gate 1 observation acceptance; no simulator/backend/mechanism imports."""
import math
from home_observation import HomeConfirmationPolicy, HomeObservation
from task_observation_types import (TaskObservation, TaskObservationAcceptance,
                                    LocalTaskRanges, LocalTaskLight)


def accept_task_observation(observation, *, now_s, threshold_dbm):
    """Missing/invalid evidence holds task dispatch, without a truth fallback.

    Gate 1 freshness is a synchronous-frame equality requirement, not a new
    Gate 2 clearance or movement authorization.
    """
    invalid = TaskObservationAcceptance(False, False, 'TASK_OBSERVATION_UNAVAILABLE')
    if type(observation) is not TaskObservation or observation.valid is not True:
        return invalid
    o = observation
    if not (type(o.sequence) is int and o.sequence >= 0
            and type(o.ranges) is LocalTaskRanges and type(o.light) is LocalTaskLight
            and type(o.home) is HomeObservation):
        return invalid
    values = (o.captured_at_s, now_s, threshold_dbm, o.ranges.front_m,
              o.ranges.left_m, o.ranges.right_m, o.light.solar_max)
    if not all(type(v) in (float, int) and math.isfinite(v) for v in values):
        return invalid
    if o.captured_at_s != now_s or min(values[3:6]) < 0 or not 0 <= o.light.solar_max <= 1:
        return invalid
    r, l, h = o.ranges, o.light, o.home
    if not (r.front_valid is True and r.left_valid is True and r.right_valid is True
            and type(r.corner_rays) is tuple and len(r.corner_rays) == 2):
        return invalid
    for ray in r.corner_rays:
        if not (type(ray) is tuple and len(ray) == 4 and ray[2] is True and ray[3] is True
                and all(type(v) in (float, int) and math.isfinite(v) and v >= 0 for v in ray[:2])):
            return invalid
    if not (type(l.detected) is bool and type(l.guidance_active) is bool
            and l.strongest_direction in ('LEFT', 'CENTER', 'RIGHT', 'NONE')
            and (l.endpoint_id is None or type(l.endpoint_id) is str)
            and (not l.detected or bool(l.endpoint_id))
            and type(h.nest_presence) is bool
            and (h.rssi_dbm is None or (type(h.rssi_dbm) in (int,float) and math.isfinite(h.rssi_dbm)))):
        return invalid
    return TaskObservationAcceptance(True, HomeConfirmationPolicy(threshold_dbm).evaluate(h), 'CURRENT_LOCAL_TASK_FRAME')

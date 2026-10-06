"""Common robot-local timing validation; no provider, simulator or task access."""
import math
from sensor_recovery_types import TEMPORAL_MODEL_V1


def temporal_authorized(assessment, now_s, *, application=False):
    t = assessment.temporal
    if t is None or now_s is None:
        return False
    values = (t.captured_at_s, t.assessed_at_s, t.expected_delay_s, t.horizon_s,
              t.valid_until_s, t.uncertainty_m, t.max_age_s, t.max_delay_s, now_s, t.max_obstacle_speed_mps)
    if not all(type(v) in (int, float) and math.isfinite(v) for v in values):
        return False
    if not (t.authorized is True and t.model == TEMPORAL_MODEL_V1
            and t.horizon_s == assessment.dt_s and 0 < t.horizon_s <= 1
            and t.max_age_s == .050 and t.max_delay_s == .020
            and 0 <= t.expected_delay_s <= t.max_delay_s and 0 <= t.uncertainty_m <= .002
            and 0 <= t.max_obstacle_speed_mps <= 1.
            and t.captured_at_s <= t.assessed_at_s <= now_s):
        return False
    start = now_s if application else now_s + t.expected_delay_s
    if application and now_s - t.assessed_at_s > t.max_delay_s + 1e-12:
        return False
    return (0 <= start - t.captured_at_s <= t.max_age_s + 1e-12
            and start + t.horizon_s <= t.valid_until_s + 1e-12)

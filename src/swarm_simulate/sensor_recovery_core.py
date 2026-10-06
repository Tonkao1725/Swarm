"""Opt-in development recovery core. No simulator, task, or validator access."""
import math
# Compatibility re-exports preserve the development harness's existing API.
from sensor_recovery_types import Command, BodyMotion, WheelMotion, LocalObservation, RecoveryDecision


class DevelopmentRecovery:
    """Local maneuver only; encoder increments are never body progress."""

    def __init__(self):
        self.state = "NORMAL"
        self.last_sequence = -1
        self.previous_command = Command()
        self.invalid_count = 0
        self.stalled_count = 0
        self.elapsed_s = 0.0
        self.travel_m = 0.0
        self.rotation_rad = 0.0
        self.estimated_forward_m = 0.0
        self.estimated_lateral_m = 0.0
        self.estimated_yaw_rad = 0.0
        self.verify_count = 0
        self.turn_direction = 1.0
        self.back_off_direction = -1.0
        self.back_off_forward_m = 0.0
        self.back_off_lateral_m = 0.0
        self.back_off_yaw_rad = 0.0
        self.turn_signed_yaw_rad = 0.0

    def _emit(self, command, reason):
        self.previous_command = command
        return RecoveryDecision(command, self.state, reason)

    @staticmethod
    def _valid(o):
        return (
            math.isfinite(o.dt_s) and 0 < o.dt_s <= 1
            and o.body.valid and o.contact_valid
            and all(math.isfinite(v) for v in (
                o.body.forward_m, o.body.lateral_m, o.body.yaw_rad))
            and math.hypot(o.body.forward_m, o.body.lateral_m) <= o.dt_s
            and abs(o.body.yaw_rad) <= 2 * o.dt_s
            and type(o.contact) is bool
            and len(o.clearances_m) == 8
            and all(v is not None and math.isfinite(v) and v >= 0
                    for v in o.clearances_m)
        )

    @staticmethod
    def _clear(o, index, distance):
        return all(o.clearances_m[i % 8] > distance + 0.02
                   for i in (index - 1, index, index + 1))

    def decide(self, o: LocalObservation, requested: Command) -> RecoveryDecision:
        if self.state in {"COMPLETE", "FAILED"}:
            return self._emit(Command(), "TERMINAL")
        if self.state != "NORMAL" and math.isfinite(o.dt_s) and o.dt_s > 0:
            self.elapsed_s += min(o.dt_s, 1.0)
            if self.elapsed_s >= 5.0:
                self.state = "FAILED"
                return self._emit(Command(), "RECOVERY_TIMEOUT")
        if o.sequence <= self.last_sequence or not self._valid(o):
            self.invalid_count += 1
            if self.invalid_count >= 3:
                self.state = "FAILED"
            return self._emit(Command(), "INVALID_OR_STALE_OBSERVATION")
        self.last_sequence = o.sequence
        self.invalid_count = 0
        if not all(math.isfinite(v) for v in (requested.linear_mps, requested.angular_radps)):
            self.state = "FAILED"
            return self._emit(Command(), "INVALID_COMMAND")

        b = o.body
        self.estimated_forward_m += b.forward_m
        self.estimated_lateral_m += b.lateral_m
        self.estimated_yaw_rad += b.yaw_rad
        travel = math.hypot(b.forward_m, b.lateral_m)
        if self.state == "BACK_OFF":
            self.back_off_forward_m += b.forward_m
            self.back_off_lateral_m += b.lateral_m
            self.back_off_yaw_rad += b.yaw_rad
            intended = self.previous_command.linear_mps * self.back_off_direction > 0 and abs(self.previous_command.angular_radps) <= 1e-9
            if not intended and (travel > 1e-5 or abs(b.yaw_rad) > 1e-4):
                self.state = "FAILED"
                return self._emit(Command(), "UNCOMMANDED_RECOVERY_MOTION")
            if intended:
                if (self.back_off_direction * b.forward_m < -1e-5
                        or abs(b.lateral_m) > 1e-5 or abs(b.yaw_rad) > 1e-4):
                    self.state = "FAILED"
                    return self._emit(Command(), "UNINTENDED_BACK_OFF_MOTION")
                self.travel_m += self.back_off_direction * b.forward_m
        elif self.state == "TURN":
            self.turn_signed_yaw_rad += b.yaw_rad
            intended = self.previous_command.angular_radps * self.turn_direction > 0 and abs(self.previous_command.linear_mps) <= 1e-9
            if not intended and (travel > 1e-5 or abs(b.yaw_rad) > 1e-4):
                self.state = "FAILED"
                return self._emit(Command(), "UNCOMMANDED_RECOVERY_MOTION")
            if intended:
                if self.turn_direction * b.yaw_rad < -1e-4 or travel > 1e-5:
                    self.state = "FAILED"
                    return self._emit(Command(), "UNINTENDED_TURN_MOTION")
                self.rotation_rad += self.turn_direction * b.yaw_rad

        commanded = abs(self.previous_command.linear_mps) > 1e-9 or abs(self.previous_command.angular_radps) > 1e-9
        # A tiny nonzero drift is not successful execution of a larger command.
        # Development-only low-progress definition; never inferred from encoders.
        translation_progress = travel > 1e-5 and travel >= 0.1 * abs(self.previous_command.linear_mps) * o.dt_s
        rotation_progress = abs(b.yaw_rad) > 1e-4 and abs(b.yaw_rad) >= 0.1 * abs(self.previous_command.angular_radps) * o.dt_s
        progress = (abs(self.previous_command.linear_mps) > 1e-9 and translation_progress) or (
            abs(self.previous_command.angular_radps) > 1e-9 and rotation_progress)
        self.stalled_count = self.stalled_count + 1 if commanded and not progress else 0
        direction = 0 if requested.linear_mps >= 0 else 4
        blocked = abs(requested.linear_mps) > 0 and not self._clear(o, direction, abs(requested.linear_mps) * o.dt_s)
        if self.state == "NORMAL":
            if o.contact or blocked or self.stalled_count >= 3:
                self.state = "BACK_OFF"
                self.elapsed_s = 0.0
            else:
                return self._emit(requested, "NORMAL_LOCAL_COMMAND")
        if self.state == "BACK_OFF":
            if self.travel_m >= 0.10 and not o.contact:
                self.state = "TURN"
                self.turn_direction = 1.0 if o.clearances_m[2] >= o.clearances_m[6] else -1.0
            elif self._clear(o, 4 if self.back_off_direction < 0 else 0, 0.22 * o.dt_s):
                return self._emit(Command(self.back_off_direction * 0.22, 0), "OBSERVED_CLEAR_REVERSE" if self.back_off_direction < 0 else "OBSERVED_CLEAR_FORWARD_DEPARTURE")
            else:
                return self._emit(Command(), "REAR_BLOCKED_WAIT")
        if self.state == "TURN":
            if self.rotation_rad >= math.pi / 4:
                self.state = "VERIFY"
                return self._emit(Command(), "REORIENTATION_OBSERVED")
            if o.contact or min(o.clearances_m[2], o.clearances_m[6]) <= 0.02:
                return self._emit(Command(), "TURN_CLEARANCE_WAIT")
            return self._emit(Command(0, self.turn_direction * 0.90), "LOCAL_REORIENT")
        if self.state == "VERIFY":
            safe = not o.contact and self._clear(o, 0, 0.22 * o.dt_s)
            still = travel <= 1e-5 and abs(b.yaw_rad) <= 1e-4
            self.verify_count = self.verify_count + 1 if safe and still else 0
            if self.travel_m >= 0.10 and self.rotation_rad >= math.pi / 4 and self.verify_count >= 2:
                self.state = "COMPLETE"
                return self._emit(Command(), "LOCAL_RECOVERY_COMPLETE")
            return self._emit(Command(), "LOCAL_VERIFY_WAIT")
        raise RuntimeError("Unhandled recovery state")

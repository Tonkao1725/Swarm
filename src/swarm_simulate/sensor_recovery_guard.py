"""Development-only episode boundary; no task, physics or validation access."""
from dataclasses import replace
import math

from sensor_recovery_core import DevelopmentRecovery
from sensor_recovery_types import Command, BodyMotion, RecoveryStatus, NavigationRecoveryResult, ClearanceVerdict, CLEARANCE_MODEL_V1
from sensor_recovery_temporal import temporal_authorized


class DevelopmentRecoveryGuard:
    def __init__(self, footprint_radius_m=.25, *, footprint_id="CIRCULAR_FOOTPRINT_V1"):
        if not math.isfinite(footprint_radius_m) or footprint_radius_m <= 0:
            raise ValueError("Invalid configured footprint")
        self._footprint_radius = footprint_radius_m
        self._footprint_id = footprint_id
        self._issued_result = None
        self._current_observation = None
        self._authorization_id = 0
        self._consumed_authorization_id = -1
        self._capture_high_water_s = -math.inf
        self._clock_high_water_s = -math.inf
        self._core = DevelopmentRecovery()
        self._sequence = -1
        self._episode_id = 0
        self._active = False
        self._terminal = None
        self._handoff = False
        self._episode_elapsed_s = 0.

    def reset(self, episode_id: int):
        """Caller acknowledgment/retry; never abort an active episode implicitly."""
        if self._terminal is None or type(episode_id) is not int or episode_id != self._episode_id:
            raise ValueError("Reset requires the current terminal episode id")
        self._core = DevelopmentRecovery()
        self._active = False
        self._terminal = None
        self._handoff = True
        self._episode_elapsed_s = 0.
        self._issued_result = None
        self._current_observation = None

    def _result(self, command, status, reason, progress=False):
        if status != RecoveryStatus.PASS_THROUGH and not self._active:
            self._episode_id += 1
            self._active = True
            self._episode_elapsed_s = 0.
        self._authorization_id += 1
        sequence = (self._current_observation.sequence if self._current_observation is not None
                    and type(self._current_observation.sequence) is int else -1)
        result = NavigationRecoveryResult(command, status, self._episode_id, reason, progress,
                                          self._authorization_id, sequence)
        self._issued_result = result
        if status in (RecoveryStatus.COMPLETED, RecoveryStatus.FAILED):
            self._terminal = result
        return result

    def _assessment_valid(self, assessment, observation):
        counts = (assessment.required_cells, assessment.free_cells,
                  assessment.occupied_cells, assessment.unknown_cells)
        return (assessment.sequence == observation.sequence and assessment.dt_s == observation.dt_s
                and assessment.footprint_radius_m == self._footprint_radius and assessment.margin_m == .020
                and assessment.model == CLEARANCE_MODEL_V1
                and assessment.footprint_id == self._footprint_id
                and all(type(n) is int and n >= 0 for n in counts)
                and (counts[0] > 0 or (assessment.contact_departure in {"INTO", "TANGENTIAL", "UNKNOWN"}
                                      and assessment.verdict != ClearanceVerdict.SAFE))
                and sum(counts[1:]) == counts[0]
                and assessment.verdict in (ClearanceVerdict.SAFE, ClearanceVerdict.OCCUPIED, ClearanceVerdict.UNKNOWN)
                and (assessment.verdict != ClearanceVerdict.SAFE or counts[1] == counts[0]))

    def _authorize(self, decision, observation, now_s):
        if decision.state == "COMPLETE":
            proof = [a for a in observation.clearance_assessments if a.command == Command(.22, 0)]
            if not (len(proof) == 1 and proof[0].verdict == ClearanceVerdict.SAFE
                    and proof[0].temporal is not None and proof[0].temporal.captured_at_s == observation.captured_at_s
                    and temporal_authorized(proof[0], now_s)):
                self._core.state = "VERIFY"
                self._core.verify_count = 0
                self._core.previous_command = Command()
                return self._result(Command(), RecoveryStatus.ACTIVE, "VERIFICATION_CLEARANCE_UNAVAILABLE")
        if decision.command == Command():
            return None
        matches = [a for a in observation.clearance_assessments if a.command == decision.command]
        if (len(matches) == 1 and matches[0].verdict == ClearanceVerdict.SAFE
                and matches[0].temporal is not None
                and matches[0].temporal.captured_at_s == observation.captured_at_s
                and temporal_authorized(matches[0], now_s)):
            return None
        self._core.previous_command = Command()
        reason = ("LOCAL_TEMPORAL_NOT_AUTHORIZED" if len(matches) == 1
                  and matches[0].verdict == ClearanceVerdict.SAFE else "LOCAL_SWEPT_CLEARANCE_NOT_SAFE")
        return self._result(Command(), RecoveryStatus.ACTIVE, reason)

    def authorize_application(self, result, observation, applied_at_s):
        """Executor must recheck immediately before actuation; no simulator access."""
        if self._terminal is not None:
            return self._terminal
        if result == self._issued_result and result.command == Command():
            return result
        matches = [a for a in observation.clearance_assessments if a.command == result.command]
        if (result == self._issued_result and result.authorization_id != self._consumed_authorization_id
                and observation.sequence == self._sequence and result.observation_sequence == observation.sequence
                and observation == self._current_observation
                and len(matches) == 1 and self._assessment_valid(matches[0], observation)
                and matches[0].temporal is not None
                and matches[0].temporal.captured_at_s == observation.captured_at_s
                and matches[0].verdict == ClearanceVerdict.SAFE
                and temporal_authorized(matches[0], applied_at_s, application=True)):
            self._consumed_authorization_id = result.authorization_id
            return result
        self._core.previous_command = Command()
        return self._result(Command(), RecoveryStatus.ACTIVE, "APPLICATION_NOT_TEMPORALLY_AUTHORIZED")

    def decide(self, observation, requested, *, now_s=None):
        self._current_observation = observation
        if self._terminal is not None:
            if type(observation.sequence) is int and observation.sequence > self._sequence:
                self._sequence = observation.sequence
            if type(now_s) in (int, float) and math.isfinite(now_s):
                self._clock_high_water_s = max(self._clock_high_water_s, now_s)
                if (type(observation.captured_at_s) in (int, float) and math.isfinite(observation.captured_at_s)
                        and observation.captured_at_s <= now_s):
                    self._capture_high_water_s = max(self._capture_high_water_s, observation.captured_at_s)
            return self._terminal
        if self._active and math.isfinite(observation.dt_s) and 0 < observation.dt_s <= 1:
            self._episode_elapsed_s += observation.dt_s
            if self._episode_elapsed_s >= 5.:
                return self._result(Command(), RecoveryStatus.FAILED, "RECOVERY_TIMEOUT")
        if (not all(math.isfinite(v) for v in (requested.linear_mps, requested.angular_radps))
                or abs(requested.linear_mps) > .22 or abs(requested.angular_radps) > .90):
            return self._result(Command(), RecoveryStatus.FAILED, "COMMAND_OUTSIDE_CERTIFIED_ENVELOPE")

        sequence = observation.sequence
        integer_sequence = type(sequence) is int and sequence >= 0
        fresh = integer_sequence and sequence > self._sequence
        consecutive = fresh and (self._sequence < 0 or sequence == self._sequence + 1)
        if fresh:
            self._sequence = sequence
        valid = (consecutive and bool(observation.clearance_assessments)
                 and type(now_s) in (int, float) and math.isfinite(now_s)
                 and now_s >= self._clock_high_water_s
                 and type(observation.captured_at_s) in (int, float) and math.isfinite(observation.captured_at_s)
                 and observation.captured_at_s >= self._capture_high_water_s
                 and 0 <= now_s - observation.captured_at_s <= .050 + 1e-12
                 and all(self._assessment_valid(a, observation) for a in observation.clearance_assessments)
                 and self._core._valid(observation))
        if type(now_s) in (int, float) and math.isfinite(now_s):
            self._clock_high_water_s = max(self._clock_high_water_s, now_s)
        if valid:
            self._capture_high_water_s = observation.captured_at_s
        if not valid:
            # Convert freshness/coverage failure into the core's existing stop policy.
            invalid = replace(observation, contact_valid=False)
            decision = self._core.decide(invalid, requested)
            status = RecoveryStatus.FAILED if decision.state == "FAILED" else RecoveryStatus.ACTIVE
            return self._result(Command(), status, "UNAVAILABLE_LOCAL_OBSERVATION" if status == RecoveryStatus.ACTIVE else decision.reason)

        if self._handoff:
            # A sensing handoff is not an executable recovery interval. Require
            # current local evidence, but do not select/issue a departure yet.
            proofs = [a for a in observation.clearance_assessments
                      if a.verdict == ClearanceVerdict.SAFE and a.temporal is not None
                      and a.temporal.captured_at_s == observation.captured_at_s
                      and temporal_authorized(a, now_s)]
            if not proofs or (observation.contact and not any(
                    a.contact_departure == "AWAY" and a.command.angular_radps == 0
                    and abs(a.command.linear_mps) == .22 for a in proofs)):
                self._core.previous_command = Command()
                return self._result(Command(), RecoveryStatus.ACTIVE, "RESET_HANDOFF_EVIDENCE_UNAVAILABLE")
            self._handoff = False
            self._core.last_sequence = observation.sequence
            self._core.invalid_count = 0
            self._core.previous_command = Command()
            return self._result(Command(), RecoveryStatus.PASS_THROUGH, "RESET_HANDOFF")

        if self._core.state == "NORMAL" and observation.contact:
            candidates = [a for a in observation.clearance_assessments
                          if a.command.angular_radps == 0 and abs(a.command.linear_mps) == .22
                          and a.contact_departure == "AWAY" and a.verdict == ClearanceVerdict.SAFE
                          and a.temporal is not None and a.temporal.captured_at_s == observation.captured_at_s
                          and temporal_authorized(a, now_s)]
            if candidates:
                # Reverse remains the default if both local candidates are authorized.
                self._core.back_off_direction = -1. if any(a.command.linear_mps < 0 for a in candidates) else 1.
            else:
                self._core.previous_command = Command()
                return self._result(Command(), RecoveryStatus.ACTIVE, "CONTACT_DEPARTURE_UNAVAILABLE")

        decision = self._core.decide(observation, requested)

        veto = self._authorize(decision, observation, now_s)
        if veto is not None:
            return veto

        if decision.state == "NORMAL":
            if self._active:
                self._core.previous_command = Command()
                return self._result(Command(), RecoveryStatus.COMPLETED, "SENSING_HOLD_RESOLVED")
            return self._result(decision.command, RecoveryStatus.PASS_THROUGH, decision.reason, True)
        status = {"COMPLETE": RecoveryStatus.COMPLETED, "FAILED": RecoveryStatus.FAILED}.get(
            decision.state, RecoveryStatus.ACTIVE)
        return self._result(decision.command, status, decision.reason)

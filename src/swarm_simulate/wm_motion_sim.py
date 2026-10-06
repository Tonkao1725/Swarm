"""Private Stage 5 prototype body-flow/gyro composer, not physical hardware.

Independent frozen sensor instances feed signed BodyMotion to a value-only WM
boundary. Simulator truth stays inside synthesis and existing validation sinks.
The guard decision supplies ownership only, never a displacement estimate.
"""
from dataclasses import asdict, replace
import json
import math
from sensor_recovery_sim import PrototypeLocalSensorsV1
from sensor_recovery_types import BodyMotion, Command, LocalObservation
from wm_motion_boundary import MotionInterval, MotionSample, WorkingMemoryMotionBoundary, finite


class WorkingMemoryMotionComposer:
    def __init__(self, runner):
        self._runner = runner
        self._sensors = {s.scout_id: PrototypeLocalSensorsV1(runner.env, s.scout_id) for s in runner.scouts}
        self._boundary = WorkingMemoryMotionBoundary()
        self._interval_id = 0
        self._pending = {}
        self._samples = {}
        self._base_time = {s.scout_id: float(runner.env.time) for s in runner.scouts}
        self._baseline_good = {}

    def bind_batch(self):
        r = self._runner
        self._interval_id += 1
        self._pending = {}
        self._samples = {}
        for scout in r.scouts:
            proposal, observation, decision, applied, allowed = r._recovery_runtime()._receipts[scout.scout_id]
            required = (allowed and applied.task_progress_allowed and
                        applied.command == Command(*proposal.command) and
                        scout.phase not in {'COMPLETE', 'DEPLETED', 'CONTACT_STALLED'})
            memory = scout.working_memory
            start = float(r.env.time)
            self._baseline_good[scout.scout_id] = math.isclose(self._base_time[scout.scout_id], start,
                                                            rel_tol=0., abs_tol=1e-9)
            interval = MotionInterval(scout.scout_id, None if memory is None else memory.cycle_id,
                proposal.generation, self._interval_id, self._sensors[scout.scout_id].sequence + 1,
                start, start + float(r.env.step_time), 'TASK' if required else 'QUARANTINED')
            self._pending[scout.scout_id] = (interval, scout.phase in {'EXPLORE', 'HARVEST'})

    def close_batch(self):
        for scout in self._runner.scouts:
            expected, record = self._pending[scout.scout_id]
            try:
                observation = self._sensors[scout.scout_id].read()
            except (OSError, ValueError, TypeError):
                observation = None
            if not isinstance(observation, LocalObservation):
                self._samples[scout.scout_id] = None
                continue  # do not certify the next cumulative gap as one step
            actual_end = float(self._runner.env.time)
            self._base_time[scout.scout_id] = actual_end
            # Floating simulator tick rounding is not a latency permission.
            correct_time = math.isclose(actual_end, expected.end_s, rel_tol=0., abs_tol=1e-9)
            correct_duration = finite(observation.dt_s) and math.isclose(
                observation.dt_s, expected.end_s - expected.start_s, rel_tol=0., abs_tol=1e-9)
            identity = replace(expected, sequence=observation.sequence if type(observation.sequence) is int else -1,
                               end_s=expected.end_s if correct_time else actual_end)
            body = observation.body
            if (type(body) is not BodyMotion or type(body.valid) is not bool or
                    not all(type(v) in (float, int) for v in (body.forward_m, body.lateral_m, body.yaw_rad)) or
                    not correct_duration or not self._baseline_good[scout.scout_id]):
                body = BodyMotion(0., 0., 0., False)
            self._samples[scout.scout_id] = MotionSample(identity, body)

    def consume(self, scout):
        expected, record = self._pending[scout.scout_id]
        sample = self._samples.get(scout.scout_id)
        memory = scout.working_memory
        operation = self._boundary.consume(memory, expected, sample, record_breadcrumb=record)
        if memory is not None and not memory.is_valid:
            scout.wm_target_lock = None
            scout.wm_target_lock_x_m = scout.wm_target_lock_y_m = 0.
            scout.wm_stuck_ticks = 0
            scout.return_obstacle_escape_active = False
            scout.return_obstacle_escape_attempts = 0
            scout.return_obstacle_escape_start_x_m = scout.return_obstacle_escape_start_y_m = 0.
        with (self._runner.run_dir / 'development_wm_motion_trace.jsonl').open('a', encoding='utf8') as stream:
            stream.write(json.dumps(dict(expected=asdict(expected),
                observation=None if sample is None else asdict(sample), operation=operation,
                validity=None if memory is None else getattr(memory, 'validity', 'WM_VALID'),
                reason=None if memory is None else getattr(memory, 'uncertainty_reason', ''),
                estimate=None if memory is None else [memory.x_m, memory.y_m, memory.heading_rad]),
                sort_keys=True) + '\n')
        return operation

"""Private Stage 4 simulation composer, never supplied to the local controller.

Category C prototype: static obstacles and controlled circular Scouts, no births,
teleports or unowned moving obstacles during a certified command interval.
Body flow/gyro and validation use separate frozen sensor/recorder instances.
"""
from dataclasses import asdict, is_dataclass, replace
import hashlib
import json
from recovery_runtime_boundary import RecoveryBoundary
from sensor_recovery_types import Command, TemporalAuthorization
from sensor_recovery_sim import PrototypeLocalSensorsV1, GroundTruthValidator
from local_clearance_sim import PrototypeLocalAreaOccupancySensorV1, PrototypeLocalPlanarContactSensorV1
from local_clearance_provider import LocalGridClearanceProvider
from task_transaction import TaskTransactions, TaskAuthorizationRequest


def _trace_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if is_dataclass(value):
        return _trace_value(asdict(value))
    if isinstance(value, dict):
        return {str(k): _trace_value(v) for k, v in sorted(value.items(), key=lambda pair: str(pair[0]))}
    if isinstance(value, (tuple, list)):
        return [_trace_value(v) for v in value]
    if isinstance(value, set):
        return sorted((_trace_value(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))
    raise TypeError('Unsupported validation log value')


class RecoveryObservationComposer:
    def __init__(self, env, *, scout_count, static_fixture=False):
        self._env = env
        self._static_fixture = static_fixture
        self._sensors = {}
        self._area = PrototypeLocalAreaOccupancySensorV1()
        self._contact = PrototypeLocalPlanarContactSensorV1()
        self._provider = LocalGridClearanceProvider()
        controlled = {id(robot) for robot in env.robot_list[:scout_count]}
        self._scene_eligible = (all(robot.shape == 'circle' and robot.radius == .25
                                   for robot in env.robot_list[:scout_count])
                               and all(id(obj) in controlled or obj.static is True for obj in env.objects))

    def read(self, scout_id, requested):
        if scout_id not in self._sensors:
            self._sensors[scout_id] = PrototypeLocalSensorsV1(self._env, scout_id)
        observation = self._sensors[scout_id].read()
        now, dt = float(self._env.time), float(self._env.step_time)
        expiry = now + dt
        static = self._static_fixture and scout_id == 0
        # Bound every material point of a controlled .25m circular Scout:
        # .22m/s translation + .25m * .90rad/s rotation. Static walls add zero.
        speed = 0. if static else .22 + .25 * .90
        grid = self._area.read(self._env, scout_id, observation.sequence,
            static_scene_declared=static, captured_at_s=now, static_valid_until_s=expiry)
        if not static:
            grid = replace(grid, max_obstacle_speed_mps=speed, motion_model_valid_until_s=expiry)
        temporal = TemporalAuthorization(now, now, 0., dt, expiry, 0.,
            source_model='STATIC_FIXTURE_V1' if static else 'LOCAL_BOUNDED_MOTION_V1',
            max_obstacle_speed_mps=speed, authorized=self._scene_eligible)
        contact = self._contact.read(self._env, scout_id, observation.sequence,
                                    captured_at_s=now, static_valid_until_s=expiry)
        candidates = tuple(dict.fromkeys((requested, Command(), Command(.22, 0.),
                                         Command(-.22, 0.), Command(0., .9), Command(0., -.9))))
        assessments = tuple(self._provider.assess(grid, c, dt, temporal=temporal,
                            contact=contact if contact.planes else None) for c in candidates)
        return replace(observation, captured_at_s=now, clearance_assessments=assessments)


class DevelopmentRecoveryRuntime:
    def __init__(self, runner):
        self._runner = runner
        if not hasattr(runner, '_task_transactions'):
            runner._task_transactions = TaskTransactions(runner)
        self._tasks = runner._task_transactions
        self._raw = RecoveryObservationComposer(runner.env,
            scout_count=runner.scout_count,
            static_fixture=getattr(runner, 'development_recovery_static_fixture', False))
        self.boundaries = {s.scout_id: RecoveryBoundary() for s in runner.scouts}
        self._validators = {s.scout_id: GroundTruthValidator(runner.env, s.scout_id) for s in runner.scouts}
        self._receipts = {}

    def reset(self, scout_id, episode_id):
        self.boundaries[scout_id].reset(episode_id)

    def prepare(self, scout, sensor):
        r = self._runner
        task_observation = r._synthesize_task_observation(sensor)
        proposal = self._tasks.propose(scout, task_observation)
        try:
            seam = getattr(r, '_development_task_authorization', None)
            request = TaskAuthorizationRequest(proposal.token, proposal.scout_id, proposal.generation,
                                               proposal.observation_sequence, proposal.command)
            task_authorized = True if seam is None else seam(request)
            if type(task_authorized) is not bool:
                raise ValueError('Task authorization must be boolean')
            requested = Command(*proposal.command) if task_authorized else Command()
            observation = self._raw.read(scout.scout_id, requested)
            boundary = self.boundaries[scout.scout_id]
            decision = boundary.decide(observation, requested, float(r.env.time))
            return scout, proposal, task_authorized, observation, decision
        except Exception:
            self._tasks.discard(proposal)
            raise

    def resolve_one(self, prepared, applied):
        scout, proposal, task_authorized, observation, decision = prepared
        allow = (task_authorized and applied.task_progress_allowed
                 and applied.command == Command(*proposal.command))
        result = self._tasks.resolve(proposal, scout, proposal.observation_sequence, allow=allow)
        self._receipts[scout.scout_id] = (proposal, observation, decision, applied, allow)
        return (applied.command.linear_mps, applied.command.angular_radps,
                result[2] if allow else 'TASK_VETO', result[3], result[4])

    def resolve_batch(self, prepared):
        # The simulator clock and scene cannot advance between this application
        # phase and the single physics batch. No sensing/decision recomputation.
        r = self._runner
        applications = []
        try:
            for item in prepared:
                scout, proposal, task_authorized, observation, decision = item
                application = getattr(r, '_development_recovery_application', None)
                candidate, packet, clock = (decision, observation, float(r.env.time))
                if application is not None:
                    candidate, packet, clock = application(candidate, packet, clock)
                if candidate.command != Command() and not r._environment_accounting().motion_permitted(scout.scout_id):
                    # The environment inhibits motion for the same historical
                    # depleted/absorbed ledger states. Submit the actuator's zero
                    # command to the frozen mismatch refusal; do not override an
                    # authorized result or leave an unexecuted previous command.
                    candidate = replace(candidate, command=Command())
                applications.append(self.boundaries[scout.scout_id].apply(candidate, packet, clock))
            if getattr(r, 'development_recovery_static_fixture', False) and any(
                    result.command != Command() for item, result in zip(prepared, applications, strict=True)
                    if item[0].scout_id != 0):
                raise ValueError('Static Scout-0 fixture requires all other Scouts stationary')
            return [self.resolve_one(item, applied) for item, applied in zip(prepared, applications, strict=True)]
        except Exception:
            for item in prepared:
                self._tasks.discard(item[1])
            raise  # no physics step after failed commit/authorization composition

    def command_batch(self):
        r = self._runner
        prepared = []
        try:
            for scout, sensor in zip(r.scouts, r.sensors, strict=True):
                prepared.append(self.prepare(scout, sensor))
            return self.resolve_batch(prepared)
        except Exception:
            for item in prepared:
                self._tasks.discard(item[1])
            raise

    def before_physics(self):
        # Physics-owner latch release, identical in purpose to frozen
        # DevelopmentPhysics: recompute collisions for this authorized batch.
        # Flags are written, never consulted by a recovery decision.
        for robot in self._runner.env.robot_list[:self._runner.scout_count]:
            robot.stop_flag = False
            robot.collision_flag = False

    def record_after_physics(self, scout):
        # Validation sink only; nothing here is fed back to the boundary.
        proposal, observation, decision, applied, allowed = self._receipts[scout.scout_id]
        state = self.boundaries[scout.scout_id].guard._core.state
        zero_kind = ('NONZERO_TASK' if allowed else 'NONZERO_GUARD') if applied.command != Command() else (
            'RESET_HANDOFF' if applied.reason == 'RESET_HANDOFF' else
            'TERMINAL_LATCH' if applied.status.value in ('COMPLETED', 'FAILED') else
            'VERIFY_STATIONARY' if state == 'VERIFY' else
            'TASK_ZERO' if allowed else 'GUARD_OR_AUTHORIZATION_HOLD')
        row = dict(time_s=float(self._runner.env.time), scout_id=scout.scout_id,
            observation=asdict(observation), proposal_token=proposal.token, task_command=proposal.command,
            guard_state=state, command_ownership=zero_kind,
            decision=asdict(decision), application=asdict(applied), task_committed=allowed,
            phase=scout.phase, rng_sha256=hashlib.sha256(repr(scout.rng.getstate()).encode()).hexdigest(),
            energy=scout.internal_energy, minimum_energy=scout.minimum_internal_energy,
            trip_distance_m=scout.trip_distance_m,
            wm=None if scout.working_memory is None else _trace_value(vars(scout.working_memory)),
            em=None if scout.experience_memory is None else _trace_value(vars(scout.experience_memory)),
            validation_only=self._validators[scout.scout_id].read())
        with (self._runner.run_dir / 'development_recovery_trace.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(row, sort_keys=True) + '\n')

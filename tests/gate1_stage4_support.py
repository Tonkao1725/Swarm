"""Local-contract fixtures for the real Stage 4 proposal/guard/commit bridge."""
from dataclasses import replace
from types import SimpleNamespace
from shapely.geometry import LineString
from validate_task_transactions import configured
from recovery_runtime_sim import DevelopmentRecoveryRuntime
from recovery_runtime_boundary import RecoveryBoundary
from local_clearance_sim import PrototypeLocalAreaOccupancySensorV1, PrototypeLocalPlanarContactSensorV1
from local_clearance_provider import LocalGridClearanceProvider
from sensor_recovery_types import BodyMotion, CellObservation, Command, LocalObservation, TemporalAuthorization

COMMANDS = (Command(), Command(.22, 0.), Command(-.22, 0.), Command(0., .9), Command(0., -.9))
AREA = PrototypeLocalAreaOccupancySensorV1()
EMPTY = AREA.synthesize_local([], 0, static_scene_declared=True, captured_at_s=0., static_valid_until_s=30.)
PROVIDER = LocalGridClearanceProvider()
CONTACTS = {name: PrototypeLocalPlanarContactSensorV1().read_fixture(
    [LineString([(x, -.6), (x, .6)])], [], 0, captured_at_s=0., static_valid_until_s=30.)
    for name, x in (('front', .25), ('rear', -.25))}


def packet(seq, now, scene='clear', body=BodyMotion(0., 0., 0.), requested=None):
    grid = replace(EMPTY, sequence=seq, captured_at_s=now)
    if scene == 'unknown': grid = replace(grid, cells=(CellObservation.UNKNOWN,) * len(grid.cells))
    if scene == 'occupied': grid = replace(grid, cells=(CellObservation.OCCUPIED,) * len(grid.cells))
    contact = None
    beams = [2.] * 8
    if scene in ('front', 'rear', 'unknown_contact'):
        contact = replace(CONTACTS['rear' if scene == 'rear' else 'front'], sequence=seq, residual_grid=grid)
        if scene == 'unknown_contact': contact = replace(contact, attribution_valid=False)
        beams[4 if scene == 'rear' else 0] = 0.
    timing = TemporalAuthorization(now, now, 0., .1, 30., 0.)
    candidates = COMMANDS if requested is None else tuple(dict.fromkeys((*COMMANDS, requested)))
    assessments = tuple(PROVIDER.assess(grid, c, .1, temporal=timing, contact=contact) for c in candidates)
    return LocalObservation(seq, .1, body, contact is not None, True, tuple(beams), False, assessments, now)


class Fixture:
    def __init__(self, kind='explore_forward'):
        self.runner, self.scout, self.task_observation, tasks = configured(kind)
        r = self.runner
        r.development_recovery_guard = True
        r.development_task_transactions = True
        r.development_recovery_static_fixture = False
        runtime = DevelopmentRecoveryRuntime.__new__(DevelopmentRecoveryRuntime)
        runtime._runner, runtime._tasks = r, tasks
        runtime.boundaries = {0: RecoveryBoundary()}
        runtime._receipts = {}
        runtime._raw = SimpleNamespace(read=lambda sid, requested: self.local)
        r._task_transactions = tasks
        r._development_recovery_runtime = runtime
        r._synthesize_task_observation = lambda _: self.task_observation
        self.runtime, self.sequence = runtime, 0

    @property
    def guard(self): return self.runtime.boundaries[0].guard

    def step(self, scene='clear', body=BodyMotion(0., 0., 0.), mutate=None):
        self.sequence += 1
        now = float(self.runner.env.time)
        self.task_observation = replace(self.task_observation, sequence=self.sequence, captured_at_s=now)
        self.local = packet(self.sequence, now, scene, body)
        if mutate is not None: self.local = mutate(self.local)
        self.runner._environment_accounting()._acquisition[0] = (now, SimpleNamespace(
            detected=self.task_observation.light.detected, endpoint_id=self.task_observation.light.endpoint_id))
        result = self.runner._command_for(self.scout, None)
        self.runner.env.time += .1
        return result

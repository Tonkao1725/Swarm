"""Development task transactions, using lazy field journals (no mechanism clones).

The planner reuses historical arithmetic on owned field overlays. Only touched
containers are copied; the Scout, WM, EM and simulator objects are never cloned.
Prepared journals stay private to the composer. Public proposals are frozen data.
"""
from dataclasses import dataclass, fields, is_dataclass
from types import MethodType, SimpleNamespace
import hashlib
import json
import random


def frozen(value):
    if value is None or type(value) in (str, int, float, bool):
        return value
    if type(value) in (list, tuple):
        return tuple(frozen(v) for v in value)
    if type(value) is dict:
        if not all(type(k) in (str, int) for k in value):
            raise TypeError('Non-scalar task dictionary key')
        return tuple((k, frozen(v)) for k, v in value.items())
    if type(value) is set:
        return tuple(sorted(frozen(v) for v in value))
    if is_dataclass(value) and value.__dataclass_params__.frozen:
        return tuple((f.name, frozen(getattr(value, f.name))) for f in fields(value))
    raise TypeError('Unsupported task value')


def fingerprint(scout):
    # Private task version check. Independent physical pose/reporting sinks
    # are excluded, rather than inspected as task-version inputs.
    sinks = {'previous_pose', 'distance_m', 'stationary_rotation_steps',
             'max_stationary_rotation_steps', 'persistent_stationary_turn_deadlock'}
    def encode(value):
        if isinstance(value, random.Random):
            return value.getstate()
        if is_dataclass(value):
            return {f.name: encode(getattr(value, f.name)) for f in fields(value)
                    if value is not scout or f.name not in sinks}
        if type(value) is dict:
            return {str(k): encode(v) for k, v in value.items()}
        if type(value) in (tuple, list):
            return [encode(v) for v in value]
        if type(value) is set:
            return sorted(encode(v) for v in value)
        if value is None or type(value) in (str, int, float, bool):
            return value
        return encode(vars(value))
    owned_identity = (id(scout.rng), id(scout.working_memory), id(scout.experience_memory))
    return hashlib.sha256(json.dumps((owned_identity, encode(scout)), sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class PendingDelta:
    owner: str
    field: str
    value: tuple | str | float | int | bool | None


@dataclass(frozen=True, slots=True)
class TaskProposal:
    token: int
    scout_id: int
    generation: int
    observation_sequence: int
    command: tuple[float, float]
    action: str
    deltas: tuple[PendingDelta, ...]
    events: tuple
    mechanism_operations: tuple
    accounting_operation: str | None
    rng_advanced: bool


@dataclass(frozen=True, slots=True)
class TaskAuthorizationRequest:
    token: int
    scout_id: int
    generation: int
    observation_sequence: int
    command: tuple[float, float]


class FieldJournal:
    """An overlay, never an instance/copy of the underlying mechanism class."""
    def __init__(self, source, name):
        object.__setattr__(self, '_source', source)
        object.__setattr__(self, '_name', name)
        object.__setattr__(self, '_pending', {})
        object.__setattr__(self, '_children', {})
        object.__setattr__(self, '_operations', [])

    def __getattr__(self, name):
        if name in self._pending:
            return self._pending[name]
        value = getattr(self._source, name)
        if name in ('working_memory', 'experience_memory') and value is not None:
            if name not in self._children:
                self._children[name] = FieldJournal(value, name)
            return self._children[name]
        if isinstance(value, random.Random):
            temporary = random.Random()
            temporary.setstate(value.getstate())
            self._pending[name] = temporary
            return temporary
        descriptor = getattr(type(self._source), name, None)
        if callable(descriptor):
            def call(*args, **kwargs):
                self._operations.append((self._name, name, frozen(args), frozen(kwargs)))
                return MethodType(descriptor, self)(*args, **kwargs)
            return call
        if type(value) in (list, set, dict):
            # Pre-command methods only mutate the top-level collection; its
            # immutable entries remain shared. Reject other mutable members.
            for member in (value.values() if type(value) is dict else value):
                frozen(member)
            self._pending[name] = value.copy()
            return self._pending[name]
        return value

    def __setattr__(self, name, value):
        self._pending[name] = value

    def deltas(self):
        rows = []
        for name, value in self._pending.items():
            if isinstance(value, random.Random):
                continue
            if frozen(value) != frozen(getattr(self._source, name)):
                rows.append(PendingDelta(self._name, name, frozen(value)))
        for child in self._children.values():
            rows.extend(child.deltas())
        return tuple(rows)

    def apply(self):
        # Validation happens before this non-reentrant assignment-only phase.
        for name, value in self._pending.items():
            if isinstance(value, random.Random):
                getattr(self._source, name).setstate(value.getstate())
            else:
                setattr(self._source, name, value)
        for child in self._children.values():
            child.apply()


class TaskTransactions:
    HELPERS = frozenset({'_command_for', '_explore_command', '_return_command',
        '_em_guided_explore_command', '_start_turn', '_continue_turn', '_clear_escape',
        '_obstacle_escape_command', '_begin_clear_side_turn', '_contact_recovery_command',
        '_forward_body_clearance_safe'})

    def __init__(self, runner):
        self._runner = runner
        self._next = 0
        self._prepared = {}
        self._generation = {}
        self._latest_sequence = {}

    def propose(self, scout, observation):
        r = self._runner
        before = fingerprint(scout)
        journal = FieldJournal(scout, 'task')
        latch = SimpleNamespace(stop_flag=None, collision_flag=None)
        accounting = []
        composer = self
        class Planner:
            development_task_transactions = False
            development_task_observation = True
            development_environment_accounting = True
            env = SimpleNamespace(time=float(r.env.time), step_time=r.env.step_time,
                                  robot_list={scout.scout_id: latch})
            def _synthesize_task_observation(self, ignored):
                return observation
            def _task_accounting_request(self, request):
                ack, prepared = r._environment_accounting().prepare_task_request(request)
                accounting.append(prepared)
                return ack
            def __getattr__(self, name):
                if name in composer.HELPERS:
                    return MethodType(getattr(type(r), name), self)
                value = getattr(r, name)
                if type(value) not in (str, int, float, bool, type(None)):
                    raise TypeError('Planner capability denied: ' + name)
                return value
        result = Planner()._command_for(journal, None)
        assert fingerprint(scout) == before, 'Planning mutated live task state'
        self._next += 1
        generation = self._generation.get(scout.scout_id, 0)
        seq = observation.sequence if observation is not None else -1
        operations = tuple(journal._operations + [op for c in journal._children.values() for op in c._operations])
        # Existing WM/EM local-frame values remain private prepared data.
        # Neither authorization nor the public proposal needs coordinates.
        visible_deltas = []
        for delta in journal.deltas():
            if (delta.field.endswith(('_x_m', '_y_m', '_target_lock'))
                    or delta.field in ('entries', 'active_route')):
                operations += ((delta.owner, 'apply_prepared_local_memory_delta', (delta.field,), ()),)
            else:
                visible_deltas.append(delta)
        if latch.stop_flag is False:
            operations += (('environment', 'clear_legacy_recovery_latches', (), ()),)
        events = frozen(journal._pending.get('em_log_events', []))
        if result[2] in ('RESOURCE_LIGHT_DETECTED', 'HARVEST_ACTIVE', 'HARVEST_COMPLETE', 'NEST_REACHED', 'DELIVER'):
            events += (('committed_action_event', result[2]),)
        proposal = TaskProposal(self._next, scout.scout_id, generation, seq,
            (result[0], result[1]), result[2], tuple(visible_deltas),
            events, operations,
            accounting[0]['operation'] if accounting else None,
            'rng' in journal._pending and journal._pending['rng'].getstate() != scout.rng.getstate())
        self._latest_sequence[scout.scout_id] = seq
        self._prepared[proposal.token] = (proposal, scout, before, journal, result, accounting, latch, float(r.env.time))
        return proposal

    def resolve(self, proposal, scout, sequence, *, allow=True):
        # Consume even on mismatch/exception; never re-evaluate the decision.
        if type(proposal) is not TaskProposal:
            raise ValueError('Malformed proposal')
        prepared = self._prepared.pop(proposal.token, None)
        if prepared is None or prepared[0] is not proposal:
            raise ValueError('Unknown, discarded, or already committed proposal')
        _, original, before, journal, result, accounting, latch, proposed_at = prepared
        if (original is not scout or proposal.scout_id != scout.scout_id or
            sequence != proposal.observation_sequence or
            self._latest_sequence.get(scout.scout_id) != proposal.observation_sequence or
            float(self._runner.env.time) != proposed_at or
            proposal.generation != self._generation.get(scout.scout_id, 0) or
            fingerprint(scout) != before):
            raise ValueError('Stale or mismatched proposal')
        if type(allow) is not bool:
            raise ValueError('Authorization must be ALLOW/VETO')
        if not allow:
            return (0., 0., 'TASK_VETO', result[3], result[4])
        owner = self._runner._environment_accounting()
        for request in accounting:
            owner.validate_prepared(request)
        # All fallible checks and the optional fault-injection hook precede
        # every task/accounting/latch write.
        hook = getattr(self._runner, '_development_before_task_commit', None)
        if hook is not None:
            hook(proposal)
        if (fingerprint(scout) != before
                or float(self._runner.env.time) != proposed_at
                or self._latest_sequence.get(scout.scout_id) != proposal.observation_sequence
                or self._generation.get(scout.scout_id, 0) != proposal.generation):
            raise ValueError('Intervening mutation before commit')
        for request in accounting:
            owner.validate_prepared(request)
        robot = self._runner.env.robot_list[scout.scout_id] if latch.stop_flag is False else None
        journal.apply()
        for request in accounting:
            owner.apply_prepared(request)
        if robot is not None:
            robot.stop_flag = False
            robot.collision_flag = False
        self._generation[scout.scout_id] = proposal.generation + 1
        return result

    def discard(self, proposal):
        self._prepared.pop(proposal.token, None)

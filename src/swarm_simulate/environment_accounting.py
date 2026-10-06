"""Environment-only accounting composer; no service objects enter task packets.

The runner remains the legacy storage and event supervisor. This owner performs
ledger mutations in their historical phases, without proposal/commit changes.
"""
import math
from accounting_types import AccountingRequest, AccountingAck, EnergyAck, NestAck


class EnvironmentAccounting:
    def __init__(self, runner):
        self._runner = runner
        self._env = runner.env
        self._sources = runner.energy_sensor
        self._acquisition = {}

    def observe(self, scout_id, sensor):
        from task_observation_types import TaskObservation, LocalTaskRanges, LocalTaskLight
        from task_observation_sim import synthesize_home
        snapshot = sensor.read()
        if snapshot is None:
            self._acquisition.pop(scout_id, None)
            return None
        reading = self._sources.read(snapshot.pose, sensor)
        if reading is None:
            self._acquisition.pop(scout_id, None)
            return None
        # Retain authoritative eligibility privately, before projecting values.
        self._acquisition[scout_id] = (float(snapshot.sim_time_s), reading)
        ranges = LocalTaskRanges(float(snapshot.front_m), float(snapshot.left_m), float(snapshot.right_m),
            bool(snapshot.front_valid), bool(snapshot.left_valid), bool(snapshot.right_valid),
            tuple(tuple(sensor.ray_distance(a)) for a in (-math.pi/4, math.pi/4)))
        light = LocalTaskLight(bool(reading.detected), reading.endpoint_id,
            bool(reading.guidance_active), reading.strongest_direction, float(reading.solar_max))
        r = self._runner
        return TaskObservation(int(snapshot.sequence),float(snapshot.sim_time_s),ranges,light,
            synthesize_home(snapshot.pose,r._nest_beacon,r.home_region_radius_m))

    def task_request(self, request):
        if (type(request) is not AccountingRequest or type(request.scout_id) is not int
                or not 0 <= request.scout_id < len(self._runner.scouts)
                or type(request.operation) is not str
                or (request.acquisition_id is not None and type(request.acquisition_id) is not str)):
            raise TypeError('An immutable accounting request is required')
        r = self._runner
        s = r.scouts[request.scout_id]
        return self._apply_task_request(request, s)

    def _apply_task_request(self, request, s):
        r = self._runner
        if request.operation == 'HARVEST':
            frame = self._acquisition.get(request.scout_id)
            endpoint = next((e for e in self._sources.endpoints
                             if e.endpoint_id == s.harvest_resource_id),None)
            if (s.phase != 'HARVEST' or request.acquisition_id != s.harvest_resource_id
                    or frame is None or frame[0] != float(self._env.time) or endpoint is None
                    or not frame[1].detected or frame[1].endpoint_id != endpoint.endpoint_id):
                return AccountingAck(False)
            increment = endpoint.relative_harvest_rate * self._env.step_time
            s.carried_harvest_energy = min(r.harvest_payload_target,s.carried_harvest_energy+increment)
            s.total_harvested_energy += increment
            s.harvest_elapsed_s += self._env.step_time
            return AccountingAck(True,increment,s.carried_harvest_energy >= r.harvest_payload_target-1e-12,
                                 float(self._env.time))
        if request.operation == 'RELEASE_PAYLOAD':
            if s.phase != 'DELIVER':
                return AccountingAck(False)
            s.last_delivered_energy = s.carried_harvest_energy
            s.delivered_harvest_energy += s.last_delivered_energy
            s.carried_harvest_energy = 0.
            return AccountingAck(True,s.last_delivered_energy,time_s=float(self._env.time),
                trip_complete=r.mission_mode=='trip_limited' and s.trip_id>=r.trip_count)
        raise ValueError('Unsupported task accounting request')

    _TASK_LEDGER_FIELDS = ('phase', 'harvest_resource_id', 'trip_id',
        'carried_harvest_energy', 'total_harvested_energy', 'harvest_elapsed_s',
        'last_delivered_energy', 'delivered_harvest_energy')

    def _request_binding(self, scout_id):
        s = self._runner.scouts[scout_id]
        frame = self._acquisition.get(scout_id)
        acquisition = None if frame is None else (frame[0], bool(frame[1].detected), frame[1].endpoint_id)
        return (tuple(getattr(s, k) for k in self._TASK_LEDGER_FIELDS),
                float(self._env.time), self._env.step_time,
                tuple((e.endpoint_id, e.relative_harvest_rate) for e in self._sources.endpoints),
                acquisition, self._runner.harvest_payload_target,
                self._runner.mission_mode, self._runner.trip_count)

    def prepare_task_request(self, request):
        """Private composer preview; authoritative lookup stays in this owner."""
        from types import SimpleNamespace
        if (type(request) is not AccountingRequest or type(request.scout_id) is not int
                or not 0 <= request.scout_id < len(self._runner.scouts)
                or type(request.operation) is not str
                or (request.acquisition_id is not None and type(request.acquisition_id) is not str)):
            raise TypeError('Invalid accounting request')
        binding = self._request_binding(request.scout_id)
        ledger = SimpleNamespace(**dict(zip(self._TASK_LEDGER_FIELDS, binding[0], strict=True)))
        ack = self._apply_task_request(request, ledger)
        delta = tuple((k, getattr(ledger, k)) for k, old in zip(self._TASK_LEDGER_FIELDS, binding[0], strict=True)
                      if getattr(ledger, k) != old)
        return ack, dict(scout_id=request.scout_id, operation=request.operation,
                         binding=binding, delta=delta, consumed=False)

    def validate_prepared(self, prepared):
        if prepared['consumed'] or prepared['binding'] != self._request_binding(prepared['scout_id']):
            raise ValueError('Stale or consumed environment transaction')

    def apply_prepared(self, prepared):
        """Assignment-only commit after all composer validation, never re-evaluate."""
        s = self._runner.scouts[prepared['scout_id']]
        for name, value in prepared['delta']:
            setattr(s, name, value)
        prepared['consumed'] = True

    def charge(self, scout_id, moved, yaw):
        r = self._runner; s = r.scouts[scout_id]
        before = s.internal_energy
        consumed = r.energy_cost_per_encoder_distance * (moved + .07 * abs(yaw))
        s.internal_energy = max(0.,before-consumed)
        s.minimum_internal_energy = min(s.minimum_internal_energy,s.internal_energy)
        depleted = s.internal_energy <= 1e-12 and s.phase not in {'COMPLETE','CONTACT_STALLED','DEPLETED','DELIVER'}
        if depleted:
            s.depleted=True; s.phase='DEPLETED'
        return EnergyAck(before,consumed,depleted)

    def motion_permitted(self, scout_id):
        """Scalar physical-ledger eligibility; no controller/environment handle."""
        s = self._runner.scouts[scout_id]
        return s.internal_energy > 1e-12 and s.phase not in {'DEPLETED', 'COMPLETE', 'CONTACT_STALLED'}

    def mandatory_depletion(self, scout_id):
        r=self._runner; s=r.scouts[scout_id]
        if (s.internal_energy<=1e-12 and s.phase not in {'COMPLETE','CONTACT_STALLED','DEPLETED','DELIVER'}
                and not (s.phase=='RETURN_HOME' and s.carried_harvest_energy>0.
                         and r._home_confirmed_for_scout(scout_id))):
            s.depleted=True; s.phase='DEPLETED'

    def can_restore(self, scout_id):
        r=self._runner;s=r.scouts[scout_id]
        return s.phase=='DEPLETED' and r.nest_energy>1e-12 and r._home_confirmed_for_scout(scout_id)

    def withdraw(self, scout_id, *, restoration=False):
        r=self._runner;s=r.scouts[scout_id];before=r.nest_energy
        # Caller retains historical eligibility-check ordering; target is absorbing.
        if r.mission_mode == 'research' and self.target_reached():return NestAck(before,0.,before)
        required = r.internal_energy_capacity-s.internal_energy
        if not restoration:required=max(0.,required)
        amount=min(required,r.nest_energy)
        if amount>0.:
            r.nest_energy-=amount;r.total_nest_withdrawal+=amount
            s.internal_energy+=amount;s.nest_withdrawn_energy+=amount
            if restoration:s.depleted=False;s.phase='EXPLORE'
        return NestAck(before,amount,r.nest_energy)

    def credit_delivery(self, scout_id):
        r=self._runner;before=r.nest_energy;amount=r.scouts[scout_id].last_delivered_energy
        r.gross_delivered_energy+=amount;r.nest_energy+=amount
        return NestAck(before,amount,r.nest_energy)

    def target_reached(self):
        r=self._runner
        return r.nest_energy+1e-12>=float(r.nest_energy_target)

    def all_depleted(self):
        r=self._runner
        for s in r.scouts:
            if s.phase not in {'DEPLETED','COMPLETE'} or self.can_restore(s.scout_id):return False
        return True

    def trip_limit_reached(self):
        return all(s.phase=='COMPLETE' for s in self._runner.scouts)

    def maximum_steps(self):
        return int(math.ceil(self._runner.duration_s/self._env.step_time))

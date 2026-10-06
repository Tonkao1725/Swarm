# Simulation development sensor/recovery contract V1

> Current temporal/contact/signed semantics and gate verdicts: [Recovery temporal/contact contract V1](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md). Earlier schemas, hashes and provisional blockers below are retained as historical evidence.


Date: 2026-10-05. Approved scope: Option 1, explicit simulation development contract. **Written before runtime implementation.** Historical `main.py` and `BaselineSwarmRunner` remain unchanged. This is a separately opted-in recovery test runtime, not a new foraging condition or a claim of physical hardware readiness.

Architecture supplement: [SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md](SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md). Gates 1/2 remain provisional; no Common scientific subsystem is frozen and Gate 3 has not started. Reference-label isolation tests do not implement C1–C5.

## Observations and field provenance

The development controller receives only immutable per-robot values. It has no simulator/environment reference, global pose, obstacle geometry, peer list, map, resource/energy information, or validator access.

| Field | Provenance and meaning |
|---|---|
| `Command.linear_mps`, `angular_radps` | Requested body velocity; intention, never proof of execution. |
| Wheel center/yaw increments and left/right tick increments | Existing differential wheel conversion and noiseless, integer-quantized encoder simulator. Shafts advance independently of blocked chassis in this declared model; not body displacement. |
| `BodyMotion.forward_m`, `lateral_m`, `yaw_rad`, validity | **PrototypeLocalBodyMotionSensorV1**: ideal local planar visual/optical-flow plus gyro abstraction, synthesized from successive own poses in the simulator adapter, transformed to the previous body frame. Only small relative increments leave the adapter; no world frame/origin or accumulated global pose. Validity includes finite values and bounded per-sample motion. This sensor is NOT established physical hardware; its exact/noiseless output is a declared simulation assumption. |
| `contact`, validity | **PrototypeContactRingV1**: ideal instantaneous whole-body contact/proximity skin abstraction; own body-to-local-surface gap within 1 mm. No obstacle identity, contact normal, remote geometry or simulator collision flag is exported. A 1 mm near-contact threshold differs from exact simulator collision. |
| Eight body-relative clearances and validity | **PrototypeLocalRangeRingV1**: ideal 360° local range ring, 2 m maximum surface clearance, eight directions at 45° spacing. Ray synthesis uses world geometry internally. Reverse and corner beams are new declared prototype capabilities, not the historical 180° sensor and not existing physical ToF hardware. Sparse beams do not prove the whole swept body volume is clear. |
| `sequence`, `dt_s` | Own local sampling sequence and fixed control period. Repeated/out-of-order samples fail safe. No global scheduler or traffic state. |
| Estimated executed translation/yaw | Accumulate valid body-motion observations only; preserve signed forward/reverse and lateral increments. Progress uses observed travel magnitude, not shaft motion. Estimates are temporary recovery state; not WM/EM routes. |
| Ground-truth displacement/collision | Separate independent validation record only. Never an input to the controller. Validator measures physical outcomes and compares estimates; it cannot authorize completion or commands. |

No slip/noise tuning. Shaft quantization uses current 600 ticks/revolution and nominal wheel geometry. The extra body/contact/range sensors are explicit simulation-only assumptions. Removing them leaves recovery/body-progress inference unresolved; encoders are not a substitute.

## Replacement of historical ground-truth recovery decisions

| Historical dependency | Development replacement |
|---|---|
| True `moved`/`turned` used for no-progress detection | Valid local body-motion increments versus previous command; wheel progress is logged separately. |
| True accumulated recovery translation/rotation | Magnitude of local estimated body increments and signed observed yaw accumulated during the matching maneuver. |
| `robot.collision` / `stop_flag` used for recovery success | Local contact ring reports no contact; local forward/corner clearance is safe; observed body translation and reorientation have occurred; consecutive verification frames. No physics latch/collision boolean enters the controller. |
| True no-motion triggers bounded retry/stall | Local no-progress window and episode timeout; invalid observation stops immediately and persistent invalidity fails explicitly. |
| Controller clears simulator latches | Development harness physics adapter releases the previous stop/contact latch immediately before reevaluating an already chosen command. IR-SIM then collision-checks that command normally. This is a fixture physics policy, not sensing or navigation permission. Historical latch behavior is unchanged. |
| True pose inside directional controller snapshot | New reduced ring observation has no pose member. Geometry remains in synthesis adapter. |
| Truth-derived WM/EM updates and stored route metrics | **Not migrated.** No WM/EM objects are constructed or mutated by this development runtime. Negative-motion compatibility remains unresolved. |
| Ground-truth energy/trip distance/termination | **Not changed or reimplemented.** This test runtime has no resource, energy or mission policy. Historical foraging policies remain intact. |

## Recovery state machine and fixed development rules

`NORMAL -> BACK_OFF -> TURN -> VERIFY -> COMPLETE`; invalid sensing produces a zero command, then `FAILED` after three invalid samples. Any recovery episode exceeding 5 s also reaches `FAILED`. Terminal states issue zero motion.

NORMAL accepts requested navigation commands only when live local clearance permits the next 0.1 s translation. Contact, blocked intended direction, or three commanded-without-observed-progress frames starts a recovery episode. BACK_OFF requires valid rear clearance and stops rather than reversing into an obstacle. It seeks 0.10 m of *observed* travel and released contact. TURN picks the currently clearer side and seeks 45° of observed yaw, respecting contact and side clearance. VERIFY requires at least 3 mm observed recovery travel, 10° observed yaw, released contact, forward and ±45° clearance, and two consecutive valid stationary samples. COMPLETE means this local maneuver's observation-based checks passed; it does not certify mission success or all-direction safety.

Prototype speeds 0.22 m/s and 0.90 rad/s follow existing navigation magnitudes. Other constants are declared development-fixture rules, fixed before testing, not new scientific/mission parameters: 20 mm clearance margin, 0.10 m back-off goal, 5 s episode timeout, three no-progress/invalid frames, two verification frames. No parameter tuning for mission performance is authorized. A blocked rear or persistent missing observations yields a logged failure, not invented motion permission.

**Test-driven contract clarification:** the first run's tiny-drift fixture exposed that an absolute nonzero-motion test did not represent “little progress.” The unchanged physical fixture produced only 0.1% of commanded translation but never entered recovery. Define low progress explicitly as less than 10% of commanded travel/yaw for that sample, in addition to the original near-zero floors. This one development detection rule corrects the missing relative-progress criterion; no speeds, geometry, timeout, contact, completion or mission values were retuned. The initial failed trace is preserved as `initial_run.json`. This ratio is a prototype assumption, not a scientifically calibrated stall threshold.

## Implementation plan and development opt-in

Add a simulator-free controller/value-object module, a separate clearly named prototype sensor/physics adapter, and deterministic physical fixtures plus boundary tests. Execute only through `tests/validate_sensor_recovery_dev.py --enable-prototype`; omission refuses execution before simulation/output. Do not modify `main.py`, the historical runner, condition flags, resource/energy policy, or WM/EM. Separate runtime avoids accidentally contaminating frozen baseline results while exposing the contract to real IR-SIM contact physics.

Every tick must record requested navigation command, actual recovery command, encoder estimate, controller-visible observations, recovery decision/state, body estimate, and independently measured ground-truth displacement/collision. Output lives only under `results/sensor_recovery_contract_v1/`, labeled NOT_RESEARCH_DATA. Existing canonical evidence is never overwritten. Wheel observations are recorded separately and deliberately not used by this recovery core; body-progress decisions use the named local motion sensor.

## Required tests

Unobstructed forward/reverse; in-place rotation; frontal and angled contact; temporary obstruction/release; commanded motion with little/no body progress; missing/invalid observation; completion; timeout. Additional gates: sequence freshness, independent-robot state, forbidden schema fields, invalid rear fail-safe, and controller decisions invariant to arbitrary validator records. Software regression verifies unchanged historical source/configuration and existing condition/runtime-interface checks.

## Unresolved assumptions and remaining leaks

The intended robot has not been shown to possess the prototype motion/contact/rear/range-ring sensors. Visual-flow motion can fail on texture/lighting and gyro drift; contact skin coverage and sampling need physical design; sparse clearances can miss obstacle corners. Ideal synthesis is a scientific model assumption, not sensor calibration. Exact sensor-vs-truth agreement is expected here by construction and does not validate real sensing.

Historical recovery and WM/EM truth dependencies remain in their unchanged default runtime. The development controller alone is the new boundary. Home, peer and traffic sensing are not implemented. No traffic state machine, Experiment conditions, Experience changes, Exchange, AIH, source schedule, payload or mission changes are included. If testing reveals that the development decision needs validator truth, stop rather than route it through another field.

## Test results, files changed, Git status and diff

### Development implementation

- `src/swarm_simulate/sensor_recovery_types.py`: single owner of immutable command/body/wheel/local observation/decision schemas; no implementation dependencies.
- `src/swarm_simulate/sensor_recovery_core.py`: simulator-free local recovery controller; compatibility re-exports preserve prior type imports. No task fields, simulator imports or validation callbacks.
- `src/swarm_simulate/sensor_recovery_sim.py`: three named prototype sensors, independently quantized wheel motion, test physics stepping and separate `GroundTruthValidator`.
- `tests/validate_sensor_recovery_dev.py`: 12 deterministic physical scenarios, 10 boundary checks and two existing software regressions. Nothing in this harness is imported by the historical entry point.
- `tests/validate_sensor_recovery_architecture.py`: dependency-direction and mechanism isolation checks; C1–C5 reference labels are tests only, not scientific compositions.
- This report was created before these runtime files; the low-progress clarification above records the one contract correction discovered by testing. No old files were modified.

Run explicitly:

```powershell
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_dev.py --enable-prototype
```

Without `--enable-prototype`, execution refuses with exit 2 before simulation/output. With it, the suite exits 0 only when all expected outcomes, boundary checks and regressions pass. These are independent recovery fixtures, not an integrated alternative `BaselineSwarmRunner` mode. No resource/mission policy is instantiated, and no C1–C5 or WM/EM flags are introduced. Integration into foraging is a later task.

### Test outcomes and estimate versus physical validation

All **12 scenarios PASS their expected outcomes**, all **10 boundary checks PASS**, both existing interface/condition regressions PASS. Failure-state scenarios passing means failure was detected correctly; not that recovery succeeded everywhere.

| Scenario | Final controller state | Signed net encoder center increment (m) | Local body travel estimate (m) | Validator body travel (m) | Ticks |
|---|---|---:|---:|---:|---:|
| Unobstructed forward | NORMAL | +0.219859 | 0.220000 | 0.220000 | 10 |
| Unobstructed reverse | NORMAL | -0.219859 | 0.220000 | 0.220000 | 10 |
| In-place rotation | NORMAL | 0 | 0 | 0 | 10 |
| Frontal wall contact | COMPLETE | -0.110100 | 0.110000 | 0.110000 | 17 |
| Angled wall contact | COMPLETE | -0.110100 | 0.110000 | 0.110000 | 17 |
| Temporary obstruction then release | COMPLETE | -0.110100 | 0.110000 | 0.110000 | 27 |
| Commanded without body progress | FAILED / timeout | -1.056073 | 0 | 0 | 55 |
| Commanded with little body progress | FAILED / timeout | -1.056073 | 0.001188 | 0.001188 | 55 |
| Invalid body observation | FAILED / invalid samples | 0 | 0 | 0 | 3 |
| Missing range observations | FAILED / invalid samples | 0 | 0 | 0 | 3 |
| Recovery completion | COMPLETE | -0.110100 | 0.110000 | 0.110000 | 17 |
| Rear-blocked recovery timeout | FAILED / timeout | 0 | 0 | 0 | 52 |

Body *travel* in this table is a nonnegative magnitude; the individual forward/lateral increments and controller estimates preserve sign in every trace. In-place measured body yaw is +0.900000 rad versus quantized shaft yaw +0.899468 rad. Completed reorientation measures +0.810000 rad; fixed 0.1 s sampling produces a small 45° goal overshoot, explicitly not optimized here.

Contact fixtures start at tangential whole-body proximity to frontal/angled walls. The contact ring observes this before blindly commanding into the wall. This verifies release from known local contact geometry; it is not a validation of impact dynamics or bumper force. The trapped fixture also exercises actual IR-SIM collision reporting while the controller correctly waits. Temporary release moves obstacles away at predetermined tick 10, never because a validator requested it.

Zero/little progress fixtures explicitly impose shaft-to-body transfer of 0 / 0.001 in **fixture physics only**. Shafts still generate ticks; motion sensors observe little/no chassis movement and the controller eventually reports timeout. These are controlled immobilization/slip abstractions, not a calibrated friction/motor model. The initial tiny-drift detector failure and full traces are preserved in `initial_run.json`; the final trace is `results.json`.

The local motion abstraction is noiseless and synthesized from own motion, so its equality to independent truth validation in these fixtures is expected by construction. This establishes the declared software boundary and conditional recovery behavior, not physical sensor accuracy. Encoder/body divergence remains visible and never converted into success permission.

### Trace timing and boundary evidence

Each row has the requested command, chosen command, encoder deltas, the observation used to choose that command, and the resulting validation record. The used observation describes the **preceding** physical interval. `observation_for_applied_command_received_next_tick` describes the **current** action's sensor result, separately recorded and used only on the next controller tick. This aligns local body estimates with validator displacement without feeding the validator back. Sensor-estimated table totals include the final post-action sample; the core's accumulated estimate intentionally lags the last moving command by one observation tick.

Boundary checks cover stale samples, isolated controller instances, pose-free observation fields, simulator-free core imports, invalid rear, nonfinite/oversized motion, mandatory opt-in, and decisions invariant to fabricated validation. Every physical trace was replayed through a fresh controller with unchanged local observations and contradictory validator records: all chosen actions/states matched. Validator values are not in `decide()`'s API.

### Regression, remaining limitations and next step

The 37 historical `main.py`/source/configuration files present in the previous protected-hash manifest still match their original hashes. Files remained unchanged around the suite as well. `validate_runtime_interfaces.py` and `validate_condition_isolation.py` exit 0. This verifies no unrelated source/parameter changes; it is not a new mission or full energy/resource accounting test. No 20-seed batch or canonical output regeneration occurred.

The development controller does not need forbidden validation information under its explicitly declared local sensing model. Remaining limitations are the unavailable physical motion/contact/range-ring hardware, sparse clearance coverage, ideal/noiseless sensor assumptions, fixture contact-latch policy, fixed circular 0.25 m envelope, sampled-turn overshoot, and no transient sensor-dropout recovery/fairness/general multi-robot validation. Historical truth leaks and unsigned WM reverse semantics remain unchanged outside this harness.

Recommended next step: review whether the named prototype sensor assumptions are acceptable for subsequent development scenarios, then test dropout/occlusion and clearance failure modes before integrating common foraging recovery. WM/EM migration and traffic remain separate future decisions. No mission-performance tuning or claim of hardware readiness is warranted by these results.

### Original implementation Git snapshot (before architecture supplement)

Task delta: four new untracked files (contract, pure core, prototype adapter, validation suite); generated traces are ignored under results/sensor_recovery_contract_v1/. The tracked runtime YAML diff predates this task. No old source or configuration edits.

```text
 config/robot_world_runtime.yaml | 168 ++++++++--------------------------------
 1 file changed, 34 insertions(+), 134 deletions(-)
```

```text
 M config/robot_world_runtime.yaml
?? CLEANUP_REPORT.md
?? archive/
?? docs/C1_BASELINE_RECOVERY_MANIFEST.md
?? docs/C1_HIDDEN_HOMING_AUDIT.md
?? docs/C1_TO_C6_MODULE_BOUNDARY_AUDIT.md
?? docs/C2_WM_FINAL_BREADCRUMB_FIX_FREEZE_MANIFEST.md
?? docs/C3_FINAL_EXECUTION_PROTOCOL_V2.md
?? docs/C3_V2_FAMILIAR_ROUTE_EFFICIENCY_DESIGN_REVIEW.md
?? docs/C3_V2_FINAL_FAMILIAR_ROUTE_ARCHITECTURE_SPEC.md
?? docs/COLLISION_OBSERVABILITY_AUDIT.md
?? docs/COMMON_FREEZE_BOUNDARY_C1_C6.md
?? docs/COMMON_LOCAL_HOME_REACQUISITION_DESIGN.md
?? docs/COMMON_STATE_MACHINE_INVARIANTS.md
?? docs/CONTROLLER_OBSERVABILITY_CONTRACT.md
?? docs/CURRENT_REPO_AUDIT.md
?? docs/ENERGY_ACCOUNTING_INVARIANTS.md
?? docs/FEATURE_ISOLATION_CONTRACT.md
?? docs/FRESH_C2_ARCHITECTURE_PLAN.md
?? docs/HOME_CONFIRMATION_ONLY_CONTRACT.md
?? docs/LOCAL_ENCOUNTER_NAVIGATION_PROTOTYPE.md
?? docs/PERMANENT_REGRESSION_REGISTRY.md
?? docs/PHYSICAL_SCALE_AUDIT.md
?? docs/PHYSICS_CONTROLLER_BOUNDARY.md
?? docs/PRE_FREEZE_ARCHITECTURE_CHECKLIST.md
?? docs/R07_SE_CORNER_FIX_DECISION.md
?? docs/R07_SE_CORNER_MACRO_LIVELOCK_ROOT_CAUSE.md
?? docs/R11_RECURRENT_WALL_ESCAPE_ROOT_CAUSE.md
?? docs/REGRESSION_INHERITANCE_PLAN_C1_C6.md
?? docs/RESEARCH_CONDITION_MATRIX.md
?? docs/RESEARCH_LOGGING_SCHEMA_C1_C6.md
?? docs/RESEARCH_VALIDITY_VERDICT_PROTOCOL.md
?? docs/RESOURCE_AND_HOME_SEMANTICS_AUDIT.md
?? docs/RNG_AND_REPRODUCIBILITY_CONTRACT.md
?? docs/RSSI_ROLE_PERMANENT_CONTRACT.md
?? docs/S03_CLASSIFICATION_AND_ROOT_CAUSE.md
?? docs/S03_MACRO_LIVELOCK_FIX_DECISION.md
?? docs/SCOUT_UPDATE_ORDER_AUDIT.md
?? docs/SENSOR_MODEL_CONTRACT.md
?? docs/SIMULATION_PHYSICS_AND_COLLISION_ARCHITECTURE.md
?? docs/SIMULATION_SENSOR_RECOVERY_CONTRACT_V1.md
?? docs/STATE_OWNERSHIP_AND_LIFETIME.md
?? docs/STRESS_VALIDITY_SEED_SUITE.md
?? docs/SWARM_OBSERVATION_BOUNDARY_V1.md
?? docs/TERMINATION_CERTIFICATION.md
?? docs/UNMERGED_HISTORICAL_COMMIT_CLASSIFICATION.md
?? docs/UPDATE_ORDER_FUTURE_ROBUSTNESS_CLASSIFICATION.md
?? docs/WORKTREE_HYGIENE_POLICY.md
?? docs/WORST_CASE_VIDEO_SELECTION_METHODOLOGY.md
?? docs/cleanup_audit_20261005/
?? docs/sim_to_real_parameter_registry.json
?? docs/swarm_observation_boundary_v1_evidence.json
?? scripts/audit_controller_observability.py
?? scripts/build_final_c1_v6_advisor_package.py
?? scripts/generate_stress_seed_suite.py
?? scripts/mc_tests.py
?? scripts/oa_tests.py
?? scripts/render_canonical_c2_research_visualization.py
?? scripts/render_final_c1_representative_video.py
?? scripts/render_oa_diagnostic_video.py
?? scripts/rr_synthetic_headon.py
?? scripts/synthetic_update_order_contention_test.py
?? scripts/validate_energy_invariants.py
?? scripts/validate_false_home_deliver.py
?? scripts/validate_macro_livelock.py
?? scripts/validate_physical_bounds.py
?? scripts/validate_state_transitions.py
?? scripts/validate_termination.py
?? src/swarm_simulate/sensor_recovery_core.py
?? src/swarm_simulate/sensor_recovery_sim.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_sensor_recovery_dev.py
```

## Recovery episode lifecycle follow-up (2026-10-05)

Subsequent spatial certification is documented in
[LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md](LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md).
It supersedes coverage-boolean authorization: the boolean is now ignored, and
typed command-bound evidence from a separate local-cell provider is required.
The category C static prototype has zero false-safe across 18 adversarial cases,
with four reported false blocks. Neither gate is frozen; historical runtime and
scientific mechanisms remain untouched.

[RECOVERY_EPISODE_LIFECYCLE_V1.md](RECOVERY_EPISODE_LIFECYCLE_V1.md) now defines
typed caller status, task-progress permission, explicit terminal acknowledgment,
reset/replay protection, dropout behavior and the future migration boundary.
The development guard wraps the existing raw maneuver core; it is not connected
to the historical runner. LocalObservation now includes a default-false
`clearance_coverage_valid` assessment. Eight beams alone cannot establish swept
clearance, and the current adapter does not assert this field. The guard therefore
stops on its observations. Synthetic declared-coverage fixtures test lifecycle,
while existing IRSim fixtures remain raw-core regression evidence only.

Gate 1: PROVISIONAL. Gate 2: PROVISIONAL. Provider semantics/hardware assumptions
and historical truth leaks remain unresolved. No Gate 3, traffic or scientific
condition development was started. The lifecycle report and evidence contain the
current file list, Git status, reproducibility hashes and remaining risks; earlier
status/evidence snapshots above are preserved as historical records.


## Current Git status and architecture-review diff

This follow-up added the independent observation contract module, architecture test, architecture/gate review and two evidence JSON files. It updated the development core/adapter imports, the development test allowlist and the sensor/recovery report. Value fields, algorithms and fixture parameters were preserved; full physical traces match before/after. Historical source/configuration is unchanged. No commit or tag created.

Tracked diff below is the pre-existing runtime YAML change; the development artifacts are untracked and thus absent from git diff --stat.

```text
 config/robot_world_runtime.yaml | 168 ++++++++--------------------------------
 1 file changed, 34 insertions(+), 134 deletions(-)
```

```text
 M config/robot_world_runtime.yaml
?? CLEANUP_REPORT.md
?? archive/
?? docs/C1_BASELINE_RECOVERY_MANIFEST.md
?? docs/C1_HIDDEN_HOMING_AUDIT.md
?? docs/C1_TO_C6_MODULE_BOUNDARY_AUDIT.md
?? docs/C2_WM_FINAL_BREADCRUMB_FIX_FREEZE_MANIFEST.md
?? docs/C3_FINAL_EXECUTION_PROTOCOL_V2.md
?? docs/C3_V2_FAMILIAR_ROUTE_EFFICIENCY_DESIGN_REVIEW.md
?? docs/C3_V2_FINAL_FAMILIAR_ROUTE_ARCHITECTURE_SPEC.md
?? docs/COLLISION_OBSERVABILITY_AUDIT.md
?? docs/COMMON_FREEZE_BOUNDARY_C1_C6.md
?? docs/COMMON_LOCAL_HOME_REACQUISITION_DESIGN.md
?? docs/COMMON_STATE_MACHINE_INVARIANTS.md
?? docs/CONTROLLER_OBSERVABILITY_CONTRACT.md
?? docs/CURRENT_REPO_AUDIT.md
?? docs/ENERGY_ACCOUNTING_INVARIANTS.md
?? docs/FEATURE_ISOLATION_CONTRACT.md
?? docs/FRESH_C2_ARCHITECTURE_PLAN.md
?? docs/HOME_CONFIRMATION_ONLY_CONTRACT.md
?? docs/LOCAL_ENCOUNTER_NAVIGATION_PROTOTYPE.md
?? docs/PERMANENT_REGRESSION_REGISTRY.md
?? docs/PHYSICAL_SCALE_AUDIT.md
?? docs/PHYSICS_CONTROLLER_BOUNDARY.md
?? docs/PRE_FREEZE_ARCHITECTURE_CHECKLIST.md
?? docs/R07_SE_CORNER_FIX_DECISION.md
?? docs/R07_SE_CORNER_MACRO_LIVELOCK_ROOT_CAUSE.md
?? docs/R11_RECURRENT_WALL_ESCAPE_ROOT_CAUSE.md
?? docs/REGRESSION_INHERITANCE_PLAN_C1_C6.md
?? docs/RESEARCH_CONDITION_MATRIX.md
?? docs/RESEARCH_LOGGING_SCHEMA_C1_C6.md
?? docs/RESEARCH_VALIDITY_VERDICT_PROTOCOL.md
?? docs/RESOURCE_AND_HOME_SEMANTICS_AUDIT.md
?? docs/RNG_AND_REPRODUCIBILITY_CONTRACT.md
?? docs/RSSI_ROLE_PERMANENT_CONTRACT.md
?? docs/S03_CLASSIFICATION_AND_ROOT_CAUSE.md
?? docs/S03_MACRO_LIVELOCK_FIX_DECISION.md
?? docs/SCOUT_UPDATE_ORDER_AUDIT.md
?? docs/SENSOR_MODEL_CONTRACT.md
?? docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md
?? docs/SIMULATION_PHYSICS_AND_COLLISION_ARCHITECTURE.md
?? docs/SIMULATION_SENSOR_RECOVERY_CONTRACT_V1.md
?? docs/STATE_OWNERSHIP_AND_LIFETIME.md
?? docs/STRESS_VALIDITY_SEED_SUITE.md
?? docs/SWARM_OBSERVATION_BOUNDARY_V1.md
?? docs/TERMINATION_CERTIFICATION.md
?? docs/UNMERGED_HISTORICAL_COMMIT_CLASSIFICATION.md
?? docs/UPDATE_ORDER_FUTURE_ROBUSTNESS_CLASSIFICATION.md
?? docs/WORKTREE_HYGIENE_POLICY.md
?? docs/WORST_CASE_VIDEO_SELECTION_METHODOLOGY.md
?? docs/cleanup_audit_20261005/
?? docs/sensor_recovery_architecture_v1_evidence.json
?? docs/sensor_recovery_reproducibility_v1_evidence.json
?? docs/sim_to_real_parameter_registry.json
?? docs/swarm_observation_boundary_v1_evidence.json
?? scripts/audit_controller_observability.py
?? scripts/build_final_c1_v6_advisor_package.py
?? scripts/generate_stress_seed_suite.py
?? scripts/mc_tests.py
?? scripts/oa_tests.py
?? scripts/render_canonical_c2_research_visualization.py
?? scripts/render_final_c1_representative_video.py
?? scripts/render_oa_diagnostic_video.py
?? scripts/rr_synthetic_headon.py
?? scripts/synthetic_update_order_contention_test.py
?? scripts/validate_energy_invariants.py
?? scripts/validate_false_home_deliver.py
?? scripts/validate_macro_livelock.py
?? scripts/validate_physical_bounds.py
?? scripts/validate_state_transitions.py
?? scripts/validate_termination.py
?? src/swarm_simulate/sensor_recovery_core.py
?? src/swarm_simulate/sensor_recovery_sim.py
?? src/swarm_simulate/sensor_recovery_types.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
```


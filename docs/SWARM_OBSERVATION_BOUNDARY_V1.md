# Swarm controller observation boundary V1

Date: 2026-10-05. Target: multi-robot `BaselineSwarmRunner` at HEAD `c6f80ba`.

**Status: audit and proposed contract; runtime migration blocked pending research/design approval.** Read the cleanup report, cleanup plan and local-encounter stop report before this analysis. No claim is made that the existing controller now satisfies this contract. No traffic, C1–C5, Exchange, AIH or policy implementation is included.

## 1–2. Current truth dependency map and classification

Classify the consumer and downstream effects, not the variable name. A scalar derived from truth is still a leak if it stands in for an unimplemented physical observation. The same truth sample may legitimately serve physics and logging while leaking through a different consumer.

| Site / dataflow | Class | Finding |
|---|---|---|
| `_add_scouts`, `_state` initialization; `env.step(commands)` | A PHYSICS-ONLY | Spawn placement, body integration and collision enforcement require simulator truth. No robot receives another robot's pose here. |
| `_pose()` at `swarm_baseline.py:542` | Mixed producer | Reads own simulator `_state`; classify each downstream consumer below. |
| `_draw_scout_heading_markers`; trajectory/coverage fields | C VALIDATION-ONLY | Truth position/heading for graphics, distance and coverage reporting may remain. |
| `ESP32NestBeaconModel.sample(pose)` | B SENSOR-SYNTHESIS | Produces scalar RSSI. Geometry stays in adapter; RSSI model is provisional and not a bearing sensor. |
| `_environment_home_confirmed` / `_environment_nest_reached` | B SENSOR-SYNTHESIS, unvalidated physical presence abstraction | True region containment plus RSSI yields Home observation. Boot, arrival, depleted restoration and delivery depend on it. Real presence mechanism explicitly TBD in `RealHomeAdapterStub`; do not call it hardware-established. |
| `IRSimDirectionalRangeSensor._pose()` / `read()` | B internally, D at interface | Geometry for ray synthesis is legitimate; `DirectionalRangeSnapshot.pose` exposes actual global pose to a controller-facing object. Remove it from a new observation projection, not by relabelling it. |
| `energy_sensor.read(snapshot.pose, sensor)` | B SENSOR-SYNTHESIS | Uses own true pose, source geometry and LOS to produce solar/acquisition observations. `EnergyReading` also exposes exact distance/bearing and endpoint metadata: use a whitelist projection. Existing movement functions use categorical light/detection rather than exact resource coordinates. |
| `_command_for` HARVEST endpoint lookup / rate accumulation | A environment/accounting mixed into dispatcher | Source ID/rate used for physical accumulation, not route ranking. Separate environment bookkeeping from observations without altering rates or payload policy. |
| `run():1562–1564` true pose delta -> `moved` / `turned` | D CONTROLLER-LEAK at control consumers | Perfect body displacement, not encoder measurement. Also used for valid passive reporting. |
| `run():1591+` -> recovery translation/rotation -> `_recovery_physically_succeeded` -> recovery transition | D CONTROLLER-LEAK | True body progress changes whether recovery exits/retries/stalls; not merely validation. |
| `run():1646+` true no-progress -> `contact_stall_steps` -> recovery | D CONTROLLER-LEAK | Automatic contact recovery activation depends on unobserved body motion. |
| `_recovery_physically_succeeded():739+` reads `robot.collision` / `stop_flag` | D CONTROLLER-LEAK | Exact simulator obstruction booleans gate controller state. They are not proven bumper/motor-stall observations merely because they are booleans. |
| `_contact_recovery_command():714+` clears simulator contact/stop latch | A physics responsibility, coupled to controller | Physics latch handling should be isolated as command admissibility. This is not a physical contact sensor and cannot feed a synthetic success permission back upward. |
| `run():1676+` true heading/moved -> `CycleWorkingMemory.update_executed_motion` -> waypoint heading/pop/escape decisions | D CONTROLLER-LEAK | Module has no simulator import, but input provenance is truth-derived. |
| Same deltas -> EM accumulator / shortcut distance -> transformed route/selection/validation | D CONTROLLER-LEAK | Cross-cycle decisions inherit perfect body feedback. Removing truth must not silently redesign stored-route/frame semantics. |
| `run():1579+` true motion -> wheel-path energy cost -> depletion | A physical energy model; internal-energy observation needed | Keep existing energy accounting formula; changing its input to spinning encoder distance would change energy policy/model. Energy affects active/depleted states through the existing physical ledger. This is legitimate physics/state synthesis if bounded energy is provided, not exposed as pose. |
| `_record_physical_stationary_rotation` true motion -> deadlock flags/outcome | C diagnostic with validity/outcome effects | Reporting of engineering failure is allowed. Do not repurpose these validator flags as navigation inputs; validity/termination reporting is not an own-motion sensor. |
| Trip distance/recovery/EM performance counters | Mixed C/D | Trace usage: metric-only counters may use truth; a counter used to rank/replace a route or release recovery becomes control-relevant. |
| `env.time`, `env.step_time`, own `scout_id` | Proposed realistic local clock/config/identity | No global traffic information; expose local values without giving controller the environment object. |
| `_retired_return_policy` | Inactive | Returns `None`; the exact home-vector comments are not active behavior. Baseline return is local clearance plus bounded/random primitives, not true-home-vector steering. WM return uses its local frame, currently fed by truth deltas. |

The old `CONTROLLER_OBSERVABILITY_CONTRACT.md` calls true deltas encoder-equivalent and simulator flags contact-equivalent. Under this user's stricter provenance rule those claims do not establish physical sensing. Some historical contracts describe later contact-release fields absent at current HEAD. They remain historical evidence and were not rewritten. Function-body forbidden-field searches miss indirect truth -> accumulator -> later decision flows.

## 3. Proposed explicit controller contract

All observations are per robot, timestep-stamped, validity-aware and immutable value objects; no `env`, mutable simulator robot, pose metadata or shared swarm list crosses the interface.

| Proposed field | Provenance / constraints |
|---|---|
| Four directional ranges + validity; declared ±45° corner channels | Local simulated ranges. Invalid/outside-FOV never implies free. Dense LiDAR extraction does not prove extra physical ToF channels exist. |
| Left/center/right solar readings, coarse direction and local acquisition-valid flag | Sensor synthesis only; exclude source coordinates, exact distance/bearing, quality/rate/ranking and remote source state. Endpoint tags needed for physical accounting remain environment metadata. |
| Scalar Nest RSSI | Local radio abstraction; no Nest coordinates or derived global bearing. |
| Home presence / confirmed flag | Explicit simulation-only abstraction pending physical mechanism; cannot be presented as hardware-realistic yet. |
| Signed left/right encoder tick deltas and derived signed center/heading increments | Own wheel sensing only; no truth-delta substitution and no exact/quantization diagnostic fields. Body progress under slip is not guaranteed. |
| Local timestep/clock, own configured Robot ID | No access to global scheduler state or other Scouts. |
| Own internal energy observation | Existing internal ledger, unchanged units/accounting; exclude other robots' energy and traffic priority based on energy. Physical measurement mechanism needs specification. |

Pose-free range projection should preserve current reduced scalar/validity values; truth pose remains adapter-private or in a separate logging/validation record. Existing `DirectionalRangeSnapshot` cannot simply lose its pose in place because the one-robot path and resource/Home synthesis depend on it. A new projection and dispatcher separation is smaller and safer than breaking that shared API.

No peer/rear observation is populated in V1. Unsupported capabilities are explicitly unavailable, not a fabricated clear measurement. The final portable decision core must have neither direct nor transitive access to the simulator.

## 4–5. Existing observations and missing capabilities

Existing modeled observations: directional ranging, three solar channels, scalar RSSI, time and identity, and encoder quantization/odometry components in the alternate runtime. Hardware layouts/calibration remain provisional; an existing simulation is not evidence of installed hardware. Inspect `SENSOR_MODEL_CONTRACT.md`, wheel/encoder configuration and Home stub for that distinction.

Missing: swarm wheel/contact dynamics consistent with encoder generation; a documented physical obstruction/contact observation; reliable body progress under wheel slip; rear ranging; locally perceived peer identity/bearing and bounded communication; a decided physical Home-presence mechanism. Current front LiDAR covers ±90° only. Corner-ray availability in simulation also needs an explicit physical realization before claiming hardware equivalence.

## 6. Encoder / own-motion design

Reusable pipeline: own applied wheel angular rates -> `EncoderSimulator.update` -> integer tick deltas -> `DifferentialDriveOdometry.update` -> signed center displacement and heading estimate. Instantiate independently per Scout; initialize local odometry to `(0,0,0)`, never the global spawn pose. Retain encoder resolution 600 ticks/revolution and configured wheel geometry when comparing components; introduce no noise or tuning. The existing model is noiseless but integer-quantized, not exact continuous body sensing.

Controller output should be just own signed increments; estimated local coordinates may be private short-term navigation state. Exact floating tick counts and quantization error are diagnostics, not controller inputs. Forward and reverse must retain sign; accumulated path length for diagnostics is a separate absolute quantity.

`IRSimBackend.apply_velocity` computes its physical wheel model before `env.step`, then updates encoders from those wheel rates without reading whether collision stopped body motion. Reusing this pipeline is technically small but **does not supply observed body progress or contact sensing**. Never force encoder counts to zero using simulator collision flags or true pose deltas: that would hide the same leak inside a sensor label.

`CycleWorkingMemory.update_executed_motion` currently drops `moved_m <= 1e-9`, then integrates unsigned movement in its heading. Feeding negative encoder motion loses reverse travel; feeding absolute motion makes reverse look forward. Therefore replacing WM/EM motion inputs requires an explicit signed-motion compatibility decision and tests. No memory/frame/route semantics were changed here.

## 7. Recovery implications and stop condition

Existing recovery's two distinct facts are (1) the body actually translated/rotated and (2) it is no longer obstructed. Encoders alone establish neither under spinning wheels/blocked chassis. Range observation can indicate some current clearance but does not replace arbitrary contact/side/rear obstruction or prove body displacement.

The user requires stopping before substantial recovery redesign or proposing capabilities the intended hardware cannot supply. The current repository does not establish the required contact/body-progress sensing, and Home presence is explicitly undecided. These are unresolved research/hardware choices. **Stop before wiring a replacement into active recovery, WM or EM.** Do not simply rename `collision` a bumper, use command duration as proof of execution, or pass validation results into decisions.

## 8. Future peer/rear interface (design only)

Peer observation: own local sensor timestamp, validity, detected peer ID if obtainable, relative range/bearing within declared local range/FOV/occlusion limits. No absolute pose, remote peer list or corridor state. Identity-unavailable is distinct from no peer.

Rear observation: measured relative backward clearance plus validity and angular/body-envelope coverage. Current adapter explicitly returns `inside_fov=False`, `valid=False` for a rear ray; its maximum-range placeholder is not clearance. A future prototype rear/peer adapter must be named as a simulation abstraction and not claimed as existing hardware.

## 9. Traffic communication boundary

Design-only traffic message schema: sender Robot ID, locally scoped encounter token/sequence, enumerated movement intent, acknowledgement and release. No free-form task payload; whitelist exact fields. Exclude resource location/state/quality, routes, confidence, Experience records, AIH, energy-policy decisions and global position. Local delivery range/visibility and stale-message validity must be defined before a transport implementation. No Experience Exchange or traffic state machine was added.

## 10. Minimum proposed code changes / actual files changed

Before integration, proposed additions are a pure `swarm_observations.py` contract, a separate pose-free simulator observation adapter, and a per-Scout encoder observer reusing existing components. Proposed runtime changes are the multi-Scout dispatcher/observation projection, separation of sensor synthesis/accounting/validation from controller inputs, and explicit development opt-in in `main.py`; default historical behavior remains untouched until validation. Contact recovery and signed WM/EM motion compatibility are approval gates, not high-confidence replacements.

Actual files added in this task: this report, `tests/diagnose_swarm_observation_boundary.py` and `docs/swarm_observation_boundary_v1_evidence.json` (bounded diagnostic evidence). No active source, memory, parameter, configuration, logging schema or policy was modified. Diagnostic execution uses a temporary world outside the repository and avoids old result paths. The new diagnostic script is not imported by the runtime.

## 11–12. Tests and before/after results

Reproduce with `.venv/Scripts/python.exe -B tests/diagnose_swarm_observation_boundary.py`. This writes only this task's evidence JSON; the synthetic wall world lives in a temporary directory. Ten checks passed. PASS means the specified diagnostic expectation held, including confirmation of existing deficiencies; it does not mean the controller boundary is compliant.

| Diagnostic | Observed result |
|---|---|
| Encoder forward / reverse, 1 s at ±0.22 m/s | Signed center estimates +0.219859 / -0.219859 m; no noise added. |
| Rotation / stopped | +0.899468 rad at 0.9 rad/s for 1 s; stopped increments zero. |
| Current WM reverse input | `moved_m=-0.22` leaves local x at 0; negative translation ignored. |
| Rear ray at π | `inside_fov=False`, `valid=False`, distance placeholder 5 m; must not mean free. |
| Current range snapshot | Contains true pose; interface exposure confirmed. |
| Real IR-SIM wall contact through existing `IRSimBackend`, 30 ticks | Chassis displacement 0.264 m, estimated shaft-derived forward distance 0.659918 m; 19 collision ticks, 18 ticks with stationary chassis and continuing encoder estimate. |
| `validate_runtime_interfaces.py` | PASS, exit 0. |
| `validate_condition_isolation.py` | PASS, exit 0. |

The wall rig uses the existing 0.25 m body radius, 0.1 s timestep and nominal wheel/encoder components with imperfections disabled. Its synthetic wall placement is a diagnostic fixture, not a changed research maze or parameter. Truth is read by this separate diagnostic only to compare body motion with shaft estimates; no diagnostic result feeds the runtime controller. The observed drift is evidence about this existing backend's collision/shaft model, not a measurement of real wheel slip or a prediction of swarm mission performance.

No observation-driven runtime migration was made, so an old-vs-new navigation comparison would be misleading. Existing behavior remains the before state; no new performance/mission-validity claim is made. Main, every active source module and all config files were hash-checked around the probe; none changed. Full search/resource/return/delivery/cycle validation for a new controller is **not performed**, because there is no new controller. No canonical seeds or 20-seed batch are used.

## 13–14. Remaining dependencies and limitations

All active controller leaks listed above remain until a scoped migration is approved. Source-only isolation is insufficient; signed updates, quantization and collision slip can alter WM/EM routes and recovery. Energy remains based on the current physical motion proxy, not new shaft travel. Home sensing is a declared simulation abstraction, not a certified physical observation. Full common-boundary enforcement will require separate environment and controller responsibilities plus transitive dataflow tests, rather than only searching function bodies for forbidden names.

## 15. Options requiring research/design approval

1. **Recommended: approve a separately named simulation development sensor model and recovery contract.** Define shaft/body behavior under contact, the local obstruction sensing abstraction and explicit Home-presence abstraction. Then implement per-robot pose-free observations and signed encoder integration behind development opt-in, comparing unobstructed and ordinary-contact cases before WM/EM migration. Label every prototype capability; leave frozen defaults intact. Hardware realization remains pending.
2. **Approve a sensor-only preparatory layer without recovery migration.** Add immutable projections and per-robot encoder diagnostics in shadow mode. This is useful incremental infrastructure but does not make the active controller truth-free or enable safe traffic retreat.
3. **Choose physical sensors first.** Specify available contact/progress, Home-presence and rear/peer sensing; calibrate their simulation contract before modifying recovery. Stronger physical grounding, but it delays the prototype.

Await the selected recovery/sensor contract before active implementation. No broad refactor, invented hardware shortcut, resource/energy change or traffic feature is authorized by this stop report.

## Diff summary and git status --short

Task additions: one report, one reproducible diagnostic script, one diagnostic evidence JSON. No tracked code changes. The tracked runtime YAML diff below predates this task.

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
?? tests/diagnose_swarm_observation_boundary.py
```


# Local clearance provider contract V1

> Current temporal/contact/signed semantics and gate verdicts: [Recovery temporal/contact contract V1](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md). Earlier schemas, hashes and provisional blockers below are retained as historical evidence.


Development only, 2026-10-05. This proposal precedes runtime changes. No Gate 3,
historical runner migration, traffic, conditions or mission tuning.

## Geometric definition

For body-frame footprint F, margin m=0.020m, constant requested differential-drive
command (v,w), and bounded horizon 0<dt<=1s, required free region is
S = union over t in [0,dt] of (translation(t)+rotation(w*t)F) expanded by m.
Translation is (v*t,0) when w=0, otherwise
(v*sin(w*t)/w, v*(1-cos(w*t))/w). Signed v defines forward/reverse.
Rotation applies even at zero translation; circular bodies retain the same disk,
noncircular bodies sweep their rotating footprint. Curved translation is covered.
Touching an occupied boundary is blocked. Unknown is never free. This is a
static-scene, single-command authorization, not a braking or moving-obstacle claim.
Raw measurements must carry an explicit static-scene fixture assumption. It
defaults false in the adapter, and undeclared temporal support returns INVALID.
This assumption is not sensed or a clearance certificate; it is a restriction on
eligible development fixtures. Sensor synthesis never checks future collision.

The first conservative provider uses configured circumradius R (contains F) and
an axis-aligned bounding rectangle containing S. For |v|<=.22, |w|<=.90, dt<=1,
|w|dt<pi/2. Hence x lies between min(0,v*dt) and max(0,v*dt), and
|y|<=|v*w|dt²/2. Expand these bounds by R+m. This analytical containment has no
path sampling gaps and includes all intermediate rotations. Overcoverage is
allowed and counted as false blocking. Configuration is .25m fixture circumradius;
the documented intended physical circular radius is .05m, not silently substituted.

## Raw sensing and hardware boundary

`sensor_types.py`, `irsim_range_sensor.py`, and `PHYSICAL_SCALE_AUDIT.md` specify
FL +20°, FR -20°, SL +90°, SR -90° four VL53L0X positions. Extrinsics, beam
footprints, occlusion, minimum-size detection, uncertainty and calibration are
not established sufficiently to certify area coverage. Historical simulator
LiDAR spans ±90° with 181 ideal rays; it is not 181 physical ToF sensors.

Missing certified regions: the rear swept shell (nominal rays give no x<0 coverage), wedges between front
and side directions, near-body lateral/front corner strips not crossed by rays,
and blind/minimum-range space around the footprint. Four scalar ranges cannot
certify the positive-area swept shell. Forward avoidance lacks continuous front
coverage; recovery rotation lacks all-around swept-shell coverage; reverse and
future reverse Yield/Retreat lack rear coverage. No category A claim is supported.
These findings use repository sensor intent, not assumed manufacturer beam cones.

Implement `PrototypeLocalAreaOccupancySensorV1`: category **C, simulation-only
prototype**. It observes a bounded body-frame square as .01m square cells. Every
cell is FREE only when its entire closed area is measured empty, OCCUPIED when
any obstacle intersects it, UNKNOWN when not measured or invalid. Ideal area
occupancy has no occlusion/noise and detects arbitrarily thin intersecting objects;
it is a declared nonphysical abstraction, not a ray-derived sensor or installed
360° hardware. Simulator geometry is used only inside this raw synthesis adapter.
No command, future collision result or validator feedback enters sensor synthesis.

## Provider and controller ownership

Raw adapter -> immutable LocalCoverageGrid -> LocalGridClearanceProvider ->
immutable command-relative ClearanceAssessment in LocalObservation -> guard.
The provider knows only local cells, configured footprint bound and command/dt.
It never receives a simulator, world pose, world geometry or collision result.
Each assessment binds sequence, command, dt, footprint circumradius, margin,
required/free/occupied/unknown cell counts, typed verdict, and model version.
It is SAFE exactly when all required cells exist, are valid FREE, and the packet
and command satisfy the model bounds. Missing/out-of-bounds coverage is UNKNOWN;
occupied takes precedence. Invalid metadata returns INVALID. The controller sees
no cell coordinates, geometry, global pose, map or obstacle positions.

Assessment counts explain the coverage conclusion; they are not cryptographic
proof against a dishonest provider. Correct provider configuration and raw sensing
are trusted boundary obligations, enforced by deterministic independent geometry
tests. The obsolete coverage boolean is retained for fixture serialization only
and ignored by the guard. It never authorizes motion.

The composer assesses requested, reverse and both turn candidates using the same
raw frame. The guard requires a matching SAFE assessment for the **actual selected
command**, not just the original request. Missing, stale, mismatched or non-SAFE
assessments veto movement. The guard imports only common value types/core, never
provider/adapter. Zero commanded motion is always permitted as a stop; it does not
claim that an already touching robot is collision-free. This remains an opt-in
development boundary, not Common Navigation implementation.

Spatial clearance holds share the existing five-second episode budget, including
when the raw maneuver core remains NORMAL. Stops do not accumulate invented
execution; after timeout the caller must explicitly acknowledge/reset. This
closes an otherwise unbounded valid-but-blocked guard hold, without tuning motion.

## Adversarial validation results

| Geometry / sensing case | Provider | Guard | Independent required-margin sweep |
|---|---|---|---|
| Directly ahead | OCCUPIED | Stop | Intersects |
| Between old eight-ray directions | OCCUPIED | Stop | Intersects |
| Thin 0.2mm obstacle | OCCUPIED | Stop | Intersects |
| Corner obstacle | OCCUPIED | Stop | Intersects |
| Diagonal wall with curved translation | OCCUPIED | Stop | Intersects |
| Concave corner | OCCUPIED | Stop | Intersects |
| Narrow passage | OCCUPIED | Stop | Intersects |
| Rear obstacle, reverse request | OCCUPIED | Stop | Intersects |
| Obstacle inside noncircular rotational sweep | OCCUPIED | Stop | Intersects |
| Obstacle just outside required footprint | SAFE | Pass-through | Clear |
| Partially unobserved free scene | UNKNOWN | Stop | Clear: false block |
| Invalid sensor coverage | INVALID | Stop | Clear: false block |
| Obstacle in conservative bounding-box corner | OCCUPIED | Stop | Clear: false block |
| Clear forward | SAFE | Pass-through | Clear |
| Clear reverse | SAFE | Pass-through | Clear |
| Clear translating turn | SAFE | Pass-through | Clear |
| Clear in-place noncircular rotation | SAFE | Pass-through | Clear |
| Unknown rear | UNKNOWN | Stop | Clear: false block |

**False-safe: 0/18. False-block: 4/18.** These are deterministic case counts, not
statistical sensor error rates. Unknown/invalid free scenes account for three
false blocks; conservative bounding geometry accounts for one. One other case
is physically clear but intersects the required 20mm margin, so is correctly
blocked under this contract, not counted as a false block. Excessive conservative
blocking could prevent later navigation/recovery; no parameters were tuned to
these scenes. Analytical containment, whole-cell occupancy and unknown rejection
apply uniformly to all scenes and headings.

Fourteen certification checks PASS, including commanded no-progress recovery
whose requested forward assessment is SAFE but reverse override is OCCUPIED,
missing override evidence, ignored legacy true boolean, stale sequence, dt,
footprint/count mismatches, out-of-grid/malformed packets, undeclared temporal
model, world-frame invariance of raw synthesis, validator independence, immutable
pose-free payload fields and explicit opt-in. Persistently blocked valid coverage
fails at the five-second budget and resets explicitly.

Each geometry trace records requested command, the entire local raw cell frame,
provider conclusion/counts, controller observation, guard result, and independent
validation outcome. Provider and guard run first; validation runs afterward and
is recorded only. Validation separately constructs trajectories and rotating
footprints at 401 poses, then inflates by a Lipschitz motion bound to contain
intermediate poses and numerical circle approximation error. It does not call the
provider's bounding formula or read its result. This is a conservative independent
geometry validator, not an IRSim collision flag. Its small outer approximation
can conservatively label near-boundary cases blocked; it cannot excuse false-safe.

Existing regressions: 25 lifecycle checks, 16 architecture checks, 12 IRSim raw-core
scenarios, 10 boundary checks and two historical software regressions PASS. All
37 protected historical source/main/config files match earlier hashes. Raw-core
physical regressions remain separate from guarded area-provider certification;
they do not demonstrate successful closed-loop contact departure with this guard.

## Architecture and replacement review

Local raw measurement and local coverage computation have distinct owners. New
local provider import closure is only itself/common types; raw adapter closure is
only itself/common types (plus external geometry/math). Guard closure remains
guard/core/common types. The automated architecture review permits no condition,
Experience, Exchange or AIH dependency; all five reference labels use identical
guard contracts without mechanism construction. They are not research conditions.

A different raw sensing backend can provide conservative FREE/OCCUPIED/UNKNOWN
cells and reuse this provider. A different assessment implementation can provide
the same model-bound immutable evidence without any guard import or navigation
change. Test replacement of an equivalent immutable local frame preserves the
assessment and decision. This demonstrates value-interface substitution, not
actual physical sensor sufficiency. Required cell counts are common area units,
not ToF return counts. Calibration, extrinsics and configured circumradius are
provider/composer obligations; the controller cannot validate their physical truth.

## Future traffic compatibility, without implementation

The contract detects insufficient **next-step** passing clearance when observed
local occupancy overlaps the robot's required footprint envelope. Signed reverse
commands have their own assessment; rear UNKNOWN stops them. No corridor identity,
global occupancy, map, remote robot position, encounter protocol, yield decision
or retreat state is added. Instantaneous local measurements are discarded after
their frame and are not a retained map. Recovery does not receive the raw grid.

This does not certify a complete passing maneuver or moving-peer safety. A future
traffic provider needs time-bounded free-space guarantees under relative motion,
latency and uncertainty; those remain Gate 1–2 contract questions. They must not
be postponed into a traffic implementation.

## Reproducibility

Use the repository .venv from E:\\SwarmSimulate:

```powershell
.venv/Scripts/python.exe -B tests/validate_local_clearance_provider.py --enable-prototype --output results/local_clearance_provider_v1/run01.json
.venv/Scripts/python.exe -B tests/validate_local_clearance_provider.py --enable-prototype --output results/local_clearance_provider_v1/run02.json
.venv/Scripts/python.exe -B tests/validate_recovery_episode_lifecycle.py --enable-prototype --output results/local_clearance_provider_v1/lifecycle_run01.json
.venv/Scripts/python.exe -B tests/validate_recovery_episode_lifecycle.py --enable-prototype --output results/local_clearance_provider_v1/lifecycle_run02.json
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_architecture.py
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_dev.py --enable-prototype --output-root results/local_clearance_provider_v1/raw_core_regression
```

Both certification traces are byte-identical, SHA-256
`aa908dae18069bfa3f37fcdcfc9fc4b7023955f45631318e7643ff4d2fb9b192`.
Both lifecycle traces are byte-identical, SHA-256
`df507b6452aabad28d42d26f6985fb5aeb300d55cc30fbecd37121473f11f8c3`.
`local_clearance_provider_v1_evidence.json` retains summaries, source hashes,
check names, regressions and pair comparisons. Full traces are ignored development
NOT_RESEARCH_DATA, separate from previous traces/research evidence. Earlier evidence
manifests retain earlier source versions rather than claiming current-source hashes.

## Hardware classification, remaining blockers and gate decisions

Classification: **C — simulation-only prototype**. Intended ToF sensors do not
demonstrate category A coverage. Extra/calibrated physical sensing might eventually
produce conservative local free-space evidence; no category B design or hardware
capability is asserted or implemented here. No Gate 2 hardware-ready claim.

**Gate 1 verdict: PROVISIONAL.** Historical truth-leak migration is not authorized
and remains untouched; ideal body/contact sensor abstractions remain development
models. Truth is confined to raw synthesis and independent validation in the new
clearance path, not leaked into provider/controller payloads.

**Gate 2 verdict: PROVISIONAL.** Static swept-region geometry, provider ownership,
unknown handling and false-safe tests are defined and pass. No frozen public
interface is claimed yet. Remaining blockers:

- Temporal guarantee semantics for moving obstacles, capture age, actuator delay,
  sensing uncertainty and braking are not represented by this static certificate.
  The fixture's explicit static assumption defaults false; it is not a hardware
  observation. A future time-dependent contract may require interface redesign.
- Strict S includes current footprint/margin. Existing contact therefore blocks
  departure in every direction, even when moving away would resolve it. A valid
  contact-departure acceptance rule must be specified using local sensing, not
  relaxed using collision predictions or a task/traffic exception.
- The raw recovery core still accepts backoff travel magnitude, not verified
  signed reverse progress, in its COMPLETE criteria. Motion is preserved signed,
  but directional completion semantics need a separate Gate 2 review.
- Intended physical near-body/front/rear area coverage, error bounds and calibrated
  footprint/extrinsics are unresolved. Current WM ignores negative motion and is
  neither fixed nor migrated.

Stop before Gate 3. No historical integration, scientific conditions, traffic,
resource/energy/mission/source policy changes or mission-performance tuning.

## Files changed and concise diff summary

- Added `src/swarm_simulate/local_clearance_provider.py` and `local_clearance_sim.py`.
- Added `tests/validate_local_clearance_provider.py`.
- Extended `sensor_recovery_types.py` with immutable raw coverage/assessment types.
- Updated `sensor_recovery_guard.py` to use actual-command assessment and bounded
  episode holds; coverage boolean has no authority.
- Updated lifecycle and architecture tests for typed evidence and new dependencies.
- Added this contract and `docs/local_clearance_provider_v1_evidence.json`.
- Updated gate review, lifecycle/sensor contract amendments and architecture evidence.

No changes to raw maneuver thresholds, historical runner, protected main/source/
configuration, WM/EM/Exchange/AIH, research conditions or archived results. The
tracked YAML diff predates this work. New development files remain untracked, so
tracked `git diff --stat` omits them. No commit/tag/merge was created.

## Git status --short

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
?? docs/LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md
?? docs/LOCAL_ENCOUNTER_NAVIGATION_PROTOTYPE.md
?? docs/PERMANENT_REGRESSION_REGISTRY.md
?? docs/PHYSICAL_SCALE_AUDIT.md
?? docs/PHYSICS_CONTROLLER_BOUNDARY.md
?? docs/PRE_FREEZE_ARCHITECTURE_CHECKLIST.md
?? docs/R07_SE_CORNER_FIX_DECISION.md
?? docs/R07_SE_CORNER_MACRO_LIVELOCK_ROOT_CAUSE.md
?? docs/R11_RECURRENT_WALL_ESCAPE_ROOT_CAUSE.md
?? docs/RECOVERY_EPISODE_LIFECYCLE_V1.md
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
?? docs/local_clearance_provider_v1_evidence.json
?? docs/recovery_episode_lifecycle_v1_evidence.json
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
?? src/swarm_simulate/local_clearance_provider.py
?? src/swarm_simulate/local_clearance_sim.py
?? src/swarm_simulate/sensor_recovery_core.py
?? src/swarm_simulate/sensor_recovery_guard.py
?? src/swarm_simulate/sensor_recovery_sim.py
?? src/swarm_simulate/sensor_recovery_types.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_local_clearance_provider.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
```

Tracked diff summary (pre-existing runtime YAML only):

```text
 config/robot_world_runtime.yaml | 168 ++++++++--------------------------------
 1 file changed, 34 insertions(+), 134 deletions(-)
```

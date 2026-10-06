# Sensor/recovery architecture and freeze-gate review V1

## Current Gate 1 Stage 5 design stop - 2026-10-06

**STAGE 5 BLOCKED before runtime edits. Gate 1 PROVISIONAL; Stages 0-4 retain PASS; Gate 2 RE-FROZEN. Stage 6 and Gate 3 NOT STARTED.**

[Stage 5 WM report](GATE1_MIGRATION_STAGE5_WM_V1.md) and [evidence](gate1_migration_stage5_wm_v1_evidence.json) record the pre-edit WM source audit and a missing-motion uncertainty/resumption gap. Signed 2D motion is representable, but skipping an invalid task interval leaves a pose that existing Return pop/heading/skip logic assumes valid. Recovery sensing hold/reset cannot reconstruct that interval or relocalize WM. Ten paired design-gap checks reproduce; fresh Stage 4 integration/physical/parity/handoff outputs match accepted hashes exactly. No runtime, WM, EM, frozen guard or scientific policy changes are made. An explicit WM uncertainty/resumption contract is required before migration can continue.

## Current Gate 1 Stage 4 resumed checkpoint - 2026-10-06

**STAGE 4 PASS - CHECKPOINT READY. Gate 1 PROVISIONAL; Stages 0-3 retain PASS; Stage 4 PASS/CHECKPOINTED. Gate 2 RE-FROZEN. Stages 5/6 and Gate 3 NOT STARTED.**

[Resumed Stage 4 report](GATE1_MIGRATION_STAGE4_RESUME_V1.md) and [evidence](gate1_migration_stage4_resume_v1_evidence.json) certify opt-in frozen-guard integration before Stage 3 commit, application authorization, historical recovery isolation and recovery-owned memory/task quarantine. Two byte-identical 245-check matrices and six physical episodes (34 checks each) pass; six characterization aggregates retain the accepted reference hash. All twelve re-frozen files and four behavior hashes remain unchanged. Inherited regressions pass except the sole expected historical runner no-edit assertion. The historical blocked report and superseding Gate 2 repair evidence remain preserved. No Stage 5/6, Gate 3, policy, Exchange or AIH work starts.

## Current narrow Gate 2 reset repair checkpoint - 2026-10-06

**DEFECT REPAIRED - GATE 2 RE-FROZEN. Gate 1 PROVISIONAL; Stages 0-3 retain PASS; Stage 4 BLOCKED/PENDING RESUMPTION. Gate 3 and Stages 5/6 NOT STARTED.**

[Reset repair report](GATE2_RESET_HANDOFF_DEFECT_REPAIR_V1.md) and [superseding evidence](gate2_reset_handoff_defect_repair_v1_evidence.json) retain unconditional zero reset handoff. The guard consumes usable fresh sensing before contact/core command generation; task progress stays forbidden and the incoming BodyMotion interval is discarded. Ninety-eight repair checks and all six former blocker cases pass in byte-identical pairs. All affected Gate 2 suites and historical regressions pass apart from the existing historical runner no-edit assertion. Old manifests remain untouched; new source/lifecycle hashes explicitly supersede the old hashes. No Stage 4 integration or WM/EM/policy work resumed.

## Current Gate 1 Stage 4 integration stop - 2026-10-06

**Gate 1 PROVISIONAL; Stages 0/1/2/3 retain PASS checkpoints; Stage 4 BLOCKED before runtime edits. Gate 2 FROZEN; Gate 3 and Stages 5/6 NOT STARTED.**

[Stage 4 report](GATE1_MIGRATION_STAGE4_V1.md) and [evidence](gate1_migration_stage4_v1_evidence.json) record a frozen lifecycle contradiction: the documented unconditional zero-command reset handoff becomes an authorized signed contact departure after either COMPLETE or FAILED. Six local-contract cases reproduce identically: two clear-reset controls PASS and four contact-reset cases FAIL the documented handoff. Task permission remains false and departure proofs remain SAFE/AWAY; this is a lifecycle contract discrepancy, not a false-safe claim. No runtime, frozen implementation, frozen test, scientific policy or WM/EM change was made. The accepted Stage 3 checkpoint remains authoritative. Reopening the frozen handoff decision requires explicit subsequent authorization; no reopening is performed here.

## Current Gate 1 Stage 3 checkpoint — 2026-10-06

**Gate 1 PROVISIONAL; Stages 0/1/2 PASS; Stage 3 PASS/CHECKPOINTED. Gate 2 FROZEN for simulation architecture; Gate 3 NOT STARTED. Gate 1 Stages 4/5/6 NOT STARTED.**

[Stage 3 report](GATE1_MIGRATION_STAGE3_V1.md) and [evidence](gate1_migration_stage3_v1_evidence.json) record the default-off proposal/authorization/commit boundary. Forty-five transaction and five real-loop veto checks pass. Default, Stage 1, Stage 2 and two final Stage 3 ALLOW traces match the accepted reference byte-for-byte. Required regressions pass; the historical architecture no-edit assertion remains the sole expected failure. Frozen sources/evidence and four behavioral hashes are preserved. No recovery integration, WM/EM migration, traffic, condition or policy work has started.

## Historical accepted Gate 1 Stage 2 checkpoint ? 2026-10-06

**Gate 1 PROVISIONAL; Stage 2 PASS/CHECKPOINTED; Stage 3 NOT STARTED. Gate 2 FROZEN for simulation architecture; Gate 3 NOT STARTED.**

[Stage 2 report](GATE1_MIGRATION_STAGE2_V1.md) and [evidence](gate1_migration_stage2_v1_evidence.json) record the default-off environment accounting extraction. Six aggregate parity traces match the accepted Stage 0 reference byte-for-byte; 21 golden checks and six required regression suites pass. Frozen source and four behavior hashes are unchanged. Architecture has 16 passing checks and the existing expected historical no-edit assertion failure for the authorized runner edit. No proposal/commit, recovery integration, WM/EM migration, traffic or policy work is authorized by this checkpoint. Historical reviews below retain their original scope and dates.


Date: 2026-10-05. Historical HEAD: `c6f80ba`. Scope: explicitly opted-in sensor/recovery development fixtures. The additional architecture requirements apply to future development; this review does not implement C1–C5.

**Current verdict: Gate 1 PROVISIONAL; Gate 2 FROZEN for opted-in simulation architecture only; Gate 3 STOPPED.** No Git tag/commit/freeze operation was performed.

Current Gate 1 verdict: **PROVISIONAL**. Current Gate 2 verdict: **FROZEN (simulation architecture only)**.

## Latest temporal/contact review ? 2026-10-06

[Recovery temporal/contact contract](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md) and [source/reproducibility manifest](recovery_temporal_contact_v1_evidence.json) supersede earlier temporal, contact and signed-completion blockers below. Historical sections retain their original evidence and are not current gate verdicts.

39 matrix cases and two guarded physics episodes pass: zero false-safe, 13 conservative false-blocks. Four fresh evidence pairs are byte-identical. Additional 25 lifecycle, 14 spatial, 17 architecture, 12 physical-scenario and 10 boundary checks plus two historical regressions pass; 37 historical files remain unchanged.

Ownership: raw area/contact synthesis owns simulator-to-local sensing; pure provider owns swept clearance and model-bound temporal guarantees; immutable types own packet semantics; common temporal helper validates clock/horizon bounds; guard owns selection, application recheck, single-use authorization, suspension and episode lifecycle; core owns signed recovery phases. Independent validation never enters the controller. No mechanism or condition selection is added.

Freeze criteria pass within explicit Category C assumptions: spatial and temporal semantics stable, locally justified separating contact, signed completion, fail-closed unknowns, independent zero false-safe certification, backend substitution without Common redesign, deterministic reproducibility and dependency isolation. No public interface redesign remains within this declared simulation model.

Hardware calibration, sensing coverage/contact attribution, clock/registration guarantees and actuator expiry enforcement remain unresolved. Moving contact and unbounded obstacle motion are unsupported and stop. These are deployment limitations, not hardware-readiness claims. Historical GT leaks and WM negative-motion behavior remain unchanged. No Local Encounter/Yield/Retreat, C1?C5 implementation, migration or Gate 3 work. No commit/tag/merge performed. Full file inventory, git status and preserved pre-existing tracked diff are in the manifest.

## Historical reviews (superseded where noted)
The lifecycle follow-up below supersedes the earlier unresolved-lifecycle review.
See [Recovery episode lifecycle](RECOVERY_EPISODE_LIFECYCLE_V1.md) for the full
pre-implementation proposal, migration map, dropout rules, results and Git status.

## Previous lifecycle follow-up results

25 lifecycle/robustness checks, 14 architecture checks, 12 existing IRSim scenarios,
10 physical boundary checks and 2 historical software regressions PASS. Every core
field is fresh after acknowledged reset. The caller stub preserves Search,
resource decisions, Experience, Exchange, AIH and condition state on all blocked
frames, including completion and reset handoff. No real conditions were built.

`clearance_coverage_valid` defaults false, so the sparse adapter cannot authorize
guarded motion. An independent geometry witness shows why: a 4mm-radius obstacle
at 0.27m and 22.5° misses all eight beams but intersects the next swept 0.25m-radius
robot footprint. Testing catches this limitation; passing tests do not remove it.
The wrapper fails closed rather than treating ray distances as full clearance.

The lifecycle pair is byte-identical (SHA-256
`37ac3a0eb16d4b8f58abd7d576cc4cf39cb45fdcbd5e029f4a43576af3b9c333`).
The physical regression pair is byte-identical (SHA-256
`8eb79ba94294656a2798f51f63414fc80fe8d84d38a07f03986ff253d833c594`).
`recovery_episode_lifecycle_v1_evidence.json` retains current source hashes,
check names, signed encoder/body/truth summaries and reproducibility evidence.
The older evidence below remains a record of the previous schema/review.

Changed this iteration: added guard, lifecycle test/document/evidence; extended
common types with coverage assessment and typed status/result; expanded architecture
test/evidence; updated these contracts and the sensor-contract cross-reference.
No raw maneuver parameters, historical runner, resource/energy policy, mission
termination, source behavior or scientific mechanisms changed. Full current
`git status --short` and the pre-existing tracked YAML diff are recorded in the
lifecycle document. Stop: neither gate satisfies the freeze requirements.

## Ownership and dependency direction

Latest clearance iteration: [LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md](LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md)
supersedes the coverage-boolean interpretation and earlier sparse-coverage blocker.
Current command authorization uses typed, sequence/dt/command/footprint-bound
assessments from a local-cell provider. The legacy boolean is ignored.

```text
prototype raw local area measurement -> LocalCoverageGrid (provider only)
LocalGridClearanceProvider -> ClearanceAssessment -> LocalObservation
LocalObservation + requested Command -> unchanged generic guard entry point
guard checks actual chosen command's assessment -> applied command / typed status
independent world geometry validator -> recorder only
```

18 adversarial static cases PASS, false-safe **0**, false-block **4**. Four clear
movement controls are accepted; unknown rear, incomplete coverage and invalid
coverage stop. Conservative box corners also block. Fourteen certification checks,
25 lifecycle checks and 16 architecture checks PASS; existing 12 physical scenarios,
10 boundary checks and two regressions PASS. Full trace pairs reproduce exactly.
All 37 protected historical files remain unchanged.

The spatial semantics and ownership gap are now resolved for the declared category
C static prototype. Category A physical coverage is not demonstrated. **Gate 2
remains PROVISIONAL**: temporal validity for moving objects/delayed sensors and
contact-departure semantics are not finalized; their public guarantees may require
interface redesign. Strict full-sweep clearance blocks departure from existing
contact, and the raw core's backoff success still counts magnitude rather than
signed reverse execution. These are Gate 1–2 issues, not Gate 3 work.
**Gate 1 remains PROVISIONAL** pending separately authorized historical truth-leak
migration. No freeze, traffic, conditions or historical integration.

New provider/adapter have no mechanism or controller imports; the guard has no
provider/simulator import. Replacement local sensing can produce the same immutable
grid/assessment contracts without changing guard logic, but time-dependent sensing
guarantees still need review. See the new contract for exact tests, remaining risks,
source hashes, files changed, current Git status and concise diff summary.

`sensor_recovery_types.py` now owns the immutable contracts. The adapter and recovery implementation import it independently. Core compatibility re-exports preserve previous imports; each value type still has one definition.

```text
physics -> prototype sensors -> LocalObservation -> Common recovery
common navigation intent ----> Command -----------^
Common recovery -> RecoveryDecision -> physics
physics -> independent validator -> recorder only
```

| Module / class | Responsibility | Inputs | Outputs | Allowed dependencies | Forbidden dependencies | Conditions using it |
|---|---|---|---|---|---|---|
| `sensor_recovery_types.py` | Immutable common observation/action contract | Explicit local values | Command, BodyMotion, WheelMotion, LocalObservation, RecoveryDecision | Dataclasses | Simulator, navigation, conditions, EM/Exchange/AIH | Fixtures now; intended same interface for all |
| `sensor_recovery_core.py:DevelopmentRecovery` | Common local recovery | LocalObservation, requested Command | RecoveryDecision; per-instance temporary state | Common types, math | Adapter, validator, task knowledge, condition checks, WM/EM/Exchange/AIH | Fixtures now; intended shared implementation for all |
| `sensor_recovery_guard.py:DevelopmentRecoveryGuard` | Episode ownership, terminal latch, explicit reset, sensing hold, handoff | LocalObservation, proposed Command, caller acknowledgment | Typed NavigationRecoveryResult including task-progress permission | Core, common types, dataclasses, math | Physics/validator access, tasks, condition identity or mechanisms | Same guard in all reference fixtures |
| `local_clearance_sim.py:PrototypeLocalAreaOccupancySensorV1` | Category C command-independent bounded raw area measurement | Simulator geometry internally, explicit static fixture eligibility | LocalCoverageGrid | Common types, geometry, math | Recovery/provider/task/mechanism dependencies, collision prediction | Opt-in fixtures only |
| `local_clearance_provider.py:LocalGridClearanceProvider` | Conservative continuous swept-region coverage assessment | LocalCoverageGrid, command, dt, configured circumradius | Immutable ClearanceAssessment | Common types, math | Simulator, world geometry, core/navigation, mechanisms | Same contract for all reference labels |
| `sensor_recovery_sim.py:PrototypeLocalSensorsV1` | Named simulation sensor synthesis | Own simulator state and local geometry | Pose-free LocalObservation | Common types, geometry/simulator | Navigation implementation, conditions/mechanisms, validator result | Common adapter candidate; not hardware-ready |
| `sensor_recovery_sim.py:DevelopmentPhysics` | Fixture actuation/shaft model | Already-chosen Command, fixture slip scale | Physical step, WheelMotion | Common types, wheel/encoder/odometry, simulator | Policy/condition decisions, research mechanisms, validator permissions | Fixture only; physics remains common |
| `sensor_recovery_sim.py:GroundTruthValidator` | Independent physical outcome reporting | Simulator truth | Validation-only record | Simulator, math | Choosing any controller action | Tests/analysis across all, never a mechanism |
| `validate_sensor_recovery_dev.py` | Opt-in fixture composition and recording | CLI, predetermined world/events | Non-research traces/verdict | Independent adapters/core | Canonical result replacement or condition implementation | No scientific condition runs |
| `validate_sensor_recovery_architecture.py` | Dependency/isolation review | Import closure, test-only labels | Architecture evidence | Common interfaces/test tools | Constructing real conditions or changing behavior | Reference labels only |

Three independent adapter classes share a file but do not share controller state or duplicate decisions. The controller receives none of their instances. Future mechanisms depend on common interfaces; Common modules must never import mechanisms. AIH has no navigation authority; traffic messages remain separate from Experience Exchange.

## Future ownership/interface ledger (design only)

| Gate / owner | Responsibility and inputs -> outputs | Allowed dependencies | Forbidden coupling | Intended conditions |
|---|---|---|---|---|
| G1 observation contract | Local sensing -> validity-aware robot observations | Value contracts | Truth/map/remote state in controller payloads | All |
| G2 sensor/recovery | Sensor synthesis and observations + command -> guarded action/status | G1 contracts | Mechanism imports or validator permission | All |
| G3 Common Navigation | Avoidance, home return, future local traffic; local intent/sensing -> movement/status | G1/G2 contracts | WM/EM/Exchange/AIH implementations or condition flags | All |
| G4 physical energy model | Physical transfer/cost events -> energy/payload/Nest ledger | Physics/accounting interfaces | Scientific condition selection or decision policy | All |
| G4 base foraging policy | Permitted task/own-energy inputs -> fixed task/energy decisions | Accounting/navigation/task interfaces | Duplicated per-condition accounting, raw geometry | All; selected AIH bias only at an energy-decision interface |
| G5 composition | Explicit common module selection -> fixed-policy composition | Common interfaces | Implicit mechanism construction/copied navigation | C1 |
| G6 Experience | Own experience inputs -> typed task/intent advice | Stable common interfaces | Common imports of EM; EM required for common return | C2–C5 |
| G7 Exchange | Dedicated experience messages -> Experience updates | Experience/communication interfaces | Traffic messages or global-state side channels | C3/C5 |
| G8 AIH | Approved internal inputs -> selected energy-decision bias | Energy-policy interfaces | Navigation control/Common imports of AIH | C4/C5 |
| G9 composition | Explicit independent mechanism wiring -> complete composition | Common and selected mechanism interfaces | Shared mutable side channels or mechanism branches in Common | C5 |

These are requirements, not new stubs, behavior, condition definitions, finalized AIH inputs or equations. Physical energy accounting and fixed energy decisions have separate owners; neither was changed.

## Composability and disabled-mechanism tests

For the current **recovery component only**, the five composition questions have a conditional YES: all use the identical `(LocalObservation, Command) -> RecoveryDecision` API. No mechanism is required/imported/instantiated, and the core never knows a condition name. Future mechanisms influence their owning task/energy layer, not recovery internals.

The C1–C5 reference fixtures poison *all* research-mechanism imports, including the C5 fixture, and exercise this identical Common API. They verify common-layer independence, not that real scientific compositions exist. Gates 5–9 must separately test actual construction: C1 no EM/Exchange/AIH; C2 no Exchange/AIH; C3 no AIH; C4 no Exchange; C5 may compose all three. No disabled mechanism instance or hidden payload may enter Common. Those future construction tests cannot honestly be declared implemented before the compositions exist.

## Architectural conflicts: stop before freeze

1. **Historical runner is not the proposed Common architecture.** It mixes task accounting, recovery, sensing, WM/EM and feature flags, with historical truth leaks. Preserving it does not close Gate 1 project-wide. A scoped migration/extraction plan is needed; do not copy it into per-condition controllers.
2. **Recovery episode lifecycle is specified and tested in development.** The per-robot guard owns temporary motion, returns typed status and task-progress permission, latches terminal zero commands, and requires explicit episode acknowledgment. Reset clears all maneuver state while preserving sequence replay protection. It has not been integrated into continuous scientific navigation.
3. **Sensing remains conditional.** Ideal body motion/contact and sparse 360° ranging are declared abstractions, not established hardware. Dropout stops and bounded failure now have deterministic tests. A swept-footprint obstacle can miss all eight rays. The new default-false coverage assessment stops the guard; no credible physical provider is implemented. Provider semantics may require public interface redesign, preventing freeze.
4. **Signed WM compatibility remains unresolved.** Current WM ignores negative translation. Its motion/frame migration requires separate tests; Common recovery must not require or mutate it. Experience/Exchange/AIH remain unchanged.

Remaining Gate 1–2 work is local provider coverage/error/watchdog validation and a separately authorized historical boundary migration. The migration map identifies interception before task mutations. Do not proceed to traffic/conditions or hide the sensing gap in Gate 3.

## Freeze gate ledger

| Gate | Status | Evidence / remaining work |
|---|---|---|
| 1 Simulation/controller boundary | PROVISIONAL | Guard/core pose-free and validator-independent; historical leaks and hardware sensing assumptions remain |
| 2 Common sensor/recovery | PROVISIONAL | Static category C spatial certification passes; temporal guarantees/contact-departure/signed completion remain unresolved |
| 3 Common Navigation including traffic | NOT STARTED / blocked | No traffic, common home-return migration or continuous composition |
| 4 Common foraging/accounting/fixed policy | NOT STARTED | Historical policy preserved; common extraction not implemented |
| 5 C1 functional baseline | NOT STARTED | No new condition |
| 6 Experience -> C2 | NOT STARTED | No memory migration/new condition |
| 7 Exchange -> C3 | NOT STARTED | No Exchange implementation |
| 8 AIH -> C4 | NOT STARTED | No AIH implementation/formula |
| 9 Exchange + AIH -> C5 | NOT STARTED | No composition |

Each gate requires architecture, dependencies, controller information boundary, deterministic/regression tests, scientific-variable isolation, reproducibility, limitations and diff review. Code execution alone never freezes a gate. No gate is declared frozen by this document.

## Previous architecture-review validation and reproducibility

- 11 architecture checks PASS: direct/transitive mechanism exclusion; contract/adapter/core dependency direction; no condition selection; identical interface across reference labels; no required mechanism construction; per-instance isolation; immutable values; rejected mechanism payload; unchanged historical files.
- 12 physical scenarios, 10 boundary checks and two existing software regressions PASS after the type extraction. Outcomes are unchanged.
- 37 historical main/source/config files match their earlier protected hashes; no scientific variables changed.
- `sensor_recovery_architecture_v1_evidence.json` records import closures/reference fixtures. `sensor_recovery_reproducibility_v1_evidence.json` records full-trace comparisons and source hashes.
- Fresh traces remain under ignored `results/sensor_recovery_contract_v1/architecture_review_run_*`. Original traces and the initial failed low-progress run are retained. All are NOT_RESEARCH_DATA.

Runs 03 and 04 after the ownership change are byte-identical, SHA-256 `e253ff8e74f54cbf14e51b19b97e8aee2056560908e1e0efc2648af56c7d065a`. They also match the full pre-extraction run 01 trace byte-for-byte. The reproducibility evidence records current source hashes. This supports unchanged fixture behavior and repeatability, not a scientific freeze or hardware validation.

The type extraction changes ownership only, preserving fields/compatibility imports/algorithms. The core-import allowlist now permits the independent contract plus math. No behavior/parameter tuning in this review.

## Regression inheritance

After an explicit Common freeze, all conditions inherit the same version. A Common defect is fixed once in its owner; all affected conditions rerun regression, and documentation identifies why the freeze reopened and its new checkpoint. Never patch C3 alone or copy Common code to conceal a shared defect. Current prototype results/tags do not establish future inheritance.

## Previous architecture-review Git status and diff snapshot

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


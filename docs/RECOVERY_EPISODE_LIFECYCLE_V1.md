# Recovery episode lifecycle V1

> Current temporal/contact/signed semantics and gate verdicts: [Recovery temporal/contact contract V1](RECOVERY_TEMPORAL_CONTACT_CONTRACT_V1.md). Earlier schemas, hashes and provisional blockers below are retained as historical evidence.


Date: 2026-10-05. Development only; historical runner remains unchanged.

Subsequent clearance iteration: [LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md](LOCAL_CLEARANCE_PROVIDER_CONTRACT_V1.md)
supersedes the boolean coverage proposal below. The guard now ignores that boolean
and checks a typed assessment for its actual selected command. A whole-episode
five-second clock also bounds spatial veto holds while the raw core stays NORMAL.
Current tests use explicit synthetic assessment fixtures; previous evidence below
remains historical. Gate 1 and Gate 2 remain PROVISIONAL.

## Proposed contract, written before implementation

The per-robot Common Recovery Guard creates monotonically numbered episodes when
local contact, obstruction, stalled execution, or unavailable sensing prevents
pass-through. Navigation proposes a command without committing task mutations.
The guard alone owns the applied movement until an explicit terminal result.
It knows neither tasks nor scientific mechanisms. The caller preserves its own
intent, resource decisions, Search counters, Experience, Exchange, AIH and
condition state. Physics/accounting continues to account actual applied commands;
validation records truth independently. Task progress must not consume recovery
motion, including the interval observed on the completion/reset boundary.

```mermaid
stateDiagram-v2
    NORMAL --> ACTIVE: local trigger / guard creates episode
    ACTIVE --> COMPLETED: locally verified maneuver or sensing hold resolved
    ACTIVE --> FAILED: invalid command / repeated invalid sensing / timeout
    COMPLETED --> NORMAL: caller explicitly acknowledges episode id
    FAILED --> NORMAL: caller explicitly authorizes retry with episode id
```

Public immutable result: actual command, typed PASS_THROUGH/ACTIVE/COMPLETED/FAILED
status, episode id (zero before the first episode), and navigation-level reason.
The explicit `task_progress_allowed` flag permits caller task progression only
on ordinary PASS_THROUGH; it is false on reset handoff and every other status.
ACTIVE suspends it. COMPLETED
means the local maneuver criteria were observed, or a stationary sensing hold
received a fresh valid sample; it does not mean task success, arrival, global
clearance or hardware safety certification. FAILED means no locally justified
continuation is available within the contract. Terminal results latch a zero
command until caller acknowledgment. The caller may preserve/replan its intent
after completion, or stop/escalate/explicitly retry after failure. Recovery makes
no mission termination decision.

Reset requires the current terminal episode id; active reset, stale acknowledgment
and repeated acknowledgment are rejected. Reset creates a fresh maneuver core:
distance, rotation, elapsed time, verification, invalid/stall counts, estimates,
contact-related state and failure state do not carry over. Episode numbering and
the observation sequence high-water mark survive reset to reject replay. The
first fresh interval after reset is discarded with a zero-command PASS_THROUGH
handoff; this prevents the final recovery interval from becoming task progress.
The caller must use the flag rather than interpreting reasons or core internals.

## Necessary clearance contract extension

An eight-ray ring does not certify an obstacle-free swept robot footprint. Add
`clearance_coverage_valid` to LocalObservation, default false. Its provenance is
a local sensing provider's coverage/health assessment for the robot footprint and
the bounded command envelope (translation <= .22 m/s, yaw <= .90 rad/s, dt <=1s,
20mm clearance margin); it is not a simulator collision result or map lookup.
The current sparse-ray adapter never asserts it. Synthetic tests may explicitly
assert it for fully observed fixtures. No physical provider is implemented or
claimed. An eventual dense local range/contact provider must define and validate
this assessment; scalar ray distances alone cannot derive it. The guard fails
closed when it is absent/false or a request exceeds that envelope. This addition
is intentionally provisional, and prevents a freeze of the public interface.

One invalid/stale/inconsistent sample stops immediately and starts a sensing hold.
Three consecutive invalid samples fail. During an existing maneuver invalid samples
stop, do not contribute estimated motion, and do not reset the maneuver timeout.
A fresh valid sample resolves an idle sensing hold with COMPLETED and zero motion;
an interrupted maneuver resumes its own verification criteria. No encoder motion
substitutes for missing body motion. Sequence must be integer, nonnegative and
consecutive once initialized; a gap stops once and establishes a new high-water
mark; repeats/backward samples remain invalid. Missing packets must be represented
by an invalid observation; a caller that stops invoking the guard requires an
external actuator watchdog, which this synchronous fixture does not implement.

## Future historical migration boundary (design only)

| Historical responsibility | Future owner / replacement |
|---|---|
| `_pose`, run-loop true moved/turned | Common Observation: signed local body increments; pose remains validation only |
| collision/stop flags in recovery decisions | Common Observation: valid local contact and certified clearance; flags remain physics |
| recovery initiation, `_contact_recovery_command`, `_recovery_physically_succeeded`, timeout | Common Recovery: guard plus local maneuver core; typed terminal result |
| heading/path command selection | Common Navigation: propose immutable intent/command without task effects |
| task transitions, harvest/delivery/resource decisions | Caller task owner: commit only authorized normal task events |
| wheel actuation, latch handling, actual energy/payload/Nest accounting | Physics/accounting, independent of recovery task suspension |
| actual displacement/collision comparisons | Independent validator; recorder only |
| WM/EM motion updates | Remain historical pending separate signed/frame compatibility tests |

The smallest safe future interception is **before `_command_for` commits task
changes**, not just before env.step: split proposal from task commit, pass the
proposal and observation to the guard, then deliver only its explicit result to
the task owner. `_command_for` currently mutates tasks/resources before returning
a command. Intercepting its returned command would be too late. No extraction,
Common Navigation implementation, condition construction or runner migration is
authorized in this iteration.

## Implementation and evidence

`sensor_recovery_types.py` owns RecoveryStatus and NavigationRecoveryResult.
`sensor_recovery_guard.py` owns the per-robot lifecycle and wraps the existing
development maneuver core. No maneuver thresholds were tuned. Terminal calls
consume sequence high-water marks but do not update estimates or choose actions.
Missing coverage/freshness is converted into the existing invalid-sample stop
path. Both test executables require `--enable-prototype`; there is no default
runtime wiring or change to BaselineSwarmRunner.

| Validation | Result | Limit |
|---|---|---|
| Lifecycle / robustness | 25 checks PASS | Synthetic declared-coverage fixtures, not installed hardware |
| Episode A COMPLETE/reset/NORMAL/B | PASS | Every core field matches a fresh instance immediately after reset |
| FAILED/reset/new episode | PASS for each repeated fault | Caller explicitly authorizes retry; replay high-water mark survives |
| Caller suspension | PASS on active, terminal and handoff frames | Stub commits six task/mechanism fields only when explicit permission is true; no real scientific conditions |
| Body/range/contact dropout, invalid rear | Single stop + resolution; repeated failure PASS | No encoder fallback or missing-motion interpolation |
| Stale, gap and noninteger sequence | Stop/replay protection PASS | Provider must restart with a fresh consecutive sequence |
| Sparse blind obstacle | PASS: zero guarded command | Geometry witness intersects swept disk but misses all eight rays |
| Stalled body, spinning shafts | PASS: timeout, zero observed body progress | Independent prescribed kinematics, not IRSim in lifecycle fixtures |
| Validator independence | PASS | No truth argument/controller import; unrelated validator values cannot affect replay |
| Architecture | 14 checks PASS | Reference C1–C5 labels only, not scientific compositions |
| Existing physical fixtures | 12 scenarios + 10 boundary checks PASS | Raw maneuver regression, not certified guarded physical operation |
| Existing software regressions | 2 PASS | Runtime interfaces and historical condition isolation |
| Historical protection | 37 files unchanged | Includes earlier pre-existing runtime configuration state |

The lifecycle trace records requested/applied command, independent shaft estimate,
controller-visible local observation, typed decision, signed controller estimate,
task stub state and validation-only displacement for each fixture step. Sensing
observations refer to the previous interval; encoder and outcome refer to the
just-applied command. Synthetic ideal body/shaft outcomes agree only where the
fixture prescribes ideal execution. In the stalled fixture shafts turn while
body observation and validation remain zero; the controller fails, not completes.
IRSim regression retains signed forward/reverse, in-place rotation, frontal and
angled walls, temporary release, no/little progress, invalid/missing observations,
completion and timeout. Its truth is only recorded after command selection.

## Reproduction

From E:\\SwarmSimulate, use the existing .venv (system Python lacks Shapely):

```powershell
.venv/Scripts/python.exe -B tests/validate_recovery_episode_lifecycle.py --enable-prototype --output results/recovery_episode_lifecycle_v1/run01.json
.venv/Scripts/python.exe -B tests/validate_recovery_episode_lifecycle.py --enable-prototype --output results/recovery_episode_lifecycle_v1/run02.json
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_architecture.py
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_dev.py --enable-prototype --output-root results/sensor_recovery_contract_v1/lifecycle_review_run01
.venv/Scripts/python.exe -B tests/validate_sensor_recovery_dev.py --enable-prototype --output-root results/sensor_recovery_contract_v1/lifecycle_review_run02
```

Run pairs must be byte-identical. Hashes, source hashes, check names and physical
summaries are retained in `recovery_episode_lifecycle_v1_evidence.json`; detailed
traces remain ignored NOT_RESEARCH_DATA. Earlier reproducibility evidence describes
the earlier schema and is preserved; the new coverage field changes serialized
observations, not the old physical maneuver outcomes.

## Remaining risks and gate decisions

**Gate 1 verdict: PROVISIONAL.** Development controller/validator isolation is
enforced, but historical runner truth leaks remain. Local motion/contact providers
are ideal named simulation abstractions, with no established hardware error,
latency, reference-frame or missing-packet watchdog model.

**Gate 2 verdict: PROVISIONAL.** Episode ownership, typed caller result, suspension,
reset, failure and deterministic reproduction are specified and tested. A credible
local swept-clearance provider is still missing. The new coverage field's envelope
and provenance require provider validation and may require interface redesign.
Default sparse observations correctly stop the guard; synthetic completion tests
do not demonstrate physical availability of certified coverage. The raw core's
magnitude-based backoff criterion also does not certify signed retreat direction;
its completion proves only its documented local fixture criteria. Hardware sensing
and richer motion-direction/clearance acceptance must be reviewed in Gates 1–2.
Current WM's ignored negative motion remains a known issue, with no migration.

No scientifically defensible clearance certification can be obtained from the
current eight rays alone. Stop here. Gate 3, traffic, home navigation, conditions,
mission tuning, memory/Exchange/AIH and historical migration remain unstarted.

## Files changed and concise diff summary

Added lifecycle contract, development guard, opt-in lifecycle validation and its
evidence manifest. Extended immutable types with fail-closed coverage and typed
results; expanded architecture checks/evidence; updated gate review and original
sensor-contract cross-reference. The raw maneuver core, adapter, original physical
test and historical runtime are unchanged in this iteration. Existing untracked
artifacts and the pre-existing tracked YAML diff are preserved; no commit/tag.

Iteration file list:

- `src/swarm_simulate/sensor_recovery_types.py`
- `src/swarm_simulate/sensor_recovery_guard.py`
- `tests/validate_recovery_episode_lifecycle.py`
- `tests/validate_sensor_recovery_architecture.py`
- `docs/RECOVERY_EPISODE_LIFECYCLE_V1.md`
- `docs/SENSOR_RECOVERY_ARCHITECTURE_GATES_V1.md`
- `docs/SIMULATION_SENSOR_RECOVERY_CONTRACT_V1.md`
- `docs/recovery_episode_lifecycle_v1_evidence.json`
- `docs/sensor_recovery_architecture_v1_evidence.json`

Detailed test traces/console output are under the ignored development results
directories named in the reproduction commands. They are separate from research
results and earlier evidence.

The full `git status --short` snapshot follows below; untracked development work
does not appear in tracked `git diff --stat`.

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
?? src/swarm_simulate/sensor_recovery_core.py
?? src/swarm_simulate/sensor_recovery_guard.py
?? src/swarm_simulate/sensor_recovery_sim.py
?? src/swarm_simulate/sensor_recovery_types.py
?? tests/diagnose_swarm_observation_boundary.py
?? tests/validate_recovery_episode_lifecycle.py
?? tests/validate_sensor_recovery_architecture.py
?? tests/validate_sensor_recovery_dev.py
```

Tracked diff (pre-existing YAML only):

```text
 config/robot_world_runtime.yaml | 168 ++++++++--------------------------------
 1 file changed, 34 insertions(+), 134 deletions(-)
```

# Recovery temporal/contact contract V1

Final review 2026-10-06; proposal recorded before implementation on 2026-10-05. Historical HEAD c6f80ba.

**Gate 1: PROVISIONAL. Gate 2: FROZEN for explicitly opted-in simulation architecture. Gate 3: STOPPED.** This is a documented architecture checkpoint, without a Git commit/tag or hardware certification. Historical runtime, C1–C5, WM/EM, Exchange, AIH, policies, sources and termination remain intact. Local Encounter/Yield/Retreat are not implemented.

## Values and provenance

| Value | Origin and interpretation |
| --- | --- |
| Command | Signed requested linear/angular velocity: intent, not executed movement. |
| WheelMotion | Development actuator/encoder estimate, recorded separately; never body progress under slip/contact. |
| BodyMotion | Signed forward/lateral/yaw increments and validity from ideal prototype body-flow/gyro local sensing. |
| LocalObservation | Immutable sequence, interval, body estimate, local contact/ranges, capture time and provider assessments; no pose or validation data. Legacy coverage boolean cannot authorize motion. |
| LocalCoverageGrid | Raw closed-cell FREE/OCCUPIED/UNKNOWN evidence, local geometry and capture/sequence; outside coverage is UNKNOWN. Temporal declarations come from the prototype model. |
| LocalContactCoverage | Ideal locally attributed planes, normals/offsets/points/extents, uncertainty and residual occupancy. Simulation prototype, not existing hardware. |
| ClearanceAssessment | Provider-produced command/horizon/footprint/model, counts, spatial verdict, contact classification and optional temporal authorization. |
| TemporalAuthorization | Provider guarantee from raw capture, local declared model and comparable monotonic clock: assessment/delay/horizon/expiry/uncertainty/speed bound. |
| NavigationRecoveryResult | Guard-owned command/status/episode/reason/task permission, observation sequence and single-use authorization ID. |
| Validation-only displacement | Independent simulator pose/collision reader, invoked after decisions; never supplied to the controller. |

Raw sensor → provider → immutable contracts → Common guard/core. Only raw simulation synthesis and independent validation use simulator state. Every test records intent, encoder estimate, controller observations/decision and validation truth separately.

## Spatial and temporal authorization

Spatial SAFE alone does not authorize movement. Whole closed cells intersecting the conservative constant-twist swept footprint must be FREE, with unchanged 20mm margin plus uncertainty. Footprint/model identity and radius are bound to guard configuration. Missing coverage, invalid numeric metadata and packet/command mismatch stop.

The common timing model is LOCAL_TIME_BOUNDED_CLEARANCE_V1. All fields are finite. Horizon equals the command interval and is in (0,1] seconds. Capture age is at most 50ms; expected/application delay at most 20ms; uncertainty is 0–2mm. Capture ≤ assessment ≤ current time, and start + full horizon ≤ expiry. Sequence, capture and clock high-water marks survive reset. Missing/negative/stale/backward/expired timing fails closed.

Current provider models:

- STATIC_FIXTURE_V1: declared static scene through expiry, zero obstacle speed.
- LOCAL_BOUNDED_MOTION_V1: declared speed ≤1m/s for every obstacle material point, including rotation, through expiry. Required region expands by speed × (expiry − capture), covering the latest admissible application and unknown ingress. No births, teleportation or unbounded motion. This is a conditional prototype declaration, not hardware velocity sensing or future ground-truth prediction.

Unsupported changing scenes cannot authorize movement. Common checks the generic guarantee without selecting backend provenance; future local providers can implement the same immutable interface. Moving contact departure is unsupported and stops.

Executor must call authorize_application immediately before each nonzero actuation and use its returned command and task permission. The latest equal immutable packet/result and sequence are bound to a consumed-once authorization ID. Replayed/replaced/late/expired application stops. A preliminary permission cannot bypass this check. Executor must end actuation by the certified horizon.

Capture-frame registration must remain valid: fixture body is held between measurement/application, or a replacement provider includes tracking/registration error in uncertainty. The synchronous fixture executes one bounded interval; hardware watchdog and historical integration are not implemented. Unbounded actuator faults violate the model; subsequent unintended sensing fails recovery but does not guarantee fault prevention.

## Contact departure

PrototypeLocalPlanarContactSensorV1 is Category C ideal local surface attribution. Residual occupancy includes every obstacle except the exactly identified surface. Unknown attribution, initial penetration, inadequate plane extent or uncertain contact geometry stops. Provider sees local planes, not world pose/tasks/global geometry/traffic exceptions.

For outward normal n, observed offset d and configured support h, require h ≤ d. Evaluate surface-point normal velocity and the continuous maximum/endpoint footprint projection under constant twist. Circle center and polygon vertex projections use analytic trigonometric extrema including interior critical angles, without sampling gaps.

| Classification | Behavior |
| --- | --- |
| INTO | Inward velocity or worsening initial gap: stop. |
| TANGENTIAL | No strictly separating normal velocity while within margin: stop. Circular in-place rotation at contact is tangential. |
| AWAY | Strict outward velocity, no reduction of initial gap, strictly increased endpoint gap: departure may pass. |
| SEPARATED | Entire continuous sweep satisfies full margin and uncertainty: ordinary safe clearance. |
| UNKNOWN | Missing attribution/extent, uncertainty or unsupported moving contact: stop. |

Only the specifically attributed separating surface can omit margin while its gap opens; it cannot be penetrated or approached. Other obstacles retain full margin/coverage; all simultaneous planes must pass. Nonzero contact uncertainty stops. Nearby planes remain measurable after release; SEPARATED safely refines conservative box overlap. Curved circle translation and noncircular rotation into/away are evaluated analytically.

On contact the guard selects only a SAFE, temporally authorized AWAY signed linear departure; reverse is preferred if both qualify. Otherwise zero command, without inventing a maneuver.

## Recovery and signed completion

NORMAL → BACK_OFF → TURN → VERIFY → COMPLETE; repeated invalid sensing, timeout or unintended motion → FAILED. Terminal results latch zero until matching episode reset. Reset provides one sensing handoff; ACTIVE, terminal and handoff frames forbid task progress. Existing limits remain five nominal seconds and three invalid frames.

BACK_OFF retains signed forward/lateral/yaw and intended direction separately. Progress is direction × net signed forward estimate only after the corresponding actual command. Wrong sign, lateral displacement or unexpected yaw fails; lateral magnitude cannot complete back-off. TURN counts only matching signed yaw after intended pure rotation; opposite yaw/translation fails. Motion during stopped/unrelated recovery commands fails as uncommanded motion. Existing stationary tolerances are 10µm translation and 0.0001rad yaw.

Completion requires 0.10m intended signed back-off, π/4 intended turn, two stationary verification frames and current spatial/temporal forward-clearance proof; missing proof holds VERIFY. No speed/margin/mission tuning. WM still ignores negative movement: known issue, not silently patched. WM/EM do not consume the new estimate.

## Ground-truth replacement and remaining leaks

| Historical recovery dependency | Development replacement |
| --- | --- |
| Collision/no-progress trigger | Valid local contact and body-motion estimate versus prior command; invalid observations stop. |
| Pose displacement progress | Signed prototype body-flow/gyro increments. |
| Global clearance/collision prediction | Command-bound local swept-cell assessment, temporal guarantee and application recheck. |
| World-geometry escape selection | Locally attributed separation plus residual occupancy. |
| Physical success from pose/heading | Signed phase progress, stationary observations and current verification clearance. |
| Ground-truth heading in WM/EM | Not migrated; historical leak remains outside development controller. |

Historical _pose, run-loop moved/turned, _recovery_physically_succeeded, no-progress triggering and WM/EM heading remain ground-truth dependent. Future Gate 3 interception must precede _command_for task/resource mutations. This iteration fixes no historical leak through migration.

## Tests and evidence

39 deterministic temporal/contact/signed cases pass: **zero false-safe, 13 conservative false-blocks**. Two additional full guarded IRSim episodes complete: frontal −0.11m and rear +0.11m world-x displacement, each approximately +0.81rad turn. Signed estimates and ground truth are separate per-interval records; truth is checked after controller decisions.

Coverage: fresh/stale/excess-age/delay/missing time, expiry/uncertainty, sequence replay, backwards clock, single-use application, unsupported changing obstacles, bounded moving obstruction and unknown ingress; front/rear ±motion, side tangent/into, rectangular rotation away/into, ambiguous/secondary contacts; reverse actual reverse/forward/lateral/insufficient/correct, correct/incorrect turns and uncommanded motion. Contact validator uses independent continuous interval bounds between samples. Signed phase cases are isolated core tests; both physics episodes exercise synthesis/provider/guard/application together.

The 13 false-blocks include physically empty scenes without valid temporal/observation guarantees and conservative unknown contact/ingress. They are required fail-closed cases, not a population performance rate. Earlier 18 spatial cases pass with zero false-safe and four conservative geometric false-blocks; no performance tuning removed these.

25 lifecycle checks, 14 spatial checks, 17 architecture checks, 12 physical scenarios, 10 boundary checks and two historical runtime/condition regressions pass. Physical scenarios cover unobstructed forward/reverse/rotation, frontal/angled wall, temporary release, little/no progress, invalid/missing sensing, completion and timeout. Architecture checks verify dependency closure, immutability, isolation and 37 unchanged historical files. Reference condition labels are interface tests, not scientific C1–C5 runs.

Four fresh execution pairs are byte-identical. [Evidence manifest](recovery_temporal_contact_v1_evidence.json) contains hashes, commands, cases/checks, signed physical comparisons, source checkpoint and repository status. Use .venv/Scripts/python.exe -B; system Python lacks Shapely. Development runners require --enable-prototype.

## Freeze and hardware limitations

Ideal body flow/gyro, whole-area occupancy, exact planar attribution/footprint and temporal declarations are simulation-only abstractions. Intended four ToF channels cannot establish whole swept-area/rear clearance or exact contact attribution. Hardware cones, calibration, latency, uncertainty, registration, actual footprint and actuator expiry enforcement remain unresolved. Historical 0.25m fixture radius is not the intended 0.05m physical robot radius.

Gate 1 remains PROVISIONAL. Gate 2 is FROZEN only for declared simulation architecture: spatial/temporal semantics stable, departure local, completion signed, unknowns fail closed, false-safe checks pass, provider substitution needs no Common redesign, reproducibility and isolation pass. No public-interface redesign is required within this model. Unsupported hardware/moving-contact models remain deployment limitations. Extensions require a new contract review.

Gate 3 remains stopped. No Local Encounter/Yield/Retreat, historical integration, WM/EM migration or scientific performance claim follows.

## Files and repository state

This iteration extends sensor_recovery_types/core/guard, local_clearance_provider/sim; adds sensor_recovery_temporal and validate_recovery_temporal_contact; updates lifecycle/spatial/architecture tests, contract/gates and earlier-document supersession notices. It adds temporal/contact evidence and refreshes architecture evidence. Earlier sensor_recovery_sim and physical scenario tests remain present.

Development files are currently untracked. The tracked diff is the preserved pre-existing config/robot_world_runtime.yaml change, 34 insertions and 134 deletions. Full git status --short, changed-file inventory and concise diff are in the manifest. Unrelated pre-existing files remain. No commit/merge/tag or mission tuning.

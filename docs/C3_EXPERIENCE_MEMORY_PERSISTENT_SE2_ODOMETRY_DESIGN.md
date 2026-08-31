# C3 EXPERIENCE MEMORY — PERSISTENT SE(2) ODOMETRY FRAME (FINAL)

**Status: DESIGN ONLY. No behavioral code was written or modified. No C1/C2 file touched. No simulation run.**
**Supersedes:** the heading-only persistence mechanism proposed in [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md) Sections F/K (that document's Sections A-E, on *why* `previous_pose.theta_rad` cannot be used directly, remain correct and are the foundation this document builds on). This document is the **authoritative, final** specification for the C3 cross-cycle route-reference frame — read after the other four C3 documents, all of which now point here for this specific mechanism.

---

## A. Exact current C2 incremental odometry inputs

Traced precisely in `swarm_baseline.py`'s main tick loop (~line 1244-1354):

```python
pose = self._pose(self.env, scout.scout_id)                                    # backend read (see G)
moved = math.hypot(pose.x_m - scout.previous_pose.x_m, pose.y_m - scout.previous_pose.y_m)  # scalar, this-tick linear displacement
turned = abs(_wrap(pose.theta_rad - scout.previous_pose.theta_rad)) > 1e-7
heading_delta = _wrap(pose.theta_rad - scout.previous_pose.theta_rad)           # this-tick rotation
...
wm_operation = scout.working_memory.update_executed_motion(
    moved_m=moved, heading_delta_rad=heading_delta,
    cycle_id=scout.cycle_id,
    record_breadcrumb=scout.phase in {"EXPLORE", "HARVEST"},
)
```

**Exactly two incremental scalars are computed, once per tick, and are the only motion information WM itself ever consumes:** `moved` (a *scalar* linear displacement magnitude for this tick) and `heading_delta` (a rotation this tick). WM's own internal integration (`c2_working_memory.py`, `update_executed_motion`) is a textbook polar/body-frame dead-reckoning step:

```python
self.heading_rad = wrap(self.heading_rad + heading_delta_rad)
self.x_m += moved_m * math.cos(self.heading_rad)
self.y_m += moved_m * math.sin(self.heading_rad)
```

This is precisely the standard differential-drive odometry integration `(v·dt, ω·dt) → (dx, dy, dθ)` — the same equations a real wheel-encoder odometry stack computes every control tick.

## B. Whether these inputs can support persistent x/y/heading integration

**Yes, directly, with no new incremental quantity required.** The same two scalars (`moved`, `heading_delta`) already flow through the tick loop regardless of whether EM is enabled (they are computed unconditionally, before the `working_memory_enabled` gate). A second, EM-private accumulator can consume the *identical* two values, run through the *identical* integration formula WM already uses, and simply never be reset at cycle boundaries. No new sensor read, no new simulator query, and — critically — **no duplication of raw simulator world-pose access inside Experience Memory**: EM never touches `pose`/`env.robot_list[...]._state` itself; it only ever reads `moved`/`heading_delta`, the same pre-computed values already handed to WM.

## C. Final persistent EM odometry state schema

New `ScoutState` fields, allocated/updated **only** when `experience_memory_enabled=True` (mirrors the existing `working_memory: CycleWorkingMemory | None` gating pattern exactly):

```python
em_odom_x_m: float = 0.0
em_odom_y_m: float = 0.0
em_odom_heading_rad: float = 0.0
```

Initialized once, at the Scout's first tick of the run (boot), and updated every subsequent tick alongside (never instead of) WM's own update, using the *same already-computed* `moved`/`heading_delta`:

```python
scout.em_odom_heading_rad = wrap(scout.em_odom_heading_rad + heading_delta)
scout.em_odom_x_m += moved * math.cos(scout.em_odom_heading_rad)
scout.em_odom_y_m += moved * math.sin(scout.em_odom_heading_rad)
```

**Never reset** by `CycleWorkingMemory.reset()`/`start_cycle()` — this accumulator's whole purpose is to be the one thing that survives across cycle boundaries, unlike WM's own per-cycle-reset `x_m/y_m/heading_rad`.

## D. Departure-pose snapshot schema

At every `start_cycle()` moment — proven, in the prior heading audit (Section C there), to occur **only** while the Scout is confirmed within the physical Home/Nest region, without exception — snapshot the persistent accumulator's *current* value into the `ExperienceRecord` being created/updated for that cycle:

```python
departure_em_x_m: float          # scout.em_odom_x_m at this cycle's start_cycle()
departure_em_y_m: float          # scout.em_odom_y_m at this cycle's start_cycle()
departure_em_heading_rad: float  # scout.em_odom_heading_rad at this cycle's start_cycle()
```

This replaces the single `departure_heading_ref_rad` scalar proposed in the (now fully superseded) prior document with a full SE(2) departure pose. **This pose lives entirely in the arbitrary local frame established at Scout boot — it is never a world coordinate**, exactly as the task requires.

## E. Exact SE(2) transform used between learned and current departure frames

Let a stored route waypoint be `P_i = (x_i, y_i)`, expressed (unchanged from all prior documents) in the **learning cycle's own WM-local frame** — i.e., relative to that cycle's departure point, with local heading-zero equal to the Scout's actual heading at that moment.

Let `T_source = (x_s, y_s, θ_s)` = the *learning* cycle's departure-pose snapshot (D), and `T_current = (x_c, y_c, θ_c)` = the *current* (replaying) cycle's own departure-pose snapshot — both expressed in the same persistent EM odometry frame (C), so they are directly comparable.

**Step 1 — express `P_i` in the persistent EM odometry frame** (compose with `T_source`, standard SE(2) forward transform: rotate then translate):

```
P_i_em.x = x_s + x_i·cos(θ_s) − y_i·sin(θ_s)
P_i_em.y = y_s + x_i·sin(θ_s) + y_i·cos(θ_s)
```

**Step 2 — express that same point relative to the current cycle's departure frame** (compose with `T_current⁻¹`, inverse SE(2) transform: translate then rotate by `−θ_c`):

```
dx = P_i_em.x − x_c
dy = P_i_em.y − y_c
P_i_current.x =  dx·cos(θ_c) + dy·sin(θ_c)
P_i_current.y = −dx·sin(θ_c) + dy·cos(θ_c)
```

Equivalently, in one step: `P_i_current = T_current⁻¹ ∘ T_source (P_i)`, with net rotation `Δθ = θ_s − θ_c` and a translation term that only vanishes when `x_s=x_c, y_s=y_c` — **this is the generalization of the previous (superseded) rotate-only design**: that design implicitly assumed `x_s=x_c, y_s=y_c` (departure position exactly repeats every cycle), which the task's own worked example (a 0.25 m departure-position shift) correctly shows is not guaranteed. This transform is computed **once**, at route-selection/replay time (unchanged timing from all prior documents — not per-tick), producing `P_i_current`, a plain `(x, y)` pair directly usable as a movement target in the **current cycle's live WM-comparable frame** (i.e., directly comparable to `memory.x_m, memory.y_m`, exactly as the un-corrected route already was in every prior document's H/I/J sections — no other consuming code changes).

The controller still physically drives toward `P_i_current` tick by tick, through the existing EM-guided-EXPLORE / shortcut / abort machinery (base doc H/I; amendment B-E) — **no teleportation, no global planner**, exactly as previously approved and unchanged here.

## F. Experience route representation

Unchanged in shape from all prior documents: `route: list[(x_m, y_m)]`, cycle-relative WM breadcrumbs in the learning cycle's own local frame. **Extended** with the three new departure-pose scalars (D) stored alongside the route in the same `ExperienceRecord`, so the route can always be related back to the persistent EM odometry frame at replay time (E). No simulator world coordinate is stored anywhere in the record — every stored number is either a WM-local breadcrumb (already-approved category) or a persistent-EM-odometry-frame scalar (C/D, itself built only from `moved`/`heading_delta`, per A/B).

## G. Confirmation: no absolute simulator pose enters EM behavior

**Confirmed by construction.** EM's own code (the accumulator update in C, the snapshot in D, the transform in E) never reads `pose`, `previous_pose`, or `env.robot_list[...]._state` — it reads only `moved` and `heading_delta`, the two pre-computed scalars already handed to WM's `update_executed_motion` regardless of EM. **One honest caveat, stated plainly and not hidden:** in the *current* implementation, `moved`/`heading_delta` are themselves computed (once, in the shared main loop, for WM's benefit as much as EM's) by differencing two consecutive raw simulator ground-truth poses (Section A) — this is a **simulation-fidelity abstraction already accepted for WM** in the base design, not a new privileged read introduced by EM. EM adds no *new* dependency on `pose`; it consumes exactly the same already-computed, already-WM-trusted incremental values. This distinction — *where the simulation's incremental-odometry proxy itself is sourced* vs. *what EM's own code is allowed to read* — is the one this document keeps explicit rather than blurring.

## H. Real-hardware equivalent signal source

Standard differential-drive wheel-encoder odometry: each control tick, `moved_m ≈ ((v_left + v_right) / 2) · dt` (mean wheel linear velocity integrated over the tick) and `heading_delta_rad ≈ ((v_right − v_left) / wheel_base) · dt` (differential wheel velocity integrated over the tick), or the rotational term substituted with a gyroscope's own angular-rate integration if the real hardware design includes one. This is the textbook equations any differential-drive mobile robot with wheel encoders already computes — no compass, no GPS, no SLAM, no external reference of any kind.

## I. Drift limitations (stated explicitly, not hidden)

- **In the current simulation, this accumulator is numerically drift-free**, because `moved`/`heading_delta` are themselves exact simulator ground-truth deltas (A/G) — there is no injected sensor noise anywhere in `swarm_baseline.py`'s pose pipeline for the research-mode runner. This must be described as an **idealized odometry abstraction** (per the task's own required framing), not as evidence of achievable real-world localization accuracy.
- **On real hardware, BOTH translation and rotation accumulate real drift** — this document corrects the *scope* of the drift caveat versus the immediately-prior (heading-only) document, which flagged only rotational drift. Differential-drive dead-reckoning is well known to accumulate **wheel-slip error, encoder quantization error, and both translational and rotational drift**, typically growing with total distance travelled and total rotation accumulated since the last external correction — and this design has **no** external correction mechanism (no landmark, no map, no loop closure) by definition (J).
- **No concrete drift-rate figure can be given yet** — it depends on real encoder/wheel hardware not yet built or characterized. The design choice that matters now is architectural: because the accumulator is a plain running sum with no assumed accuracy bound, a future iteration can add a calibrated "staleness" cutoff (discount or stop trusting a stored departure pose once real measured drift since it was recorded exceeds some bound) without changing this design's structure — only its parameters, once real hardware data exists. This refinement remains **explicitly deferred**, consistent with this project's stated minimalism preference (same treatment as confidence-aging in the base document, Section M there).

## J. Why this remains dead reckoning rather than SLAM/global mapping

The persistent EM odometry frame is:
- **Arbitrary** — its origin/heading-zero is simply "wherever the Scout happened to be, facing whichever direction, at the moment its very first tick ran" — not tied to any true world coordinate, compass bearing, or surveyed reference point.
- **Local to one Scout** — `em_odom_x_m/y_m/heading_rad` are per-`ScoutState` fields; Scout 0 has no access to Scout 1's or Scout 2's accumulator (unchanged, consistent with the base document's no-Exchange isolation).
- **Initialized once at boot**, never re-synchronized against any external reference for the rest of the run.
- **Purely dead-reckoned** — a running sum of self-measured increments, with no correction step of any kind.
- **Not globally corrected** — there is no loop-closure detection, no landmark re-observation logic, no drift-correction mechanism anywhere in this design.
- **Not shared** — never transmitted between Scouts (no Exchange in C3), never written to any shared/runner-level state.
- **Not a map** — it stores no obstacle geometry, no occupancy grid, no graph of visited places; it is a single running pose estimate, nothing else.

**The Scout does not know, and this design gives it no way to ever learn:** true world x/y, global north/compass heading, global Nest coordinates, or exact Resource world position. It only ever knows "how has my own pose changed since I started moving," exactly as a real robot with only wheel encoders would. **This is the definitional difference from SLAM:** SLAM builds and maintains a map and corrects its own pose *against* that map (or against re-observed landmarks); this design builds nothing and corrects against nothing — it only integrates and, when real drift eventually matters, gracefully degrades (I), never silently "snaps" to a corrected truth the way a SLAM system's loop closure would.

## K. Confirmation C1/C2 remain untouched

- `em_odom_x_m/y_m/heading_rad` and the `ExperienceRecord` departure-pose fields are **new, EM-private state**, allocated/updated only behind the same `experience_memory_enabled` gate already used throughout the C3 design.
- WM's own `x_m/y_m/heading_rad` (`c2_working_memory.py`) are **completely unmodified** — still reset every cycle exactly as today; C2's `_return_command`/RETURN_HOME path continues to read *only* the live, current-cycle WM object, never the persistent EM accumulator or any transformed route.
- The persistent accumulator's update (C) reads `moved`/`heading_delta` — values **already computed unconditionally** in the shared tick loop today, before any WM/EM gate — so adding a second consumer of those same two numbers changes nothing about what C1 or C2 compute or when.
- **C2 → C3 remains Experience Memory ON only.**

## L. Exact implementation files that will be required next

Extends (does not replace) the file list in the base document (Section R) and the prior heading audit:
- `src/swarm_simulate/swarm_baseline.py` — add `ScoutState.em_odom_x_m/y_m/heading_rad` (C); add the accumulator update alongside the existing `heading_delta`/`moved` computation (~line 1345-1354), gated on `experience_memory_enabled`; add the departure-pose snapshot (D) at both `start_cycle()` call sites (~line 1157-1158 and ~1472).
- `src/swarm_simulate/c3_experience_memory.py` (new, per base doc R) — `ExperienceRecord` schema extended with the three departure-pose fields (F); the SE(2) transform function (E) as a small, pure, unit-testable helper (`transform_route(route, source_pose, current_pose) -> list[(x,y)]`), taking only plain floats/tuples — no `ScoutState`, no simulator object, no environment dependency, mirroring `c2_working_memory.py`'s own "no environment/sensor dependency" module discipline.
- No other file from the base document's file list (R) changes as a result of this correction.

## M. Corrections required in previous C3 documents

- **`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`, Sections F, H, K:** the recommended mechanism there (heading-only persistence, `em_persistent_heading_rad`, rotate-only replay) is **superseded in scope** by this document — position must also persist and be corrected (this document's A-E), not just heading. That document's Sections A-D (tracing why `previous_pose.theta_rad` is invalid as a direct source) remain fully correct and are unaffected.
- **`C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md`, Section C** ("How route replay is re-anchored at the Nest each cycle"): its claim that "position translation is implicitly handled by the new local origin" (i.e., that position never needs explicit correction because it's bounded by the Home-region radius) is **narrowed, not simply confirmed** — that bound is real and small, but the task's own worked example correctly shows it is not automatically zero, so it must be explicitly corrected (E), not merely tolerated as noise. This document's Section E replaces the "rotate-only" transform with the full SE(2) transform.
- **`C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md`, "J-bis" wording:** the corrected insertion text (superseding both the original and the heading-audit's Section K version) is:

  > **J-bis. Cross-cycle frame re-anchoring (final; see `C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md` for full derivation).** Each `ExperienceRecord` additionally stores a departure pose `(departure_em_x_m, departure_em_y_m, departure_em_heading_rad)`, snapshotted from a Scout-private, never-cycle-reset persistent odometry accumulator (`em_odom_x_m/y_m/heading_rad`) at the instant the recording cycle's `start_cycle()` fired. That accumulator integrates the same `moved`/`heading_delta` scalars WM already consumes every tick, just without WM's own per-cycle reset. When a record is selected for replay, compute the full SE(2) transform between the stored departure pose and the current cycle's own departure-pose snapshot (`T_current⁻¹ ∘ T_source`) and apply it once to every stored waypoint before use as a movement target. This corrects both rotation and translation between cycles — earlier drafts of this document corrected rotation only, which the Home-region containment bound does not make exactly zero. This transform has no effect on WM itself, on loop pruning, on the shortcut mechanism, or on RETURN_HOME.
- **`C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md`:** no direct edit required (it never specified the transform mechanism itself); its header pointer should be updated to name this document as the final authority (done below).

---

**C3 PERSISTENT SE2 ODOMETRY DESIGN: COMPLETE — READY FOR IMPLEMENTATION APPROVAL**

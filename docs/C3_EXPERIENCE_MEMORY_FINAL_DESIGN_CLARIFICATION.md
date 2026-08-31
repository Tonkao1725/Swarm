# C3 EXPERIENCE MEMORY — FINAL DESIGN CLARIFICATION

**Status: DESIGN ONLY. No behavioral code was written or modified. No C1/C2 file touched. No simulation run.**
**Amends/clarifies:** [`C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md`](C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md) and [`C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md`](C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md) — read those first. This document locks two architectural details neither prior document made fully explicit.

> **CORRECTED, then further extended.** [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md): Sections B, E, and the "J-bis" wording below proposed sourcing `departure_heading_ref_rad` from `scout.previous_pose.theta_rad`, which was subsequently traced to IR-SIM's own simulator ground-truth backend state (`env.robot_list[scout_id]._state`) — **not reproducible by the planned real robot's sensor set**. That audit's own recommended fix (heading-only persistence) was then itself extended to a **full SE(2) (position + heading) persistent frame** by [`C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md`](C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md), which is now the **final, authoritative** document for this mechanism. **The paragraphs below are retained for record only.**

---

## A. Current C2 breadcrumb coordinate frame (re-audited precisely)

From `c2_working_memory.py`, verified line-by-line:

- `start_cycle(cycle_id)` sets `self.x_m = self.y_m = self.heading_rad = 0.0` and stores a single origin `WMEntry(cycle_id, 0.0, 0.0)`. **This zero point is defined as "wherever the Scout physically is, facing whatever direction it is physically facing, at the exact instant `start_cycle()` is called"** — not any fixed simulation-world point or bearing.
- `update_executed_motion(moved_m, heading_delta_rad, ...)` integrates: `heading_rad = wrap(heading_rad + heading_delta_rad)`, then `x_m += moved_m*cos(heading_rad)`, `y_m += moved_m*sin(heading_rad)`. Pure dead-reckoning, driven entirely by per-tick deltas the caller supplies.
- `heading_delta_rad` itself is computed once per tick in `swarm_baseline.py` (~line 1347): `heading_delta = wrap(pose.theta_rad - scout.previous_pose.theta_rad)` — i.e., WM's heading is itself already built from a **difference** of two successive pose reads, never an absolute value. `scout.previous_pose` (`ScoutState.previous_pose`) is **not reset by WM's cycle boundary** — it persists continuously for the Scout's entire run, independent of `start_cycle()`/`reset()`.

**Conclusion: WM's frame is already a per-cycle-reset LOCAL frame, anchored at the Scout's own departure pose (position AND heading) for that specific cycle.** This is exactly the "Nest departure frame" concept the task describes — but it is re-established **independently, from scratch, every cycle**, with no relationship maintained between one cycle's frame and the next. That is fine for C2 (WM is only ever read within the same cycle it was written), but it is precisely the gap that matters for EM, which by definition reads a route written in a *different, earlier* cycle's frame.

## B. Proposed C3 Experience coordinate frame

> **⚠ SOURCE CORRECTED — see [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md) Section F/K.** `scout.previous_pose.theta_rad` (used below) was traced to IR-SIM's simulator ground-truth backend state and is **not** reproducible by the planned real robot. The *shape* of this section (one stored scalar, rotate-not-translate at replay) is still correct; only the source of the scalar changes to a new EM-private, continuously-integrated `em_persistent_heading_rad` accumulator. Read as historical record only.

**Each stored `ExperienceRecord.route` remains expressed in the local frame of the cycle in which it was learned (unchanged from the existing design docs) — but the record additionally stores one new scalar: `departure_heading_ref_rad`, a snapshot of `scout.previous_pose.theta_rad` taken at the exact moment that cycle's `start_cycle()` fired.** *(superseded — see warning above)*

At **replay time** in a later cycle `k`, the EM layer computes:

```
heading_offset_rad = wrap(scout.previous_pose.theta_rad_at_cycle_k_start - stored.departure_heading_ref_rad)
```
*(superseded — the corrected formula substitutes `em_persistent_heading_rad` snapshots for both terms; see the heading audit document Section F/K)*

(the *current* cycle's own `departure_heading_ref_rad`, captured at cycle `k`'s own `start_cycle()`, minus the *stored* one), and **rotates every stored waypoint by `heading_offset_rad`** before treating it as a target in the current cycle's frame — **position is not translated**, only rotated (justification in D). This is a single, one-time transform applied once when a route is selected for replay (base doc Section G/H) — not a per-tick recomputation, and not a change to how WM itself stores or reads its own entries.

## C. How route replay is re-anchored at the Nest each cycle

Re-anchoring is **implicit in when `start_cycle()` is called**, not in any new coordinate machinery. Traced precisely in `swarm_baseline.py`:
- The **very first** `start_cycle()` (cycle 1, t=0) fires at line ~1157-1158, **immediately after** `scout.boot_home_confirmed = True` is set (line 1150) — which itself only happens after the canonical Home predicate (physical Home-region containment **and** RSSI) has already passed; the code raises `INVALID_INITIAL_HOME_STATE` above that point otherwise.
- **Every subsequent** `start_cycle()` (line ~1472) fires immediately after a `DELIVER`, which is only reachable after `NEST_REACHED`, which uses the **same** canonical Home predicate (`_environment_nest_reached` → `_environment_home_confirmed`).

**Therefore: every `start_cycle()` call in the entire codebase, without exception, occurs at a moment when the Scout is provably inside the physical Home/Nest region.** This is the re-anchoring mechanism — not a new one to build, but an existing invariant to *rely on*. It bounds the **position** offset between any two cycles' departure points to at most the Home/Nest region's own diameter (`2 * self.home_region_radius_m`, an existing, small, fixed physical constant already used by the Home-confirmation logic itself). It does **not** bound the **heading** offset at all — nothing in the codebase requires the Scout to face any particular direction while inside the Home region — which is exactly why B proposes correcting heading but not position.

## D. Why no global/world coordinates are required

- The position bound in C comes from an **already-existing, already-validated physical containment check** (Home-region radius), not from reading any coordinate. EM never needs to know *where* the Home region is in world terms — it only relies on the fact (already guaranteed by existing, unmodified C1/C2-shared code) that consecutive departure points are physically close to each other.
- The heading correction in B uses only a **difference of two of the Scout's own successive pose self-observations** (`scout.previous_pose.theta_rad` at two different times). A difference of two same-source readings is frame-invariant: it equals the true physical rotation the Scout underwent between those two moments, **regardless of what absolute convention `theta_rad`'s zero-point represents internally** — the controller never reads or stores that absolute value anywhere, only the delta. This is the exact same principle already accepted for WM's own `heading_delta_rad` (itself already a difference of two `theta_rad` reads, one tick apart) in the currently-frozen C2 design — this amendment only widens the time gap between the two reads (one whole cycle apart, instead of one tick apart), it does not introduce a new *category* of information.
- No `EnergyEndpoint`/Nest world coordinate, no map, and no simulator-side alignment/registration step is read or computed anywhere in this transform.

## E. Sim-to-Real odometry implications

> **⚠ CORRECTED:** this bullet asserted `scout.previous_pose.theta_rad`'s role would be "filled on real hardware by the robot's own persistent yaw estimate" without disclosing that, as proposed here, it was sampled as two isolated *simulator ground-truth* readings, not itself a persistent accumulator — real hardware has no such absolute value to sample at all. See [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md) Sections C/G/H for the corrected mechanism (a genuine, never-reset, continuously-integrated accumulator) and an honest drift discussion.

- The heading correction (B) requires only a **continuously-running heading integrator that is never artificially reset** — exactly what a real robot's gyro or wheel-differential odometry already provides natively. No new sensor class is needed; `scout.previous_pose.theta_rad`'s role here is filled on real hardware by the robot's own persistent yaw estimate. *(superseded — see warning above)*
- **Position is deliberately never carried across cycles this way** — this is the key drift-limiting property the task asked about. Real-hardware position dead-reckoning accumulates unbounded error over a long run; by never trusting a cross-cycle *position* delta (only ever a heading delta, and only ever resetting position to a fresh local zero at each Home-confirmed departure), the design's worst-case position error per EM replay is capped at the Home-region containment radius — a small, fixed, already-budgeted physical tolerance — **not** a function of how long the run has been going or how many cycles have elapsed. This is materially better long-run drift behavior than if the design had instead tried to maintain one single unbroken whole-run position estimate.
- **Known simplification (flagged, not hidden):** in the current simulation, `scout.previous_pose` is effectively noiseless dead-reckoning (no imperfection/drift model is layered onto the heading integration itself, distinct from the separately-modeled `imperfection_model.py` effects elsewhere in the stack). A real gyro/encoder accumulates heading error over a full cycle's duration too. This is not a *new* gap introduced by this amendment — WM's own existing `heading_rad` already carries the identical idealization within a single cycle — but it is worth recording explicitly (consistent with this project's existing `known_limitations` documentation convention, e.g. in `config/c1_c2_research_freeze_manifest.json`) as a calibration item for future real-hardware work, not something this design claims to have solved.

## F. Exact meaning of `_forward_body_clearance_safe`

Re-read verbatim from `swarm_baseline.py` (~line 672-690):

```python
def _forward_body_clearance_safe(self, snapshot, sensor) -> bool:
    if snapshot.front_m <= self.safe_front_m:
        return False
    corner_clearance = self.turn_side_clearance_m + (self.linear_speed_mps * self.env.step_time)
    for offset in (-math.pi/4.0, math.pi/4.0):
        ray, _, inside, valid = sensor.ray_distance(offset)
        if inside and valid and ray <= corner_clearance:
            return False
    return True
```

Its own docstring is explicit: *"This is a current sensor gate only: it retains neither an obstacle location nor a past choice."* It checks exactly three fresh ToF rays (front + two ±45° corner rays) against thresholds sized for **one single tick's worth of forward travel** (`linear_speed_mps * step_time`). **It certifies nothing beyond the immediate next tick's forward step.** It is re-evaluated from scratch on every call, every tick, unconditionally — it has no memory of having been called before and no knowledge of geometry beyond the current sensor snapshot's momentary range.

## G. Confirmation: shortcut safety is evaluated continuously, not globally

**Confirmed — this is exactly how the design already works, and no part of the two prior documents claims otherwise, but the exact sequence is stated explicitly here to remove any ambiguity:**

1. A bounded-lookahead candidate waypoint `route[k+m]` is *chosen* (amendment doc B/C) — this is a one-time target *selection*, not a safety certification.
2. The Scout begins physically moving toward it, one tick at a time, exactly like any other commanded movement in this controller.
3. **`_forward_body_clearance_safe` (and the existing side-clearance checks) run every single control tick, unconditionally**, exactly as they already do for every other movement branch (EXPLORE, plain WM retrace, etc.) — choosing a farther shortcut target changes *which heading* the Scout aims for, it does **not** reduce, skip, or batch the number of safety evaluations performed en route.
4. Movement continues only while each successive tick's fresh check passes.
5. If a tick's check fails and the bounded stuck-tick/retry budget (amendment doc E) is exhausted, the shortcut aborts — `EXPERIENCE_SHORTCUT_ABORT` — falling back to the plain next-waypoint EM replay, exactly as already specified.
6. At no point is any simulator geometry, global line-of-sight query, or raycast against `robot_world.yaml`'s true wall layout consulted to "pre-approve" the shortcut. The Scout genuinely does not know whether `route[k+m]` is reachable until it has tried, tick by tick, to get there — **a shortcut can genuinely fail**, exactly as the task requires.

## H. Whether any part of the existing design documents needs correction

**Yes, one precision gap — not a design error, a documentation-completeness gap:**

Neither `C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md` nor the route-improvement amendment ever explicitly states how a stored route's coordinates, written in one cycle's local frame, are to be reconciled with a different, later cycle's local frame before being used as a movement target. The documents were correct about *what* frame WM breadcrumbs use *within* a cycle (base doc D/J), but silent on the *cross-cycle* frame-reconciliation step — which only becomes a live question once a route is actually replayed in a cycle other than the one that recorded it (i.e., exactly the situation the base design's own Section H already describes, just without spelling out this transform). This clarification document supplies the missing piece; no previously-stated mechanism (loop pruning, shortcut bounded-lookahead, best-route replacement, confidence rules) needs to change as a result — this transform is applied once, at route-selection time, before any of those mechanisms run, and is invisible to all of them (they continue to operate on already-current-frame coordinates exactly as already documented).

## I. Exact design wording to add to the C3 documents

> **⚠ SUPERSEDED — do not insert the paragraph below as originally worded.** See [`C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md`](C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md) Section K for the corrected J-bis wording that should actually be inserted into `C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md`. The paragraph below is retained only to show what was corrected and why (its `scout.previous_pose.theta_rad` source is invalid — Sections A-D of the heading audit).

> **J-bis. Cross-cycle frame re-anchoring** *(historical, superseded — do not implement as worded)*. Each `ExperienceRecord` additionally stores `departure_heading_ref_rad: float`, a snapshot of `scout.previous_pose.theta_rad` taken at the instant the recording cycle's `start_cycle()` fired. When a record is selected for replay (base doc Section G), before any waypoint is used as a movement target, compute `heading_offset_rad = wrap(current_departure_heading_ref_rad − stored.departure_heading_ref_rad)` and rotate every stored waypoint by this offset. Position is **not** translated (only rotated) — the residual position offset between any two cycles' departure points is already bounded by the existing Home/Nest physical-containment radius (`self.home_region_radius_m`), since every `start_cycle()` call, by construction, only ever fires while the Scout is confirmed within that region. This transform is applied once, at selection time; it has no effect on WM itself, on loop pruning, on the shortcut mechanism, or on RETURN_HOME, all of which continue to operate purely on already-current-cycle-frame coordinates exactly as already specified.

## Confirmation

C2 → C3 remains EM-ON-only. **The specific source proposed in this document for the heading-reference scalar (`scout.previous_pose.theta_rad`) was subsequently found, in the follow-up heading audit, to be simulator ground truth and not real-robot-reproducible — see `C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md` for the corrected source (a new, EM-private, continuously-integrated accumulator) and the authoritative final specification.** The surrounding architecture described in this document (one stored scalar per cycle, rotate-not-translate at replay, position bounded by Home-region containment, no global coordinates) remains valid and is carried forward unchanged in the correction. No behavioral code was written for this task.

---

**C3 EXPERIENCE MEMORY FINAL DESIGN CLARIFICATION: COMPLETE — WAITING FOR IMPLEMENTATION APPROVAL**

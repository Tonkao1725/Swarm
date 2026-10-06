"""Pure local-cell coverage assessment; no simulator or navigation access."""
import math
from sensor_recovery_types import CellObservation, ClearanceAssessment, ClearanceVerdict
from sensor_recovery_temporal import temporal_authorized


class LocalGridClearanceProvider:
    def __init__(self, footprint_radius_m=.25, *, vertices=(), footprint_id="CIRCULAR_FOOTPRINT_V1"):
        if not math.isfinite(footprint_radius_m) or footprint_radius_m <= 0:
            raise ValueError("A positive configured footprint circumradius is required")
        self.radius = footprint_radius_m
        self.margin = .020
        self.vertices = tuple(vertices)
        self.footprint_id = footprint_id
        if self.vertices and (len(self.vertices) < 3 or any(
                not (math.isfinite(x) and math.isfinite(y)) for x,y in self.vertices)):
            raise ValueError("Invalid configured polygon footprint")
        if any(math.hypot(x, y) > self.radius for x, y in self.vertices):
            raise ValueError("Footprint exceeds configured circumradius")

    @staticmethod
    def _extrema(a, b, c, lo, hi):
        angles = [lo, hi]
        base = math.atan2(b, a)
        for k in range(-3, 4):
            candidate = base + k * math.pi
            if lo <= candidate <= hi:
                angles.append(candidate)
        return max(a * math.cos(t) + b * math.sin(t) + c for t in angles)

    def _departure(self, contact, command, dt_s, sequence, uncertainty):
        if not (contact.attribution_valid is True and contact.sequence == sequence
                and contact.residual_grid.sequence == sequence and contact.planes
                and contact.geometry_uncertainty_m == 0 and uncertainty == 0):
            return "UNKNOWN"
        v, w = command.linear_mps, command.angular_radps
        classifications = []
        for plane in contact.planes:
            nx, ny, d, px, py = plane.normal_x, plane.normal_y, plane.offset_m, plane.point_x_m, plane.point_y_m
            if not (plane.valid is True and all(math.isfinite(z) for z in (nx, ny, d, px, py, plane.tangent_extent_m))
                    and abs(math.hypot(nx, ny) - 1) <= 1e-9
                    and abs(nx * px + ny * py - d) <= 1e-9):
                return "UNKNOWN"
            support = max(nx*x + ny*y for x,y in self.vertices) if self.vertices else self.radius
            if support > d + 1e-9:
                return "UNKNOWN"
            if not self.vertices and math.hypot(px-nx*d, py-ny*d) > 1e-9:
                return "UNKNOWN"
            velocity = nx * v + w * (-nx * py + ny * px)
            if plane.tangent_extent_m < self.radius + abs(v) * dt_s + self.margin + abs(-ny*px + nx*py):
                if velocity > 1e-9: return "INTO"
                if velocity >= -1e-9: return "TANGENTIAL"
                return "UNKNOWN"
            if not self.vertices:
                if w == 0:
                    maximum, endpoint = support + max(0., nx*v*dt_s), support + nx*v*dt_s
                else:
                    a,b,c = -ny*v/w,nx*v/w,ny*v/w+support
                    maximum = self._extrema(a,b,c,min(0.,w*dt_s),max(0.,w*dt_s))
                    endpoint = a*math.cos(w*dt_s)+b*math.sin(w*dt_s)+c
            else:
                maximum, endpoint = -math.inf, -math.inf
                for x, y in self.vertices:
                    initial = nx*x + ny*y
                    if w == 0:
                        point_max = initial + max(0., nx*v*dt_s)
                        end = initial + nx*v*dt_s
                    else:
                        a, b, c = initial - ny*v/w, -nx*y + ny*x + nx*v/w, ny*v/w
                        point_max = self._extrema(a,b,c,min(0.,w*dt_s),max(0.,w*dt_s))
                        end = a*math.cos(w*dt_s)+b*math.sin(w*dt_s)+c
                    maximum, endpoint = max(maximum, point_max), max(endpoint, end)
            if maximum + self.margin + uncertainty <= d - 1e-9:
                classifications.append("SEPARATED")
                continue
            if velocity > 1e-9: return "INTO"
            if velocity >= -1e-9: return "TANGENTIAL"
            if maximum > support + 1e-9 or endpoint >= support - 1e-9:
                return "INTO"
            classifications.append("AWAY")
        return "AWAY" if "AWAY" in classifications else "SEPARATED"

    def assess(self, grid, command, dt_s, *, temporal=None, contact=None):
        departure = "NONE"
        uncertainty = (temporal.uncertainty_m if temporal is not None
                       and type(temporal.uncertainty_m) in (int, float)
                       and math.isfinite(temporal.uncertainty_m) else 0.)
        def result(verdict, required=0, free=0, occupied=0, unknown=0):
            return ClearanceAssessment(grid.sequence, command, dt_s, self.radius, self.margin,
                                       required, free, occupied, unknown, verdict, temporal=temporal,
                                       contact_departure=departure, footprint_id=self.footprint_id)
        if not (grid.valid is True and grid.model == "LOCAL_AREA_OCCUPANCY_V1"
                and type(grid.sequence) is int and grid.sequence >= 0
                and type(grid.width) is int and type(grid.height) is int
                and 0 < grid.width <= 1000 and 0 < grid.height <= 1000
                and type(grid.cells) is tuple and len(grid.cells) == grid.width * grid.height
                and all(isinstance(c, CellObservation) for c in grid.cells)
                and all(math.isfinite(v) for v in (grid.origin_x_m, grid.origin_y_m,
                        grid.cell_size_m, dt_s, command.linear_mps, command.angular_radps))
                and .001 <= grid.cell_size_m <= .1 and 0 < dt_s <= 1
                and abs(command.linear_mps) <= .22 and abs(command.angular_radps) <= .90):
            return result(ClearanceVerdict.INVALID)
        if temporal is not None:
            preliminary = result(ClearanceVerdict.UNKNOWN)
            timing_valid = temporal_authorized(preliminary, temporal.assessed_at_s)
            static = (timing_valid and grid.static_scene_declared is True and temporal.source_model == "STATIC_FIXTURE_V1"
                      and temporal.max_obstacle_speed_mps == 0 and type(grid.static_valid_until_s) in (int,float)
                      and math.isfinite(grid.static_valid_until_s) and temporal.valid_until_s <= grid.static_valid_until_s)
            moving = (timing_valid and temporal.source_model == "LOCAL_BOUNDED_MOTION_V1"
                      and type(grid.max_obstacle_speed_mps) in (int,float) and math.isfinite(grid.max_obstacle_speed_mps)
                      and 0 <= grid.max_obstacle_speed_mps <= temporal.max_obstacle_speed_mps <= 1.
                      and type(grid.motion_model_valid_until_s) in (int,float) and math.isfinite(grid.motion_model_valid_until_s)
                      and temporal.valid_until_s <= grid.motion_model_valid_until_s)
            if not (grid.captured_at_s == temporal.captured_at_s
                    and timing_valid and (static or moving)):
                temporal = None
                uncertainty = 0.
        if contact is not None:
            ordinary = self.assess(grid, command, dt_s, temporal=temporal)
            # Actual contact planes override an inconsistent all-free raw frame.
            if ordinary.verdict == ClearanceVerdict.SAFE and all(
                    p.offset_m > self.radius + self.margin + uncertainty for p in contact.planes):
                return ordinary
            departure = self._departure(contact, command, dt_s, grid.sequence, uncertainty)
            if temporal is not None and temporal.max_obstacle_speed_mps != 0:
                departure = "UNKNOWN"  # No stationarity certificate for moving contact surfaces.
            if departure not in {"AWAY", "SEPARATED"}:
                return result(ClearanceVerdict.UNKNOWN if departure == "UNKNOWN" else ClearanceVerdict.OCCUPIED)
            grid = contact.residual_grid
            # Reuse the same packet validation/coverage rules on measured residual occupancy.
            residual = self.assess(grid, command, dt_s, temporal=temporal)
            from dataclasses import replace
            return replace(residual, contact_departure=departure)
        # Protect every possible start up to the certificate deadline. Local cells
        # must cover obstacle reachability, including ingress from outside sensing.
        motion_reserve = (temporal.max_obstacle_speed_mps * (temporal.valid_until_s-temporal.captured_at_s)
                          if temporal is not None else 0.)
        expansion = self.radius + self.margin + uncertainty + motion_reserve
        x0 = min(0., command.linear_mps * dt_s) - expansion
        x1 = max(0., command.linear_mps * dt_s) + expansion
        side = abs(command.linear_mps * command.angular_radps) * dt_s * dt_s / 2
        y0, y1 = -expansion - side, expansion + side
        # Include both neighboring cells on touching boundaries, with numerical padding.
        size = grid.cell_size_m
        if not all(math.isfinite(q) for q in ((x0-grid.origin_x_m)/size,(x1-grid.origin_x_m)/size,
                                            (y0-grid.origin_y_m)/size,(y1-grid.origin_y_m)/size)):
            return result(ClearanceVerdict.INVALID)
        ix0 = math.floor((x0 - grid.origin_x_m) / size - 1e-9)
        ix1 = math.floor((x1 - grid.origin_x_m) / size + 1e-9)
        iy0 = math.floor((y0 - grid.origin_y_m) / size - 1e-9)
        iy1 = math.floor((y1 - grid.origin_y_m) / size + 1e-9)
        required = (ix1 - ix0 + 1) * (iy1 - iy0 + 1)
        counts = {cell: 0 for cell in CellObservation}
        # Iterate only existing grid cells; missing area remains unknown.
        present = 0
        for y in range(max(0, iy0), min(grid.height - 1, iy1) + 1):
            for x in range(max(0, ix0), min(grid.width - 1, ix1) + 1):
                counts[grid.cells[y * grid.width + x]] += 1
                present += 1
        free, occupied = counts[CellObservation.FREE], counts[CellObservation.OCCUPIED]
        unknown = counts[CellObservation.UNKNOWN] + required - present
        verdict = (ClearanceVerdict.OCCUPIED if occupied else
                   ClearanceVerdict.UNKNOWN if unknown else ClearanceVerdict.SAFE)
        return result(verdict, required, free, occupied, unknown)

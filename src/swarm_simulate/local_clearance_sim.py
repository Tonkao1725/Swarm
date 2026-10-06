"""Category C ideal area-occupancy raw sensor; explicitly NOT intended hardware."""
import math
from shapely.geometry import box
from shapely.affinity import translate, rotate
from shapely.ops import unary_union
from sensor_recovery_types import CellObservation, LocalCoverageGrid, LocalContactPlane, LocalContactCoverage


class PrototypeLocalAreaOccupancySensorV1:
    def synthesize_local(self, local_geometries, sequence, unknown_indices=(), valid=True,
                         *, static_scene_declared=False, captured_at_s=None, static_valid_until_s=None):
        # A bounded instantaneous measurement, no retained map or command input.
        width, size, origin = 120, .01, -.6
        obstacles = unary_union(local_geometries)
        unknown = set(unknown_indices)
        cells = []
        for y in range(width):
            for x in range(width):
                index = y * width + x
                cell = box(origin + x * size, origin + y * size,
                           origin + (x + 1) * size, origin + (y + 1) * size)
                cells.append(CellObservation.UNKNOWN if index in unknown else
                             CellObservation.OCCUPIED if obstacles.intersects(cell) else CellObservation.FREE)
        return LocalCoverageGrid(sequence, origin, origin, size, width, width, tuple(cells), valid,
                                 static_scene_declared=static_scene_declared, captured_at_s=captured_at_s,
                                 static_valid_until_s=static_valid_until_s)

    def read(self, env, robot_id, sequence, *, static_scene_declared=False,
             captured_at_s=None, static_valid_until_s=None):
        robot = env.robot_list[robot_id]
        x, y, heading = (float(v) for v in robot._state.reshape(-1)[:3])
        local = [rotate(translate(obj.geometry, -x, -y), -heading * 180 / math.pi,
                        origin=(0., 0.)) for obj in env.objects if obj is not robot]
        return self.synthesize_local(local, sequence, static_scene_declared=static_scene_declared,
                                     captured_at_s=captured_at_s, static_valid_until_s=static_valid_until_s)


class PrototypeLocalPlanarContactSensorV1:
    """Category C exact local planar surface/contact attribution, not installed hardware."""
    def read_fixture(self, local_segments, other_local_geometry, sequence, *, vertices=(), radius=.25,
                     captured_at_s=None, static_valid_until_s=None):
        from shapely.geometry import Point
        planes = []
        valid = bool(local_segments)
        for segment in local_segments:
            closest = segment.interpolate(segment.project(Point(0., 0.)))
            distance = closest.distance(Point(0., 0.))
            if distance <= 0 or segment.geom_type != "LineString" or len(segment.coords) != 2:
                valid = False
                continue
            nx, ny = closest.x / distance, closest.y / distance
            if vertices:
                px, py = max(vertices, key=lambda q: nx*q[0] + ny*q[1])
                support = nx*px + ny*py
            else:
                px, py, support = nx*radius, ny*radius, radius
            px,py = px+nx*(distance-support),py+ny*(distance-support)
            extent = min(Point(px, py).distance(Point(*p)) for p in segment.coords)
            valid = valid and support <= distance+1e-9 and segment.distance(Point(px, py)) <= 1e-9
            planes.append(LocalContactPlane(nx, ny, distance, px, py, extent))
        residual = PrototypeLocalAreaOccupancySensorV1().synthesize_local(
            other_local_geometry, sequence, static_scene_declared=True,
            captured_at_s=captured_at_s, static_valid_until_s=static_valid_until_s)
        return LocalContactCoverage(sequence, residual, tuple(planes), valid)

    def read(self, env, robot_id, sequence, *, radius=.25, captured_at_s=None, static_valid_until_s=None):
        """Ideal bounded local plane segmentation. Never exposes world pose."""
        from shapely.geometry import Point, LineString
        robot=env.robot_list[robot_id]
        x,y,h=(float(v) for v in robot._state.reshape(-1)[:3])
        surfaces,others=[],[]
        window=box(-.6,-.6,.6,.6)
        for obj in env.objects:
            if obj is robot: continue
            local=rotate(translate(obj.geometry,-x,-y),-h*180/math.pi,origin=(0.,0.)).intersection(window)
            if local.is_empty: continue
            if local.geom_type != "Polygon":
                others.append(local);continue
            coords=list(local.exterior.coords)
            edges=[LineString([a,b]) for a,b in zip(coords,coords[1:])]
            face=min(edges,key=lambda e:e.distance(Point(0.,0.)))
            foot=face.interpolate(face.project(Point(0.,0.)))
            d=foot.distance(Point(0.,0.))
            if d >= radius-1e-9 and d>0 and all((foot.x*a+foot.y*b)/d >= d-1e-9 for a,b in coords):
                surfaces.append(face)
            else: others.append(local)
        return self.read_fixture(surfaces,others,sequence,radius=radius,
                                 captured_at_s=captured_at_s,static_valid_until_s=static_valid_until_s)

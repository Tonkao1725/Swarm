"""Explicit prototype sensors and physics fixture; never physical hardware claims.

Ground truth is internal to sensor synthesis. Validator is a separate consumer.
No object from this module is handed to DevelopmentRecovery.
"""
import math
import numpy as np
from shapely.geometry import Point, LineString
from sensor_recovery_types import BodyMotion, LocalObservation, WheelMotion
from encoder_model import EncoderConfig, EncoderSimulator
from odometry import DifferentialDriveOdometry
from motion_types import RobotPose
from wheel_model import DifferentialDriveConfig, DifferentialDriveModel


class PrototypeLocalSensorsV1:
    def __init__(self, env, robot_id=0):
        self.env, self.robot_id = env, robot_id
        self.previous = self._pose()
        self.sequence = 0

    def _pose(self):
        return tuple(float(v) for v in self.env.robot_list[self.robot_id]._state.reshape(-1))

    def read(self):
        x, y, theta = self._pose()
        px, py, previous_heading = self.previous
        dx, dy = x - px, y - py
        forward = dx * math.cos(previous_heading) + dy * math.sin(previous_heading)
        lateral = -dx * math.sin(previous_heading) + dy * math.cos(previous_heading)
        yaw = math.atan2(math.sin(theta - previous_heading), math.cos(theta - previous_heading))
        dt = float(self.env.step_time)
        valid = all(math.isfinite(v) for v in (forward, lateral, yaw)) and math.hypot(forward, lateral) <= 1.0 * dt and abs(yaw) <= 2.0 * dt
        self.previous = (x, y, theta)
        self.sequence += 1
        robot = self.env.robot_list[self.robot_id]
        center = Point(x, y)
        geometries = [obj.geometry for obj in self.env.objects if obj is not robot]
        # Sensor fixture radius matches the synthetic robot, not research scaling.
        radius = 0.25
        contact = any(center.distance(g) <= radius + 0.001 for g in geometries)
        clearances = []
        for i in range(8):
            angle = theta + i * math.pi / 4
            ray = LineString([(x, y), (x + 2.25 * math.cos(angle), y + 2.25 * math.sin(angle))])
            distances = [center.distance(hit) for g in geometries
                         if not (hit := ray.intersection(g)).is_empty]
            clearances.append(max(0.0, min([2.25] + distances) - radius))
        return LocalObservation(self.sequence, dt, BodyMotion(forward, lateral, yaw, valid),
                                contact, True, tuple(clearances))


class DevelopmentPhysics:
    """Chosen command -> physics and separate shaft observation; no body oracle."""
    def __init__(self, env, robot_id=0):
        self.env, self.robot_id = env, robot_id
        config = DifferentialDriveConfig()
        self.drive = DifferentialDriveModel(config)
        self.encoder = EncoderSimulator(EncoderConfig())
        self.odometry = DifferentialDriveOdometry(config, 600, RobotPose(0, 0, 0))

    def step(self, command, shaft_to_body_scale=1.0):
        if not math.isfinite(shaft_to_body_scale) or not 0 <= shaft_to_body_scale <= 1:
            raise ValueError("Invalid fixture shaft-to-body scale")
        wheels = self.drive.apply(command.linear_mps, command.angular_radps)
        robot = self.env.robot_list[self.robot_id]
        # Physics only: re-evaluate candidate commands rather than an old latch.
        robot.stop_flag = False
        robot.collision_flag = False
        self.env.step(np.array([[wheels.reconstructed_linear_velocity_mps * shaft_to_body_scale],
                               [wheels.reconstructed_angular_velocity_radps * shaft_to_body_scale]]),
                      action_id=self.env.objects.index(robot))
        e = self.encoder.update(wheels.applied_left_wheel_radps,
                                wheels.applied_right_wheel_radps, self.env.step_time)
        o = self.odometry.update(e)
        return WheelMotion(e.delta_left_ticks, e.delta_right_ticks,
                           o.delta_center_distance_m, o.delta_theta_rad)


class GroundTruthValidator:
    """Validation-only physical outcome. Never passed to the controller."""
    def __init__(self, env, robot_id=0):
        self.env, self.robot_id = env, robot_id
        self.previous = self._pose()

    def _pose(self):
        return tuple(float(v) for v in self.env.robot_list[self.robot_id]._state.reshape(-1))

    def read(self):
        pose = self._pose()
        old = self.previous
        self.previous = pose
        return {"dx_world_m": pose[0] - old[0], "dy_world_m": pose[1] - old[1],
                "distance_m": math.hypot(pose[0] - old[0], pose[1] - old[1]),
                "yaw_rad": math.atan2(math.sin(pose[2] - old[2]), math.cos(pose[2] - old[2])),
                "collision": bool(self.env.robot_list[self.robot_id].collision)}

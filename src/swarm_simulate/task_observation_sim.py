"""Private environment synthesis. Truth-rich adapters never enter task packets."""
import math
from home_observation import HomeObservation
from task_observation_types import TaskObservation, LocalTaskRanges, LocalTaskLight


def synthesize_scout_home(env, scout_id, beacon, radius_m):
    from motion_types import RobotPose
    state = env.robot_list[scout_id]._state.reshape(-1)
    return synthesize_home(RobotPose(float(state[0]), float(state[1]), float(state[2])), beacon, radius_m)


def synthesize_home(pose, beacon, radius_m):
    """Existing simulation Home presence abstraction, not physical hardware."""
    return HomeObservation(math.hypot(pose.x_m-beacon.nest_x_m,
                                      pose.y_m-beacon.nest_y_m) <= radius_m,
                           beacon.sample(pose))


def synthesize_task_observation(sensor, energy_sensor, beacon, radius_m):
    snapshot = sensor.read()
    if snapshot is None:
        return None
    reading = energy_sensor.read(snapshot.pose, sensor)
    if reading is None:
        return None
    ranges = LocalTaskRanges(float(snapshot.front_m), float(snapshot.left_m), float(snapshot.right_m),
        bool(snapshot.front_valid), bool(snapshot.left_valid), bool(snapshot.right_valid),
        tuple(tuple(sensor.ray_distance(a)) for a in (-math.pi/4, math.pi/4)))
    light = LocalTaskLight(bool(reading.detected), reading.endpoint_id,
        bool(reading.guidance_active), reading.strongest_direction, float(reading.solar_max))
    return TaskObservation(int(snapshot.sequence), float(snapshot.sim_time_s), ranges, light,
        synthesize_home(snapshot.pose, beacon, radius_m))

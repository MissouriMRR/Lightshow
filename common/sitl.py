"""Port layout for ArduPilot SITL drones, shared by launch_sitl.py and main.py.

Each drone N (1-based) gets:
- SITL instance N-1 with MAVLink sysid N, serving MAVLink on TCP sitl_port(N)
- a MAVProxy that forwards it to main.py on UDP drone_mavlink_port(N) and to
  the ground station on UDP GS_TELEMETRY_PORT, which every drone shares
"""

GS_TELEMETRY_PORT = 14550
DRONE_MAVLINK_PORT_BASE = 14600


def sitl_port(drone_num: int) -> int:
    return 5760 + 10 * (drone_num - 1)


def drone_mavlink_port(drone_num: int) -> int:
    return DRONE_MAVLINK_PORT_BASE + drone_num

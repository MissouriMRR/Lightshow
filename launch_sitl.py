"""Launch an ArduPilot SITL drone for every drone in the show.

For each drone N this starts ``arducopter`` at the drone's first show frame
and a MAVProxy routing its MAVLink to main.py and the ground station (see
common/sitl.py for ports). Logs go to ~/sitl/droneN/. Ctrl+C stops everything.

Then run ``uv run main.py -i N --sitl`` for each drone.
"""

import argparse
import subprocess
import time
from pathlib import Path

from common.config import NETWORK_CONFIG_PATH, SHOW_PATH
from common.sitl import GS_TELEMETRY_PORT, drone_mavlink_port, sitl_port, SITL_BASE_PORT
from drone.config_parser import ConfigParser

ARDUPILOT_DIR = Path.home() / "ardupilot"
ARDUCOPTER = ARDUPILOT_DIR / "build/sitl/bin/arducopter"
COPTER_DEFAULTS = ARDUPILOT_DIR / "Tools/autotest/default_params/copter.parm"
MAVPROXY = Path.cwd() / ".venv/lib/python3.12/site-packages/MAVProxy/mavproxy.py"
SITL_DIR = Path.home() / "sitl"

GROUND_ELEVATION_M = 340.0
"""Show altitudes are relative to the ground; SITL's home altitude is above sea level."""


def start_drone(
    config: ConfigParser, drone_id: str, speedup: int
) -> list[subprocess.Popen[bytes]]:
    n = int(drone_id)
    first_frame = config.get_frame_names(drone_id)[0]
    coords = config.get_frame_coordinates(drone_id, first_frame)
    if coords is None:
        raise SystemExit(f"Drone {drone_id} has no coordinates for {first_frame!r}")
    lat, lon, alt = coords

    work_dir = SITL_DIR / f"drone{n}"
    work_dir.mkdir(parents=True, exist_ok=True)

    with open(work_dir / "arducopter.log", "wb") as log:
        sitl = subprocess.Popen(
            [
                str(ARDUCOPTER),
                "--base-port",
                str(sitl_port(n)),
                "-w",
                f"-I{n - 1}",
                "--model",
                "+",
                "--speedup",
                str(speedup),
                "--home",
                f"{lat},{lon},{GROUND_ELEVATION_M + alt},0",
                "--sysid",
                str(n),
                "--defaults",
                str(COPTER_DEFAULTS),
            ],
            cwd=work_dir,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    time.sleep(1)  # let SITL open its TCP port before MAVProxy connects

    with open(work_dir / "mavproxy.log", "wb") as log:
        mavproxy = subprocess.Popen(
            [
                str(MAVPROXY),
                f"--master=tcp:127.0.0.1:{sitl_port(n)}",
                f"--out=udp:127.0.0.1:{drone_mavlink_port(n)}",
                f"--out=udp:127.0.0.1:{GS_TELEMETRY_PORT}",
                "--daemon",
                "--non-interactive",
            ],
            cwd=work_dir,
            stdout=log,
            stderr=subprocess.STDOUT,
        )

    print(f"[SITL] Drone {n}: home {lat:.6f},{lon:.6f}", end="  ")
    print(f"main.py <- udp {drone_mavlink_port(n)}  GS <- udp {GS_TELEMETRY_PORT}")
    return [sitl, mavproxy]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-d",
        "--drones",
        type=str,
        help="Comma-separated drone ids (default: all in the show)",
    )
    parser.add_argument("--speedup", type=int, default=1, help="SITL time multiplier")
    args = parser.parse_args()

    config = ConfigParser(NETWORK_CONFIG_PATH, SHOW_PATH)
    drone_ids = (
        args.drones.split(",")
        if args.drones
        else [d for d in config.get_drone_ids() if d != "0"]
    )

    processes: list[subprocess.Popen[bytes]] = []
    try:
        for drone_id in drone_ids:
            processes += start_drone(config, drone_id, args.speedup)
        print("[SITL] All drones started. Ctrl+C to stop.")

        while all(p.poll() is None for p in processes):
            time.sleep(1)
        print("[SITL] A process exited; check the logs in ~/sitl/droneN/")
    except KeyboardInterrupt:
        pass
    finally:
        for p in processes:
            p.terminate()
        for p in processes:
            p.wait()
        print("[SITL] Stopped.")


if __name__ == "__main__":
    main()

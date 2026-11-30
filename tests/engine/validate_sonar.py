"""Check baked geometry, regional cache isolation and live sonar rebuilds."""

import re
import time

import numpy as np
from _runtime import check, cli, engine, run_validation

TPS = 30
RANGE_MIN, RANGE_MAX, BINS = 0.3, 12.0, 234
RANGES = RANGE_MIN + (np.arange(BINS) + 0.5) * (RANGE_MAX - RANGE_MIN) / BINS
THRESHOLD = 1e-3
ZERO = [0.0, 0.0, 0.0]
NO_THRUST = np.zeros(8)
OFFSET = 0.24
DEPTH = -5.0
BOX_A = np.array([OFFSET + 3.25, -18.0, DEPTH])
BOX_B = np.array([OFFSET + 4.25, -4.0, DEPTH])
TARGET = [OFFSET + 4.0, 10.0, DEPTH]
LATE = [OFFSET + 5.0, 24.0, DEPTH]
SENSORS = {"port": ("fast", "slow"), "starboard": ("fast",)}


def sonar(name, hz, *, downward=False):
    return {
        "sensor_type": "SinglebeamSonar",
        "sensor_name": name,
        "Hz": hz,
        "location": [OFFSET, 0, 0],
        "rotation": [0, 90 if downward else 0, 0],
        "configuration": {
            "OpeningAngle": 35 if downward else 100,
            "RangeMin": RANGE_MIN,
            "RangeMax": RANGE_MAX,
            "RangeBins": BINS,
            "AddSigma": 0,
            "MultSigma": 0,
            "RangeSigma": 0,
            "ShowWarning": False,
            "InitOctreeRange": 15,
        },
    }


def rangefinder(name, *, downward=False):
    return {
        "sensor_type": "RangeFinderSensor",
        "sensor_name": name,
        "location": [OFFSET, 0, 0],
        "rotation": [0, 90 if downward else 0, 0],
        "configuration": {"LaserCount": 1, "LaserAngle": 0, "LaserMaxDistance": RANGE_MAX},
    }


def agent(name, location, sensors):
    return {
        "agent_name": name,
        "agent_type": "BlueROV2",
        "location": location,
        "control_scheme": 0,
        "sensors": sensors,
    }


def scenario(world, agents, octree_min, bounds):
    return {
        "name": "Native sonar octree validation",
        "world": world,
        "package_name": "Ocean",
        "main_agent": agents[0]["agent_name"],
        "ticks_per_sec": TPS,
        "octree_min": octree_min,
        "octree_max": 5.0,
        "env_min": bounds[0],
        "env_max": bounds[1],
        "agents": agents,
    }


def ranges(profile):
    profile = np.asarray(profile, dtype=float)
    if profile.shape != (BINS,) or not np.isfinite(profile).all():
        raise ValueError(f"Malformed sonar profile of shape {profile.shape}")
    return RANGES[profile > THRESHOLD]


def near(echoes, expected, tolerance):
    return bool(np.any(np.abs(echoes - expected) <= tolerance))


def validate_static(args, report):
    # A co-located independent visibility ray identifies the baked geometry range.
    config = scenario(
        "SimpleUnderwater",
        [
            agent(
                "survey",
                [0, 0, DEPTH],
                [sonar("down", 10, downward=True), rangefinder("ray", downward=True)],
            )
        ],
        0.12,
        ([-24, -24, -56], [24, 24, 4]),
    )
    observations = []
    with engine(args.package_root, config, report, args.output) as env:
        for depth in (-5, -8, -12, -16, -20, -24, -28, -32, -36, -40, -44, -48):
            state = {}
            for _ in range(12):
                env.agents["survey"].set_physics_state([0, 0, depth], ZERO, ZERO, ZERO)
                current = env.step(NO_THRUST, publish=False)
                if "down" in current:
                    state = current
            if not state:
                raise ValueError("The static-scene sonar did not produce a fresh capture")
            ray = float(state["ray"][0])
            echoes = ranges(state["down"])
            hit = RANGE_MIN <= ray < RANGE_MAX and near(echoes, ray, 0.3)
            observations.append(
                {"depth_m": depth, "ray_range_m": ray, "echo_ranges_m": echoes.tolist(), "match": hit}
            )
            distinct_hits = {round(row["ray_range_m"], 1) for row in observations if row["match"]}
            if len(distinct_hits) >= 2:
                break
    check(
        report,
        "baked_static_echoes_match_independent_rangefinder",
        len(distinct_hits) >= 2,
        range_tolerance_m=0.3,
        observations=observations,
    )


class LiveScene:
    def __init__(self, env, report):
        self.env = env
        self.report = report
        self.positions = {
            "port": [0.0, BOX_A[1], DEPTH],
            "starboard": [0.0, BOX_A[1] + 1.1, DEPTH],
            "target": TARGET,
        }
        self.latest_ray_m = None

    def advance(self, ticks, sample_from=0):
        captures = {}
        for tick in range(1, ticks + 1):
            for name, loc in self.positions.items():
                rot = [0, 0, 180] if name in ("target", "late") else ZERO
                self.env.agents[name].set_physics_state(loc, rot, ZERO, ZERO)
                self.env.act(name, NO_THRUST)
            state = self.env.tick(publish=False)
            if tick >= sample_from:
                ray = state["port"].get("ray")
                if ray is not None:
                    self.latest_ray_m = float(ray[0])
                for name, sensors in SENSORS.items():
                    for sensor in sensors:
                        if sensor in state[name]:
                            captures[f"{name}/{sensor}"] = (tick, ranges(state[name][sensor]))
        return captures

    def aim(self, lane):
        self.positions["port"] = [0.0, lane, DEPTH]
        self.positions["starboard"] = [0.0, lane + 1.1, DEPTH]

    def observe(self, stage, expected_range, present, captures=None, tolerance=0.3):
        if captures is None:
            captures = self.advance(12, sample_from=7)
        for name, sensors in SENSORS.items():
            for sensor in sensors:
                label = f"{name}/{sensor}"
                tick, echoes = captures.get(label, (None, np.array([])))
                detected = near(echoes, expected_range, tolerance)
                check(
                    self.report,
                    f"{stage}/{label}",
                    tick is not None and detected == present,
                    capture_tick=tick,
                    range_m=expected_range,
                    range_tolerance_m=tolerance,
                    expected_echo=present,
                    echo_ranges_m=echoes.tolist(),
                )

    def rebuild(self, stage, region=None):
        started = time.monotonic()
        ticks = self.env.rebuild_sonar_octree(region)
        if type(ticks) is not int or not 6 <= ticks <= 1000:
            raise ValueError(f"Invalid number of settle ticks for {stage}: {ticks!r}")
        captures = self.advance(ticks, sample_from=max(1, ticks - 5))
        self.report["rebuilds"][stage] = {
            "settle_ticks": ticks,
            "wall_seconds": round(time.monotonic() - started, 3),
            "region_m": region,
        }
        return captures


def region_for(center):
    return (center - 0.6).tolist(), (center + 0.6).tolist()


def cell_versions(package, region):
    folder = package / "Windows/Holodeck/Octrees/OpenWater/min6_max768"
    versions = {}
    for path in folder.glob("*.json"):
        if not re.fullmatch(r"-?\d+_-?\d+_-?\d+", path.stem):
            continue
        center = np.array([int(value) / 100 for value in path.stem.split("_")])
        center[1] *= -1  # Unreal uses the opposite Y axis from the client.
        half_cell = 7.68 / 2
        if np.all(center + half_cell >= region[0]) and np.all(center - half_cell <= region[1]):
            stat = path.stat()
            versions[path.name] = (stat.st_mtime_ns, stat.st_size)
    return versions


def spawn_box(env, center):
    env.spawn_prop("box", location=center.tolist(), scale=0.5, sim_physics=False, material="steel")


def validate_live(args, report):
    from holoocean.agents import AgentDefinition

    package = args.package_root
    port_sensors = [sonar("fast", 10), sonar("slow", 5)]
    if args.upstream_baseline:
        port_sensors.append(rangefinder("ray"))
    agents = [
        agent("port", [0, BOX_A[1], DEPTH], port_sensors),
        agent("starboard", [0, BOX_A[1] + 1.1, DEPTH], [sonar("fast", 15)]),
        agent("target", TARGET, []),
    ]
    config = scenario("OpenWater", agents, 0.06, ([-40, -40, -20], [40, 40, 8]))
    with engine(package, config, report, args.output) as env:
        if not args.upstream_baseline and not callable(getattr(env, "rebuild_sonar_octree", None)):
            raise TypeError("Install the patched HoloOcean Python client for the live sonar tests")
        live = LiveScene(env, report)
        live.advance(24)
        if not args.upstream_baseline:
            live.aim(TARGET[1])
            live.observe("initial_agent_echo", 3.77, True, tolerance=0.45)
        live.aim(BOX_A[1])
        live.observe("open_water_before_spawn", 3.0, False)
        if args.upstream_baseline:
            check(
                report,
                "independent_rangefinder_clear_before_runtime_spawn",
                live.latest_ray_m == -1,
                ray_range_m=live.latest_ray_m,
            )

        spawn_box(env, BOX_A)
        live.observe("runtime_box_missing_before_full_rebuild", 3.0, False)
        if args.upstream_baseline:
            range_m = live.latest_ray_m
            check(
                report,
                "independent_rangefinder_detects_sonar_invisible_runtime_box",
                range_m is not None and abs(range_m - 3.0) <= 0.05,
                ray_range_m=range_m,
                expected_range_m=3.0,
                range_tolerance_m=0.05,
            )
            return
        captures = live.rebuild("full_for_box_a")
        live.observe("runtime_box_visible_at_full_rebuild_deadline", 3.0, True, captures)
        live.aim(TARGET[1])
        live.observe("initial_agent_preserved_after_full_rebuild", 3.77, True, tolerance=0.45)

        live.aim(BOX_B[1])
        spawn_box(env, BOX_B)
        live.observe("second_box_missing_before_regional_rebuild", 4.0, False)
        region_a, region_b = region_for(BOX_A), region_for(BOX_B)
        unrelated_before = cell_versions(package, region_a)
        captures = live.rebuild("regional_for_box_b", region_b)
        live.observe("second_box_visible_at_regional_rebuild_deadline", 4.0, True, captures)
        touched_before = cell_versions(package, region_b)
        captures = live.rebuild("repeat_same_region", region_b)
        live.observe("second_box_visible_at_repeated_rebuild_deadline", 4.0, True, captures)
        unrelated_after = cell_versions(package, region_a)
        touched_after = cell_versions(package, region_b)
        check(
            report,
            "regional_rebuild_preserves_unrelated_cell_files",
            bool(unrelated_before) and unrelated_before == unrelated_after,
            preserved_cells=sorted(unrelated_before),
        )
        check(
            report,
            "repeated_regional_rebuild_rewrites_touched_cell_files",
            bool(touched_before) and bool(touched_after) and touched_before != touched_after,
            touched_cells=sorted(touched_after),
        )
        live.aim(BOX_A[1])
        live.observe("unrelated_box_echo_preserved_after_regional_rebuilds", 3.0, True)

        live.aim(LATE[1])
        env.add_agent(
            AgentDefinition("late", "BlueROV2", sensors=[], starting_loc=LATE, starting_rot=[0, 0, 180])
        )
        env.tick(publish=False)
        live.positions["late"] = LATE
        live.observe("late_agent_missing_before_rebuild", 4.77, False, tolerance=0.45)
        captures = live.rebuild("full_for_late_agent")
        live.observe("late_agent_visible_at_rebuild_deadline", 4.77, True, captures, tolerance=0.45)

        # A full rebuild generates cells near the observing agents. Visit both boxes before reset.
        live.aim(BOX_A[1])
        live.observe("first_box_cached_before_reset", 3.0, True)
        live.aim(BOX_B[1])
        live.observe("second_box_cached_before_reset", 4.0, True)
        env.reset()
        del live.positions["late"]
        live.aim(LATE[1])
        live.advance(24)
        live.observe("late_agent_removed_by_reset", 4.77, False, tolerance=0.45)
        live.aim(BOX_A[1])
        live.observe("stale_box_echo_after_reset_before_rebuild", 3.0, True)
        captures = live.rebuild("full_after_reset")
        live.observe("removed_box_echo_cleared_at_rebuild_deadline", 3.0, False, captures)
        live.aim(BOX_B[1])
        live.observe("second_removed_box_echo_cleared", 4.0, False)
        live.aim(TARGET[1])
        live.observe("scenario_agent_echo_after_reset_and_rebuild", 3.77, True, tolerance=0.45)

        moved = BOX_A + [2, 0, 0]
        live.aim(BOX_A[1])
        spawn_box(env, moved)
        live.observe("moved_box_missing_before_rebuild", 5.0, False)
        captures = live.rebuild("regional_for_moved_box", region_for(moved))
        live.observe("moved_box_visible_at_new_range", 5.0, True, captures)
        live.observe("original_box_range_stays_clear", 3.0, False, captures)


def validate(args, report):
    report["upstream_baseline"] = args.upstream_baseline
    report["sensor_settings"] = {
        "ticks_per_sec": TPS,
        "range_min_m": RANGE_MIN,
        "range_max_m": RANGE_MAX,
        "range_bins": BINS,
        "intensity_threshold": THRESHOLD,
    }
    report["rebuilds"] = {}
    validate_static(args, report)
    validate_live(args, report)


if __name__ == "__main__":
    parser = cli(__doc__)
    parser.add_argument(
        "--upstream-baseline",
        action="store_true",
        help="Witness the stock engine missing a runtime prop without using the rebuild API",
    )
    args = parser.parse_args()
    raise SystemExit(
        run_validation(args, validate, ["--upstream-baseline"] if args.upstream_baseline else [])
    )

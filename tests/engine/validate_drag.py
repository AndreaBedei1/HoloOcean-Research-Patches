"""Measure native BlueROV2 drag using position-independent SI force references."""

# The force reconstruction and measurement procedure are adapted from Andrea
# Bedei's HoloVirtualBattery drag audit under the MIT license. See LICENSE.drag-audit.

import math

import numpy as np
from _runtime import check, cli, engine, run_validation

# HoloOcean v2.3.0: BlueROV2.cpp, HolodeckBuoyantAgent.h, Conversion.h.
MASS_KG = 11.5
WATER_DENSITY_KG_M3 = 997.0
COEFFICIENT = 0.8
AREA_M2 = 0.45
DAMPING_PER_S = 1.0
GRAVITY_M_S2 = 9.8
ZERO = np.zeros(3)
NO_THRUST = np.zeros(8)
POSITION = [0.0, 0.0, -5.0]
AXES = np.eye(3)


def scenario(ticks_per_sec):
    return {
        "name": "BlueROV2 native drag validation",
        "package_name": "Ocean",
        "world": "SimpleUnderwater",
        "main_agent": "rov",
        "ticks_per_sec": ticks_per_sec,
        "agents": [
            {
                "agent_name": "rov",
                "agent_type": "BlueROV2",
                "control_scheme": 0,
                "location": POSITION,
                "sensors": [
                    {"sensor_type": "CollisionSensor"},
                    {"sensor_type": "DynamicsSensor", "configuration": {"UseCOM": True, "UseRPY": True}},
                ],
            }
        ],
    }


def cases():
    yield "neutral", ZERO, ZERO, 0, NO_THRUST, ZERO
    yield "matched_current", [0.4, -0.3, 0.2], None, 0, NO_THRUST, ZERO
    for sign in (-1, 1):
        for axis, unit in zip("xyz", AXES):
            speed = unit * (sign * 0.4)
            yield f"still_water_{axis}_{sign:+d}", speed, ZERO, 0, NO_THRUST, ZERO
            yield f"current_{axis}_{sign:+d}", ZERO, speed, 0, NO_THRUST, ZERO
    for speed in (0.2, 0.8):
        yield f"still_water_x_{speed:g}", [speed, 0, 0], ZERO, 0, NO_THRUST, ZERO
    yield "combined_velocity_and_current_yaw90", [0.4, -0.2, 0.1], [-0.1, 0.3, -0.2], 90, NO_THRUST, ZERO
    value = 10 / (2 * math.sqrt(2))
    for axis, action, force in zip(
        "xyz",
        (
            [0, 0, 0, 0, value, value, value, value],
            [0, 0, 0, 0, value, -value, value, -value],
            [2.5, 2.5, 2.5, 2.5, 0, 0, 0, 0],
        ),
        10 * AXES,
    ):
        yield f"thrust_{axis}_10_N", ZERO, ZERO, 0, action, force
    yield "gravity_in_air", ZERO, ZERO, 0, NO_THRUST, [0, 0, -MASS_KG * GRAVITY_M_S2]


def measure(env, tps, case, scale):
    name, initial, current, yaw, action, reference_force = case
    env.set_ocean_currents("rov", list(initial))
    agent = env.agents["rov"]
    agent.set_physics_state(POSITION, [0, 0, yaw], initial, ZERO)
    previous = env.step(NO_THRUST, publish=False)
    # Prime the dynamics sensor before changing the current or taking a derivative.
    before = previous["DynamicsSensor"][3:6].astype(float)
    dt = 1 / tps
    gain = 1 - DAMPING_PER_S * dt
    prime_error = float(np.linalg.norm(before - gain * np.asarray(initial)))
    current = before.copy() if current is None else np.asarray(current, dtype=float)
    env.set_ocean_currents("rov", current.tolist())
    in_air = name == "gravity_in_air"
    if in_air:
        agent.set_physics_state([0, 0, 20], [0, 0, 0], ZERO, ZERO)
        before = ZERO.copy()

    samples = []
    for _ in range(4):
        state = env.step(np.asarray(action), publish=False)
        dynamics = state["DynamicsSensor"].astype(float)
        velocity = dynamics[3:6]
        relative = before - current
        drag = (
            ZERO
            if in_air
            else -0.5 * WATER_DENSITY_KG_M3 * COEFFICIENT * AREA_M2 * np.linalg.norm(relative) * relative
        )
        expected = drag * scale
        observed = MASS_KG * (velocity / gain - before) / dt - reference_force
        error = float(np.linalg.norm(observed - expected))
        magnitude = float(np.linalg.norm(expected))
        # A force floor covers float32 quantization at the historical 0.01 scale.
        tolerance = 0.002 + 0.005 * magnitude
        measured_scale = float(observed @ drag / (drag @ drag)) if np.linalg.norm(drag) > 1e-8 else None
        expected_velocity = gain * (before + (expected + reference_force) * dt / MASS_KG)
        angular_speed = float(np.linalg.norm(dynamics[12:15]))
        collision = bool(np.any(state["CollisionSensor"]))
        tick_interval = float(state["t"] - previous["t"])
        if not np.isfinite(dynamics).all() or not np.isfinite(observed).all():
            raise ValueError(f"Nonfinite dynamics in {name} at {tps} ticks/s")
        samples.append(
            {
                "passed": error <= tolerance
                and not collision
                and angular_speed < 1e-4
                and math.isclose(tick_interval, dt, abs_tol=1e-9),
                "interval_s": tick_interval,
                "before_m_s": before.tolist(),
                "after_m_s": velocity.tolist(),
                "predicted_after_m_s": expected_velocity.tolist(),
                "applied_reference_force_N": list(reference_force),
                "drag_SI_N": drag.tolist(),
                "expected_native_drag_N": expected.tolist(),
                "observed_native_drag_N": observed.tolist(),
                "force_error_N": error,
                "force_tolerance_N": tolerance,
                "observed_to_SI_ratio": measured_scale,
                "angular_speed_rad_s": angular_speed,
                "collision": collision,
            }
        )
        before, previous = velocity, state
    return current.tolist(), samples, prime_error


def validate(args, report):
    report["model"] = {
        "mass_kg": MASS_KG,
        "water_density_kg_m3": WATER_DENSITY_KG_M3,
        "drag_coefficient": COEFFICIENT,
        "area_m2": AREA_M2,
        "linear_damping_per_s": DAMPING_PER_S,
        "gravity_m_s2": GRAVITY_M_S2,
        "expected_native_to_SI_ratio": args.expected_scale,
        "ticks_per_sec": args.ticks_per_sec,
        "drag_force_N": "-0.5 * density * Cd * area * |velocity-current| * (velocity-current)",
        "reconstruction": "mass * (velocity_after / (1-damping*dt) - velocity_before) / dt - other_force",
        "historical_reference_first_step_N_at_0_4_m_s": {"upstream": 0.287136, "corrected": 28.7136},
    }
    for tps in args.ticks_per_sec:
        first_x = {}
        with engine(args.package_root, scenario(tps), report, args.output) as env:
            for case in cases():
                name = case[0]
                current, samples, prime_error = measure(env, tps, case, args.expected_scale)
                check(
                    report,
                    f"{tps}/{name}",
                    prime_error < 2e-6 and all(sample["passed"] for sample in samples),
                    current_m_s=current,
                    yaw_degrees=case[3],
                    priming_velocity_error_m_s=prime_error,
                    samples=samples,
                )
                if name in ("still_water_x_0.2", "still_water_x_+1", "still_water_x_0.8"):
                    first_x[name] = -samples[0]["observed_native_drag_N"][0]
        low, medium, high = (
            first_x[name] for name in ("still_water_x_0.2", "still_water_x_+1", "still_water_x_0.8")
        )
        ratios = [medium / low, high / medium] if low > 0 and medium > 0 else []
        check(
            report,
            f"{tps}/quadratic_speed_doubling",
            len(ratios) == 2 and all(abs(ratio - 4) < 0.05 for ratio in ratios),
            measured_ratios=ratios,
            expected_ratio=4,
        )


if __name__ == "__main__":
    parser = cli(__doc__)
    parser.add_argument(
        "--expected-scale",
        type=float,
        choices=(0.01, 1.0),
        default=1.0,
        help="Expected native force relative to SI, 1 for patched or 0.01 for upstream",
    )
    parser.add_argument("--ticks-per-sec", type=int, nargs="+", default=[60, 100, 200])
    args = parser.parse_args()
    if len(set(args.ticks_per_sec)) != len(args.ticks_per_sec) or any(
        tps < 20 for tps in args.ticks_per_sec
    ):
        parser.error("--ticks-per-sec expects unique tick rates of at least 20 Hz")
    raise SystemExit(
        run_validation(
            args,
            validate,
            [
                "--expected-scale",
                str(args.expected_scale),
                "--ticks-per-sec",
                *map(str, args.ticks_per_sec),
            ],
        )
    )

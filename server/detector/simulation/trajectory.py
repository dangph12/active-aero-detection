"""Physics-based synthetic telemetry generator with irregular sampling and 1 km/h quantization."""

from __future__ import annotations

import random

from server.detector.engine import DriverBaseline
from server.detector.physics import (
    DEFAULT_A_ROLL,
    DEFAULT_M_EFF_KG,
    DEFAULT_M_KG,
    DEFAULT_RHO,
    G,
    ZBaselineModel,
    ers_mech_kw,
    power_taper_scale,
)
from server.detector.simulation.models import SimScenario, SimulatedRun
from server.detector.telemetry import (
    AccelSignal,
    CarSignal,
    RaceContext,
    TelemetrySample,
    TrackState,
    compute_raw_diff,
    compute_timestamp_slopes,
)

DT_POOL = (0.16, 0.20, 0.24, 0.24, 0.24, 0.28, 0.32, 0.40)
SUBSTEP_S = 0.02
SUPERCLIP_DC_KW = -200.0
MASS_RATIO = DEFAULT_M_KG / DEFAULT_M_EFF_KG


def _sample_irregular_times(duration_s: float, rng: random.Random) -> list[float]:
    times = [0.0]
    while times[-1] < duration_s:
        times.append(round(times[-1] + rng.choice(DT_POOL), 4))
    return times


def _wing_fraction(t: float, scenario: SimScenario) -> float:
    if not scenario.enable_x_mode or t < scenario.x_open_s or t >= scenario.x_close_s:
        return 0.0
    if scenario.actuator_ramp_s <= 0.0:
        return 1.0
    return min(1.0, (t - scenario.x_open_s) / scenario.actuator_ramp_s)


def _instant_accel(v_ms: float, t: float, scenario: SimScenario, noise: float) -> float:
    if t >= scenario.x_close_s:
        return -18.0
    v_kmh = v_ms * 3.6
    a_drive = scenario.p_eff_per_kg * (power_taper_scale(v_kmh) / v_ms)
    if scenario.superclip_at_kmh is not None and v_kmh >= scenario.superclip_at_kmh:
        # Replace ERS discharge with regenerative superclipping at high speed
        p_clip_w = ers_mech_kw(SUPERCLIP_DC_KW) * 1000.0
        a_drive = (400_000.0 + p_clip_w) * 0.95 / (DEFAULT_M_EFF_KG * v_ms)
    wing_frac = _wing_fraction(t, scenario)
    k_curr = scenario.k_z_true - wing_frac * scenario.delta_k
    v_air = max(0.0, v_ms + scenario.wind_ms)
    a_drag = k_curr * (1.0 - scenario.tow_factor) * v_air * v_air
    a_grade = MASS_RATIO * G * scenario.grade
    return a_drive - a_drag - DEFAULT_A_ROLL - a_grade + noise


def _integrate_speed(
    times: list[float],
    scenario: SimScenario,
    rng: random.Random,
) -> tuple[list[float], list[float]]:
    v_ms = scenario.v_start_kmh / 3.6
    s_lap = 1000.0
    t_curr = times[0]
    speeds_ms: list[float] = [v_ms]
    s_laps: list[float] = [s_lap]
    for target_t in times[1:]:
        noise = rng.gauss(0.0, scenario.ers_noise_std_ms2) if scenario.ers_noise_std_ms2 > 0.0 else 0.0
        while t_curr < target_t - 1e-9:
            step = min(SUBSTEP_S, target_t - t_curr)
            a_curr = _instant_accel(v_ms, t_curr, scenario, noise)
            v_ms = max(20.0, v_ms + a_curr * step)
            s_lap += v_ms * step
            t_curr += step
        speeds_ms.append(v_ms)
        s_laps.append(s_lap)
    return speeds_ms, s_laps


def simulate_trajectory(scenario: SimScenario, *, seed: int = 2026) -> SimulatedRun:
    """Generate one irregular, quantized synthetic telemetry stream with exact ground truth."""
    rng = random.Random(seed)
    times = _sample_irregular_times(scenario.duration_s, rng)
    true_v_ms, s_laps = _integrate_speed(times, scenario, rng)
    meas_v_kmh = [float(round(v * 3.6)) if scenario.quantize_kmh else (v * 3.6) for v in true_v_ms]
    meas_v_ms = [v / 3.6 for v in meas_v_kmh]

    a_raw = compute_raw_diff(times, meas_v_ms)
    a_obs = compute_timestamp_slopes(times, meas_v_ms, window_s=1.2, causal=False)
    a_causal = compute_timestamp_slopes(times, meas_v_ms, window_s=1.0, causal=True)

    # Calibrate nominal baseline on the exact physics model (with optional k_Z bias perturbation)
    model = ZBaselineModel(
        p_eff_per_kg=scenario.p_eff_per_kg,
        k_z=scenario.k_z_true * scenario.k_z_bias_scale,
        a_roll=DEFAULT_A_ROLL,
        use_ers_taper=True,
        n_samples=300,
        rmse=scenario.sigma_z,
    )
    baseline = DriverBaseline(driver_number=1, model=model, sigma_z=scenario.sigma_z, used_fallback=False)

    samples: list[TelemetrySample] = []
    truth_x: list[bool] = []
    for i, t in enumerate(times):
        braking = t >= scenario.x_close_s
        is_x = scenario.enable_x_mode and (scenario.x_open_s <= t < scenario.x_close_s)
        truth_x.append(is_x)
        samples.append(
            TelemetrySample(
                session_key=90001,
                driver_number=1,
                car=CarSignal(
                    t=t,
                    v_ms=meas_v_ms[i],
                    v_kmh=meas_v_kmh[i],
                    throttle=0.0 if braking else 100.0,
                    brake=100.0 if braking else 0.0,
                    n_gear=7 if meas_v_kmh[i] < 285.0 else 8,
                    rpm=11500.0,
                    is_shift=False,
                ),
                accel=AccelSignal(raw=a_raw[i], obs=a_obs[i], causal=a_causal[i]),
                track=TrackState(
                    s_lap=s_laps[i],
                    grade=scenario.grade,
                    a_lat_g=0.1,
                    zone="SIM_A1" if (scenario.x_open_s <= t < scenario.x_close_s) else None,
                    pre_zone=None,
                    in_pu_cut=False,
                ),
                ctx=RaceContext(
                    is_sc_vsc=False,
                    overtake_enabled=False,
                    interval_s=scenario.interval_s,
                    gap_to_leader_s=scenario.interval_s,
                    rho=DEFAULT_RHO,
                    wind_speed=abs(scenario.wind_ms),
                    lap_number=1,
                    compound="MEDIUM",
                ),
            )
        )
    return SimulatedRun(scenario=scenario, samples=samples, truth_x=truth_x, baseline=baseline)

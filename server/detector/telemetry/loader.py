"""PostgreSQL telemetry loaders returning enriched per-driver TelemetrySample streams."""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from typing import Any

from server.detector.physics import DEFAULT_RHO, G, PowerUnitCircuitConfig, air_density
from server.detector.telemetry.context import (
    interpolate_s_lap,
    is_in_intervals,
    lookup_interval,
    lookup_lap_compound,
    lookup_weather,
    overtake_state_at,
    parse_race_control_windows,
)
from server.detector.telemetry.models import (
    AccelSignal,
    CarSignal,
    RaceContext,
    TelemetrySample,
    TrackState,
)
from server.detector.telemetry.signals import compute_timestamp_slopes
from server.detector.telemetry.track import (
    TrackModel,
    build_curvature_profile,
    build_grade_profile,
    derive_zone_ends,
    refine_zone_starts,
)


@dataclass(frozen=True)
class _SessionContextTables:
    w_times: list[float]
    w_rho: list[float]
    w_wind: list[float]
    sc_windows: list[tuple[float, float]]
    overtake_events: list[tuple[float, bool]]
    pu_config: PowerUnitCircuitConfig


@dataclass(frozen=True)
class _DriverAuxStreams:
    loc_times: list[float]
    loc_s: list[float]
    int_times: list[float]
    int_vals: list[tuple[float | None, float | None]]
    lap_starts: list[float]
    lap_nums: list[int]
    stint_rows: list[tuple[int | None, int | None, str | None]]


def load_pu_config(
    db: Any,
    meeting_key: int,
    *,
    include_qualifying_only: bool = False,
) -> PowerUnitCircuitConfig:
    """Load per-meeting FIA Document 7 Power Unit windows from PostgreSQL."""
    cfg_row = db.execute(
        "SELECT max_power_reduction_kw_s FROM power_unit_configurations WHERE meeting_key=%s",
        (meeting_key,),
    ).fetchone()
    if cfg_row is None:
        return PowerUnitCircuitConfig()
    rows = db.execute(
        "SELECT rule_code, start_m, end_m, qualifying_only FROM power_unit_windows "
        "WHERE meeting_key=%s ORDER BY rule_code, window_index",
        (meeting_key,),
    ).fetchall()
    by_rule: dict[str, list[tuple[float, float]]] = {"C5.2.8iii": [], "C5.12.4": [], "C5.12.5": []}
    for rule_code, start_m, end_m, q_only in rows:
        applicable = not q_only or include_qualifying_only
        if applicable and rule_code in by_rule:
            by_rule[rule_code].append((float(start_m), float(end_m)))
    return PowerUnitCircuitConfig(
        alt1_windows_m=tuple(by_rule["C5.2.8iii"]),
        c5_12_4_windows_m=tuple(by_rule["C5.12.4"]),
        c5_12_5_windows_m=tuple(by_rule["C5.12.5"]),
        max_power_reduction_kw_s=float(cfg_row[0]) if cfg_row[0] is not None else None,
    )


def _sample_grade_bins(db: Any, grade_session_key: int, base: TrackModel) -> tuple[float, ...]:
    drivers = [
        r[0]
        for r in db.execute(
            "SELECT driver_number FROM session_drivers WHERE session_key=%s ORDER BY driver_number LIMIT 4",
            (grade_session_key,),
        ).fetchall()
    ]
    s_vals: list[float] = []
    z_vals: list[float] = []
    for drv in drivers:
        loc_rows = db.execute(
            "SELECT x, y, z FROM location WHERE session_key=%s AND driver_number=%s AND z IS NOT NULL AND z <> 0 ORDER BY timestamp",
            (grade_session_key, drv),
        ).fetchall()
        hint: int | None = None
        for lx, ly, lz in loc_rows:
            s, hint = base.project(float(lx), float(ly), hint)
            s_vals.append(s)
            z_vals.append(float(lz))
    return build_grade_profile(
        s_vals, z_vals, total_length_m=base.total_length_m, coordinate_scale=base.coordinate_scale, bin_size_m=25.0,
    )


def load_track_model(db: Any, meeting_key: int, grade_session_key: int | None = None) -> TrackModel:
    """Load circuit polyline, FIA Straight Mode zone boundaries, curvature, and elevation grade profile."""
    pts = db.execute(
        "SELECT x, y FROM circuit_points WHERE meeting_key=%s ORDER BY point_index",
        (meeting_key,),
    ).fetchall()
    coords = db.execute(
        "SELECT zone_code, x, y, coordinate_scale FROM straight_coordinates "
        "WHERE meeting_key=%s AND grip_mode='normal' ORDER BY zone_code",
        (meeting_key,),
    ).fetchall()
    if not pts or not coords:
        raise ValueError(f"Missing circuit geometry or straight_coordinates for meeting {meeting_key}")

    scale = float(coords[0][3])
    xs = tuple(float(p[0]) for p in pts)
    ys = tuple(float(p[1]) for p in pts)
    cum = [0.0]
    for i in range(1, len(xs)):
        cum.append(cum[-1] + math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]) / scale)
    total_len = cum[-1] + math.hypot(xs[0] - xs[-1], ys[0] - ys[-1]) / scale

    base = TrackModel(
        meeting_key=meeting_key, xs=xs, ys=ys, cum_s=tuple(cum),
        total_length_m=total_len, coordinate_scale=scale,
        zone_starts_m={}, zone_ends_m={}, grade_bins=(), grade_bin_size_m=25.0,
    )
    raw_starts = {str(code): base.project(float(zx), float(zy))[0] for code, zx, zy, _ in coords}
    curvature_bins = build_curvature_profile(xs, ys, tuple(cum), total_length_m=total_len, bin_size_m=25.0)
    zone_starts = refine_zone_starts(raw_starts, curvature_bins, total_len)
    zone_ends = derive_zone_ends(zone_starts, curvature_bins, total_len, braking_margin_m=60.0)
    grade_bins = _sample_grade_bins(db, grade_session_key, base) if grade_session_key is not None else ()

    return TrackModel(
        meeting_key=meeting_key, xs=xs, ys=ys, cum_s=tuple(cum),
        total_length_m=total_len, coordinate_scale=scale,
        zone_starts_m=zone_starts, zone_ends_m=zone_ends,
        grade_bins=grade_bins,
        grade_bin_size_m=total_len / len(grade_bins) if grade_bins else 25.0,
        curvature_bins=curvature_bins,
    )


def _load_session_context(db: Any, session_key: int, pu_config: PowerUnitCircuitConfig) -> _SessionContextTables:
    weather_rows = db.execute(
        "SELECT EXTRACT(EPOCH FROM timestamp), pressure, air_temperature, humidity, wind_speed "
        "FROM weather WHERE session_key=%s ORDER BY timestamp",
        (session_key,),
    ).fetchall()
    w_times = [float(r[0]) for r in weather_rows]
    w_rho = [
        air_density(float(r[1]), float(r[2]), float(r[3]) if r[3] is not None else None)
        if r[1] is not None and r[2] is not None
        else DEFAULT_RHO
        for r in weather_rows
    ]
    w_wind = [float(r[4]) if r[4] is not None else 0.0 for r in weather_rows]
    rc_rows = [
        (float(r[0]), r[1], r[2])
        for r in db.execute(
            "SELECT EXTRACT(EPOCH FROM timestamp), category, message "
            "FROM race_control WHERE session_key=%s ORDER BY event_index",
            (session_key,),
        ).fetchall()
    ]
    sc_windows, overtake_events = parse_race_control_windows(rc_rows)
    return _SessionContextTables(w_times, w_rho, w_wind, sc_windows, overtake_events, pu_config)


def _load_driver_aux(db: Any, session_key: int, drv: int, track: TrackModel) -> _DriverAuxStreams:
    loc_rows = db.execute(
        "SELECT EXTRACT(EPOCH FROM timestamp), x, y "
        "FROM location WHERE session_key=%s AND driver_number=%s AND x IS NOT NULL AND y IS NOT NULL ORDER BY timestamp",
        (session_key, drv),
    ).fetchall()
    loc_times: list[float] = []
    loc_s: list[float] = []
    hint: int | None = None
    for lt, lx, ly in loc_rows:
        s, hint = track.project(float(lx), float(ly), hint)
        loc_times.append(float(lt))
        loc_s.append(s)

    int_rows = db.execute(
        "SELECT EXTRACT(EPOCH FROM timestamp), interval_s, gap_to_leader_s "
        "FROM intervals WHERE session_key=%s AND driver_number=%s ORDER BY timestamp",
        (session_key, drv),
    ).fetchall()
    lap_rows = db.execute(
        "SELECT lap_number, EXTRACT(EPOCH FROM date_start) "
        "FROM laps WHERE session_key=%s AND driver_number=%s AND date_start IS NOT NULL ORDER BY lap_number",
        (session_key, drv),
    ).fetchall()
    stint_rows = [
        (r[0], r[1], r[2])
        for r in db.execute(
            "SELECT lap_start, lap_end, compound FROM stints WHERE session_key=%s AND driver_number=%s ORDER BY stint_number",
            (session_key, drv),
        ).fetchall()
    ]
    return _DriverAuxStreams(
        loc_times=loc_times,
        loc_s=loc_s,
        int_times=[float(r[0]) for r in int_rows],
        int_vals=[(float(r[1]) if r[1] is not None else None, float(r[2]) if r[2] is not None else None) for r in int_rows],
        lap_starts=[float(r[1]) for r in lap_rows],
        lap_nums=[int(r[0]) for r in lap_rows],
        stint_rows=stint_rows,
    )


def _build_track_state(t_i: float, v_ms: float, track: TrackModel, aux: _DriverAuxStreams, pu: PowerUnitCircuitConfig) -> TrackState:
    s_lap = interpolate_s_lap(aux.loc_times, aux.loc_s, t_i, track.total_length_m)
    if s_lap is None:
        return TrackState(None, 0.0, 0.0, None, None, False, False)
    zone, pre_zone = track.classify_zone(s_lap)
    a_lat_g = (v_ms * v_ms * track.curvature_at(s_lap)) / G
    return TrackState(
        s_lap,
        track.grade_at(s_lap),
        a_lat_g,
        zone,
        pre_zone,
        pu.in_power_cut_window(s_lap),
        pu.in_alt1_window(s_lap),
    )


def _build_race_context(t_i: float, sess_ctx: _SessionContextTables, aux: _DriverAuxStreams) -> RaceContext:
    rho, wind = lookup_weather(t_i, sess_ctx.w_times, sess_ctx.w_rho, sess_ctx.w_wind)
    interval_s, gap_leader_s = lookup_interval(t_i, aux.int_times, aux.int_vals)
    lap_num, compound = lookup_lap_compound(t_i, aux.lap_starts, aux.lap_nums, aux.stint_rows)
    return RaceContext(
        is_sc_vsc=is_in_intervals(t_i, sess_ctx.sc_windows),
        overtake_enabled=overtake_state_at(t_i, sess_ctx.overtake_events),
        interval_s=interval_s,
        gap_to_leader_s=gap_leader_s,
        rho=rho,
        wind_speed=wind,
        lap_number=lap_num,
        compound=compound,
    )


def _load_driver_samples(
    db: Any,
    session_key: int,
    drv: int,
    track: TrackModel,
    window_s: float,
    sess_ctx: _SessionContextTables,
) -> list[TelemetrySample]:
    car_rows = db.execute(
        "SELECT EXTRACT(EPOCH FROM timestamp), speed, throttle, brake, n_gear, rpm "
        "FROM car_data WHERE session_key=%s AND driver_number=%s ORDER BY timestamp",
        (session_key, drv),
    ).fetchall()
    if not car_rows:
        return []

    aux = _load_driver_aux(db, session_key, drv, track)
    times = [float(r[0]) for r in car_rows]
    speeds_kmh = [float(r[1]) if r[1] is not None else 0.0 for r in car_rows]
    speeds_ms = [v / 3.6 for v in speeds_kmh]
    gears = [int(r[4]) if r[4] is not None else 0 for r in car_rows]
    a_obs_list = compute_timestamp_slopes(times, speeds_ms, window_s=window_s, causal=False)
    a_causal_list = compute_timestamp_slopes(times, speeds_ms, window_s=window_s, causal=True)
    shift_times = [times[i] for i in range(1, len(times)) if gears[i] != gears[i - 1]]

    samples: list[TelemetrySample] = []
    for i, row in enumerate(car_rows):
        t_i = times[i]
        v_ms = speeds_ms[i]
        a_raw = (v_ms - speeds_ms[i - 1]) / (t_i - times[i - 1]) if (i > 0 and 0.0 < (t_i - times[i - 1]) <= 1.0) else None
        sp = bisect.bisect_left(shift_times, t_i - 0.5)
        car = CarSignal(
            t=t_i, v_ms=v_ms, v_kmh=speeds_kmh[i],
            throttle=float(row[2]) if row[2] is not None else 0.0,
            brake=float(row[3]) if row[3] is not None else 0.0,
            n_gear=gears[i], rpm=float(row[5]) if row[5] is not None else 0.0,
            is_shift=sp < len(shift_times) and shift_times[sp] <= t_i + 0.5,
        )
        accel = AccelSignal(raw=a_raw, obs=a_obs_list[i], causal=a_causal_list[i])
        t_state = _build_track_state(t_i, v_ms, track, aux, sess_ctx.pu_config)
        r_ctx = _build_race_context(t_i, sess_ctx, aux)
        samples.append(TelemetrySample(session_key, drv, car, accel, t_state, r_ctx))
    return samples


def load_session_samples(
    db: Any,
    session_key: int,
    track: TrackModel,
    *,
    window_s: float = 1.2,
    driver_limit: int | None = None,
    pu_config: PowerUnitCircuitConfig | None = None,
) -> dict[int, list[TelemetrySample]]:
    """Load and enrich all driver telemetry samples for one PostgreSQL session."""
    sess_ctx = _load_session_context(db, session_key, pu_config or PowerUnitCircuitConfig())
    driver_nums = [
        int(r[0])
        for r in db.execute(
            "SELECT driver_number FROM session_drivers WHERE session_key=%s ORDER BY driver_number",
            (session_key,),
        ).fetchall()
    ]
    if driver_limit is not None:
        driver_nums = driver_nums[:driver_limit]

    result: dict[int, list[TelemetrySample]] = {}
    for drv in driver_nums:
        samples = _load_driver_samples(db, session_key, drv, track, window_s, sess_ctx)
        if samples:
            result[drv] = samples
    return result

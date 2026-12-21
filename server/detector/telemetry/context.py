"""Time-indexed lookups for lap distance, race control, weather, intervals, and stints."""

from __future__ import annotations

import bisect

from server.detector.physics import DEFAULT_RHO


def interpolate_s_lap(
    loc_times: list[float],
    loc_s: list[float],
    target_t: float,
    total_length_m: float,
    max_gap_s: float = 1.5,
) -> float | None:
    """Interpolate circular lap distance s_lap at target_t from sorted (loc_times, loc_s)."""
    if not loc_times:
        return None
    pos = bisect.bisect_left(loc_times, target_t)
    if pos == 0:
        return loc_s[0] if (loc_times[0] - target_t) <= max_gap_s else None
    if pos >= len(loc_times):
        return loc_s[-1] if (target_t - loc_times[-1]) <= max_gap_s else None
    t0, t1 = loc_times[pos - 1], loc_times[pos]
    if (t1 - t0) > max_gap_s:
        return None
    frac = (target_t - t0) / (t1 - t0) if t1 > t0 else 0.0
    s0, s1 = loc_s[pos - 1], loc_s[pos]
    ds = s1 - s0
    if ds < -0.5 * total_length_m:
        ds += total_length_m
    elif ds > 0.5 * total_length_m:
        ds -= total_length_m
    return (s0 + frac * ds) % total_length_m


def _step_sc_window(
    t: float,
    cat: str,
    msg: str,
    sc_start: float | None,
    in_red_flag: bool,
    sc_windows: list[tuple[float, float]],
) -> tuple[float | None, bool]:
    is_sc_msg = cat == "SAFETYCAR" or "SAFETY CAR" in msg or "VSC" in msg
    if "RED FLAG" in msg or "SESSION ABORTED" in msg:
        return (t if sc_start is None else sc_start), True
    if ("SESSION STARTED" in msg or "STANDING START" in msg or "ROLLING START" in msg) and sc_start is not None:
        sc_windows.append((sc_start, t))
        return None, False
    if is_sc_msg and "DEPLOYED" in msg and sc_start is None:
        return t, in_red_flag
    if is_sc_msg and ("ENDING" in msg or "IN THIS LAP" in msg) and sc_start is not None:
        sc_windows.append((sc_start, t + 20.0))
        return None, False
    if msg == "TRACK CLEAR" and sc_start is not None and not in_red_flag:
        sc_windows.append((sc_start, t))
        return None, False
    return sc_start, in_red_flag


def parse_race_control_windows(
    rc_rows: list[tuple[float, str | None, str | None]],
) -> tuple[list[tuple[float, float]], list[tuple[float, bool]]]:
    """Return (sc_vsc_windows, overtake_transitions) from sorted (t, category, message) rows."""
    sc_windows: list[tuple[float, float]] = []
    sc_start: float | None = None
    in_red_flag = False
    overtake_events: list[tuple[float, bool]] = []

    for t, category, message in rc_rows:
        msg = (message or "").upper()
        cat = (category or "").upper()
        if "OVERTAKE DISABLED" in msg:
            overtake_events.append((t, False))
        elif "OVERTAKE ENABLED" in msg:
            overtake_events.append((t, True))
        sc_start, in_red_flag = _step_sc_window(t, cat, msg, sc_start, in_red_flag, sc_windows)
    if sc_start is not None and rc_rows:
        sc_windows.append((sc_start, rc_rows[-1][0] + 60.0))
    return sc_windows, overtake_events


def is_in_intervals(t: float, windows: list[tuple[float, float]]) -> bool:
    return any(lo <= t <= hi for lo, hi in windows)


def overtake_state_at(t: float, events: list[tuple[float, bool]]) -> bool:
    idx = bisect.bisect_right(events, t, key=lambda ev: ev[0]) - 1
    return events[idx][1] if idx >= 0 else True


def lookup_weather(t_i: float, w_times: list[float], w_rho: list[float], w_wind: list[float]) -> tuple[float, float]:
    if not w_times:
        return DEFAULT_RHO, 0.0
    wi = max(0, bisect.bisect_right(w_times, t_i) - 1)
    return w_rho[wi], w_wind[wi]


def lookup_interval(
    t_i: float,
    int_times: list[float],
    int_vals: list[tuple[float | None, float | None]],
) -> tuple[float | None, float | None]:
    if not int_times:
        return None, None
    ii = bisect.bisect_right(int_times, t_i) - 1
    if ii < 0 or (t_i - int_times[ii]) > 10.0:
        return None, None
    return int_vals[ii]


def lookup_lap_compound(
    t_i: float,
    lap_starts: list[float],
    lap_nums: list[int],
    stint_rows: list[tuple[int | None, int | None, str | None]],
) -> tuple[int | None, str | None]:
    if not lap_starts:
        return None, None
    li = bisect.bisect_right(lap_starts, t_i) - 1
    if li < 0:
        return None, None
    lap_num = lap_nums[li]
    for ls, le, comp in stint_rows:
        if ls is not None and le is not None and ls <= lap_num <= le:
            return lap_num, comp
    return lap_num, None

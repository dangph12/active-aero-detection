"""Timestamp-aware longitudinal acceleration derivatives and change-point contrast scores."""

from __future__ import annotations


def _window_ols_slope(
    times: list[float],
    speeds_ms: list[float],
    w_start: int,
    w_end: int,
    t_ref: float,
) -> float | None:
    count = w_end - w_start + 1
    st = sv = stt = stv = 0.0
    for j in range(w_start, w_end + 1):
        # Center around t_ref to avoid catastrophic cancellation on large UTC epoch seconds
        dt = times[j] - t_ref
        v = speeds_ms[j]
        st += dt
        sv += v
        stt += dt * dt
        stv += dt * v
    denom = count * stt - st * st
    return (count * stv - st * sv) / denom if denom > 1e-9 else None


def compute_timestamp_slopes(
    times: list[float],
    speeds_ms: list[float],
    *,
    window_s: float = 1.2,
    causal: bool = False,
    min_points: int = 3,
    max_gap_s: float = 1.0,
) -> list[float | None]:
    """Compute longitudinal acceleration dv/dt via timestamp-aware local OLS regression."""
    n = len(times)
    out: list[float | None] = [None] * n
    half = window_s / 2.0
    left = 0
    right = 0

    for i in range(n):
        t_i = times[i]
        lo_t = (t_i - window_s) if causal else (t_i - half)
        hi_t = t_i if causal else (t_i + half)

        while left < n and times[left] < lo_t:
            left += 1
        right = max(right, i)
        while right + 1 < n and times[right + 1] <= hi_t:
            right += 1

        w_start = i
        while w_start > left and (times[w_start] - times[w_start - 1]) <= max_gap_s:
            w_start -= 1
        w_end = i
        while w_end < right and (times[w_end + 1] - times[w_end]) <= max_gap_s:
            w_end += 1

        if (w_end - w_start + 1) >= min_points:
            out[i] = _window_ols_slope(times, speeds_ms, w_start, w_end, t_i)
    return out


def _in_side_bounds(
    t_j: float,
    prev_t: float,
    step: int,
    bound_lo: float,
    bound_hi: float,
    max_gap_s: float,
) -> bool:
    if step < 0 and t_j < bound_lo:
        return False
    if step > 0 and t_j > bound_hi:
        return False
    return abs(t_j - prev_t) <= max_gap_s


def _collect_side_values(
    times: list[float],
    values: list[float | None],
    start_idx: int,
    step: int,
    bound_lo: float,
    bound_hi: float,
    max_gap_s: float,
) -> list[float]:
    collected: list[float] = []
    n = len(times)
    j = start_idx
    prev_t = times[start_idx]
    while 0 <= j < n and _in_side_bounds(times[j], prev_t, step, bound_lo, bound_hi, max_gap_s):
        t_j = times[j]
        prev_t = t_j
        val = values[j]
        if val is not None and bound_lo <= t_j <= bound_hi:
            collected.append(val)
        j += step
    return collected


def _changepoint_at(
    times: list[float],
    values: list[float | None],
    i: int,
    half_window_s: float,
    causal: bool,
    min_points_per_side: int,
    max_gap_s: float,
) -> float | None:
    if values[i] is None:
        return None
    t_i = times[i]
    eps = 1e-9
    if causal:
        pre_vals = _collect_side_values(times, values, i, -1, t_i - 2.0 * half_window_s, t_i - half_window_s - eps, max_gap_s)
        post_vals = _collect_side_values(times, values, i, -1, t_i - half_window_s, t_i, max_gap_s)
    else:
        pre_vals = _collect_side_values(times, values, i, -1, t_i - half_window_s, t_i - eps, max_gap_s)
        post_vals = _collect_side_values(times, values, i, 1, t_i, t_i + half_window_s, max_gap_s)
    if len(pre_vals) < min_points_per_side or len(post_vals) < min_points_per_side:
        return None
    return (sum(post_vals) / len(post_vals)) - (sum(pre_vals) / len(pre_vals))


def compute_changepoint_scores(
    times: list[float],
    values: list[float | None],
    *,
    half_window_s: float = 1.0,
    causal: bool = False,
    min_points_per_side: int = 2,
    max_gap_s: float = 1.0,
) -> list[float | None]:
    """Compute local step-contrast score: mean(after) - mean(before)."""
    return [
        _changepoint_at(times, values, i, half_window_s, causal, min_points_per_side, max_gap_s)
        for i in range(len(times))
    ]

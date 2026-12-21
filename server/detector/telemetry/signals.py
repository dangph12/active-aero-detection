"""Timestamp-aware longitudinal acceleration derivatives, EWMA smoothing, and change-point scores."""

from __future__ import annotations

import math

from server.detector.telemetry.savgol import (
    compute_savgol_irregular,
    compute_savgol_uniform,
    sliding_window_bounds,
    window_ols_slope,
)


def compute_raw_diff(
    times: list[float],
    speeds_ms: list[float],
    *,
    max_gap_s: float = 1.0,
) -> list[float | None]:
    """Compute causal backward finite difference dv/dt on native irregular timestamps."""
    n = len(times)
    out: list[float | None] = [None] * n
    for i in range(1, n):
        dt = times[i] - times[i - 1]
        if 0.0 < dt <= max_gap_s:
            out[i] = (speeds_ms[i] - speeds_ms[i - 1]) / dt
    return out


def _ewma_step(prev: float | None, val: float | None, dt: float, tau_s: float) -> float | None:
    if val is None:
        return None
    if prev is None or tau_s <= 0.0:
        return val
    alpha = 1.0 - math.exp(-dt / tau_s)
    return alpha * val + (1.0 - alpha) * prev


def compute_ewma_accel(
    times: list[float],
    speeds_ms: list[float],
    *,
    tau_s: float = 0.6,
    max_gap_s: float = 1.0,
) -> list[float | None]:
    """Compute causal time-aware EWMA over raw finite-difference acceleration."""
    raw = compute_raw_diff(times, speeds_ms, max_gap_s=max_gap_s)
    n = len(times)
    out: list[float | None] = [None] * n
    prev: float | None = None
    for i in range(n):
        dt = times[i] - times[i - 1] if i > 0 else 0.0
        prev = _ewma_step(prev, raw[i], dt, tau_s)
        out[i] = prev
    return out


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
    bounds = sliding_window_bounds(times, window_s, causal, max_gap_s)
    return [
        window_ols_slope(times, speeds_ms, ws, we, times[i]) if (we - ws + 1) >= min_points else None
        for i, (ws, we) in enumerate(bounds)
    ]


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


__all__ = [
    "compute_changepoint_scores",
    "compute_ewma_accel",
    "compute_raw_diff",
    "compute_savgol_irregular",
    "compute_savgol_uniform",
    "compute_timestamp_slopes",
]

"""Savitzky-Golay local polynomial derivatives on irregular and uniform grids."""

from __future__ import annotations

import bisect
import math


def _solve_3x3(m: list[list[float]], rhs: list[float]) -> tuple[float, float, float] | None:
    """Solve a 3x3 linear system using Cramer's rule; return None if ill-conditioned."""
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, k = m[2]
    det = a * (e * k - f * h) - b * (d * k - f * g) + c * (d * h - e * g)
    if abs(det) <= 1e-12:
        return None
    r0, r1, r2 = rhs
    d0 = r0 * (e * k - f * h) - b * (r1 * k - f * r2) + c * (r1 * h - e * r2)
    d1 = a * (r1 * k - f * r2) - r0 * (d * k - f * g) + c * (d * r2 - r1 * g)
    d2 = a * (e * r2 - r1 * h) - b * (d * r2 - r1 * g) + r0 * (d * h - e * g)
    return d0 / det, d1 / det, d2 / det


def window_ols_slope(
    times: list[float],
    speeds_ms: list[float],
    w_start: int,
    w_end: int,
    t_ref: float,
) -> float | None:
    """Fit v(dt) = c0 + c1*dt around t_ref and return c1 = dv/dt."""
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


def window_poly2_slope(
    times: list[float],
    speeds_ms: list[float],
    w_start: int,
    w_end: int,
    t_ref: float,
) -> float | None:
    """Fit v(dt) = c0 + c1*dt + c2*dt^2 around t_ref and return c1 = dv/dt at t_ref."""
    count = float(w_end - w_start + 1)
    s1 = s2 = s3 = s4 = 0.0
    y0 = y1 = y2 = 0.0
    for j in range(w_start, w_end + 1):
        dt = times[j] - t_ref
        dt2 = dt * dt
        v = speeds_ms[j]
        s1 += dt
        s2 += dt2
        s3 += dt2 * dt
        s4 += dt2 * dt2
        y0 += v
        y1 += dt * v
        y2 += dt2 * v
    sol = _solve_3x3([[count, s1, s2], [s1, s2, s3], [s2, s3, s4]], [y0, y1, y2])
    return sol[1] if sol is not None else None


def sliding_window_bounds(
    times: list[float],
    window_s: float,
    causal: bool,
    max_gap_s: float,
) -> list[tuple[int, int]]:
    """Compute contiguous [w_start, w_end] index bounds around each timestamp."""
    n = len(times)
    bounds: list[tuple[int, int]] = []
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
        bounds.append((w_start, w_end))
    return bounds


def compute_savgol_irregular(
    times: list[float],
    speeds_ms: list[float],
    *,
    window_s: float = 1.2,
    poly_order: int = 2,
    causal: bool = True,
    min_points: int = 4,
    max_gap_s: float = 1.0,
) -> list[float | None]:
    """Compute timestamp-aware local polynomial (Savitzky-Golay) derivative dv/dt."""
    slope_fn = window_ols_slope if poly_order == 1 else window_poly2_slope
    req_pts = min_points if poly_order == 1 else max(min_points, 3)
    bounds = sliding_window_bounds(times, window_s, causal, max_gap_s)
    return [
        slope_fn(times, speeds_ms, ws, we, times[i]) if (we - ws + 1) >= req_pts else None
        for i, (ws, we) in enumerate(bounds)
    ]


def _contiguous_segments(times: list[float], max_gap_s: float) -> list[tuple[int, int]]:
    n = len(times)
    if n == 0:
        return []
    segments: list[tuple[int, int]] = []
    start = 0
    for i in range(1, n):
        if (times[i] - times[i - 1]) > max_gap_s:
            segments.append((start, i - 1))
            start = i
    segments.append((start, n - 1))
    return segments


def _interp_linear(xs: list[float], ys: list[float], x: float) -> float:
    idx = bisect.bisect_left(xs, x)
    if idx <= 0:
        return ys[0]
    if idx >= len(xs):
        return ys[-1]
    x0, x1 = xs[idx - 1], xs[idx]
    span = x1 - x0
    frac = (x - x0) / span if span > 1e-12 else 0.0
    return ys[idx - 1] * (1.0 - frac) + ys[idx] * frac


def _interp_grid_accel(grid_a: list[float | None], t0: float, dt_s: float, t_val: float) -> float | None:
    n_grid = len(grid_a)
    pos = (t_val - t0) / dt_s
    k0 = int(math.floor(pos))
    k1 = min(n_grid - 1, k0 + 1)
    a0 = grid_a[k0] if 0 <= k0 < n_grid else None
    a1 = grid_a[k1] if 0 <= k1 < n_grid else None
    if a0 is not None and a1 is not None:
        frac = pos - k0
        return a0 * (1.0 - frac) + a1 * frac
    return a0


def _savgol_uniform_segment(
    seg_t: list[float],
    seg_v: list[float],
    dt_s: float,
    window_pts: int,
    poly_order: int,
    causal: bool,
) -> list[float | None]:
    t0, t1 = seg_t[0], seg_t[-1]
    n_grid = int(math.floor((t1 - t0) / dt_s)) + 1
    if n_grid < window_pts:
        return [None] * len(seg_t)
    grid_t = [t0 + k * dt_s for k in range(n_grid)]
    grid_v = [_interp_linear(seg_t, seg_v, gt) for gt in grid_t]
    half_pts = window_pts // 2
    slope_fn = window_ols_slope if poly_order == 1 else window_poly2_slope
    grid_a: list[float | None] = [None] * n_grid
    for k in range(n_grid):
        lo = (k - window_pts + 1) if causal else (k - half_pts)
        hi = k if causal else (k + half_pts)
        if lo >= 0 and hi < n_grid:
            grid_a[k] = slope_fn(grid_t, grid_v, lo, hi, grid_t[k])
    return [_interp_grid_accel(grid_a, t0, dt_s, t_val) for t_val in seg_t]


def compute_savgol_uniform(
    times: list[float],
    speeds_ms: list[float],
    *,
    dt_s: float = 0.25,
    window_pts: int = 5,
    poly_order: int = 2,
    causal: bool = True,
    max_gap_s: float = 1.0,
) -> list[float | None]:
    """Resample speed to uniform grid dt_s per contiguous segment and apply Savitzky-Golay dv/dt."""
    out: list[float | None] = [None] * len(times)
    for start, end in _contiguous_segments(times, max_gap_s):
        seg_a = _savgol_uniform_segment(
            times[start : end + 1],
            speeds_ms[start : end + 1],
            dt_s,
            window_pts,
            poly_order,
            causal,
        )
        for offset, val in enumerate(seg_a):
            out[start + offset] = val
    return out

"""Filter suite definition and synthetic ramp/quantization latency benchmark."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from server.detector.telemetry import (
    compute_ewma_accel,
    compute_raw_diff,
    compute_savgol_irregular,
    compute_savgol_uniform,
    compute_timestamp_slopes,
)

FilterFn = Callable[[list[float], list[float]], list[float | None]]


@dataclass(frozen=True)
class FilterSpec:
    name: str
    family: str
    causal: bool
    fn: FilterFn


def build_filter_suite() -> list[FilterSpec]:
    """Return the canonical Phase 4 candidate derivative/smoothing filters."""
    return [
        FilterSpec("raw_diff", "finite_diff", True, lambda t, v: compute_raw_diff(t, v)),
        FilterSpec("ewma_tau0.4", "ewma", True, lambda t, v: compute_ewma_accel(t, v, tau_s=0.4)),
        FilterSpec("ewma_tau0.6", "ewma", True, lambda t, v: compute_ewma_accel(t, v, tau_s=0.6)),
        FilterSpec("ewma_tau0.8", "ewma", True, lambda t, v: compute_ewma_accel(t, v, tau_s=0.8)),
        FilterSpec("ols_causal_0.8s", "ols", True, lambda t, v: compute_timestamp_slopes(t, v, window_s=0.8, causal=True)),
        FilterSpec("ols_causal_1.0s", "ols", True, lambda t, v: compute_timestamp_slopes(t, v, window_s=1.0, causal=True)),
        FilterSpec("ols_causal_1.2s", "ols", True, lambda t, v: compute_timestamp_slopes(t, v, window_s=1.2, causal=True)),
        FilterSpec("ols_causal_1.4s", "ols", True, lambda t, v: compute_timestamp_slopes(t, v, window_s=1.4, causal=True)),
        FilterSpec("ols_causal_1.6s", "ols", True, lambda t, v: compute_timestamp_slopes(t, v, window_s=1.6, causal=True)),
        FilterSpec("savgol_irreg_p2_1.2s", "savgol_irreg", True, lambda t, v: compute_savgol_irregular(t, v, window_s=1.2, poly_order=2, causal=True)),
        FilterSpec("savgol_irreg_p2_1.6s", "savgol_irreg", True, lambda t, v: compute_savgol_irregular(t, v, window_s=1.6, poly_order=2, causal=True)),
        FilterSpec("savgol_irreg_p2_2.0s", "savgol_irreg", True, lambda t, v: compute_savgol_irregular(t, v, window_s=2.0, poly_order=2, causal=True)),
        FilterSpec("savgol_unif_p1_5pt", "savgol_unif", True, lambda t, v: compute_savgol_uniform(t, v, dt_s=0.25, window_pts=5, poly_order=1, causal=True)),
        FilterSpec("savgol_unif_p2_5pt", "savgol_unif", True, lambda t, v: compute_savgol_uniform(t, v, dt_s=0.25, window_pts=5, poly_order=2, causal=True)),
        FilterSpec("savgol_unif_p2_7pt", "savgol_unif", True, lambda t, v: compute_savgol_uniform(t, v, dt_s=0.25, window_pts=7, poly_order=2, causal=True)),
        FilterSpec("ols_centered_1.2s", "ols_ref", False, lambda t, v: compute_timestamp_slopes(t, v, window_s=1.2, causal=False)),
        FilterSpec("savgol_unif_cent_p2_5pt", "savgol_ref", False, lambda t, v: compute_savgol_uniform(t, v, dt_s=0.25, window_pts=5, poly_order=2, causal=False)),
    ]


def _generate_irregular_times(duration_s: float, rng: random.Random) -> list[float]:
    dt_pool = (0.16, 0.20, 0.24, 0.24, 0.24, 0.28, 0.32, 0.40)
    times = [0.0]
    while times[-1] < duration_s:
        times.append(round(times[-1] + rng.choice(dt_pool), 4))
    return times


def _simulate_ramp_speed(
    times: list[float],
    *,
    v0_ms: float = 72.0,
    a_base: float = 1.5,
    delta_a: float = 0.90,
    t_onset: float = 6.0,
    ramp_s: float = 0.4,
    quantize_kmh: bool = True,
) -> tuple[list[float], list[float]]:
    speeds: list[float] = []
    true_a: list[float] = []
    v = v0_ms
    prev_t = times[0]
    for t in times:
        dt = t - prev_t
        prev_t = t
        if t <= t_onset:
            a_curr = a_base
        elif t < t_onset + ramp_s:
            a_curr = a_base + delta_a * ((t - t_onset) / ramp_s)
        else:
            a_curr = a_base + delta_a
        v += a_curr * dt
        v_meas = round(v * 3.6) / 3.6 if quantize_kmh else v
        speeds.append(v_meas)
        true_a.append(a_curr)
    return speeds, true_a


def _first_crossing_lag(
    times: list[float],
    est: list[float | None],
    t_onset: float,
    target_val: float,
) -> float | None:
    for t, val in zip(times, est, strict=True):
        if t >= t_onset and val is not None and val >= target_val:
            return t - t_onset
    return None


def _run_one_synthetic_trial(spec: FilterSpec, rng: random.Random) -> tuple[float | None, float | None, float | None]:
    times = _generate_irregular_times(14.0, rng)
    speeds, _ = _simulate_ramp_speed(times, v0_ms=72.0, a_base=1.5, delta_a=0.90, t_onset=6.0, ramp_s=0.4, quantize_kmh=True)
    est = spec.fn(times, speeds)
    pre_errs = [val - 1.5 for t, val in zip(times, est, strict=True) if 2.0 <= t <= 5.8 and val is not None]
    noise_std = math.sqrt(sum(e * e for e in pre_errs) / len(pre_errs)) if pre_errs else None
    lag50 = _first_crossing_lag(times, est, 6.0, 1.5 + 0.45)
    lag80 = _first_crossing_lag(times, est, 6.0, 1.5 + 0.72)
    return noise_std, lag50, lag80


def benchmark_synthetic_filters(suite: list[FilterSpec], *, trials: int = 80, seed: int = 2026) -> list[dict[str, Any]]:
    """Measure quantization noise RMS and 50%/80% ramp response lag under irregular sampling."""
    raw_noise: float | None = None
    rows: list[dict[str, Any]] = []
    for spec in suite:
        rng = random.Random(seed)
        results = [_run_one_synthetic_trial(spec, rng) for _ in range(trials)]
        noises = [r[0] for r in results if r[0] is not None]
        lags50 = [r[1] for r in results if r[1] is not None]
        lags80 = [r[2] for r in results if r[2] is not None]
        mean_noise = sum(noises) / len(noises) if noises else float("nan")
        if spec.name == "raw_diff":
            raw_noise = mean_noise
        reduction_pct = (1.0 - mean_noise / raw_noise) * 100.0 if raw_noise and math.isfinite(mean_noise) else 0.0
        rows.append({
            "filter": spec.name,
            "family": spec.family,
            "causal": spec.causal,
            "quant_noise_rms": round(mean_noise, 4),
            "noise_reduction_pct": round(reduction_pct, 1),
            "lag_50_s": round(sum(lags50) / len(lags50), 3) if lags50 else None,
            "lag_80_s": round(sum(lags80) / len(lags80), 3) if lags80 else None,
        })
    return rows

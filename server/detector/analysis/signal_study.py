"""Signal processing benchmark CLI and real-session filter evaluation.

Run via:
    python -m server.detector.analysis.signal_study --meeting-key 1289 [--sessions 11321 11326] [--json-out path.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from server.db import load
from server.detector.analysis.filter_benchmark import (
    FilterSpec,
    benchmark_synthetic_filters,
    build_filter_suite,
)
from server.detector.analysis.mask_audit import analyze_masks
from server.detector.analysis.metrics import (
    is_clean_full_throttle,
    is_free_air,
    roc_auc,
    summarize,
    tpr_at_fpr,
)
from server.detector.physics import DEFAULT_A_ROLL, ZBaselineModel, fit_z_baseline
from server.detector.telemetry import (
    TelemetrySample,
    load_pu_config,
    load_session_samples,
    load_track_model,
)


def analyze_sampling_jitter(by_driver: dict[int, list[TelemetrySample]]) -> dict[str, Any]:
    """Quantify irregular timestamp spacing, duplicates, and >1s dropouts."""
    raw_dts = [
        samples[i].car.t - samples[i - 1].car.t
        for samples in by_driver.values()
        for i in range(1, len(samples))
    ]
    dts = [dt for dt in raw_dts if dt > 0.0]
    gap_gt_05s = sum(1 for dt in dts if dt > 0.5)
    gap_gt_1s = sum(1 for dt in dts if dt > 1.0)
    total = len(raw_dts)
    return {
        "total_intervals": total,
        "zero_or_neg_dt": total - len(dts),
        "gt_05s_count": gap_gt_05s,
        "gt_05s_pct": round(100.0 * gap_gt_05s / total, 3) if total else 0.0,
        "gt_1s_count": gap_gt_1s,
        "gt_1s_pct": round(100.0 * gap_gt_1s / total, 3) if total else 0.0,
        "dt_stats": summarize(dts),
    }


def _collect_driver_z_obs(
    samples: list[TelemetrySample],
    accels: list[float | None],
) -> list[tuple[float, float, float]]:
    return [
        (s.car.v_ms, a_val, s.track.grade)
        for s, a_val in zip(samples, accels, strict=True)
        if a_val is not None
        and is_clean_full_throttle(s)
        and is_free_air(s)
        and s.track.zone is None
        and not s.track.in_pu_cut
        and 180.0 <= s.car.v_kmh <= 310.0
    ]


def _fit_driver_or_fallback(
    obs: list[tuple[float, float, float]],
    fallback: ZBaselineModel,
) -> ZBaselineModel:
    if len(obs) < 60:
        return fallback
    try:
        fitted = fit_z_baseline(obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    except ValueError:
        return fallback
    return fitted if 0.0002 <= fitted.k_z <= 0.0020 else fallback


def _fit_driver_models_for_accel(
    by_driver: dict[int, list[TelemetrySample]],
    accel_by_driver: dict[int, list[float | None]],
) -> tuple[ZBaselineModel, dict[int, ZBaselineModel]]:
    obs_by_drv = {
        drv: _collect_driver_z_obs(samples, accel_by_driver[drv])
        for drv, samples in by_driver.items()
    }
    global_obs = [row for rows in obs_by_drv.values() for row in rows]
    global_model = fit_z_baseline(global_obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    driver_models = {drv: _fit_driver_or_fallback(obs, global_model) for drv, obs in obs_by_drv.items()}
    return global_model, driver_models


def _split_driver_residuals(
    samples: list[TelemetrySample],
    accels: list[float | None],
    model: ZBaselineModel,
) -> tuple[list[float], list[float]]:
    eligible = [
        (s, a_val)
        for s, a_val in zip(samples, accels, strict=True)
        if a_val is not None and is_clean_full_throttle(s) and is_free_air(s) and s.car.v_kmh >= 250.0
    ]
    z_neg: list[float] = []
    x_pos: list[float] = []
    for s, a_val in eligible:
        res = a_val - model.predict(s.car.v_ms, s.track.grade)
        if s.track.zone is not None:
            x_pos.append(res)
        elif not s.track.in_pu_cut:
            z_neg.append(res)
    return z_neg, x_pos


def evaluate_filters_on_session(
    by_driver: dict[int, list[TelemetrySample]],
    suite: list[FilterSpec],
) -> list[dict[str, Any]]:
    """Evaluate each candidate filter on real Silverstone telemetry (σ_Z, AUC, TPR@5%FPR)."""
    times_by_drv = {d: [s.car.t for s in ss] for d, ss in by_driver.items()}
    speeds_by_drv = {d: [s.car.v_ms for s in ss] for d, ss in by_driver.items()}
    rows: list[dict[str, Any]] = []
    for spec in suite:
        accel_by_drv = {d: spec.fn(times_by_drv[d], speeds_by_drv[d]) for d in by_driver}
        _, driver_models = _fit_driver_models_for_accel(by_driver, accel_by_drv)
        z_neg: list[float] = []
        x_pos: list[float] = []
        for drv, samples in by_driver.items():
            d_neg, d_pos = _split_driver_residuals(samples, accel_by_drv[drv], driver_models[drv])
            z_neg.extend(d_neg)
            x_pos.extend(d_pos)
        z_stats = summarize(z_neg)
        x_stats = summarize(x_pos)
        _, tpr = tpr_at_fpr(z_neg, x_pos, target_fpr=0.05)
        rows.append({
            "filter": spec.name,
            "family": spec.family,
            "causal": spec.causal,
            "z_std": z_stats.get("std"),
            "z_iqr": z_stats.get("iqr"),
            "z_median": z_stats.get("median"),
            "x_median": x_stats.get("median"),
            "auc": roc_auc(z_neg, x_pos),
            "tpr_at_5pct_fpr": tpr,
        })
    return rows


def _analyze_db_sessions(
    meeting_key: int,
    sessions: list[int] | None,
    driver_limit: int | None,
    suite: list[FilterSpec],
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    with load.connection() as db:
        session_keys: list[int] = sessions or [
            int(r[0])
            for r in db.execute(
                "SELECT session_key FROM sessions WHERE meeting_key=%s ORDER BY session_key",
                (meeting_key,),
            ).fetchall()
        ]
        if not session_keys:
            raise SystemExit(f"No loaded sessions found for meeting_key={meeting_key}")
        pu_config = load_pu_config(db, meeting_key)
        track = load_track_model(db, meeting_key, grade_session_key=session_keys[-1])
        for sk in session_keys:
            by_driver = load_session_samples(
                db, sk, track, window_s=1.2, driver_limit=driver_limit, pu_config=pu_config,
            )
            results[str(sk)] = {
                "sampling_jitter": analyze_sampling_jitter(by_driver),
                "filter_comparison": evaluate_filters_on_session(by_driver, suite),
                "mask_analysis": analyze_masks(by_driver),
            }
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Signal processing filter and mask benchmark")
    parser.add_argument("--meeting-key", type=int, default=1289)
    parser.add_argument("--sessions", type=int, nargs="+", default=None)
    parser.add_argument("--driver-limit", type=int, default=None)
    parser.add_argument("--synthetic-only", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    suite = build_filter_suite()
    sessions_report = (
        {}
        if args.synthetic_only
        else _analyze_db_sessions(args.meeting_key, args.sessions, args.driver_limit, suite)
    )
    report: dict[str, Any] = {
        "meeting_key": args.meeting_key,
        "synthetic_benchmark": benchmark_synthetic_filters(suite),
        "sessions": sessions_report,
    }

    text = json.dumps(report, indent=2)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text, encoding="utf-8")
        print(f"Wrote signal study results to {args.json_out}")
    else:
        print(text)


__all__ = [
    "FilterSpec",
    "analyze_masks",
    "analyze_sampling_jitter",
    "benchmark_synthetic_filters",
    "build_filter_suite",
    "evaluate_filters_on_session",
]


if __name__ == "__main__":
    main()

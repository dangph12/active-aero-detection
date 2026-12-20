"""Residual analysis & X-mode identifiability orchestrator and CLI.

Run via:
    python -m server.detector.analysis.identifiability --meeting-key <id> [--sessions <id> ...] [--json-out path.json]
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from server.db import load
from server.detector.analysis.confounders import analyze_confounders
from server.detector.analysis.metrics import (
    is_clean_full_throttle,
    is_free_air,
    roc_auc,
    summarize,
    tpr_at_fpr,
)
from server.detector.analysis.sensitivity import (
    fit_driver_models,
    kz_sensitivity_sweep,
    residual_split,
)
from server.detector.physics import (
    DEFAULT_A_ROLL,
    PowerUnitCircuitConfig,
    ZBaselineModel,
    fit_coasting_kz,
    fit_z_baseline,
)
from server.detector.telemetry import (
    TelemetrySample,
    TrackModel,
    load_pu_config,
    load_session_samples,
    load_track_model,
)


def _zone_and_speed_breakdowns(
    all_samples: list[TelemetrySample],
    driver_models: dict[int, ZBaselineModel],
    track: TrackModel,
    neg_drv: list[float],
) -> tuple[dict[str, Any], dict[str, Any]]:
    zone_breakdown: dict[str, Any] = {}
    for code in sorted(track.zone_starts_m):
        in_vals = [
            s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, s.track.grade)
            for s in all_samples
            if is_clean_full_throttle(s) and is_free_air(s) and s.track.zone == code and s.car.v_kmh >= 220.0 and s.accel.obs is not None
        ]
        pre_vals = [
            s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, s.track.grade)
            for s in all_samples
            if is_clean_full_throttle(s) and is_free_air(s) and s.track.pre_zone == f"PRE_{code}" and s.track.zone is None and s.car.v_kmh >= 180.0 and s.accel.obs is not None
        ]
        zone_breakdown[code] = {
            "in_zone": summarize(in_vals),
            "pre_zone": summarize(pre_vals),
            "auc_vs_global_z": roc_auc(neg_drv, in_vals),
        }

    speed_bands = ((200.0, 250.0), (250.0, 280.0), (280.0, 300.0), (300.0, 400.0))
    speed_breakdown: dict[str, Any] = {}
    for lo, hi in speed_bands:
        label = f"{int(lo)}-{int(hi) if hi < 400 else '350+'} km/h"
        band_neg = [
            s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, s.track.grade)
            for s in all_samples
            if is_clean_full_throttle(s) and is_free_air(s) and s.track.zone is None and not s.track.in_pu_cut and lo <= s.car.v_kmh < hi and s.accel.obs is not None
        ]
        band_pos = [
            s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, s.track.grade)
            for s in all_samples
            if is_clean_full_throttle(s) and is_free_air(s) and s.track.zone is not None and lo <= s.car.v_kmh < hi and s.accel.obs is not None
        ]
        thr, tpr = tpr_at_fpr(band_neg, band_pos, 0.05)
        speed_breakdown[label] = {
            "z_out": summarize(band_neg),
            "x_in": summarize(band_pos),
            "auc": roc_auc(band_neg, band_pos),
            "thr_5pct_fpr": thr,
            "tpr_at_5pct_fpr": tpr,
        }
    return zone_breakdown, speed_breakdown


def analyze_session(
    db: Any,
    session_key: int,
    track: TrackModel,
    *,
    window_s: float = 1.2,
    driver_limit: int | None = None,
    pu_config: PowerUnitCircuitConfig | None = None,
) -> dict[str, Any]:
    """Run the complete residual & identifiability analysis suite for one session."""
    by_driver = load_session_samples(
        db, session_key, track, window_s=window_s, driver_limit=driver_limit, pu_config=pu_config,
    )
    all_samples = [s for samples in by_driver.values() for s in samples]

    z_clean = [
        s for s in all_samples
        if is_clean_full_throttle(s) and is_free_air(s) and s.track.zone is None and not s.track.in_pu_cut and s.car.v_kmh >= 200.0
    ]
    accel_comparison = {
        "a_raw": summarize([s.accel.raw for s in z_clean if s.accel.raw is not None]),
        "a_obs_centered": summarize([s.accel.obs for s in z_clean if s.accel.obs is not None]),
        "a_causal": summarize([s.accel.causal for s in z_clean if s.accel.causal is not None]),
    }

    z_fit_obs = [
        (s.car.v_ms, s.accel.obs, s.track.grade)
        for s in all_samples
        if is_clean_full_throttle(s) and is_free_air(s) and s.track.zone is None and not s.track.in_pu_cut
        and 180.0 <= s.car.v_kmh <= 310.0 and s.accel.obs is not None
    ]
    z_fit_unmasked = [
        (s.car.v_ms, s.accel.obs, s.track.grade)
        for s in all_samples
        if is_clean_full_throttle(s, max_lat_g=99.0) and is_free_air(s) and s.track.zone is None and not s.track.in_pu_cut
        and 180.0 <= s.car.v_kmh <= 310.0 and s.accel.obs is not None
    ]
    global_taper = fit_z_baseline(z_fit_obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    global_flat = fit_z_baseline(z_fit_obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=False)
    global_unmasked = fit_z_baseline(z_fit_unmasked, a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    driver_models = fit_driver_models(by_driver, global_taper)

    coasting_obs = [
        (s.car.v_ms, s.accel.obs, s.track.grade)
        for s in all_samples
        if s.car.throttle == 0.0 and s.car.brake == 0.0 and not s.ctx.is_sc_vsc and not s.car.is_shift and s.accel.obs is not None and s.car.v_kmh >= 150.0
    ]
    try:
        ck, cn = fit_coasting_kz(coasting_obs)
        coasting_kz: dict[str, Any] = {"k_z": round(ck, 6), "n": cn}
    except ValueError:
        coasting_kz = {"k_z": None, "n": len(coasting_obs)}

    neg_global, pos_global = residual_split(by_driver, {d: global_taper for d in by_driver}, min_speed_kmh=250.0)
    neg_drv, pos_drv = residual_split(by_driver, driver_models, min_speed_kmh=250.0)
    z_res_with_grade = [s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, s.track.grade) for s in z_clean if s.accel.obs is not None]
    z_res_no_grade = [s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, 0.0) for s in z_clean if s.accel.obs is not None]
    zone_breakdown, speed_breakdown = _zone_and_speed_breakdowns(all_samples, driver_models, track, neg_drv)

    return {
        "session_key": session_key,
        "window_s": window_s,
        "drivers_analyzed": len(by_driver),
        "total_samples": len(all_samples),
        "accel_smoothing_z_mode": accel_comparison,
        "baselines": {
            "global_taper": asdict(global_taper),
            "global_flat": asdict(global_flat),
            "global_unmasked_with_corners": asdict(global_unmasked),
            "coasting_kz": coasting_kz,
            "per_driver_kz_summary": summarize([m.k_z for m in driver_models.values()]),
        },
        "residuals_250plus_free_air": {
            "global_model": {
                "z_out": summarize(neg_global),
                "x_in": summarize(pos_global),
                "auc": roc_auc(neg_global, pos_global),
                "tpr_at_5pct_fpr": tpr_at_fpr(neg_global, pos_global, 0.05)[1],
            },
            "per_driver_model": {
                "z_out": summarize(neg_drv),
                "x_in": summarize(pos_drv),
                "auc": roc_auc(neg_drv, pos_drv),
                "thr_5pct_fpr": tpr_at_fpr(neg_drv, pos_drv, 0.05)[0],
                "tpr_at_5pct_fpr": tpr_at_fpr(neg_drv, pos_drv, 0.05)[1],
            },
        },
        "grade_impact_z_mode": {
            "with_grade": summarize(z_res_with_grade),
            "without_grade": summarize(z_res_no_grade),
        },
        "by_zone": zone_breakdown,
        "by_speed_band": speed_breakdown,
        "kz_sensitivity_and_cp_comparison": kz_sensitivity_sweep(by_driver, driver_models, track),
        "confounders": analyze_confounders(all_samples, driver_models),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Residual & X-mode identifiability analysis")
    parser.add_argument("--meeting-key", required=True, type=int)
    parser.add_argument("--sessions", type=int, nargs="+", default=None)
    parser.add_argument("--window-s", type=float, default=1.2)
    parser.add_argument("--driver-limit", type=int, default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    with load.connection() as db:
        session_keys: list[int] = args.sessions or [
            int(r[0])
            for r in db.execute(
                "SELECT session_key FROM sessions WHERE meeting_key=%s ORDER BY session_key",
                (args.meeting_key,),
            ).fetchall()
        ]
        if not session_keys:
            raise SystemExit(f"No loaded sessions found for meeting_key={args.meeting_key}")
        pu_config = load_pu_config(db, args.meeting_key)
        track = load_track_model(db, args.meeting_key, grade_session_key=session_keys[-1])
        report: dict[str, Any] = {
            "meeting_key": args.meeting_key,
            "track_length_m": round(track.total_length_m, 1),
            "zone_starts_m": {k: round(v, 1) for k, v in track.zone_starts_m.items()},
            "zone_ends_m": {k: round(v, 1) for k, v in track.zone_ends_m.items()},
            "pu_config": asdict(pu_config),
            "grade_range": {
                "min": round(min(track.grade_bins), 4) if track.grade_bins else 0.0,
                "max": round(max(track.grade_bins), 4) if track.grade_bins else 0.0,
            },
            "sessions": {},
        }
        for sk in session_keys:
            report["sessions"][str(sk)] = analyze_session(
                db, sk, track, window_s=args.window_s, driver_limit=args.driver_limit, pu_config=pu_config,
            )

    text = json.dumps(report, indent=2)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text, encoding="utf-8")
        print(f"Wrote identifiability results to {args.json_out}")
    else:
        print(text)


if __name__ == "__main__":
    main()

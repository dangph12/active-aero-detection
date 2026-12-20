"""Per-driver Z-mode baseline fitting, k_Z bias sweep, and residual vs change-point evaluation."""

from __future__ import annotations

from typing import Any

from server.detector.analysis.metrics import (
    is_clean_full_throttle,
    is_free_air,
    rate_above,
    roc_auc,
    summarize,
    tpr_at_fpr,
)
from server.detector.physics import DEFAULT_A_ROLL, ZBaselineModel, fit_z_baseline
from server.detector.telemetry import (
    TelemetrySample,
    TrackModel,
    compute_changepoint_scores,
)


def _fit_one_driver(samples: list[TelemetrySample], fallback: ZBaselineModel) -> ZBaselineModel:
    obs = [
        (s.car.v_ms, s.accel.obs, s.track.grade)
        for s in samples
        if is_clean_full_throttle(s)
        and is_free_air(s)
        and s.track.zone is None
        and not s.track.in_pu_cut
        and 180.0 <= s.car.v_kmh <= 310.0
        and s.accel.obs is not None
    ]
    if len(obs) < 60:
        return fallback
    try:
        fitted = fit_z_baseline(obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    except ValueError:
        return fallback
    # Reject degenerate fits when a driver lacks sufficient speed range in Z-mode
    return fitted if 0.0002 <= fitted.k_z <= 0.0020 else fallback


def fit_driver_models(
    by_driver: dict[int, list[TelemetrySample]],
    global_model: ZBaselineModel,
) -> dict[int, ZBaselineModel]:
    return {drv: _fit_one_driver(samples, global_model) for drv, samples in by_driver.items()}


def _driver_residual_split(
    samples: list[TelemetrySample],
    model: ZBaselineModel,
    k_override: float,
    min_speed_kmh: float,
) -> tuple[list[float], list[float]]:
    eligible = [
        s for s in samples
        if is_clean_full_throttle(s) and is_free_air(s) and s.car.v_kmh >= min_speed_kmh and s.accel.obs is not None
    ]
    neg: list[float] = []
    pos: list[float] = []
    for s in eligible:
        assert s.accel.obs is not None
        r = s.accel.obs - model.predict(s.car.v_ms, s.track.grade, k_z_override=k_override)
        if s.track.zone is not None:
            pos.append(r)
        elif not s.track.in_pu_cut:
            neg.append(r)
    return neg, pos


def residual_split(
    by_driver: dict[int, list[TelemetrySample]],
    models: dict[int, ZBaselineModel],
    *,
    k_z_scale: float = 1.0,
    min_speed_kmh: float = 250.0,
) -> tuple[list[float], list[float]]:
    neg: list[float] = []
    pos: list[float] = []
    for drv, samples in by_driver.items():
        model = models[drv]
        d_neg, d_pos = _driver_residual_split(samples, model, model.k_z * k_z_scale, min_speed_kmh)
        neg.extend(d_neg)
        pos.extend(d_pos)
    return neg, pos


def _driver_changepoint_eval(
    samples: list[TelemetrySample],
    model: ZBaselineModel,
    track: TrackModel,
    *,
    k_z_scale: float,
    causal: bool,
    half_window_s: float,
) -> tuple[list[float], list[float]]:
    k_override = model.k_z * k_z_scale
    times = [s.car.t for s in samples]
    residuals: list[float | None] = []
    for s in samples:
        a_val = s.accel.causal if causal else s.accel.obs
        if a_val is None or s.car.throttle < 99.0 or s.car.brake > 0.0 or s.ctx.is_sc_vsc:
            residuals.append(None)
        else:
            residuals.append(a_val - model.predict(s.car.v_ms, s.track.grade, k_z_override=k_override))
    cp_scores = compute_changepoint_scores(
        times, residuals, half_window_s=half_window_s, causal=causal,
    )
    eligible = [
        (s, score)
        for s, score in zip(samples, cp_scores, strict=True)
        if score is not None
        and is_clean_full_throttle(s)
        and is_free_air(s)
        and s.car.v_kmh >= 220.0
        and s.track.s_lap is not None
    ]
    neg: list[float] = []
    pos: list[float] = []
    for s, score in eligible:
        assert s.track.s_lap is not None
        near_entry = any(
            0.0 <= ((s.track.s_lap - start_m) % track.total_length_m) <= 220.0
            for start_m in track.zone_starts_m.values()
        )
        if near_entry and s.track.zone is not None:
            pos.append(score)
        elif s.track.zone is None and s.track.pre_zone is None and not s.track.in_pu_cut:
            neg.append(score)
    return neg, pos


def collect_changepoint_eval(
    by_driver: dict[int, list[TelemetrySample]],
    models: dict[int, ZBaselineModel],
    track: TrackModel,
    *,
    k_z_scale: float = 1.0,
    causal: bool = False,
    half_window_s: float = 1.0,
) -> tuple[list[float], list[float]]:
    """Compute (neg_scores, pos_scores) for change-point detection on residuals."""
    neg_scores: list[float] = []
    pos_scores: list[float] = []
    for drv, samples in by_driver.items():
        d_neg, d_pos = _driver_changepoint_eval(
            samples, models[drv], track,
            k_z_scale=k_z_scale, causal=causal, half_window_s=half_window_s,
        )
        neg_scores.extend(d_neg)
        pos_scores.extend(d_pos)
    return neg_scores, pos_scores


def kz_sensitivity_sweep(
    by_driver: dict[int, list[TelemetrySample]],
    models: dict[int, ZBaselineModel],
    track: TrackModel,
) -> list[dict[str, Any]]:
    """Evaluate Absolute Residual Threshold vs Change-Point Detection under δk_Z bias."""
    scales = (0.80, 0.90, 0.95, 1.00, 1.05, 1.10, 1.20)
    # Fix thresholds at 0% bias so the sweep measures real drift when k_Z is misestimated
    nom_neg_r, nom_pos_r = residual_split(by_driver, models, k_z_scale=1.0)
    nom_r_thr, _ = tpr_at_fpr(nom_neg_r, nom_pos_r, target_fpr=0.05)

    nom_neg_cp, nom_pos_cp = collect_changepoint_eval(by_driver, models, track, k_z_scale=1.0, causal=False)
    nom_cp_thr, _ = tpr_at_fpr(nom_neg_cp, nom_pos_cp, target_fpr=0.05)

    nom_neg_cp_c, nom_pos_cp_c = collect_changepoint_eval(by_driver, models, track, k_z_scale=1.0, causal=True)
    nom_cp_c_thr, _ = tpr_at_fpr(nom_neg_cp_c, nom_pos_cp_c, target_fpr=0.05)

    rows: list[dict[str, Any]] = []
    for scale in scales:
        neg_r, pos_r = residual_split(by_driver, models, k_z_scale=scale)
        neg_cp, pos_cp = collect_changepoint_eval(by_driver, models, track, k_z_scale=scale, causal=False)
        neg_cp_c, pos_cp_c = collect_changepoint_eval(by_driver, models, track, k_z_scale=scale, causal=True)

        rows.append({
            "delta_kz_pct": round((scale - 1.0) * 100.0, 1),
            "abs_residual_auc": roc_auc(neg_r, pos_r),
            "abs_residual_fpr_at_nom_thr": rate_above(neg_r, nom_r_thr),
            "abs_residual_tpr_at_nom_thr": rate_above(pos_r, nom_r_thr),
            "abs_residual_neg_median": summarize(neg_r).get("median"),
            "cp_centered_auc": roc_auc(neg_cp, pos_cp),
            "cp_centered_fpr_at_nom_thr": rate_above(neg_cp, nom_cp_thr),
            "cp_centered_tpr_at_nom_thr": rate_above(pos_cp, nom_cp_thr),
            "cp_causal_auc": roc_auc(neg_cp_c, pos_cp_c),
            "cp_causal_fpr_at_nom_thr": rate_above(neg_cp_c, nom_cp_c_thr),
            "cp_causal_tpr_at_nom_thr": rate_above(pos_cp_c, nom_cp_c_thr),
        })
    return rows

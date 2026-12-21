"""Exclusion mask coverage breakdown and threshold sensitivity sweeps."""

from __future__ import annotations

from typing import Any

from server.detector.analysis.metrics import (
    is_clean_full_throttle,
    is_free_air,
    roc_auc,
    summarize,
)
from server.detector.physics import DEFAULT_A_ROLL, ZBaselineModel, fit_z_baseline
from server.detector.telemetry import (
    MaskConfig,
    MaskReason,
    TelemetrySample,
    compute_shift_flags,
    evaluate_sample_masks,
    primary_mask_reason,
)


def _fit_and_split_global(
    clean_samples: list[TelemetrySample],
) -> tuple[ZBaselineModel, int, list[float], list[float]]:
    z_obs = [
        (s.car.v_ms, s.accel.causal, s.track.grade)
        for s in clean_samples
        if s.accel.causal is not None and s.track.zone is None and not s.track.in_pu_cut and 180.0 <= s.car.v_kmh <= 310.0
    ]
    model = fit_z_baseline(z_obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    eval_samples = [s for s in clean_samples if s.accel.causal is not None and s.car.v_kmh >= 250.0]
    z_neg: list[float] = []
    x_pos: list[float] = []
    for s in eval_samples:
        assert s.accel.causal is not None
        res = s.accel.causal - model.predict(s.car.v_ms, s.track.grade)
        if s.track.zone is not None:
            x_pos.append(res)
        elif not s.track.in_pu_cut:
            z_neg.append(res)
    return model, len(z_obs), z_neg, x_pos


def _eval_max_lat_g(all_samples: list[TelemetrySample], max_g: float) -> dict[str, Any]:
    clean = [
        s for s in all_samples
        if s.accel.causal is not None and is_clean_full_throttle(s, max_lat_g=max_g) and is_free_air(s)
    ]
    model, fit_n, z_neg, x_pos = _fit_and_split_global(clean)
    return {
        "max_lat_g": max_g,
        "z_fit_n": fit_n,
        "k_z": round(model.k_z, 6),
        "z_std": summarize(z_neg).get("std"),
        "auc_global": roc_auc(z_neg, x_pos),
    }


def _eval_shift_guard(by_driver: dict[int, list[TelemetrySample]], guard_s: float) -> dict[str, Any]:
    clean: list[TelemetrySample] = []
    for samples in by_driver.values():
        flags = compute_shift_flags([s.car.t for s in samples], [s.car.n_gear for s in samples], guard_s=guard_s)
        clean.extend(
            s
            for s, is_sh in zip(samples, flags, strict=True)
            if s.accel.causal is not None
            and s.car.throttle >= 99.0
            and s.car.brake == 0.0
            and not is_sh
            and not s.ctx.is_sc_vsc
            and s.track.s_lap is not None
            and s.track.a_lat_g <= 1.2
            and is_free_air(s)
        )
    _, _, z_neg, x_pos = _fit_and_split_global(clean)
    return {
        "shift_guard_s": guard_s,
        "z_n": len(z_neg),
        "x_n": len(x_pos),
        "z_std": summarize(z_neg).get("std"),
        "auc_global": roc_auc(z_neg, x_pos),
    }


def analyze_masks(by_driver: dict[int, list[TelemetrySample]]) -> dict[str, Any]:
    """Quantify mask coverage, primary reason breakdown, and threshold sensitivity."""
    cfg = MaskConfig()
    all_samples = [s for ss in by_driver.values() for s in ss]
    total = len(all_samples)
    primary_counts: dict[str, int] = {r.value: 0 for r in MaskReason}
    primary_counts["UNMASKED"] = 0
    in_zone_total = 0
    in_zone_unmasked = 0
    for s in all_samples:
        primary = primary_mask_reason(evaluate_sample_masks(s, cfg))
        primary_counts["UNMASKED" if primary is None else primary.value] += 1
        if s.track.zone is not None:
            in_zone_total += 1
            in_zone_unmasked += 1 if primary is None else 0

    return {
        "total_samples": total,
        "primary_reason_counts": primary_counts,
        "primary_reason_pct": {k: round(100.0 * v / total, 2) if total else 0.0 for k, v in primary_counts.items()},
        "in_zone_total": in_zone_total,
        "in_zone_unmasked": in_zone_unmasked,
        "in_zone_unmasked_pct": round(100.0 * in_zone_unmasked / in_zone_total, 2) if in_zone_total else 0.0,
        "max_lat_g_sweep": [_eval_max_lat_g(all_samples, g) for g in (0.8, 1.0, 1.2, 1.5, 2.0, 99.0)],
        "shift_guard_sweep": [_eval_shift_guard(by_driver, g) for g in (0.0, 0.3, 0.5, 0.7)],
    }

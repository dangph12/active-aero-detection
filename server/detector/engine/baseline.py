"""Per-driver Z-mode baseline calibration (Ridge shrinkage toward session prior) and sigma_Z."""

from __future__ import annotations

import math

from server.detector.analysis.metrics import is_clean_full_throttle, is_free_air
from server.detector.engine.models import DriverBaseline
from server.detector.physics import (
    DEFAULT_A_ROLL,
    ZBaselineModel,
    fit_z_baseline,
    power_taper_scale,
)
from server.detector.telemetry import TelemetrySample

MIN_DRIVER_OBS = 20
PRIOR_PSEUDO_OBS = 60.0
REF_SPEED_MS = 72.0
MIN_VALID_KZ = 0.0002
MAX_VALID_KZ = 0.0020
MIN_SIGMA_Z = 0.50


def _z_fit_observations(samples: list[TelemetrySample], *, use_causal: bool = True) -> list[tuple[float, float, float]]:
    obs: list[tuple[float, float, float]] = []
    for s in samples:
        a_val = s.accel.causal if use_causal else s.accel.obs
        if (
            a_val is not None
            and is_clean_full_throttle(s)
            and is_free_air(s)
            and s.track.zone is None
            and not s.track.in_pu_cut
            and 180.0 <= s.car.v_kmh <= 310.0
        ):
            obs.append((s.car.v_ms, a_val, s.track.grade))
    return obs


def _residual_std(samples: list[TelemetrySample], model: ZBaselineModel) -> float | None:
    residuals = [
        s.accel.causal - model.predict(s.car.v_ms, s.track.grade)
        for s in samples
        if s.accel.causal is not None
        and is_clean_full_throttle(s)
        and is_free_air(s)
        and s.track.zone is None
        and not s.track.in_pu_cut
        and s.car.v_kmh >= 240.0
    ]
    if len(residuals) < MIN_DRIVER_OBS:
        return None
    mean = sum(residuals) / len(residuals)
    var = sum((r - mean) ** 2 for r in residuals) / len(residuals)
    return max(MIN_SIGMA_Z, math.sqrt(var))


def _fit_shrunk_baseline(
    obs: list[tuple[float, float, float]],
    prior: ZBaselineModel,
    *,
    prior_weight: float = PRIOR_PSEUDO_OBS,
) -> ZBaselineModel | None:
    """Fit (p_eff, k_z) with L2 shrinkage toward session global prior to prevent collinearity flips."""
    s11 = s12 = s22 = b1 = b2 = 0.0
    for v_ms, a_obs, grade in obs:
        x1 = (power_taper_scale(v_ms * 3.6) if prior.use_ers_taper else 1.0) / v_ms
        x2 = -(v_ms * v_ms)
        r0 = a_obs - prior.predict(v_ms, grade)
        s11 += x1 * x1
        s12 += x1 * x2
        s22 += x2 * x2
        b1 += x1 * r0
        b2 += x2 * r0

    lam_p = prior_weight * ((1.0 / REF_SPEED_MS) ** 2)
    lam_k = prior_weight * (REF_SPEED_MS**4)
    a11 = s11 + lam_p
    a22 = s22 + lam_k
    det = a11 * a22 - s12 * s12
    if abs(det) <= 1e-12:
        return None

    p_eff = prior.p_eff_per_kg + (b1 * a22 - b2 * s12) / det
    k_z = prior.k_z + (a11 * b2 - s12 * b1) / det
    if not (MIN_VALID_KZ <= k_z <= MAX_VALID_KZ):
        return None

    cand = ZBaselineModel(
        p_eff_per_kg=p_eff,
        k_z=k_z,
        a_roll=prior.a_roll,
        use_ers_taper=prior.use_ers_taper,
        n_samples=len(obs),
        rmse=0.0,
    )
    sq_err = sum((a_obs - cand.predict(v_ms, grade)) ** 2 for v_ms, a_obs, grade in obs)
    return ZBaselineModel(
        p_eff_per_kg=p_eff,
        k_z=k_z,
        a_roll=prior.a_roll,
        use_ers_taper=prior.use_ers_taper,
        n_samples=len(obs),
        rmse=math.sqrt(sq_err / len(obs)),
    )


def _fit_single_driver(
    driver_number: int,
    samples: list[TelemetrySample],
    global_model: ZBaselineModel,
    global_sigma: float,
) -> DriverBaseline:
    obs = _z_fit_observations(samples)
    if len(obs) < MIN_DRIVER_OBS:
        return DriverBaseline(driver_number, global_model, global_sigma, True)
    fitted = _fit_shrunk_baseline(obs, global_model)
    if fitted is None:
        return DriverBaseline(driver_number, global_model, global_sigma, True)
    sigma = _residual_std(samples, fitted) or global_sigma
    return DriverBaseline(driver_number, fitted, sigma, False)


def fit_driver_baselines(
    by_driver: dict[int, list[TelemetrySample]],
    *,
    k_z_scale: float = 1.0,
) -> dict[int, DriverBaseline]:
    """Fit per-driver Z-mode baselines with Ridge shrinkage toward the session global prior."""
    all_samples = [s for samples in by_driver.values() for s in samples]
    global_model = fit_z_baseline(_z_fit_observations(all_samples), a_roll=DEFAULT_A_ROLL, use_ers_taper=True)
    global_sigma = _residual_std(all_samples, global_model) or 1.25
    baselines: dict[int, DriverBaseline] = {}
    for drv, samples in by_driver.items():
        base = _fit_single_driver(drv, samples, global_model, global_sigma)
        if abs(k_z_scale - 1.0) > 1e-9:
            scaled = ZBaselineModel(
                p_eff_per_kg=base.model.p_eff_per_kg,
                k_z=base.model.k_z * k_z_scale,
                a_roll=base.model.a_roll,
                use_ers_taper=base.model.use_ers_taper,
                n_samples=base.model.n_samples,
                rmse=base.model.rmse,
            )
            base = DriverBaseline(drv, scaled, base.sigma_z, base.used_fallback)
        baselines[drv] = base
    return baselines

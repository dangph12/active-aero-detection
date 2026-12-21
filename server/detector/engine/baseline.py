"""Per-driver Z-mode baseline calibration (hierarchical Ridge shrinkage with Alt-1 ERS) and sigma_Z."""

from __future__ import annotations

import math

from server.detector.analysis.metrics import is_clean_full_throttle, is_free_air
from server.detector.engine.models import DriverBaseline
from server.detector.physics import (
    DEFAULT_A_ROLL,
    DEFAULT_K_Z,
    ErsMode,
    ZBaselineModel,
    power_taper_scale,
)
from server.detector.telemetry import TelemetrySample

MIN_DRIVER_OBS = 20
REF_SPEED_MS = 72.0
GLOBAL_PRIOR_P_WEIGHT = 80.0
GLOBAL_PRIOR_K_WEIGHT = 400.0
DRIVER_PRIOR_P_WEIGHT = 60.0
DRIVER_PRIOR_K_WEIGHT = 120.0
GLOBAL_MIN_KZ = 0.00055
GLOBAL_MAX_KZ = 0.00105
DRIVER_MIN_KZ = 0.00045
DRIVER_MAX_KZ = 0.00130
MIN_SIGMA_Z = 0.50
MAX_SIGMA_Z = 1.60

PHYSICAL_PRIOR = ZBaselineModel(
    p_eff_per_kg=480.0,
    k_z=DEFAULT_K_Z,
    a_roll=DEFAULT_A_ROLL,
    use_ers_taper=True,
    n_samples=0,
    rmse=1.25,
)


def _z_fit_observations(
    samples: list[TelemetrySample],
    *,
    use_causal: bool = True,
) -> list[tuple[float, float, float, ErsMode]]:
    obs: list[tuple[float, float, float, ErsMode]] = []
    for s in samples:
        a_val = s.accel.causal if use_causal else s.accel.obs
        eligible_pu = s.track.in_alt1 or not s.track.in_pu_cut
        if (
            a_val is not None
            and is_clean_full_throttle(s)
            and is_free_air(s)
            and s.track.zone is None
            and eligible_pu
            and 180.0 <= s.car.v_kmh <= 310.0
        ):
            mode: ErsMode = "alt1" if s.track.in_alt1 else "standard"
            obs.append((s.car.v_ms, a_val, s.track.grade, mode))
    return obs


def _residual_std(samples: list[TelemetrySample], model: ZBaselineModel) -> float | None:
    residuals: list[float] = []
    for s in samples:
        eligible_pu = s.track.in_alt1 or not s.track.in_pu_cut
        if (
            s.accel.causal is not None
            and is_clean_full_throttle(s)
            and is_free_air(s)
            and s.track.zone is None
            and eligible_pu
            and s.car.v_kmh >= 240.0
        ):
            mode: ErsMode = "alt1" if s.track.in_alt1 else "standard"
            residuals.append(s.accel.causal - model.predict(s.car.v_ms, s.track.grade, mode=mode))
    if len(residuals) < MIN_DRIVER_OBS:
        return None
    mean = sum(residuals) / len(residuals)
    var = sum((r - mean) ** 2 for r in residuals) / len(residuals)
    return min(MAX_SIGMA_Z, max(MIN_SIGMA_Z, math.sqrt(var)))


def _fit_shrunk_baseline(
    obs: list[tuple[float, float, float, ErsMode]],
    prior: ZBaselineModel,
    *,
    prior_p_weight: float,
    prior_k_weight: float,
    min_kz: float,
    max_kz: float,
    clamp_kz: bool = False,
) -> ZBaselineModel | None:
    """Fit (p_eff, k_z) with L2 shrinkage toward a prior to prevent collinearity flips."""
    if not obs:
        return None
    s11 = s12 = s22 = b1 = b2 = 0.0
    for v_ms, a_obs, grade, mode in obs:
        x1 = (power_taper_scale(v_ms * 3.6, mode=mode) if prior.use_ers_taper else 1.0) / v_ms
        x2 = -(v_ms * v_ms)
        r0 = a_obs - prior.predict(v_ms, grade, mode=mode)
        s11 += x1 * x1
        s12 += x1 * x2
        s22 += x2 * x2
        b1 += x1 * r0
        b2 += x2 * r0

    lam_p = prior_p_weight * ((1.0 / REF_SPEED_MS) ** 2)
    lam_k = prior_k_weight * (REF_SPEED_MS**4)
    a11 = s11 + lam_p
    a22 = s22 + lam_k
    det = a11 * a22 - s12 * s12
    if abs(det) <= 1e-12:
        return None

    p_eff = prior.p_eff_per_kg + (b1 * a22 - b2 * s12) / det
    k_z = prior.k_z + (a11 * b2 - s12 * b1) / det
    if clamp_kz:
        k_z = max(min_kz, min(max_kz, k_z))
    elif not (min_kz <= k_z <= max_kz):
        return None

    cand = ZBaselineModel(
        p_eff_per_kg=p_eff,
        k_z=k_z,
        a_roll=prior.a_roll,
        use_ers_taper=prior.use_ers_taper,
        n_samples=len(obs),
        rmse=0.0,
    )
    sq_err = sum((a_obs - cand.predict(v_ms, grade, mode=mode)) ** 2 for v_ms, a_obs, grade, mode in obs)
    return ZBaselineModel(
        p_eff_per_kg=p_eff,
        k_z=k_z,
        a_roll=prior.a_roll,
        use_ers_taper=prior.use_ers_taper,
        n_samples=len(obs),
        rmse=math.sqrt(sq_err / len(obs)),
    )


def _fit_session_global(all_samples: list[TelemetrySample]) -> ZBaselineModel:
    obs = _z_fit_observations(all_samples)
    fitted = _fit_shrunk_baseline(
        obs,
        PHYSICAL_PRIOR,
        prior_p_weight=GLOBAL_PRIOR_P_WEIGHT,
        prior_k_weight=GLOBAL_PRIOR_K_WEIGHT,
        min_kz=GLOBAL_MIN_KZ,
        max_kz=GLOBAL_MAX_KZ,
        clamp_kz=True,
    )
    return fitted if fitted is not None else PHYSICAL_PRIOR


def _fit_single_driver(
    driver_number: int,
    samples: list[TelemetrySample],
    global_model: ZBaselineModel,
    global_sigma: float,
) -> DriverBaseline:
    obs = _z_fit_observations(samples)
    if len(obs) < MIN_DRIVER_OBS:
        return DriverBaseline(driver_number, global_model, global_sigma, True)
    fitted = _fit_shrunk_baseline(
        obs,
        global_model,
        prior_p_weight=DRIVER_PRIOR_P_WEIGHT,
        prior_k_weight=DRIVER_PRIOR_K_WEIGHT,
        min_kz=DRIVER_MIN_KZ,
        max_kz=DRIVER_MAX_KZ,
    )
    if fitted is None:
        return DriverBaseline(driver_number, global_model, global_sigma, True)
    sigma = _residual_std(samples, fitted) or global_sigma
    return DriverBaseline(driver_number, fitted, sigma, False)


def fit_driver_baselines(
    by_driver: dict[int, list[TelemetrySample]],
    *,
    k_z_scale: float = 1.0,
) -> dict[int, DriverBaseline]:
    """Fit per-driver Z-mode baselines via hierarchical Ridge shrinkage (physical prior -> session -> driver)."""
    all_samples = [s for samples in by_driver.values() for s in samples]
    global_model = _fit_session_global(all_samples)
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

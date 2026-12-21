"""Longitudinal vehicle dynamics and FIA 2026 Power Unit physics model.

All internal calculations use SI units (m, s, m/s, m/s^2, kg, W, Pa, K) unless
explicitly suffixed (e.g. ``speed_kmh``, ``pressure_hpa``, ``kw``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

G = 9.81
R_DRY_AIR = 287.05
R_WATER_VAPOR = 461.495

# Art. C5.2.21 fixed SECU electrical-to-mechanical conversion factor
SECU_ERS_EFFICIENCY = 0.97

DEFAULT_M_KG = 805.0
DEFAULT_M_EFF_KG = 840.0
DEFAULT_ETA_DRIVETRAIN = 0.95
DEFAULT_P_ICE_W = 400_000.0
DEFAULT_C_RR = 0.013
DEFAULT_A_ROLL = (DEFAULT_M_KG / DEFAULT_M_EFF_KG) * DEFAULT_C_RR * G  # ~0.122 m/s^2
DEFAULT_RHO = 1.18
DEFAULT_K_Z = 0.000723
DEFAULT_DELTA_K = 0.000139

ErsMode = Literal["standard", "overtake", "alt1"]


@dataclass(frozen=True)
class PowerUnitCircuitConfig:
    """Optional per-circuit FIA Power Unit Information windows (all lap distances in metres)."""

    alt1_windows_m: tuple[tuple[float, float], ...] = ()
    c5_12_4_windows_m: tuple[tuple[float, float], ...] = ()
    c5_12_5_windows_m: tuple[tuple[float, float], ...] = ()
    max_power_reduction_kw_s: float | None = None

    def in_alt1_window(self, s_lap: float) -> bool:
        return in_any_window(s_lap, self.alt1_windows_m)

    def in_power_cut_window(self, s_lap: float) -> bool:
        return in_any_window(s_lap, self.alt1_windows_m) or in_any_window(s_lap, self.c5_12_4_windows_m)


@dataclass(frozen=True)
class ZBaselineModel:
    """Empirical Z-mode longitudinal acceleration baseline.

    Model form on full-throttle Z-mode samples:
        a_Z(v, grade) = p_eff_per_kg * (p_scale(v) / v) - k_z * v^2 - a_roll - grade_accel
    where ``p_scale(v)`` optionally encodes the deterministic FIA C5.2.8.i ERS taper
    relative to nominal full power (``1.0`` below 290 km/h).
    """

    p_eff_per_kg: float  # effective wheel power / m_eff (W/kg = m^2/s^3) at full ERS
    k_z: float           # normalized aerodynamic drag factor (m^-1)
    a_roll: float        # rolling resistance deceleration (m/s^2)
    use_ers_taper: bool = True
    n_samples: int = 0
    rmse: float = 0.0

    def predict(
        self,
        v_ms: float,
        grade: float = 0.0,
        *,
        k_z_override: float | None = None,
        mode: ErsMode = "standard",
    ) -> float:
        if v_ms <= 1.0:
            return 0.0
        k_val = self.k_z if k_z_override is None else k_z_override
        scale = power_taper_scale(v_ms * 3.6, mode=mode) if self.use_ers_taper else 1.0
        a_grade = (DEFAULT_M_KG / DEFAULT_M_EFF_KG) * G * grade
        return self.p_eff_per_kg * (scale / v_ms) - k_val * (v_ms * v_ms) - self.a_roll - a_grade


def air_density(
    pressure_hpa: float,
    air_temp_c: float,
    humidity_pct: float | None = None,
) -> float:
    """Compute air density rho (kg/m^3) from pressure (hPa/mbar), temp (C), and optional humidity (%)."""
    p_pa = pressure_hpa * 100.0
    t_k = air_temp_c + 273.15
    if t_k <= 0.0:
        raise ValueError("Temperature must be above absolute zero")
    if humidity_pct is None:
        return p_pa / (R_DRY_AIR * t_k)
    p_sat = 610.78 * math.exp((17.27 * air_temp_c) / (air_temp_c + 237.3))
    p_v = max(0.0, min(100.0, humidity_pct)) / 100.0 * p_sat
    p_d = max(0.0, p_pa - p_v)
    return (p_d / (R_DRY_AIR * t_k)) + (p_v / (R_WATER_VAPOR * t_k))


def ers_dc_limit_kw(speed_kmh: float, mode: ErsMode = "standard") -> float:
    """Official FIA 2026 Section C Issue 19 Art. C5.2.7 & C5.2.8 ERS-K DC propulsion ceiling (kW)."""
    if mode == "overtake":
        if speed_kmh <= 337.5:
            return 350.0
        if speed_kmh < 355.0:
            return max(0.0, 7100.0 - 20.0 * speed_kmh)
        return 0.0
    if mode == "alt1":
        if speed_kmh < 310.0:
            return 250.0
        if speed_kmh < 340.0:
            return max(0.0, 1800.0 - 5.0 * speed_kmh)
        if speed_kmh < 345.0:
            return max(0.0, 6900.0 - 20.0 * speed_kmh)
        return 0.0
    if speed_kmh < 290.0:
        return 350.0
    if speed_kmh < 340.0:
        return max(0.0, 1800.0 - 5.0 * speed_kmh)
    if speed_kmh < 345.0:
        return max(0.0, 6900.0 - 20.0 * speed_kmh)
    return 0.0


def ers_mech_kw(p_dc_kw: float) -> float:
    """Convert ERS-K electrical DC power (kW) to crankshaft mechanical power (Art. C5.2.21)."""
    if p_dc_kw >= 0.0:
        return p_dc_kw * SECU_ERS_EFFICIENCY
    return p_dc_kw / SECU_ERS_EFFICIENCY


def power_taper_scale(speed_kmh: float, *, p_ice_kw: float = 400.0, mode: ErsMode = "standard") -> float:
    """Dimensionless ratio of available crankshaft power at speed_kmh vs nominal full ICE+ERS power."""
    p_full = p_ice_kw + ers_mech_kw(350.0)
    p_at_v = p_ice_kw + ers_mech_kw(ers_dc_limit_kw(speed_kmh, mode=mode))
    return p_at_v / p_full


def expected_x_delta(v_ms: float, delta_k: float = DEFAULT_DELTA_K) -> float:
    """Theoretical longitudinal acceleration lift Δa_X = Δk * v^2 (m/s^2)."""
    return delta_k * v_ms * v_ms


def in_any_window(s_lap: float, windows: tuple[tuple[float, float], ...]) -> bool:
    return any(lo <= s_lap <= hi for lo, hi in windows)


def fit_z_baseline(
    observations: list[tuple[float, float, float]],
    *,
    a_roll: float = DEFAULT_A_ROLL,
    use_ers_taper: bool = True,
) -> ZBaselineModel:
    """Fit Z-mode baseline (p_eff_per_kg, k_z) by 2-variable OLS on (v_ms, a_obs, grade) tuples.

    Model:
        y = a_obs + a_roll + a_grade = p_eff_per_kg * x1 - k_z * x2
    where x1 = scale(v) / v and x2 = v^2.
    """
    valid = [(v, a, g) for v, a, g in observations if v > 10.0 and math.isfinite(a) and math.isfinite(g)]
    if len(valid) < 5:
        raise ValueError(f"Insufficient samples to fit Z baseline: {len(valid)}")

    s11 = s12 = s22 = s1y = s2y = 0.0
    m_ratio = DEFAULT_M_KG / DEFAULT_M_EFF_KG
    for v, a, grade in valid:
        scale = power_taper_scale(v * 3.6) if use_ers_taper else 1.0
        x1 = scale / v
        x2 = -(v * v)
        y = a + a_roll + m_ratio * G * grade
        s11 += x1 * x1
        s12 += x1 * x2
        s22 += x2 * x2
        s1y += x1 * y
        s2y += x2 * y

    det = s11 * s22 - s12 * s12
    if abs(det) < 1e-18:
        raise ValueError("Singular design matrix while fitting Z baseline")

    p_eff = (s22 * s1y - s12 * s2y) / det
    k_z = (s11 * s2y - s12 * s1y) / det

    model = ZBaselineModel(
        p_eff_per_kg=p_eff,
        k_z=k_z,
        a_roll=a_roll,
        use_ers_taper=use_ers_taper,
        n_samples=len(valid),
    )
    sq_err = sum((a - model.predict(v, grade)) ** 2 for v, a, grade in valid)
    rmse = math.sqrt(sq_err / len(valid))
    return ZBaselineModel(
        p_eff_per_kg=p_eff,
        k_z=k_z,
        a_roll=a_roll,
        use_ers_taper=use_ers_taper,
        n_samples=len(valid),
        rmse=rmse,
    )


def fit_coasting_kz(
    observations: list[tuple[float, float, float]],
    *,
    a_roll: float = DEFAULT_A_ROLL,
) -> tuple[float, int]:
    """Estimate k_z directly from lift-off/coasting samples (throttle=0, brake=0).

    Under zero propulsion: -(a_obs + a_roll + a_grade) ≈ k_z * v^2.
    Note: on 2026 cars, MGU-K harvest + engine braking biases this estimate upward.
    """
    valid = [(v, a, g) for v, a, g in observations if v > 15.0 and math.isfinite(a) and math.isfinite(g)]
    if len(valid) < 5:
        raise ValueError(f"Insufficient coasting samples: {len(valid)}")
    m_ratio = DEFAULT_M_KG / DEFAULT_M_EFF_KG
    num = sum(-(a + a_roll + m_ratio * G * grade) * (v * v) for v, a, grade in valid)
    den = sum((v * v) ** 2 for v, _, _ in valid)
    if den <= 0.0:
        raise ValueError(f"Insufficient coasting samples: {len(valid)}")
    return num / den, len(valid)

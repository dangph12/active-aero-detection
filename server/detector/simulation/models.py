"""Domain models for synthetic longitudinal trajectory simulation and verification."""

from __future__ import annotations

from dataclasses import dataclass

from server.detector.engine import DriverBaseline
from server.detector.physics import DEFAULT_DELTA_K, DEFAULT_K_Z
from server.detector.telemetry import TelemetrySample


@dataclass(frozen=True)
class SimScenario:
    """Controlled physical scenario for Active Aero detector verification."""

    name: str
    enable_x_mode: bool = True
    p_eff_per_kg: float = 820.0
    k_z_true: float = DEFAULT_K_Z
    delta_k: float = DEFAULT_DELTA_K
    actuator_ramp_s: float = 0.35
    v_start_kmh: float = 195.0
    duration_s: float = 12.0
    x_open_s: float = 3.5
    x_close_s: float = 9.5
    wind_ms: float = 0.0
    tow_factor: float = 0.0
    interval_s: float = 3.5
    grade: float = 0.0
    superclip_at_kmh: float | None = None
    ers_noise_std_ms2: float = 0.35
    k_z_bias_scale: float = 1.0
    sigma_z: float = 0.90
    quantize_kmh: bool = True


@dataclass(frozen=True)
class SimulatedRun:
    """One simulated telemetry stream paired with exact ground-truth X-mode labels."""

    scenario: SimScenario
    samples: list[TelemetrySample]
    truth_x: list[bool]
    baseline: DriverBaseline

"""Domain models and configuration for the deterministic Active Aero detector."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from server.detector.physics import ZBaselineModel
from server.detector.telemetry import MaskConfig, MaskReason


class AeroState(StrEnum):
    """Three-state deterministic Active Aero classification."""

    Z_CONFIRMED = "Z_CONFIRMED"
    X_CONFIRMED = "X_CONFIRMED"
    UNKNOWN = "UNKNOWN"


class DetectionMode(StrEnum):
    """Operating mode: free detection or FIA activation-zone constrained."""

    UNCONSTRAINED = "UNCONSTRAINED"
    ZONE_CONSTRAINED = "ZONE_CONSTRAINED"


class ConfidenceFlag(StrEnum):
    """Diagnostic guard flag attached to a detection decision."""

    NONE = "NONE"
    CLOSE_TOW = "CLOSE_TOW"
    SUPERCLIP_GUARD = "SUPERCLIP_GUARD"
    OUTSIDE_FIA_ZONE = "OUTSIDE_FIA_ZONE"
    FALLBACK_BASELINE = "FALLBACK_BASELINE"


@dataclass(frozen=True)
class DriverBaseline:
    """Per-driver Z-mode baseline model and straight-line residual noise scale."""

    driver_number: int
    model: ZBaselineModel
    sigma_z: float
    used_fallback: bool


@dataclass(frozen=True)
class DetectorConfig:
    """Canonical thresholds for the Hybrid Residual + CUSUM + Change-Point state machine."""

    mode: DetectionMode = DetectionMode.UNCONSTRAINED
    causal_window_s: float = 1.0
    z_enter_threshold: float = 1.40
    z_exit_threshold: float = 0.30
    cusum_drift: float = 0.55
    cusum_threshold: float = 2.4
    cusum_cap: float = 10.0
    cp_pre_window_s: float = 2.2
    cp_post_window_s: float = 0.8
    cp_enter_threshold: float = 0.40
    no_pre_z_bonus: float = 0.40
    enter_confirm_samples: int = 2
    exit_confirm_samples: int = 2
    max_hold_masked_samples: int = 3
    max_gap_s: float = 1.0
    superclip_speed_kmh: float = 290.0
    superclip_residual_ms2: float = -1.0
    close_tow_interval_s: float = 1.2
    tow_cusum_multiplier: float = 1.5
    mask_config: MaskConfig = MaskConfig()


@dataclass(frozen=True)
class DetectionResult:
    """Per-timestamp output of the Active Aero detector (ready for DB persistence)."""

    session_key: int
    driver_number: int
    t: float
    lap_number: int | None
    s_lap: float | None
    zone: str | None
    state: AeroState
    mask_reason: MaskReason | None
    flag: ConfidenceFlag
    residual: float | None
    z_score: float | None
    cusum: float

"""Telemetry geometry, signal derivatives, context lookups, and PostgreSQL loaders."""

from server.detector.telemetry.loader import (
    load_pu_config,
    load_session_samples,
    load_track_model,
)
from server.detector.telemetry.masks import (
    MaskConfig,
    MaskReason,
    compute_shift_flags,
    evaluate_sample_masks,
    primary_mask_reason,
)
from server.detector.telemetry.models import (
    AccelSignal,
    CarSignal,
    RaceContext,
    TelemetrySample,
    TrackState,
)
from server.detector.telemetry.signals import (
    compute_changepoint_scores,
    compute_ewma_accel,
    compute_raw_diff,
    compute_savgol_irregular,
    compute_savgol_uniform,
    compute_timestamp_slopes,
)
from server.detector.telemetry.track import (
    TrackModel,
    build_curvature_profile,
    build_grade_profile,
    derive_zone_ends,
)

__all__ = [
    "AccelSignal",
    "CarSignal",
    "MaskConfig",
    "MaskReason",
    "RaceContext",
    "TelemetrySample",
    "TrackModel",
    "TrackState",
    "build_curvature_profile",
    "build_grade_profile",
    "compute_changepoint_scores",
    "compute_ewma_accel",
    "compute_raw_diff",
    "compute_savgol_irregular",
    "compute_savgol_uniform",
    "compute_shift_flags",
    "compute_timestamp_slopes",
    "derive_zone_ends",
    "evaluate_sample_masks",
    "load_pu_config",
    "load_session_samples",
    "load_track_model",
    "primary_mask_reason",
]

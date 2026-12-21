"""Canonical telemetry exclusion masks for Phase 4 signal preprocessing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from server.detector.telemetry.models import TelemetrySample


class MaskReason(StrEnum):
    """Ordered exclusion mask reasons for telemetry samples."""

    SC_VSC = "SC_VSC"
    BRAKE = "BRAKE"
    PARTIAL_THROTTLE = "PARTIAL_THROTTLE"
    GEAR_SHIFT = "GEAR_SHIFT"
    HIGH_CURVATURE = "HIGH_CURVATURE"
    LOW_SPEED = "LOW_SPEED"
    MISSING_SIGNAL = "MISSING_SIGNAL"


@dataclass(frozen=True)
class MaskConfig:
    """Canonical exclusion thresholds for active-aero detection preprocessing."""

    min_throttle: float = 99.0
    max_brake: float = 0.0
    shift_guard_s: float = 0.5
    max_lat_g: float = 1.2
    min_speed_kmh: float = 240.0
    use_causal_accel: bool = True


def compute_shift_flags(
    times: list[float],
    gears: list[int],
    guard_s: float = 0.5,
) -> list[bool]:
    """Flag samples within ±guard_s of any gear change."""
    n = len(times)
    flags = [False] * n
    change_times = [times[i] for i in range(1, n) if gears[i] != gears[i - 1]]
    if not change_times or guard_s <= 0.0:
        return flags
    c_idx = 0
    n_changes = len(change_times)
    for i, t in enumerate(times):
        while c_idx + 1 < n_changes and change_times[c_idx] < t - guard_s:
            c_idx += 1
        near_curr = abs(t - change_times[c_idx]) <= guard_s
        near_next = (c_idx + 1 < n_changes) and (abs(t - change_times[c_idx + 1]) <= guard_s)
        flags[i] = near_curr or near_next
    return flags


def evaluate_sample_masks(
    sample: TelemetrySample,
    config: MaskConfig = MaskConfig(),
    *,
    is_shift_override: bool | None = None,
    accel_override: float | None = None,
    has_accel_override: bool = False,
) -> tuple[MaskReason, ...]:
    """Return all active exclusion mask reasons in priority order."""
    reasons: list[MaskReason] = []
    if sample.ctx.is_sc_vsc:
        reasons.append(MaskReason.SC_VSC)
    if sample.car.brake > config.max_brake:
        reasons.append(MaskReason.BRAKE)
    if sample.car.throttle < config.min_throttle:
        reasons.append(MaskReason.PARTIAL_THROTTLE)
    is_shift = sample.car.is_shift if is_shift_override is None else is_shift_override
    if is_shift:
        reasons.append(MaskReason.GEAR_SHIFT)
    if sample.track.a_lat_g > config.max_lat_g:
        reasons.append(MaskReason.HIGH_CURVATURE)
    if sample.car.v_kmh < config.min_speed_kmh:
        reasons.append(MaskReason.LOW_SPEED)
    accel_val = accel_override if has_accel_override else (
        sample.accel.causal if config.use_causal_accel else sample.accel.obs
    )
    if accel_val is None or sample.track.s_lap is None:
        reasons.append(MaskReason.MISSING_SIGNAL)
    return tuple(reasons)


def primary_mask_reason(reasons: tuple[MaskReason, ...]) -> MaskReason | None:
    """Return the highest-priority mask reason, or None if sample is unmasked."""
    return reasons[0] if reasons else None

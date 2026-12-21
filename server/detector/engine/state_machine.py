"""Deterministic three-state Active Aero state machine (Z_CONFIRMED / X_CONFIRMED / UNKNOWN)."""

from __future__ import annotations

from collections import deque

from server.detector.engine.models import (
    AeroState,
    ConfidenceFlag,
    DetectionMode,
    DetectionResult,
    DetectorConfig,
    DriverBaseline,
)
from server.detector.telemetry import (
    MaskReason,
    TelemetrySample,
    evaluate_sample_masks,
    primary_mask_reason,
)

HARD_Z_MASKS = frozenset((MaskReason.SC_VSC, MaskReason.BRAKE, MaskReason.PARTIAL_THROTTLE))
TRANSIENT_MASKS = frozenset((MaskReason.GEAR_SHIFT, MaskReason.MISSING_SIGNAL))


class AeroStateMachine:
    """Per-driver deterministic Hybrid Residual + CUSUM state machine."""

    def __init__(self, baseline: DriverBaseline, config: DetectorConfig | None = None) -> None:
        self._baseline = baseline
        self._cfg = config if config is not None else DetectorConfig()
        self._state = AeroState.UNKNOWN
        self._cusum = 0.0
        self._enter_streak = 0
        self._exit_streak = 0
        self._masked_hold = 0
        self._prev_t: float | None = None
        self._prev_lap: int | None = None
        self._z_history: deque[tuple[float, float]] = deque()

    def reset(self, initial_state: AeroState = AeroState.UNKNOWN) -> None:
        """Reset transient accumulators (called at lap boundaries and telemetry dropouts)."""
        self._state = initial_state
        self._cusum = 0.0
        self._enter_streak = 0
        self._exit_streak = 0
        self._masked_hold = 0
        self._z_history.clear()

    def _check_boundaries(self, sample: TelemetrySample) -> None:
        lap = sample.ctx.lap_number
        lap_changed = self._prev_lap is not None and lap is not None and lap != self._prev_lap
        # Preserve active straight continuity across the start/finish line when lap increments by 1 inside a wraparound zone
        wraparound_straight = lap_changed and self._prev_lap is not None and lap == self._prev_lap + 1 and sample.track.zone is not None
        gap_too_large = self._prev_t is not None and (sample.car.t - self._prev_t) > self._cfg.max_gap_s
        if gap_too_large or (lap_changed and not wraparound_straight):
            self.reset(AeroState.UNKNOWN)
        self._prev_t = sample.car.t
        if lap is not None:
            self._prev_lap = lap

    def _result(
        self,
        sample: TelemetrySample,
        mask_reason: MaskReason | None,
        flag: ConfidenceFlag,
        residual: float | None,
        z_score: float | None,
    ) -> DetectionResult:
        out_flag = flag
        if out_flag == ConfidenceFlag.NONE and self._baseline.used_fallback:
            out_flag = ConfidenceFlag.FALLBACK_BASELINE
        return DetectionResult(
            session_key=sample.session_key,
            driver_number=sample.driver_number,
            t=sample.car.t,
            lap_number=sample.ctx.lap_number,
            s_lap=sample.track.s_lap,
            zone=sample.track.zone,
            state=self._state,
            mask_reason=mask_reason,
            flag=out_flag,
            residual=round(residual, 4) if residual is not None else None,
            z_score=round(z_score, 4) if z_score is not None else None,
            cusum=round(self._cusum, 4),
        )

    def _record_history(self, t: float, z_score: float) -> None:
        self._z_history.append((t, z_score))
        cutoff = t - self._cfg.cp_pre_window_s - 0.1
        while self._z_history and self._z_history[0][0] < cutoff:
            self._z_history.popleft()

    def _local_step_score(self, t_now: float) -> float | None:
        """Causal local contrast mean(post) - mean(pre), invariant to constant k_Z bias."""
        split_t = t_now - self._cfg.cp_post_window_s
        min_t = t_now - self._cfg.cp_pre_window_s
        pre = [z for t, z in self._z_history if min_t <= t < split_t]
        post = [z for t, z in self._z_history if split_t <= t <= t_now]
        if len(pre) < 2 or len(post) < 2:
            return None
        return (sum(post) / len(post)) - (sum(pre) / len(pre))

    def _predict_z(self, sample: TelemetrySample) -> float:
        ers_mode = "alt1" if sample.track.in_alt1 else "standard"
        return self._baseline.model.predict(sample.car.v_ms, sample.track.grade, mode=ers_mode)

    def _record_low_speed_straight(self, sample: TelemetrySample, primary: MaskReason) -> None:
        if primary != MaskReason.LOW_SPEED or sample.car.v_kmh < 180.0:
            return
        a_val = sample.accel.causal if self._cfg.mask_config.use_causal_accel else sample.accel.obs
        if a_val is not None:
            res = a_val - self._predict_z(sample)
            self._record_history(sample.car.t, res / self._baseline.sigma_z)

    def _handle_masked(self, sample: TelemetrySample, primary: MaskReason) -> DetectionResult:
        if primary in HARD_Z_MASKS:
            self.reset(AeroState.Z_CONFIRMED)
            return self._result(sample, primary, ConfidenceFlag.NONE, None, None)
        if primary in TRANSIENT_MASKS:
            self._masked_hold += 1
            if self._masked_hold > self._cfg.max_hold_masked_samples:
                self._state = AeroState.UNKNOWN
            return self._result(sample, primary, ConfidenceFlag.NONE, None, None)
        # HIGH_CURVATURE or LOW_SPEED: cannot sustain X_CONFIRMED in corners / low speed
        self._record_low_speed_straight(sample, primary)
        self._cusum = 0.0
        self._enter_streak = 0
        self._exit_streak = 0
        self._masked_hold = 0
        if self._state == AeroState.X_CONFIRMED:
            self._state = AeroState.UNKNOWN
        return self._result(sample, primary, ConfidenceFlag.NONE, None, None)

    def _update_cusum(self, z_score: float) -> None:
        if z_score >= 0.0:
            self._cusum = min(self._cfg.cusum_cap, max(0.0, self._cusum + (z_score - self._cfg.cusum_drift)))
        else:
            self._cusum = max(0.0, self._cusum + z_score)

    def _step_from_x(self, sample: TelemetrySample, residual: float, z_score: float) -> ConfidenceFlag:
        is_superclip = (
            sample.car.v_kmh >= self._cfg.superclip_speed_kmh
            and residual <= self._cfg.superclip_residual_ms2
        )
        if is_superclip:
            self._state = AeroState.UNKNOWN
            self._exit_streak = 0
            self._cusum = 0.0
            return ConfidenceFlag.SUPERCLIP_GUARD
        if z_score <= self._cfg.z_exit_threshold:
            self._exit_streak += 1
            if self._exit_streak >= self._cfg.exit_confirm_samples:
                self._state = AeroState.Z_CONFIRMED if z_score <= -0.35 else AeroState.UNKNOWN
                self._exit_streak = 0
                self._cusum = 0.0
        else:
            self._exit_streak = 0
        return ConfidenceFlag.NONE

    def _step_to_x(self, sample: TelemetrySample, z_score: float) -> ConfidenceFlag:
        close_tow = sample.ctx.interval_s is not None and 0.0 < sample.ctx.interval_s <= self._cfg.close_tow_interval_s
        req_cusum = self._cfg.cusum_threshold * (self._cfg.tow_cusum_multiplier if close_tow else 1.0)
        if self._cfg.mode == DetectionMode.ZONE_CONSTRAINED:
            req_z = self._cfg.z_enter_threshold
            step_ok = True
        else:
            cp_z = self._local_step_score(sample.car.t)
            req_z = self._cfg.z_enter_threshold if cp_z is not None else (self._cfg.z_enter_threshold + self._cfg.no_pre_z_bonus)
            step_ok = (cp_z >= self._cfg.cp_enter_threshold) if cp_z is not None else (z_score >= req_z)
        if z_score >= req_z:
            self._enter_streak += 1
        else:
            self._enter_streak = 0
        if self._enter_streak >= self._cfg.enter_confirm_samples and self._cusum >= req_cusum and step_ok:
            self._state = AeroState.X_CONFIRMED
            self._exit_streak = 0
            return ConfidenceFlag.CLOSE_TOW if close_tow else ConfidenceFlag.NONE
        if close_tow and z_score >= req_z:
            self._state = AeroState.UNKNOWN
            return ConfidenceFlag.CLOSE_TOW
        if z_score <= self._cfg.z_exit_threshold and self._cusum <= 0.25:
            self._state = AeroState.Z_CONFIRMED
        return ConfidenceFlag.NONE

    def step(self, sample: TelemetrySample) -> DetectionResult:
        """Process one telemetry sample and return its deterministic detection output."""
        self._check_boundaries(sample)
        reasons = evaluate_sample_masks(sample, self._cfg.mask_config)
        primary = primary_mask_reason(reasons)
        if primary is not None:
            return self._handle_masked(sample, primary)

        if self._cfg.mode == DetectionMode.ZONE_CONSTRAINED and sample.track.zone is None:
            self.reset(AeroState.Z_CONFIRMED)
            return self._result(sample, None, ConfidenceFlag.OUTSIDE_FIA_ZONE, None, None)

        self._masked_hold = 0
        a_val = sample.accel.causal if self._cfg.mask_config.use_causal_accel else sample.accel.obs
        assert a_val is not None
        residual = a_val - self._predict_z(sample)
        z_score = residual / self._baseline.sigma_z
        self._record_history(sample.car.t, z_score)
        self._update_cusum(z_score)

        flag = (
            self._step_from_x(sample, residual, z_score)
            if self._state == AeroState.X_CONFIRMED
            else self._step_to_x(sample, z_score)
        )
        return self._result(sample, None, flag, residual, z_score)

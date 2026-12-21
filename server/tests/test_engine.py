"""Unit tests for the deterministic Active Aero detector engine."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from server.detector.engine import (
    AeroState,
    AeroStateMachine,
    ConfidenceFlag,
    DetectionMode,
    DetectorConfig,
    DriverBaseline,
    detect_driver_stream,
    fit_driver_baselines,
)
from server.detector.physics import DEFAULT_A_ROLL, ZBaselineModel
from server.detector.telemetry import (
    AccelSignal,
    CarSignal,
    MaskReason,
    RaceContext,
    TelemetrySample,
    TrackState,
)


def _make_baseline(*, fallback: bool = False) -> DriverBaseline:
    model = ZBaselineModel(
        p_eff_per_kg=500.0,
        k_z=0.0008,
        a_roll=DEFAULT_A_ROLL,
        use_ers_taper=True,
        n_samples=200,
        rmse=1.0,
    )
    return DriverBaseline(driver_number=4, model=model, sigma_z=1.0, used_fallback=fallback)


def _sample(
    t: float,
    *,
    v_kmh: float = 270.0,
    a_causal: float | None = None,
    residual_delta: float = 0.0,
    baseline: DriverBaseline | None = None,
    throttle: float = 100.0,
    brake: float = 0.0,
    is_shift: bool = False,
    a_lat_g: float = 0.2,
    zone: str | None = "A2",
    is_sc_vsc: bool = False,
    interval_s: float | None = 3.5,
    lap_number: int = 10,
) -> TelemetrySample:
    v_ms = v_kmh / 3.6
    b = baseline or _make_baseline()
    accel_val = a_causal if a_causal is not None else (b.model.predict(v_ms, 0.0) + residual_delta)
    return TelemetrySample(
        session_key=11326,
        driver_number=4,
        car=CarSignal(t=t, v_ms=v_ms, v_kmh=v_kmh, throttle=throttle, brake=brake, n_gear=7, rpm=11500.0, is_shift=is_shift),
        accel=AccelSignal(raw=accel_val, obs=accel_val, causal=accel_val),
        track=TrackState(s_lap=1500.0, grade=0.0, a_lat_g=a_lat_g, zone=zone, pre_zone=None, in_pu_cut=False),
        ctx=RaceContext(is_sc_vsc=is_sc_vsc, overtake_enabled=False, interval_s=interval_s, gap_to_leader_s=3.5, rho=1.18, wind_speed=1.0, lap_number=lap_number, compound="MEDIUM"),
    )


class DetectorEngineTests(unittest.TestCase):
    def test_enter_x_confirmed_with_hysteresis_and_reset_on_brake(self):
        base = _make_baseline()
        cfg = DetectorConfig(mode=DetectionMode.UNCONSTRAINED)
        stream = [
            _sample(0.0, residual_delta=0.0, baseline=base),
            _sample(0.25, residual_delta=0.0, baseline=base),
            _sample(1.00, residual_delta=1.8, baseline=base),
            _sample(1.25, residual_delta=1.8, baseline=base),
            _sample(1.50, residual_delta=1.8, baseline=base),
            _sample(1.75, brake=100.0, throttle=0.0, residual_delta=-10.0, baseline=base),
        ]
        res = detect_driver_stream(stream, base, cfg)
        self.assertEqual(res[0].state, AeroState.Z_CONFIRMED)
        # First high sample cannot trigger alone (enter_confirm_samples=2)
        self.assertNotEqual(res[2].state, AeroState.X_CONFIRMED)
        self.assertEqual(res[3].state, AeroState.X_CONFIRMED)
        self.assertEqual(res[4].state, AeroState.X_CONFIRMED)
        self.assertEqual(res[5].state, AeroState.Z_CONFIRMED)
        self.assertEqual(res[5].mask_reason, MaskReason.BRAKE)

    def test_constant_kz_bias_without_step_is_rejected(self):
        base = _make_baseline()
        # Constant +1.6 sigma bias across pre and post windows -> cp_z == 0.0 < 0.40
        stream = [_sample(i * 0.25, residual_delta=1.6, zone=None, baseline=base) for i in range(10)]
        res = detect_driver_stream(stream, base, DetectorConfig(mode=DetectionMode.UNCONSTRAINED))
        self.assertTrue(all(r.state != AeroState.X_CONFIRMED for r in res))

    def test_zone_constrained_relaxes_changepoint_gate_inside_zone(self):
        base = _make_baseline()
        stream = [_sample(i * 0.25, residual_delta=1.6, zone="A1", baseline=base) for i in range(6)]
        uncon = detect_driver_stream(stream, base, DetectorConfig(mode=DetectionMode.UNCONSTRAINED))
        zcon = detect_driver_stream(stream, base, DetectorConfig(mode=DetectionMode.ZONE_CONSTRAINED))
        self.assertTrue(all(r.state != AeroState.X_CONFIRMED for r in uncon))
        self.assertEqual(zcon[-1].state, AeroState.X_CONFIRMED)

    def test_superclip_guard_transitions_to_unknown_not_z_confirmed(self):
        base = _make_baseline()
        stream = [
            _sample(0.0, v_kmh=250.0, residual_delta=0.0, baseline=base),
            _sample(0.25, v_kmh=260.0, residual_delta=0.0, baseline=base),
            _sample(1.00, v_kmh=275.0, residual_delta=2.0, baseline=base),
            _sample(1.25, v_kmh=285.0, residual_delta=2.0, baseline=base),
            _sample(1.50, v_kmh=295.0, residual_delta=-1.6, baseline=base),
        ]
        res = detect_driver_stream(stream, base, DetectorConfig())
        self.assertEqual(res[3].state, AeroState.X_CONFIRMED)
        self.assertEqual(res[4].state, AeroState.UNKNOWN)
        self.assertEqual(res[4].flag, ConfidenceFlag.SUPERCLIP_GUARD)

    def test_close_tow_requires_stricter_cusum_and_flags_unknown(self):
        base = _make_baseline()
        stream = [
            _sample(0.0, residual_delta=0.0, interval_s=0.8, baseline=base),
            _sample(0.25, residual_delta=0.0, interval_s=0.8, baseline=base),
            _sample(1.00, residual_delta=1.8, interval_s=0.8, baseline=base),
            _sample(1.25, residual_delta=1.8, interval_s=0.8, baseline=base),
        ]
        res = detect_driver_stream(stream, base, DetectorConfig())
        # CUSUM = 2 * (1.8 - 0.55) = 2.5 >= 2.4 (free air), but < 2.4 * 1.5 = 3.6 (close tow)
        self.assertEqual(res[3].state, AeroState.UNKNOWN)
        self.assertEqual(res[3].flag, ConfidenceFlag.CLOSE_TOW)

    def test_zone_constrained_blocks_out_of_zone_activation(self):
        base = _make_baseline()
        stream = [
            _sample(0.0, residual_delta=0.0, zone=None, baseline=base),
            _sample(0.25, residual_delta=0.0, zone=None, baseline=base),
            _sample(1.00, residual_delta=2.2, zone=None, baseline=base),
            _sample(1.25, residual_delta=2.2, zone=None, baseline=base),
            _sample(1.50, residual_delta=2.2, zone=None, baseline=base),
        ]
        unconstrained = detect_driver_stream(stream, base, DetectorConfig(mode=DetectionMode.UNCONSTRAINED))
        constrained = detect_driver_stream(stream, base, DetectorConfig(mode=DetectionMode.ZONE_CONSTRAINED))
        self.assertEqual(unconstrained[-1].state, AeroState.X_CONFIRMED)
        self.assertEqual(constrained[-1].state, AeroState.Z_CONFIRMED)
        self.assertEqual(constrained[-1].flag, ConfidenceFlag.OUTSIDE_FIA_ZONE)

    def test_gear_shift_holds_x_state_and_lap_boundary_rules(self):
        base = _make_baseline()
        machine = AeroStateMachine(base, DetectorConfig())
        machine.step(_sample(0.0, residual_delta=0.0, zone="A1", lap_number=10, baseline=base))
        machine.step(_sample(0.25, residual_delta=0.0, zone="A1", lap_number=10, baseline=base))
        machine.step(_sample(1.00, residual_delta=2.0, zone="A1", lap_number=10, baseline=base))
        r1 = machine.step(_sample(1.25, residual_delta=2.0, zone="A1", lap_number=10, baseline=base))
        self.assertEqual(r1.state, AeroState.X_CONFIRMED)
        # Brief gear shift preserves X_CONFIRMED
        r_shift = machine.step(_sample(1.50, is_shift=True, zone="A1", lap_number=10, baseline=base))
        self.assertEqual(r_shift.state, AeroState.X_CONFIRMED)
        self.assertEqual(r_shift.mask_reason, MaskReason.GEAR_SHIFT)
        # Crossing finish line inside wraparound A1 preserves continuity
        r_wrap = machine.step(_sample(1.75, residual_delta=1.5, zone="A1", lap_number=11, baseline=base))
        self.assertEqual(r_wrap.state, AeroState.X_CONFIRMED)
        # Non-consecutive lap jump resets state
        r_jump = machine.step(_sample(2.00, residual_delta=0.0, zone=None, lap_number=13, baseline=base))
        self.assertEqual(r_jump.state, AeroState.Z_CONFIRMED)

    def test_fit_driver_baselines_falls_back_when_insufficient_samples(self):
        base = _make_baseline()
        driver_a = [_sample(i * 0.25, v_kmh=200.0 + (i % 80), zone=None, baseline=base) for i in range(90)]
        driver_b = [_sample(i * 0.25, v_kmh=250.0, zone=None, baseline=base) for i in range(10)]
        baselines = fit_driver_baselines({1: driver_a, 2: driver_b})
        self.assertFalse(baselines[1].used_fallback)
        self.assertTrue(baselines[2].used_fallback)


if __name__ == "__main__":
    unittest.main()

"""Confounder quantification: tow/slipstream, Overtake Mode, wind, and high-speed ERS cuts."""

from __future__ import annotations

from typing import Any

from server.detector.analysis.metrics import (
    is_clean_full_throttle,
    is_close_tow,
    is_free_air,
    is_mid_gap,
    summarize,
)
from server.detector.physics import ZBaselineModel
from server.detector.telemetry import TelemetrySample


def analyze_confounders(
    all_samples: list[TelemetrySample],
    driver_models: dict[int, ZBaselineModel],
) -> dict[str, Any]:
    def res(s: TelemetrySample) -> float:
        assert s.accel.obs is not None
        return s.accel.obs - driver_models[s.driver_number].predict(s.car.v_ms, s.track.grade)

    z_220 = [s for s in all_samples if is_clean_full_throttle(s) and s.track.zone is None and not s.track.in_pu_cut and s.car.v_kmh >= 220.0]
    x_250 = [s for s in all_samples if is_clean_full_throttle(s) and s.track.zone is not None and s.car.v_kmh >= 250.0]

    tow_analysis = {
        "z_mode_220plus": {
            "free_air": summarize([res(s) for s in z_220 if is_free_air(s)]),
            "mid_gap_1p2_to_2s": summarize([res(s) for s in z_220 if is_mid_gap(s)]),
            "close_tow_le_1p2s": summarize([res(s) for s in z_220 if is_close_tow(s)]),
        },
        "x_zone_250plus": {
            "free_air": summarize([res(s) for s in x_250 if is_free_air(s)]),
            "mid_gap_1p2_to_2s": summarize([res(s) for s in x_250 if is_mid_gap(s)]),
            "close_tow_overtake_on": summarize([res(s) for s in x_250 if is_close_tow(s) and s.ctx.overtake_enabled]),
            "close_tow_overtake_off": summarize([res(s) for s in x_250 if is_close_tow(s) and not s.ctx.overtake_enabled]),
        },
    }

    z_free_200 = [s for s in all_samples if is_clean_full_throttle(s) and is_free_air(s) and s.track.zone is None and not s.track.in_pu_cut and s.car.v_kmh >= 200.0]
    wind_analysis = {
        "low_wind_lt_2ms": summarize([res(s) for s in z_free_200 if s.ctx.wind_speed < 2.0]),
        "mid_wind_2_to_3p5ms": summarize([res(s) for s in z_free_200 if 2.0 <= s.ctx.wind_speed < 3.5]),
        "high_wind_ge_3p5ms": summarize([res(s) for s in z_free_200 if s.ctx.wind_speed >= 3.5]),
    }

    x_290 = [res(s) for s in x_250 if is_free_air(s) and s.car.v_kmh >= 290.0]
    x_a4_290 = [res(s) for s in x_250 if is_free_air(s) and s.car.v_kmh >= 290.0 and s.track.zone == "A4"]
    power_tail = {
        "in_zone_290plus_free_air": summarize(x_290),
        "frac_below_minus_1p0": round(sum(1 for v in x_290 if v < -1.0) / len(x_290), 4) if x_290 else None,
        "frac_below_minus_1p5": round(sum(1 for v in x_290 if v < -1.5) / len(x_290), 4) if x_290 else None,
        "hangar_a4_290plus": summarize(x_a4_290),
    }

    return {"tow": tow_analysis, "wind": wind_analysis, "power_ers_tail": power_tail}

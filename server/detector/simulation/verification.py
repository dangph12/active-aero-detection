"""Monte Carlo simulation verification (V0) for the deterministic Active Aero detector.

Run via:
    python -m server.detector.simulation.verification [--trials 120] [--json-out path.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from server.detector.analysis.metrics import summarize
from server.detector.engine import (
    AeroState,
    ConfidenceFlag,
    DetectionMode,
    DetectionResult,
    DetectorConfig,
    detect_driver_stream,
)
from server.detector.simulation.models import SimScenario
from server.detector.simulation.trajectory import simulate_trajectory


def _score_single_run(
    results: list[DetectionResult],
    truth_x: list[bool],
    scenario: SimScenario,
) -> dict[str, Any]:
    superclip_guarded = sum(1 for r in results if r.flag == ConfidenceFlag.SUPERCLIP_GUARD)
    unmasked = [(r, is_x) for r, is_x in zip(results, truth_x, strict=True) if r.mask_reason is None]
    tp = sum(1 for r, is_x in unmasked if is_x and r.state == AeroState.X_CONFIRMED)
    fp = sum(1 for r, is_x in unmasked if not is_x and r.state == AeroState.X_CONFIRMED)
    tn = sum(1 for r, is_x in unmasked if not is_x and r.state != AeroState.X_CONFIRMED)
    fn = sum(1 for r, is_x in unmasked if is_x and r.state != AeroState.X_CONFIRMED)
    unk_pos = sum(1 for r, is_x in unmasked if is_x and r.state == AeroState.UNKNOWN)
    first_x = next(
        (r.t for r, is_x in unmasked if is_x and r.state == AeroState.X_CONFIRMED and r.t >= scenario.x_open_s),
        None,
    )
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "unk_pos": unk_pos,
        "superclip_guarded": superclip_guarded,
        "detected": first_x is not None,
        "false_alarm_run": fp > 0,
        "latency_s": (first_x - scenario.x_open_s) if first_x is not None else None,
    }


def evaluate_scenario(
    scenario: SimScenario,
    *,
    trials: int = 120,
    seed: int = 2026,
    config: DetectorConfig | None = None,
) -> dict[str, Any]:
    """Run Monte Carlo trials for one controlled scenario and compute exact V0 metrics."""
    cfg = config if config is not None else DetectorConfig(mode=DetectionMode.UNCONSTRAINED)
    runs = [
        _score_single_run(
            detect_driver_stream(sim.samples, sim.baseline, cfg),
            sim.truth_x,
            scenario,
        )
        for sim in (simulate_trajectory(scenario, seed=seed + idx) for idx in range(trials))
    ]
    tp = sum(r["tp"] for r in runs)
    fp = sum(r["fp"] for r in runs)
    tn = sum(r["tn"] for r in runs)
    fn = sum(r["fn"] for r in runs)
    detected = sum(1 for r in runs if r["detected"])
    false_runs = sum(1 for r in runs if r["false_alarm_run"])
    superclip_hits = sum(1 for r in runs if r["superclip_guarded"] > 0)
    latencies = [float(r["latency_s"]) for r in runs if r["latency_s"] is not None]
    within_2s = sum(1 for lat in latencies if lat <= 2.0)

    precision = round(100.0 * tp / (tp + fp), 2) if (tp + fp) else None
    recall = round(100.0 * tp / (tp + fn), 2) if (tp + fn) else None
    fpr = round(100.0 * fp / (fp + tn), 2) if (fp + tn) else 0.0
    event_det = round(100.0 * detected / trials, 2) if scenario.enable_x_mode else None
    missed = round(100.0 - event_det, 2) if event_det is not None else None
    return {
        "scenario": scenario.name,
        "enable_x_mode": scenario.enable_x_mode,
        "delta_k": scenario.delta_k,
        "k_z_bias_scale": scenario.k_z_bias_scale,
        "trials": trials,
        "event_detection_pct": event_det,
        "missed_detection_pct": missed,
        "false_alarm_run_pct": round(100.0 * false_runs / trials, 2),
        "sample_precision_pct": precision,
        "sample_recall_pct": recall,
        "sample_fpr_pct": fpr,
        "latency_s": summarize(latencies),
        "latency_within_2s_pct": round(100.0 * within_2s / len(latencies), 2) if latencies else None,
        "superclip_guarded_runs_pct": round(100.0 * superclip_hits / trials, 2),
    }


def build_v0_scenarios() -> list[SimScenario]:
    """Return the complete V0 verification matrix covering Δk, confounders, bias, and negative controls."""
    return [
        # 1. Nominal baseline
        SimScenario("baseline_nominal_dk139", delta_k=0.000139),
        # 2. Negative controls (never activate X-mode)
        SimScenario("neg_control_clean_z", enable_x_mode=False),
        SimScenario("neg_control_tailwind_5ms", enable_x_mode=False, wind_ms=-5.0),
        SimScenario("neg_control_downhill_1.5pct", enable_x_mode=False, grade=-0.015),
        SimScenario("neg_control_close_tow", enable_x_mode=False, tow_factor=0.18, interval_s=0.8),
        SimScenario("neg_control_kz_bias_plus10pct", enable_x_mode=False, k_z_bias_scale=1.10),
        # 3. Δk / ΔCd_eff sweep (0.10 to 0.22)
        SimScenario("sweep_dk093_dcd10", delta_k=0.000093),
        SimScenario("sweep_dk120_dcd13", delta_k=0.000120),
        SimScenario("sweep_dk167_dcd18", delta_k=0.000167),
        SimScenario("sweep_dk204_dcd22", delta_k=0.000204),
        # 4. Actuator ramp, wind, grade, superclipping, and close tow
        SimScenario("actuator_ramp_400ms", actuator_ramp_s=0.40),
        SimScenario("headwind_5ms", wind_ms=5.0),
        SimScenario("tailwind_5ms", wind_ms=-5.0),
        SimScenario("uphill_1.5pct", grade=0.015),
        SimScenario("downhill_1.5pct", grade=-0.015),
        SimScenario("superclip_at_320kmh", superclip_at_kmh=320.0),
        SimScenario("close_tow_with_x", tow_factor=0.15, interval_s=0.8),
        # 5. Aerodynamic parameter mismatch (δk_Z)
        SimScenario("kz_bias_minus10pct", k_z_bias_scale=0.90),
        SimScenario("kz_bias_plus10pct", k_z_bias_scale=1.10),
    ]


def run_verification_suite(*, trials: int = 120, seed: int = 2026) -> list[dict[str, Any]]:
    """Run all V0 verification scenarios under unconstrained deterministic detection."""
    cfg = DetectorConfig(mode=DetectionMode.UNCONSTRAINED)
    return [evaluate_scenario(sc, trials=trials, seed=seed, config=cfg) for sc in build_v0_scenarios()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthetic simulation verification (V0)")
    parser.add_argument("--trials", type=int, default=120)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    rows = run_verification_suite(trials=args.trials, seed=args.seed)
    text = json.dumps({"trials_per_scenario": args.trials, "seed": args.seed, "scenarios": rows}, indent=2)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text, encoding="utf-8")
        print(f"Wrote V0 verification results to {args.json_out}")
    else:
        print(text)


if __name__ == "__main__":
    main()

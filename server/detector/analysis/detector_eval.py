"""Deterministic Active Aero detector evaluation on real telemetry (unconstrained vs zone-constrained).

Run via:
    python -m server.detector.analysis.detector_eval --meeting-key 1289 [--json-out path.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from server.db import load
from server.detector.analysis.metrics import summarize
from server.detector.engine import (
    AeroState,
    ConfidenceFlag,
    DetectionMode,
    DetectionResult,
    DetectorConfig,
    detect_session,
    fit_driver_baselines,
)
from server.detector.telemetry import (
    load_pu_config,
    load_session_samples,
    load_track_model,
)


def _extract_zone_passages(results: list[DetectionResult]) -> list[list[DetectionResult]]:
    """Group contiguous in-zone samples into individual straight passages."""
    passages: list[list[DetectionResult]] = []
    current: list[DetectionResult] = []
    prev_zone: str | None = None
    for r in results:
        if r.zone is not None and r.zone == prev_zone:
            current.append(r)
        else:
            if len(current) >= 4:
                passages.append(current)
            current = [r] if r.zone is not None else []
            prev_zone = r.zone
    if len(current) >= 4:
        passages.append(current)
    return passages


def _passage_metrics(by_driver_res: dict[int, list[DetectionResult]]) -> dict[str, Any]:
    clean_passages = [
        passage
        for results in by_driver_res.values()
        for passage in _extract_zone_passages(results)
        if sum(1 for r in passage if r.mask_reason is None) >= 3
    ]
    latencies: list[float] = []
    for passage in clean_passages:
        first_x = next((r for r in passage if r.state == AeroState.X_CONFIRMED), None)
        if first_x is not None:
            latencies.append(first_x.t - passage[0].t)
    total = len(clean_passages)
    detected = len(latencies)
    rate = round(100.0 * detected / total, 2) if total else 0.0
    return {
        "clean_passages": total,
        "detected_passages": detected,
        "event_detection_rate_pct": rate,
        "latency_from_zone_entry_s": summarize(latencies),
    }


def summarize_detection(by_driver_res: dict[int, list[DetectionResult]]) -> dict[str, Any]:
    """Compute state distribution, in/out-zone rates, guard triggers, and event-level metrics."""
    all_res = [r for rs in by_driver_res.values() for r in rs]
    total = len(all_res)
    states = {s.value: sum(1 for r in all_res if r.state == s) for s in AeroState}
    flags = {f.value: sum(1 for r in all_res if r.flag == f) for f in ConfidenceFlag if f != ConfidenceFlag.NONE}

    unmasked_in = [r for r in all_res if r.mask_reason is None and r.zone is not None]
    unmasked_out = [r for r in all_res if r.mask_reason is None and r.zone is None]
    in_x = sum(1 for r in unmasked_in if r.state == AeroState.X_CONFIRMED)
    out_x = sum(1 for r in unmasked_out if r.state == AeroState.X_CONFIRMED)
    total_x = sum(1 for r in all_res if r.state == AeroState.X_CONFIRMED)
    in_zone_share = sum(1 for r in all_res if r.state == AeroState.X_CONFIRMED and r.zone is not None)

    return {
        "total_samples": total,
        "state_counts": states,
        "state_pct": {k: round(100.0 * v / total, 2) if total else 0.0 for k, v in states.items()},
        "guard_flag_counts": flags,
        "unmasked_in_zone_n": len(unmasked_in),
        "unmasked_in_zone_x_pct": round(100.0 * in_x / len(unmasked_in), 2) if unmasked_in else 0.0,
        "unmasked_out_zone_n": len(unmasked_out),
        "unmasked_out_zone_x_pct": round(100.0 * out_x / len(unmasked_out), 2) if unmasked_out else 0.0,
        "x_confirmed_in_fia_zone_pct": round(100.0 * in_zone_share / total_x, 2) if total_x else 0.0,
        "event_level": _passage_metrics(by_driver_res),
    }


def _evaluate_session(db: Any, session_key: int, track: Any, pu_config: Any) -> dict[str, Any]:
    by_driver = load_session_samples(db, session_key, track, window_s=1.0, pu_config=pu_config)
    baselines = fit_driver_baselines(by_driver)
    unconstrained = detect_session(by_driver, DetectorConfig(mode=DetectionMode.UNCONSTRAINED), baselines=baselines)
    constrained = detect_session(by_driver, DetectorConfig(mode=DetectionMode.ZONE_CONSTRAINED), baselines=baselines)
    bias_sweep: list[dict[str, Any]] = []
    for scale in (0.90, 1.00, 1.10):
        res_scaled = detect_session(by_driver, DetectorConfig(mode=DetectionMode.UNCONSTRAINED), k_z_scale=scale)
        summary = summarize_detection(res_scaled)
        bias_sweep.append({
            "delta_kz_pct": round((scale - 1.0) * 100.0, 1),
            "unmasked_in_zone_x_pct": summary["unmasked_in_zone_x_pct"],
            "unmasked_out_zone_x_pct": summary["unmasked_out_zone_x_pct"],
            "event_detection_rate_pct": summary["event_level"]["event_detection_rate_pct"],
        })
    return {
        "drivers_with_fallback_baseline": sum(1 for b in baselines.values() if b.used_fallback),
        "unconstrained": summarize_detection(unconstrained),
        "zone_constrained": summarize_detection(constrained),
        "kz_bias_sweep_unconstrained": bias_sweep,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic Active Aero detector evaluation")
    parser.add_argument("--meeting-key", type=int, default=1289)
    parser.add_argument("--sessions", type=int, nargs="+", default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    sessions_out: dict[str, Any] = {}
    with load.connection() as db:
        session_keys: list[int] = args.sessions or [
            int(r[0])
            for r in db.execute(
                "SELECT session_key FROM sessions WHERE meeting_key=%s ORDER BY session_key",
                (args.meeting_key,),
            ).fetchall()
        ]
        if not session_keys:
            raise SystemExit(f"No loaded sessions found for meeting_key={args.meeting_key}")
        pu_config = load_pu_config(db, args.meeting_key)
        track = load_track_model(db, args.meeting_key, grade_session_key=session_keys[-1])
        for sk in session_keys:
            sessions_out[str(sk)] = _evaluate_session(db, sk, track, pu_config)

    text = json.dumps({"meeting_key": args.meeting_key, "sessions": sessions_out}, indent=2)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text, encoding="utf-8")
        print(f"Wrote detector evaluation to {args.json_out}")
    else:
        print(text)


if __name__ == "__main__":
    main()

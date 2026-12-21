"""Real-telemetry FIA zone compliance audit (V1) for unconstrained Active Aero detection.

Run via:
    python -m server.detector.analysis.zone_compliance --meeting-keys 1289 [--json-out path.json]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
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
    TrackModel,
    load_pu_config,
    load_session_samples,
    load_track_model,
)


def extract_x_intervals(results: list[DetectionResult]) -> list[list[DetectionResult]]:
    """Group contiguous X_CONFIRMED samples into individual detection intervals."""
    intervals: list[list[DetectionResult]] = []
    current: list[DetectionResult] = []
    for r in results:
        if r.state == AeroState.X_CONFIRMED:
            current.append(r)
        elif current:
            intervals.append(current)
            current = []
    if current:
        intervals.append(current)
    return intervals


def extract_zone_passages(results: list[DetectionResult]) -> list[list[DetectionResult]]:
    """Group contiguous in-zone samples (>= 4 samples) into FIA straight passages."""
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


def _near_zone_exit(s_lap: float | None, track: TrackModel, margin_m: float = 180.0) -> bool:
    if s_lap is None:
        return False
    total = track.total_length_m
    return any(0.0 <= ((s_lap - end_m) % total) <= margin_m for end_m in track.zone_ends_m.values())


def _classify_anomaly(interval: list[DetectionResult], track: TrackModel) -> str:
    if any(r.flag == ConfidenceFlag.CLOSE_TOW for r in interval):
        return "close_tow"
    if _near_zone_exit(interval[0].s_lap, track):
        return "post_zone_spillover"
    if any(r.flag == ConfidenceFlag.FALLBACK_BASELINE for r in interval):
        return "fallback_baseline"
    return "unexplained_straight"


def _is_in_zone_interval(interval: list[DetectionResult]) -> bool:
    in_z = sum(1 for r in interval if r.zone is not None)
    return in_z / len(interval) >= 0.5


def _build_anomaly_record(interval: list[DetectionResult], reason: str) -> dict[str, Any]:
    s0 = interval[0].s_lap
    peak_z = max((r.z_score for r in interval if r.z_score is not None), default=None)
    return {
        "driver": interval[0].driver_number,
        "lap": interval[0].lap_number,
        "s_lap_start_m": round(s0, 1) if s0 is not None else None,
        "duration_s": round(interval[-1].t - interval[0].t, 2),
        "samples": len(interval),
        "peak_z": peak_z,
        "reason": reason,
    }


def _analyze_intervals(
    by_driver_res: dict[int, list[DetectionResult]],
    track: TrackModel,
) -> dict[str, Any]:
    all_intervals = [iv for rs in by_driver_res.values() for iv in extract_x_intervals(rs)]
    out_intervals = [iv for iv in all_intervals if not _is_in_zone_interval(iv)]
    in_zone_count = len(all_intervals) - len(out_intervals)
    anomaly_reasons: Counter[str] = Counter()
    anomaly_bins: Counter[int] = Counter()
    sample_anomalies: list[dict[str, Any]] = []

    for iv in out_intervals:
        reason = _classify_anomaly(iv, track)
        anomaly_reasons[reason] += 1
        s0 = iv[0].s_lap
        if s0 is not None:
            anomaly_bins[int(s0 // 200) * 200] += 1
        if len(sample_anomalies) < 12:
            sample_anomalies.append(_build_anomaly_record(iv, reason))

    total = len(all_intervals)
    anomalies = len(out_intervals)
    top_bins = [{"s_lap_bin_m": b, "count": c} for b, c in anomaly_bins.most_common(6)]
    return {
        "total_x_intervals": total,
        "in_zone_intervals": in_zone_count,
        "out_of_zone_anomalies": anomalies,
        "interval_in_zone_precision_pct": round(100.0 * in_zone_count / total, 2) if total else 0.0,
        "anomaly_reason_counts": dict(anomaly_reasons),
        "top_anomaly_s_lap_bins": top_bins,
        "sample_anomalies": sample_anomalies,
    }


def _classify_missed_passage(passage: list[DetectionResult]) -> str:
    unmasked = [r for r in passage if r.mask_reason is None]
    if len(unmasked) < 5:
        return "short_unmasked_window"
    if any(r.flag == ConfidenceFlag.CLOSE_TOW for r in unmasked):
        return "close_tow_suppressed"
    peak_z = max((r.z_score for r in unmasked if r.z_score is not None), default=-99.0)
    if peak_z < 1.40:
        return "low_peak_residual_or_ers_cut"
    return "insufficient_cusum_or_step"


def _collect_zone_passages(
    by_driver_res: dict[int, list[DetectionResult]],
    track: TrackModel,
) -> dict[str, list[list[DetectionResult]]]:
    passages_by_zone: dict[str, list[list[DetectionResult]]] = {z: [] for z in sorted(track.zone_starts_m)}
    all_passages = [p for rs in by_driver_res.values() for p in extract_zone_passages(rs)]
    for p in all_passages:
        z_code = p[0].zone
        if z_code in passages_by_zone and sum(1 for r in p if r.mask_reason is None) >= 3:
            passages_by_zone[z_code].append(p)
    return passages_by_zone


def _summarize_zone_passages(
    passages: list[list[DetectionResult]],
) -> tuple[dict[str, Any], Counter[str]]:
    latencies: list[float] = []
    missed_local: Counter[str] = Counter()
    for p in passages:
        first_x = next((r for r in p if r.state == AeroState.X_CONFIRMED), None)
        if first_x is not None:
            latencies.append(first_x.t - p[0].t)
        else:
            missed_local[_classify_missed_passage(p)] += 1
    total = len(passages)
    detected = len(latencies)
    report = {
        "clean_passages": total,
        "detected_passages": detected,
        "missed_passages": total - detected,
        "event_recall_pct": round(100.0 * detected / total, 2) if total else 0.0,
        "latency_from_entry_s": summarize(latencies),
        "missed_reasons": dict(missed_local),
    }
    return report, missed_local


def _analyze_by_zone(
    by_driver_res: dict[int, list[DetectionResult]],
    track: TrackModel,
) -> tuple[dict[str, Any], dict[str, int]]:
    passages_by_zone = _collect_zone_passages(by_driver_res, track)
    zone_report: dict[str, Any] = {}
    missed_reasons: Counter[str] = Counter()
    for code, passages in passages_by_zone.items():
        report, missed_local = _summarize_zone_passages(passages)
        zone_report[code] = report
        missed_reasons.update(missed_local)
    return zone_report, dict(missed_reasons)


def audit_session_compliance(
    by_driver_res: dict[int, list[DetectionResult]],
    track: TrackModel,
) -> dict[str, Any]:
    """Run full V1 spatial compliance & anomaly diagnostics on unconstrained detection results."""
    all_res = [r for rs in by_driver_res.values() for r in rs]
    unmasked_in = [r for r in all_res if r.mask_reason is None and r.zone is not None]
    unmasked_out = [r for r in all_res if r.mask_reason is None and r.zone is None]
    in_x = sum(1 for r in unmasked_in if r.state == AeroState.X_CONFIRMED)
    out_x = sum(1 for r in unmasked_out if r.state == AeroState.X_CONFIRMED)
    total_x = sum(1 for r in all_res if r.state == AeroState.X_CONFIRMED)
    x_in_zone = sum(1 for r in all_res if r.state == AeroState.X_CONFIRMED and r.zone is not None)
    by_zone, missed_reasons = _analyze_by_zone(by_driver_res, track)
    return {
        "sample_level": {
            "unmasked_in_zone_n": len(unmasked_in),
            "unmasked_in_zone_x_pct": round(100.0 * in_x / len(unmasked_in), 2) if unmasked_in else 0.0,
            "unmasked_out_zone_n": len(unmasked_out),
            "unmasked_out_zone_x_pct": round(100.0 * out_x / len(unmasked_out), 2) if unmasked_out else 0.0,
            "x_confirmed_in_fia_zone_pct": round(100.0 * x_in_zone / total_x, 2) if total_x else 0.0,
        },
        "interval_level": _analyze_intervals(by_driver_res, track),
        "by_zone": by_zone,
        "missed_passage_reasons_total": missed_reasons,
    }


def _audit_meeting(db: Any, meeting_key: int) -> dict[str, Any]:
    meta = db.execute(
        "SELECT meeting_name, year FROM meetings WHERE meeting_key=%s",
        (meeting_key,),
    ).fetchone()
    session_rows = db.execute(
        "SELECT session_key, session_name FROM sessions WHERE meeting_key=%s ORDER BY session_key",
        (meeting_key,),
    ).fetchall()
    if not session_rows:
        return {"meeting_key": meeting_key, "sessions": {}}
    pu_config = load_pu_config(db, meeting_key)
    track = load_track_model(db, meeting_key, grade_session_key=int(session_rows[-1][0]))
    sessions_out: dict[str, Any] = {}
    cfg_uncon = DetectorConfig(mode=DetectionMode.UNCONSTRAINED)
    cfg_zcon = DetectorConfig(mode=DetectionMode.ZONE_CONSTRAINED)
    for sk_raw, s_name in session_rows:
        sk = int(sk_raw)
        by_driver = load_session_samples(db, sk, track, window_s=1.0, pu_config=pu_config)
        baselines = fit_driver_baselines(by_driver)
        res_uncon = detect_session(by_driver, cfg_uncon, baselines=baselines)
        res_zcon = detect_session(by_driver, cfg_zcon, baselines=baselines)
        sessions_out[str(sk)] = {
            "session_name": s_name,
            "drivers": len(by_driver),
            "fallback_drivers": sum(1 for b in baselines.values() if b.used_fallback),
            "compliance": audit_session_compliance(res_uncon, track),
            "zone_constrained": audit_session_compliance(res_zcon, track),
        }
    return {
        "meeting_key": meeting_key,
        "meeting_name": meta[0] if meta else None,
        "year": meta[1] if meta else None,
        "track_length_m": round(track.total_length_m, 1),
        "zones": sorted(track.zone_starts_m),
        "sessions": sessions_out,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Real-telemetry FIA zone compliance audit (V1)")
    parser.add_argument("--meeting-keys", type=int, nargs="+", default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    meetings_out: dict[str, Any] = {}
    with load.connection() as db:
        keys: list[int] = args.meeting_keys or [
            int(r[0]) for r in db.execute("SELECT meeting_key FROM meetings ORDER BY meeting_key").fetchall()
        ]
        for mk in keys:
            meetings_out[str(mk)] = _audit_meeting(db, mk)

    text = json.dumps({"meetings": meetings_out}, indent=2)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text, encoding="utf-8")
        print(f"Wrote V1 zone compliance audit to {args.json_out}")
    else:
        print(text)


if __name__ == "__main__":
    main()

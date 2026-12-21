"""Persist Active Aero detector outputs into PostgreSQL (`aero_detections`).

Run via:
    python -m server.detector.persist --session-keys 11361
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from typing import Any

from server.db import load
from server.db.load.writer import insert_rows
from server.detector.engine import (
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

DETECTION_COLUMNS = (
    "session_key",
    "mode",
    "driver_number",
    "timestamp",
    "lap_number",
    "s_lap",
    "zone",
    "state",
    "mask_reason",
    "flag",
    "residual",
    "z_score",
    "cusum",
)


def _format_detection_row(mode: DetectionMode, item: DetectionResult) -> list[Any]:
    ts = datetime.fromtimestamp(item.t, tz=UTC).isoformat(timespec="microseconds")
    return [
        item.session_key,
        mode.value,
        item.driver_number,
        ts,
        item.lap_number,
        item.s_lap,
        item.zone,
        item.state.value,
        item.mask_reason.value if item.mask_reason is not None else None,
        item.flag.value,
        item.residual,
        item.z_score,
        item.cusum,
    ]


def persist_session_detections(
    db: Any,
    session_key: int,
    modes: tuple[DetectionMode, ...] = (DetectionMode.ZONE_CONSTRAINED, DetectionMode.UNCONSTRAINED),
) -> dict[str, int]:
    """Run detector for a session and atomically replace rows in `aero_detections`."""
    row = db.execute("SELECT meeting_key FROM sessions WHERE session_key=%s", (session_key,)).fetchone()
    if row is None:
        raise ValueError(f"Session {session_key} not found in database")
    meeting_key = int(row[0])
    pu_config = load_pu_config(db, meeting_key)
    track = load_track_model(db, meeting_key, grade_session_key=session_key)
    by_driver = load_session_samples(db, session_key, track, window_s=1.0, pu_config=pu_config)
    baselines = fit_driver_baselines(by_driver)

    counts: dict[str, int] = {}
    with db.transaction():
        for mode in modes:
            cfg = DetectorConfig(mode=mode)
            by_driver_res = detect_session(by_driver, cfg, baselines=baselines)
            rows = [
                _format_detection_row(mode, item)
                for results in by_driver_res.values()
                for item in results
            ]
            db.execute(
                "DELETE FROM aero_detections WHERE session_key=%s AND mode=%s",
                (session_key, mode.value),
            )
            insert_rows(db, "aero_detections", DETECTION_COLUMNS, rows)
            counts[mode.value] = len(rows)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Persist Active Aero detections to PostgreSQL")
    parser.add_argument("--session-keys", type=int, nargs="+", required=True)
    args = parser.parse_args()

    with load.connection() as db:
        for sk in args.session_keys:
            counts = persist_session_detections(db, sk)
            print(f"Persisted session={sk} counts={counts}")


if __name__ == "__main__":
    main()

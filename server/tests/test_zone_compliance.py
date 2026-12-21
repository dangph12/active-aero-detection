"""Unit tests for the V1 FIA zone compliance analyzer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from server.detector.analysis.zone_compliance import (
    audit_session_compliance,
    extract_x_intervals,
    extract_zone_passages,
)
from server.detector.engine import AeroState, ConfidenceFlag, DetectionResult
from server.detector.telemetry import TrackModel


def _res(
    t: float,
    *,
    s_lap: float,
    zone: str | None,
    state: AeroState,
    z_score: float = 0.0,
    flag: ConfidenceFlag = ConfidenceFlag.NONE,
) -> DetectionResult:
    return DetectionResult(
        session_key=11326,
        driver_number=4,
        t=t,
        lap_number=5,
        s_lap=s_lap,
        zone=zone,
        state=state,
        mask_reason=None,
        flag=flag,
        residual=z_score,
        z_score=z_score,
        cusum=0.0,
    )


class ZoneComplianceTests(unittest.TestCase):
    def test_extract_intervals_and_audit_compliance(self):
        track = TrackModel(
            meeting_key=1289,
            xs=(0.0, 100.0),
            ys=(0.0, 0.0),
            cum_s=(0.0, 100.0),
            total_length_m=5891.0,
            coordinate_scale=10.0,
            zone_starts_m={"A1": 1000.0, "A2": 3000.0},
            zone_ends_m={"A1": 1600.0, "A2": 3600.0},
            grade_bins=(),
            grade_bin_size_m=25.0,
        )
        stream = [
            # Passage 1 in A1: detected after 0.5s
            _res(0.00, s_lap=1050.0, zone="A1", state=AeroState.Z_CONFIRMED),
            _res(0.25, s_lap=1070.0, zone="A1", state=AeroState.Z_CONFIRMED),
            _res(0.50, s_lap=1090.0, zone="A1", state=AeroState.X_CONFIRMED, z_score=2.0),
            _res(0.75, s_lap=1110.0, zone="A1", state=AeroState.X_CONFIRMED, z_score=2.1),
            # Out-of-zone anomaly near exit of A1 (post-zone spillover)
            _res(1.00, s_lap=1650.0, zone=None, state=AeroState.Z_CONFIRMED),
            _res(1.25, s_lap=1670.0, zone=None, state=AeroState.X_CONFIRMED, z_score=1.8),
            _res(1.50, s_lap=1690.0, zone=None, state=AeroState.Z_CONFIRMED),
            # Passage 2 in A2: missed (low peak residual)
            _res(2.00, s_lap=3050.0, zone="A2", state=AeroState.Z_CONFIRMED, z_score=0.2),
            _res(2.25, s_lap=3070.0, zone="A2", state=AeroState.Z_CONFIRMED, z_score=0.3),
            _res(2.50, s_lap=3090.0, zone="A2", state=AeroState.Z_CONFIRMED, z_score=0.4),
            _res(2.75, s_lap=3110.0, zone="A2", state=AeroState.Z_CONFIRMED, z_score=0.5),
            _res(3.00, s_lap=3130.0, zone="A2", state=AeroState.Z_CONFIRMED, z_score=0.4),
        ]
        self.assertEqual(len(extract_x_intervals(stream)), 2)
        self.assertEqual(len(extract_zone_passages(stream)), 2)

        audit = audit_session_compliance({4: stream}, track)
        self.assertEqual(audit["interval_level"]["total_x_intervals"], 2)
        self.assertEqual(audit["interval_level"]["in_zone_intervals"], 1)
        self.assertEqual(audit["interval_level"]["out_of_zone_anomalies"], 1)
        self.assertEqual(audit["interval_level"]["anomaly_reason_counts"]["post_zone_spillover"], 1)
        self.assertEqual(audit["by_zone"]["A1"]["event_recall_pct"], 100.0)
        self.assertEqual(audit["by_zone"]["A2"]["event_recall_pct"], 0.0)
        self.assertEqual(audit["by_zone"]["A2"]["missed_reasons"]["low_peak_residual_or_ers_cut"], 1)


if __name__ == "__main__":
    unittest.main()

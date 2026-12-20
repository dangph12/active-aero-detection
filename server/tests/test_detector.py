"""Unit tests for detector physics, telemetry derivatives, and identifiability metrics."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from server.db import load
from server.detector.analysis import roc_auc, summarize, tpr_at_fpr
from server.detector.physics import (
    DEFAULT_A_ROLL,
    DEFAULT_K_Z,
    PowerUnitCircuitConfig,
    air_density,
    ers_dc_limit_kw,
    ers_mech_kw,
    expected_x_delta,
    fit_coasting_kz,
    fit_z_baseline,
)
from server.detector.telemetry import (
    TrackModel,
    build_grade_profile,
    compute_changepoint_scores,
    compute_timestamp_slopes,
    derive_zone_ends,
    load_pu_config,
)
from server.tests.test_regression import FakePgConnection


class DetectorPhysicsTests(unittest.TestCase):
    def test_air_density_dry_and_moist(self):
        self.assertAlmostEqual(air_density(1013.25, 15.0), 1.225, places=3)
        self.assertAlmostEqual(air_density(1007.0, 22.8), 1.185, places=3)
        self.assertAlmostEqual(air_density(1007.0, 22.8, 56.0), 1.1785, places=3)

    def test_ers_curves_match_section_c_issue_19(self):
        self.assertEqual(ers_dc_limit_kw(289.0, "standard"), 350.0)
        self.assertAlmostEqual(ers_dc_limit_kw(310.0, "standard"), 250.0)
        self.assertAlmostEqual(ers_dc_limit_kw(340.0, "standard"), 100.0)
        self.assertAlmostEqual(ers_dc_limit_kw(342.5, "standard"), 50.0)
        self.assertEqual(ers_dc_limit_kw(345.0, "standard"), 0.0)
        self.assertEqual(ers_dc_limit_kw(337.5, "overtake"), 350.0)
        self.assertAlmostEqual(ers_dc_limit_kw(345.0, "overtake"), 200.0)
        self.assertEqual(ers_dc_limit_kw(355.0, "overtake"), 0.0)
        self.assertEqual(ers_dc_limit_kw(250.0, "alt1"), 250.0)
        self.assertAlmostEqual(ers_dc_limit_kw(310.0, "alt1"), 250.0)
        self.assertAlmostEqual(ers_dc_limit_kw(340.0, "alt1"), 100.0)
        self.assertEqual(ers_dc_limit_kw(345.0, "alt1"), 0.0)
        self.assertAlmostEqual(ers_mech_kw(350.0), 339.5, places=3)
        self.assertAlmostEqual(ers_mech_kw(-350.0), -350.0 / 0.97, places=3)

    def test_fit_z_baseline_recovers_synthetic_parameters(self):
        true_p_eff = 820.0
        true_k_z = 0.000723
        obs: list[tuple[float, float, float]] = []
        for v_kmh in range(180, 315, 5):
            v = v_kmh / 3.6
            grade = 0.005 * math.sin(v_kmh)
            model_a = true_p_eff * (1.0 / v) - true_k_z * v * v - DEFAULT_A_ROLL - (805.0 / 840.0) * 9.81 * grade
            obs.append((v, model_a, grade))
        fitted = fit_z_baseline(obs, a_roll=DEFAULT_A_ROLL, use_ers_taper=False)
        self.assertAlmostEqual(fitted.p_eff_per_kg, true_p_eff, places=4)
        self.assertAlmostEqual(fitted.k_z, true_k_z, places=6)
        self.assertLess(fitted.rmse, 1e-9)

    def test_fit_coasting_kz(self):
        obs = [(v / 3.6, -DEFAULT_K_Z * (v / 3.6) ** 2 - DEFAULT_A_ROLL, 0.0) for v in range(160, 300, 10)]
        k_est, n = fit_coasting_kz(obs)
        self.assertEqual(n, len(obs))
        self.assertAlmostEqual(k_est, DEFAULT_K_Z, places=6)

    def test_expected_x_delta(self):
        self.assertAlmostEqual(expected_x_delta(300.0 / 3.6, 0.000139), 0.9653, places=3)


class DetectorTelemetryAndMetricsTests(unittest.TestCase):
    def test_timestamp_slopes_irregular_sampling(self):
        times = [0.0, 0.24, 0.48, 0.88, 1.12, 1.36, 1.76, 2.00]
        speeds = [50.0 + 2.5 * t for t in times]
        slopes = compute_timestamp_slopes(times, speeds, window_s=1.2, causal=False)
        causal_slopes = compute_timestamp_slopes(times, speeds, window_s=1.2, causal=True)
        for s in slopes[:-1]:
            self.assertIsNotNone(s)
            assert s is not None
            self.assertAlmostEqual(s, 2.5, places=6)
        for s in causal_slopes[2:]:
            self.assertIsNotNone(s)
            assert s is not None
            self.assertAlmostEqual(s, 2.5, places=6)

    def test_changepoint_scores_invariance_to_constant_offset(self):
        times = [i * 0.25 for i in range(20)]
        vals: list[float | None] = [0.0 if t < 2.5 else 1.0 for t in times]
        biased: list[float | None] = [v + 0.75 if v is not None else None for v in vals]
        cp_clean = compute_changepoint_scores(times, vals, half_window_s=1.0, causal=False)
        cp_biased = compute_changepoint_scores(times, biased, half_window_s=1.0, causal=False)
        self.assertAlmostEqual(cp_clean[10] or 0.0, 1.0, places=6)
        self.assertAlmostEqual(cp_biased[10] or 0.0, 1.0, places=6)

    def test_grade_profile_ignores_zero_z_and_recovers_slope(self):
        total = 1000.0
        scale = 10.0
        s_vals = [float(i * 5) for i in range(200)] + [100.0, 200.0]
        z_vals = [(100.0 + 5.0 * math.sin(2.0 * math.pi * s / total)) * scale for s in s_vals[:-2]] + [0.0, 0.0]
        grades = build_grade_profile(s_vals, z_vals, total_length_m=total, coordinate_scale=scale, bin_size_m=25.0)
        self.assertEqual(len(grades), 40)
        self.assertGreater(max(grades), 0.025)
        self.assertLess(max(grades), 0.035)

    def test_wraparound_zone_classification(self):
        track = TrackModel(
            meeting_key=1289,
            xs=(0.0, 100.0),
            ys=(0.0, 0.0),
            cum_s=(0.0, 100.0),
            total_length_m=5891.0,
            coordinate_scale=10.0,
            zone_starts_m={"A1": 5791.0, "A2": 1292.0},
            zone_ends_m={"A1": 350.0, "A2": 1950.0},
            grade_bins=(),
            grade_bin_size_m=25.0,
        )
        self.assertEqual(track.classify_zone(5820.0)[0], "A1")
        self.assertEqual(track.classify_zone(120.0)[0], "A1")
        self.assertIsNone(track.classify_zone(400.0)[0])
        self.assertEqual(track.classify_zone(5700.0), (None, "PRE_A1"))
        self.assertEqual(track.classify_zone(1400.0)[0], "A2")

    def test_derive_zone_ends_from_curvature_and_pu_config(self):
        curv = tuple(0.01 if 24 <= i <= 27 else 0.0005 for i in range(40))
        ends = derive_zone_ends({"Z1": 100.0}, curv, 1000.0, braking_margin_m=75.0)
        self.assertAlmostEqual(ends["Z1"], 525.0, places=3)
        cfg = PowerUnitCircuitConfig(alt1_windows_m=((350.0, 1000.0),))
        self.assertTrue(cfg.in_power_cut_window(500.0))
        self.assertFalse(cfg.in_power_cut_window(200.0))

    def test_load_pu_config_from_database(self):
        db = FakePgConnection()
        self.addCleanup(db.close)
        load.initialize(db)
        with db.transaction():
            db.execute("INSERT INTO meetings(meeting_key) VALUES (1289)")
            db.execute(
                "INSERT INTO power_unit_configurations VALUES (1289,8.0,8.5,6.5,8.5,3833,50,1.0,5560,5631,'FIA Doc 7')"
            )
            db.execute("INSERT INTO power_unit_windows VALUES (1289,'C5.2.8iii',0,'T1-T4',350,1000,250,0)")
            db.execute("INSERT INTO power_unit_windows VALUES (1289,'C5.12.4',0,'T6-T7',1950,2100,350,0)")
            db.execute("INSERT INTO power_unit_windows VALUES (1289,'C5.12.4',1,'Exit T17',5550,5750,350,1)")
        race_cfg = load_pu_config(db, 1289, include_qualifying_only=False)
        self.assertEqual(race_cfg.alt1_windows_m, ((350.0, 1000.0),))
        self.assertEqual(race_cfg.c5_12_4_windows_m, ((1950.0, 2100.0),))
        self.assertEqual(race_cfg.max_power_reduction_kw_s, 50.0)
        quali_cfg = load_pu_config(db, 1289, include_qualifying_only=True)
        self.assertEqual(quali_cfg.c5_12_4_windows_m, ((1950.0, 2100.0), (5550.0, 5750.0)))
        self.assertEqual(load_pu_config(db, 9999), PowerUnitCircuitConfig())

    def test_roc_auc_and_tpr_at_fpr(self):
        neg = [0.0, 0.1, 0.2, 0.3, 0.4]
        pos = [0.5, 0.6, 0.7, 0.8, 0.9]
        self.assertEqual(roc_auc(neg, pos), 1.0)
        self.assertEqual(roc_auc(pos, neg), 0.0)
        thr, tpr = tpr_at_fpr(neg, pos, target_fpr=0.2)
        self.assertIsNotNone(thr)
        self.assertEqual(tpr, 1.0)
        stats = summarize(neg)
        self.assertEqual(stats["n"], 5)
        self.assertEqual(stats["median"], 0.2)


if __name__ == "__main__":
    unittest.main()

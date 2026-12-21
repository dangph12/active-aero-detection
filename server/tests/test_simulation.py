"""Unit tests for the synthetic trajectory simulator and V0 verification suite."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from server.detector.simulation import (
    SimScenario,
    build_v0_scenarios,
    evaluate_scenario,
    simulate_trajectory,
)


class SimulationVerificationTests(unittest.TestCase):
    def test_simulate_trajectory_quantizes_speed_and_labels_truth(self):
        sc = SimScenario("nominal", enable_x_mode=True, quantize_kmh=True, ers_noise_std_ms2=0.0)
        sim = simulate_trajectory(sc, seed=42)
        self.assertGreater(len(sim.samples), 30)
        self.assertEqual(len(sim.samples), len(sim.truth_x))
        for s in sim.samples:
            self.assertAlmostEqual(s.car.v_kmh, round(s.car.v_kmh), places=6)
        self.assertTrue(any(sim.truth_x))
        self.assertFalse(sim.truth_x[0])
        self.assertFalse(sim.truth_x[-1])

    def test_negative_control_has_no_true_x_labels_and_low_fpr(self):
        sc = SimScenario("neg_clean", enable_x_mode=False)
        sim = simulate_trajectory(sc, seed=7)
        self.assertFalse(any(sim.truth_x))
        summary = evaluate_scenario(sc, trials=20, seed=7)
        self.assertIsNone(summary["event_detection_pct"])
        self.assertLessEqual(summary["sample_fpr_pct"], 10.0)

    def test_nominal_positive_detects_within_two_seconds(self):
        sc = SimScenario("pos_nominal", enable_x_mode=True, delta_k=0.000139)
        summary = evaluate_scenario(sc, trials=20, seed=123)
        self.assertGreaterEqual(summary["event_detection_pct"], 90.0)
        self.assertLessEqual(summary["latency_s"]["median"], 1.5)
        self.assertGreaterEqual(summary["latency_within_2s_pct"], 95.0)

    def test_v0_scenario_matrix_covers_controls_and_confounders(self):
        scenarios = build_v0_scenarios()
        names = {s.name for s in scenarios}
        self.assertIn("baseline_nominal_dk139", names)
        self.assertIn("neg_control_clean_z", names)
        self.assertIn("superclip_at_320kmh", names)
        self.assertIn("kz_bias_plus10pct", names)


if __name__ == "__main__":
    unittest.main()

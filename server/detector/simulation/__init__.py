"""Synthetic longitudinal telemetry simulation and V0 verification suite."""

from server.detector.simulation.models import SimScenario, SimulatedRun
from server.detector.simulation.trajectory import simulate_trajectory
from server.detector.simulation.verification import (
    build_v0_scenarios,
    evaluate_scenario,
    run_verification_suite,
)

__all__ = [
    "SimScenario",
    "SimulatedRun",
    "build_v0_scenarios",
    "evaluate_scenario",
    "run_verification_suite",
    "simulate_trajectory",
]

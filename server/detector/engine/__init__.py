"""Deterministic Active Aero detector engine (Hybrid Residual + CUSUM state machine)."""

from server.detector.engine.baseline import fit_driver_baselines
from server.detector.engine.models import (
    AeroState,
    ConfidenceFlag,
    DetectionMode,
    DetectionResult,
    DetectorConfig,
    DriverBaseline,
)
from server.detector.engine.runner import detect_driver_stream, detect_session
from server.detector.engine.state_machine import AeroStateMachine

__all__ = [
    "AeroState",
    "AeroStateMachine",
    "ConfidenceFlag",
    "DetectionMode",
    "DetectionResult",
    "DetectorConfig",
    "DriverBaseline",
    "detect_driver_stream",
    "detect_session",
    "fit_driver_baselines",
]

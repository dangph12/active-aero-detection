"""Batch runner for the deterministic Active Aero detector."""

from __future__ import annotations

from server.detector.engine.baseline import fit_driver_baselines
from server.detector.engine.models import (
    DetectionResult,
    DetectorConfig,
    DriverBaseline,
)
from server.detector.engine.state_machine import AeroStateMachine
from server.detector.telemetry import TelemetrySample


def detect_driver_stream(
    samples: list[TelemetrySample],
    baseline: DriverBaseline,
    config: DetectorConfig | None = None,
) -> list[DetectionResult]:
    """Run the deterministic state machine over one driver's time-ordered stream."""
    machine = AeroStateMachine(baseline, config)
    return [machine.step(sample) for sample in samples]


def detect_session(
    by_driver: dict[int, list[TelemetrySample]],
    config: DetectorConfig | None = None,
    *,
    baselines: dict[int, DriverBaseline] | None = None,
    k_z_scale: float = 1.0,
) -> dict[int, list[DetectionResult]]:
    """Calibrate per-driver baselines (if not provided) and run detection across all drivers."""
    cfg = config if config is not None else DetectorConfig()
    fitted = baselines if baselines is not None else fit_driver_baselines(by_driver, k_z_scale=k_z_scale)
    return {
        drv: detect_driver_stream(samples, fitted[drv], cfg)
        for drv, samples in by_driver.items()
    }

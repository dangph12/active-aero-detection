"""Composed telemetry domain models for per-timestamp vehicle, track, and race context."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CarSignal:
    t: float
    v_ms: float
    v_kmh: float
    throttle: float
    brake: float
    n_gear: int
    rpm: float
    is_shift: bool


@dataclass(frozen=True)
class AccelSignal:
    raw: float | None
    obs: float | None
    causal: float | None


@dataclass(frozen=True)
class TrackState:
    s_lap: float | None
    grade: float
    a_lat_g: float
    zone: str | None
    pre_zone: str | None
    in_pu_cut: bool
    in_alt1: bool = False


@dataclass(frozen=True)
class RaceContext:
    is_sc_vsc: bool
    overtake_enabled: bool
    interval_s: float | None
    gap_to_leader_s: float | None
    rho: float
    wind_speed: float
    lap_number: int | None
    compound: str | None


@dataclass(frozen=True)
class TelemetrySample:
    session_key: int
    driver_number: int
    car: CarSignal
    accel: AccelSignal
    track: TrackState
    ctx: RaceContext

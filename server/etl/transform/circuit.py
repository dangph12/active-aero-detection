"""Pure circuit projection and straight activation coordinate calculations."""

import bisect
import math
from typing import Literal, NotRequired, TypedDict


class ZoneConfig(TypedDict):
    corner: int
    normalGrip: float | None
    lowGrip: float | None


class StraightModeConfig(TypedDict):
    circuitLengthM: float
    source: str
    meeting_key: NotRequired[int]
    zones: dict[str, ZoneConfig]


STRAIGHT_MODE: StraightModeConfig = {
    "circuitLengthM": 5891,
    "source": "FIA British GP 2026 Circuit Map, page 2, version 2",
    "zones": {
        "A1": {"corner": 18, "normalGrip": 65, "lowGrip": 115},
        "A2": {"corner": 5, "normalGrip": 55, "lowGrip": 115},
        "A3": {"corner": 7, "normalGrip": 155, "lowGrip": None},
        "A4": {"corner": 14, "normalGrip": 65, "lowGrip": 125},
    },
}


def coordinate_number(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(
            "Coordinates, offsets and circuit length must be finite numbers"
        )
    return value


def calculate(data, config: StraightModeConfig = STRAIGHT_MODE):
    length_m = coordinate_number(config["circuitLengthM"])
    if length_m <= 0:
        raise ValueError("Circuit length must be positive")
    xs, ys = data["x"], data["y"]
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("x/y arrays must match and contain at least two points")
    points = [(coordinate_number(x), coordinate_number(y)) for x, y in zip(xs, ys, strict=True)]
    segments, cumulative = [], [0.0]
    for a, b in zip(points, points[1:] + points[:1], strict=True):
        distance = math.hypot(b[0] - a[0], b[1] - a[1])
        if distance:
            segments.append((a, b, distance))
            cumulative.append(cumulative[-1] + distance)
    total = cumulative[-1]
    if not total:
        raise ValueError("Track must have nonzero length")
    scale = total / length_m
    corners = {c["number"]: c["trackPosition"] for c in data["corners"]}
    zones = {}
    for name, zone in config["zones"].items():
        corner = zone["corner"]
        p = corners[corner]
        px, py = coordinate_number(p["x"]), coordinate_number(p["y"])
        best = (math.inf, 0.0)
        for i, (a, b, distance) in enumerate(segments):
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / distance**2))
            error = math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
            if error < best[0]:
                best = (error, cumulative[i] + t * distance)
        zones[name] = {}
        grip: Literal["normalGrip", "lowGrip"]
        for grip in ("normalGrip", "lowGrip"):
            offset = zone[grip]
            if offset is None:
                zones[name][grip] = None
            else:
                target = (best[1] + coordinate_number(offset) * scale) % total
                i = bisect.bisect_right(cumulative, target) - 1
                a, b, distance = segments[i]
                t = (target - cumulative[i]) / distance
                zones[name][grip] = {
                    "corner": corner,
                    "offsetM": offset,
                    "trackPosition": {
                        "x": a[0] + t * (b[0] - a[0]),
                        "y": a[1] + t * (b[1] - a[1]),
                    },
                }
    return {
        "source": config["source"],
        "circuitLengthM": length_m,
        "method": "closed-polyline corner projection and globally scaled arc-length interpolation",
        "estimated": True,
        "coordinateUnitsPerMetre": scale,
        "zones": zones,
    }

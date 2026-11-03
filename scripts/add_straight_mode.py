import argparse
import bisect
import json
import math
import os
import shutil
import tempfile
from pathlib import Path
from typing import Literal, TypedDict


class ZoneConfig(TypedDict):
    corner: int
    normalGrip: float | None
    lowGrip: float | None


class StraightModeConfig(TypedDict):
    circuitLengthM: float
    source: str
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


def finite(value):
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
    length_m = finite(config["circuitLengthM"])
    if length_m <= 0:
        raise ValueError("Circuit length must be positive")
    xs, ys = data["x"], data["y"]
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("x/y arrays must match and contain at least two points")
    points = [(finite(x), finite(y)) for x, y in zip(xs, ys)]
    segments, cumulative = [], [0.0]
    for a, b in zip(points, points[1:] + points[:1]):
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
        px, py = finite(p["x"]), finite(p["y"])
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
                continue
            target = (best[1] + finite(offset) * scale) % total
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        path = args.input.resolve()
        data = json.loads(path.read_text(encoding="utf-8"))
        result = calculate(data)
        print(json.dumps(result, indent=2, allow_nan=False))
        if args.dry_run:
            return
        data["straightMode"] = result
        payload = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        backup = path.with_name(path.name + ".bak")
        if not backup.exists():
            shutil.copy2(path, backup)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(payload)
        try:
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

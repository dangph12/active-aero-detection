"""Closed-loop circuit geometry: arc-length projection, grade, curvature, and straight-zone bounds."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class TrackModel:
    """Closed-loop circuit polyline, grade/curvature profiles, and FIA activation zone bounds."""

    meeting_key: int
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    cum_s: tuple[float, ...]
    total_length_m: float
    coordinate_scale: float
    zone_starts_m: dict[str, float]
    zone_ends_m: dict[str, float]
    grade_bins: tuple[float, ...]
    grade_bin_size_m: float
    curvature_bins: tuple[float, ...] = ()

    def project(self, x: float, y: float, hint_idx: int | None = None) -> tuple[float, int]:
        """Project (x, y) onto the nearest circuit polyline vertex, returning (s_lap_m, vertex_idx)."""
        n = len(self.xs)
        if hint_idx is not None:
            best_i = hint_idx
            best_d = (self.xs[best_i] - x) ** 2 + (self.ys[best_i] - y) ** 2
            for offset in range(-20, 21):
                idx = (hint_idx + offset) % n
                d = (self.xs[idx] - x) ** 2 + (self.ys[idx] - y) ** 2
                if d < best_d:
                    best_d = d
                    best_i = idx
            # Fall back to global search when off-track (e.g. pit lane / runoff > 60 m)
            if best_d <= (60.0 * self.coordinate_scale) ** 2:
                return self.cum_s[best_i], best_i
        best_i = 0
        best_d = float("inf")
        for idx in range(n):
            d = (self.xs[idx] - x) ** 2 + (self.ys[idx] - y) ** 2
            if d < best_d:
                best_d = d
                best_i = idx
        return self.cum_s[best_i], best_i

    def grade_at(self, s_lap: float) -> float:
        if not self.grade_bins:
            return 0.0
        idx = int((s_lap % self.total_length_m) / self.grade_bin_size_m) % len(self.grade_bins)
        return self.grade_bins[idx]

    def curvature_at(self, s_lap: float) -> float:
        if not self.curvature_bins:
            return 0.0
        bin_m = self.total_length_m / len(self.curvature_bins)
        idx = int((s_lap % self.total_length_m) / bin_m) % len(self.curvature_bins)
        return self.curvature_bins[idx]

    def classify_zone(self, s_lap: float, pre_margin_m: float = 200.0) -> tuple[str | None, str | None]:
        """Return (active_zone, pre_zone) for a lap distance s_lap [m]."""
        s = s_lap % self.total_length_m
        active: str | None = None
        pre: str | None = None
        for code, start_m in self.zone_starts_m.items():
            end_m = self.zone_ends_m.get(code)
            if end_m is not None:
                in_straight = (start_m <= s <= end_m) if start_m < end_m else (s >= start_m or s <= end_m)
                if in_straight:
                    active = code
                dist_before = (start_m - s) % self.total_length_m
                if 0.0 < dist_before <= pre_margin_m:
                    pre = f"PRE_{code}"
        return active, pre


def _fill_elevation_bin(elev: list[float | None], idx: int) -> float:
    val = elev[idx]
    if val is not None:
        return val
    n_bins = len(elev)
    prev_i = next((idx - k) % n_bins for k in range(1, n_bins) if elev[(idx - k) % n_bins] is not None)
    next_i = next((idx + k) % n_bins for k in range(1, n_bins) if elev[(idx + k) % n_bins] is not None)
    d_prev = (idx - prev_i) % n_bins
    d_next = (next_i - idx) % n_bins
    e_prev = elev[prev_i]
    e_next = elev[next_i]
    assert e_prev is not None and e_next is not None
    return (e_prev * d_next + e_next * d_prev) / (d_prev + d_next)


def build_grade_profile(
    s_samples: list[float],
    z_samples: list[float],
    *,
    total_length_m: float,
    coordinate_scale: float,
    bin_size_m: float = 25.0,
) -> tuple[float, ...]:
    """Estimate circular track grade profile sin(theta) ≈ dz/ds from nonzero location.z samples."""
    n_bins = max(8, int(round(total_length_m / bin_size_m)))
    actual_bin = total_length_m / n_bins
    buckets: list[list[float]] = [[] for _ in range(n_bins)]
    for s, z in zip(s_samples, z_samples, strict=True):
        # z == 0 is a known upstream dropout (~0.9% of location rows)
        if z != 0.0 and math.isfinite(z):
            idx = int((s % total_length_m) / actual_bin) % n_bins
            buckets[idx].append(z / coordinate_scale)

    elev: list[float | None] = [median(b) if b else None for b in buckets]
    if sum(1 for v in elev if v is not None) < 4:
        return tuple(0.0 for _ in range(n_bins))

    filled = [_fill_elevation_bin(elev, i) for i in range(n_bins)]
    # Suppress integer elevation quantization jitter before differentiating
    smooth = [
        sum(filled[(i + k) % n_bins] for k in (-2, -1, 0, 1, 2)) / 5.0
        for i in range(n_bins)
    ]
    return tuple(
        max(-0.15, min(0.15, (smooth[(i + 1) % n_bins] - smooth[(i - 1) % n_bins]) / (2.0 * actual_bin)))
        for i in range(n_bins)
    )


def _vertex_curvature(
    xs: tuple[float, ...],
    ys: tuple[float, ...],
    cum_s: tuple[float, ...],
    i: int,
    step: int,
    total_length_m: float,
) -> float | None:
    n = len(xs)
    p_prev = (i - step) % n
    p_next = (i + step) % n
    dx1, dy1 = xs[i] - xs[p_prev], ys[i] - ys[p_prev]
    dx2, dy2 = xs[p_next] - xs[i], ys[p_next] - ys[i]
    if (dx1 == 0.0 and dy1 == 0.0) or (dx2 == 0.0 and dy2 == 0.0):
        return None
    ds = (cum_s[p_next] - cum_s[p_prev]) % total_length_m
    if ds <= 1.0 or ds > 0.5 * total_length_m:
        return None
    d_ang = math.atan2(
        math.sin(math.atan2(dy2, dx2) - math.atan2(dy1, dx1)),
        math.cos(math.atan2(dy2, dx2) - math.atan2(dy1, dx1)),
    )
    return abs(d_ang) / (0.5 * ds)


def build_curvature_profile(
    xs: tuple[float, ...],
    ys: tuple[float, ...],
    cum_s: tuple[float, ...],
    *,
    total_length_m: float,
    bin_size_m: float = 25.0,
) -> tuple[float, ...]:
    """Compute circular track curvature |kappa| = |d(heading)/ds| (rad/m) per distance bin."""
    n = len(xs)
    n_bins = max(8, int(round(total_length_m / bin_size_m)))
    if n < 5:
        return tuple(0.0 for _ in range(n_bins))
    actual_bin = total_length_m / n_bins
    buckets: list[list[float]] = [[] for _ in range(n_bins)]
    step = max(1, n // 200)
    for i in range(n):
        kappa = _vertex_curvature(xs, ys, cum_s, i, step, total_length_m)
        if kappa is not None:
            idx = int((cum_s[i] % total_length_m) / actual_bin) % n_bins
            buckets[idx].append(kappa)
    raw = [median(b) if b else 0.0 for b in buckets]
    return tuple(
        sum(raw[(i + k) % n_bins] for k in (-1, 0, 1)) / 3.0
        for i in range(n_bins)
    )


def refine_zone_starts(
    zone_starts_m: dict[str, float],
    curvature_bins: tuple[float, ...],
    total_length_m: float,
    *,
    exit_kappa_rad_m: float = 0.0025,
    max_shift_m: float = 300.0,
) -> dict[str, float]:
    """Advance any zone start that falls inside a sweeping corner apex to the corner exit."""
    if not curvature_bins:
        return dict(zone_starts_m)
    n_bins = len(curvature_bins)
    bin_m = total_length_m / n_bins
    refined: dict[str, float] = {}
    for code, start_m in zone_starts_m.items():
        s = start_m % total_length_m
        shifted = 0.0
        while shifted < max_shift_m and curvature_bins[int(s / bin_m) % n_bins] > exit_kappa_rad_m:
            s = (s + bin_m) % total_length_m
            shifted += bin_m
        refined[code] = s
    return refined


def derive_zone_ends(
    zone_starts_m: dict[str, float],
    curvature_bins: tuple[float, ...],
    total_length_m: float,
    *,
    corner_kappa_rad_m: float = 0.004,
    min_zone_length_m: float = 150.0,
    max_zone_length_m: float = 2000.0,
    braking_margin_m: float = 0.0,
) -> dict[str, float]:
    """Derive straight-zone end distances automatically from track curvature."""
    if not curvature_bins:
        return {}
    n_bins = len(curvature_bins)
    bin_m = total_length_m / n_bins
    ends: dict[str, float] = {}
    for code, start_m in zone_starts_m.items():
        s = (start_m + min_zone_length_m) % total_length_m
        dist = min_zone_length_m
        while dist < max_zone_length_m and curvature_bins[int(s / bin_m) % n_bins] <= corner_kappa_rad_m:
            s = (s + bin_m) % total_length_m
            dist += bin_m
        ends[code] = (s - braking_margin_m) % total_length_m
    return ends

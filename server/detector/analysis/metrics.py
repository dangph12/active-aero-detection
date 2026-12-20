"""Distribution summaries, ROC-AUC separability metrics, and telemetry sample predicates."""

from __future__ import annotations

import math

from server.detector.telemetry import TelemetrySample


def quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return float("nan")
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def summarize(values: list[float]) -> dict[str, float | int]:
    clean = sorted(v for v in values if math.isfinite(v))
    n = len(clean)
    if n == 0:
        return {"n": 0}
    mean = sum(clean) / n
    var = sum((v - mean) ** 2 for v in clean) / n
    p25 = quantile(clean, 0.25)
    p75 = quantile(clean, 0.75)
    return {
        "n": n,
        "mean": round(mean, 4),
        "std": round(math.sqrt(var), 4),
        "median": round(quantile(clean, 0.50), 4),
        "iqr": round(p75 - p25, 4),
        "p5": round(quantile(clean, 0.05), 4),
        "p10": round(quantile(clean, 0.10), 4),
        "p90": round(quantile(clean, 0.90), 4),
        "p95": round(quantile(clean, 0.95), 4),
        "p99": round(quantile(clean, 0.99), 4),
    }


def roc_auc(neg: list[float], pos: list[float]) -> float | None:
    """Exact Mann-Whitney U ROC-AUC in O((N+M) log (N+M)) handling ties."""
    if not neg or not pos:
        return None
    tagged = [(v, 0) for v in neg] + [(v, 1) for v in pos]
    tagged.sort(key=lambda pair: pair[0])
    rank_sum_pos = 0.0
    i = 0
    total = len(tagged)
    while i < total:
        j = i + 1
        while j < total and tagged[j][0] == tagged[i][0]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        pos_in_tie = sum(1 for k in range(i, j) if tagged[k][1] == 1)
        rank_sum_pos += pos_in_tie * avg_rank
        i = j
    n_pos = len(pos)
    n_neg = len(neg)
    u = rank_sum_pos - n_pos * (n_pos + 1) / 2.0
    return round(u / (n_pos * n_neg), 4)


def tpr_at_fpr(neg: list[float], pos: list[float], target_fpr: float = 0.05) -> tuple[float | None, float | None]:
    """Return (threshold, tpr) at a fixed false-positive rate on neg."""
    if not neg or not pos:
        return None, None
    thr = quantile(sorted(neg), 1.0 - target_fpr)
    tpr = sum(1 for v in pos if v > thr) / len(pos)
    return round(thr, 4), round(tpr, 4)


def rate_above(vals: list[float], thr: float | None) -> float | None:
    if not vals or thr is None:
        return None
    return round(sum(1 for v in vals if v > thr) / len(vals), 4)


def is_clean_full_throttle(s: TelemetrySample, *, max_lat_g: float = 1.2) -> bool:
    return (
        s.car.throttle >= 99.0
        and s.car.brake == 0.0
        and not s.car.is_shift
        and not s.ctx.is_sc_vsc
        and s.accel.obs is not None
        and s.track.s_lap is not None
        and s.track.a_lat_g <= max_lat_g
    )


def is_free_air(s: TelemetrySample) -> bool:
    return (s.ctx.interval_s is not None and s.ctx.interval_s > 2.0) or (s.ctx.gap_to_leader_s == 0.0)


def is_close_tow(s: TelemetrySample) -> bool:
    return s.ctx.interval_s is not None and 0.0 < s.ctx.interval_s <= 1.2


def is_mid_gap(s: TelemetrySample) -> bool:
    return s.ctx.interval_s is not None and 1.2 < s.ctx.interval_s <= 2.0

"""Pure telemetry cleaning for pipeline streams."""

import json
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime
from itertools import pairwise


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return dt.astimezone(UTC)


def finite(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _parse_row_identity(row):
    try:
        key, driver = row["session_key"], row["driver_number"]
        if (
            not isinstance(key, int)
            or not isinstance(driver, int)
            or isinstance(key, bool)
            or isinstance(driver, bool)
        ):
            raise TypeError("Invalid identifiers")
        return key, driver, timestamp(row["date"])
    except (KeyError, ValueError, TypeError, AttributeError):
        return None


def _ingest_row(row, dates, seen, groups, quarantine, counts):
    parsed = _parse_row_identity(row)
    if parsed is None:
        quarantine.append(row)
        counts["quarantined"] += 1
        return
    key, driver, dt = parsed
    if dt.astimezone(dates[key][1]).date() != dates[key][0]:
        counts["outside_race_date"] += 1
        return
    signature = json.dumps(row, sort_keys=True, allow_nan=True)
    if signature in seen:
        counts["exact_duplicates"] += 1
        return
    seen.add(signature)
    groups[key, driver].append((dt, row))


def _clean_entry(i, dt, row, kind, first, timestamp_counts, counts, stats, quarantine, output, times):
    if (
        kind == "car_data"
        and first is not None
        and i < first
        and row.get("rpm") == 0
    ):
        counts["leading_zero_rpm"] += 1
        stats["leading_zero_rpm"] += 1
        return
    if kind == "location" and all(
        finite(row.get(c)) and row[c] == 0 for c in ("x", "y", "z")
    ):
        counts["zero_coordinates"] += 1
        stats["zero_coordinates"] += 1
        return
    fields = ("rpm",) if kind == "car_data" else ("x", "y", "z")
    if any(not finite(row.get(c)) for c in fields):
        stats["missing_or_nonfinite_measurements"] += 1
    if any(not finite(row.get(c)) for c in fields) or timestamp_counts[dt] > 1:
        quarantine.append(row)
        counts["quarantined"] += 1
        return
    result = dict(row)
    result["date"] = dt.isoformat()
    if kind == "car_data":
        result.pop("drs", None)
    output.append(result)
    times.append(dt)


def clean(rows, kind, dates):
    """Clean telemetry streams and return output, quarantine, and diagnostics."""
    counts = Counter(input=len(rows))
    groups = defaultdict(list)
    quarantine = []
    seen = set()
    for row in rows:
        _ingest_row(row, dates, seen, groups, quarantine, counts)
    output, diagnostics = [], []
    for (key, driver), entries in sorted(groups.items()):
        entries.sort(key=lambda pair: pair[0])
        first = next(
            (
                i
                for i, (_, r) in enumerate(entries)
                if finite(r.get("rpm")) and r["rpm"] != 0
            ),
            None,
        )
        stats = Counter(
            session_key=key,
            driver_number=driver,
            input_after_shared_filters=len(entries),
        )
        timestamp_counts = Counter(dt for dt, _ in entries)
        times = []
        for i, (dt, row) in enumerate(entries):
            _clean_entry(i, dt, row, kind, first, timestamp_counts, counts, stats, quarantine, output, times)
        gaps = sorted((b - a).total_seconds() for a, b in pairwise(times))
        stats["output"] = len(times)
        stats["conflicting_timestamp_rows"] = len(times) - len(set(times))
        diagnostics.append(
            dict(
                stats,
                no_nonzero_rpm=kind == "car_data" and first is None,
                gaps_seconds={
                    "count": len(gaps),
                    "min": min(gaps) if gaps else None,
                    "median": gaps[len(gaps) // 2] if gaps else None,
                    "max": max(gaps) if gaps else None,
                },
            )
        )
    counts["output"] = len(output)
    return output, quarantine, {"counts": dict(counts), "groups": diagnostics}

import argparse
import json
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from urllib.request import urlopen

import requests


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


def race_date(key):
    url = f"https://api.openf1.org/v1/sessions?session_key={key}"
    response = requests.get(url)
    sessions = response.json()
    matches = [s for s in sessions if str(s.get("session_key")) == str(key)]
    if len(matches) != 1:
        raise ValueError(f"Expected one session for {key}")
    return timestamp(matches[0]["date_start"]).date()


def clean(rows, kind, dates):
    counts = Counter(input=len(rows))
    groups = defaultdict(list)
    quarantine = []
    seen = set()
    for row in rows:
        try:
            key, driver = row["session_key"], row["driver_number"]
            if (
                not isinstance(key, int)
                or not isinstance(driver, int)
                or isinstance(key, bool)
                or isinstance(driver, bool)
            ):
                raise TypeError("Invalid identifiers")
            dt = timestamp(row["date"])
        except (KeyError, ValueError, TypeError, AttributeError):
            quarantine.append(row)
            counts["quarantined"] += 1
            continue
        if dt.date() != dates[key]:
            counts["outside_race_date"] += 1
            continue
        signature = json.dumps(row, sort_keys=True, allow_nan=True)
        if signature in seen:
            counts["exact_duplicates"] += 1
            continue
        seen.add(signature)
        groups[key, driver].append((dt, row))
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
        times = []
        for i, (dt, row) in enumerate(entries):
            if (
                kind == "car_data"
                and first is not None
                and i < first
                and row.get("rpm") == 0
            ):
                counts["leading_zero_rpm"] += 1
                stats["leading_zero_rpm"] += 1
                continue
            if kind == "location" and all(
                finite(row.get(c)) and row[c] == 0 for c in ("x", "y", "z")
            ):
                counts["zero_coordinates"] += 1
                stats["zero_coordinates"] += 1
                continue
            fields = ("rpm",) if kind == "car_data" else ("x", "y", "z")
            if any(not finite(row.get(c)) for c in fields):
                stats["missing_or_nonfinite_measurements"] += 1
            result = dict(row)
            if kind == "car_data":
                result.pop("drs", None)
            output.append(result)
            times.append(dt)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path(__file__).resolve().parents[1] / "data"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "cleaned_data",
    )
    args = parser.parse_args()
    source, target = args.input.resolve(), args.output.resolve()
    if source == target or source in target.parents or target in source.parents:
        parser.error("Input and output must be separate, non-overlapping directories")
    jobs, dates = [], {}
    for path in sorted(source.rglob("*.json")):
        if path.stem not in ("car_data", "location"):
            continue
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list):
            raise TypeError(f"Expected JSON array: {path}")
        for row in rows:
            key = row.get("session_key") if isinstance(row, dict) else None
            if isinstance(key, int) and not isinstance(key, bool) and key not in dates:
                dates[key] = race_date(key)
        jobs.append((path, rows))
    report = {"race_dates_utc": {str(k): str(v) for k, v in dates.items()}, "files": {}}
    for path, rows in jobs:
        cleaned, quarantine, stats = clean(rows, path.stem, dates)
        dest = target / path.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(
            json.dumps(cleaned, indent=4, ensure_ascii=False), encoding="utf-8"
        )
        dest.with_suffix(".quarantine.json").write_text(
            json.dumps(quarantine, indent=4), encoding="utf-8"
        )
        report["files"][str(path.relative_to(source))] = stats
    target.mkdir(parents=True, exist_ok=True)
    (target / "cleaning_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(f"Cleaned {len(jobs)} files into {target}")


if __name__ == "__main__":
    main()


def clean_file_main(kind):
    """CLI for cleaning a single JSON array without overwriting its source."""
    parser = argparse.ArgumentParser(description=f"Clean one OpenF1 {kind} JSON file")
    parser.add_argument("input", type=Path, help="Source JSON file")
    parser.add_argument("--output", type=Path, help="Destination JSON file")
    args = parser.parse_args()
    source = args.input.resolve()
    target = (args.output or source.with_name(f"{source.stem}.cleaned.json")).resolve()
    quarantine_path = target.with_suffix(".quarantine.json")
    report_path = target.with_suffix(".report.json")
    if source in (target, quarantine_path, report_path):
        parser.error("Output files must not overwrite the input")
    rows = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list):
        raise TypeError(f"Expected JSON array: {source}")
    keys = {
        row["session_key"]
        for row in rows
        if isinstance(row, dict)
        and isinstance(row.get("session_key"), int)
        and not isinstance(row["session_key"], bool)
    }
    dates = {key: race_date(key) for key in sorted(keys)}
    cleaned, quarantine, report = clean(rows, kind, dates)
    report["race_dates_utc"] = {str(key): str(day) for key, day in dates.items()}
    target.parent.mkdir(parents=True, exist_ok=True)
    for path, data in (
        (target, cleaned),
        (quarantine_path, quarantine),
        (report_path, report),
    ):
        path.write_text(
            json.dumps(data, indent=4, ensure_ascii=False), encoding="utf-8"
        )
    print(f"Cleaned {len(rows)} rows to {len(cleaned)}: {target}")

"""Orchestrate extraction, transformation and PostgreSQL loading."""

from datetime import timedelta, timezone

from server.db import load

from . import extract, transform
from .config import database_config


def _parse_gmt_offset(offset):
    sign = -1 if offset.startswith("-") else 1
    h, m, sec = map(int, offset.lstrip("+-").split(":"))
    return timezone(sign * timedelta(hours=h, minutes=m, seconds=sec))


def _fetch_driver_stream(client, key, driver_number, kind, dates, run_id):
    rows = client.fetch(kind, session_key=key, driver_number=driver_number)
    if not rows:
        raise ValueError(f"Empty {kind} for session {key}, driver {driver_number}")
    if any(r.get("session_key") != key or r.get("driver_number") != driver_number for r in rows):
        raise ValueError("Response identifiers do not match request")
    cleaned, quarantine, report = transform.clean(rows, kind, dates)
    with load.connection() as db:
        load.counters(db, run_id, report["counts"])
    del quarantine
    print(key, driver_number, kind, report["counts"])
    return cleaned


def _process_session(client, meeting_key, session_meta, run_id):
    key = session_meta["session_key"]
    drivers = client.fetch("drivers", session_key=key)
    if not drivers:
        raise ValueError(f"No drivers for session {key}")
    laps = client.fetch("laps", session_key=key)
    weather = client.fetch("weather", session_key=key)
    race_control = client.fetch("race_control", session_key=key)
    intervals = client.fetch("intervals", session_key=key)
    stints = client.fetch("stints", session_key=key)
    tz = _parse_gmt_offset(session_meta["gmt_offset"])
    dates = {key: (transform.timestamp(session_meta["date_start"]).astimezone(tz).date(), tz)}
    streams = {"car_data": [], "location": []}
    for driver in drivers:
        number = driver["driver_number"]
        for kind in streams:
            streams[kind].extend(_fetch_driver_stream(client, key, number, kind, dates, run_id))
    metadata = dict(session_meta, meeting_key=meeting_key)
    with load.connection() as db:
        load.session(
            db, key, drivers, streams,
            run_id=run_id, session_metadata=metadata, laps=laps,
            weather=weather, race_control=race_control, intervals=intervals, stints=stints,
        )


def _record_failure(run_id, exc):
    try:
        with load.connection() as db, db.transaction():
            db.execute(
                "UPDATE pipeline_runs SET status=%s, detail=%s, finished_at=%s WHERE run_id=%s",
                ("failed", str(exc), load.now(), run_id),
            )
    except Exception:
        pass


def _start_run(meeting_key):
    with load.connection() as db:
        config = database_config(db, meeting_key)
        with db.transaction():
            row = db.execute(
                "INSERT INTO pipeline_runs(meeting_key,status,started_at) VALUES (%s, %s, %s) RETURNING run_id",
                (meeting_key, "running", load.now()),
            ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create pipeline run")
    return config, row[0]


def _load_meeting_geometry(meeting_key, meeting, circuit, coordinates):
    with load.connection() as db:
        with db.transaction():
            load.meeting(db, meeting)
        load.geometry(db, meeting_key, circuit, coordinates)


def run(meeting_key):
    config, run_id = _start_run(meeting_key)
    try:
        client = extract.Client()
        meetings = client.fetch("meetings", meeting_key=meeting_key)
        if len(meetings) != 1 or meetings[0]["meeting_key"] != meeting_key:
            raise ValueError("Expected exactly one matching meeting")
        meeting = meetings[0]
        sessions = [
            s for s in client.fetch("sessions", meeting_key=meeting_key)
            if s["session_name"] in ("Race", "Sprint") and not s.get("is_cancelled")
        ]
        if not sessions:
            raise ValueError("No eligible sessions")
        circuit = client.get(meeting["circuit_info_url"])
        coordinates = transform.calculate(circuit, config)
        _load_meeting_geometry(meeting_key, meeting, circuit, coordinates)
        for s in sessions:
            _process_session(client, meeting_key, s, run_id)
        with load.connection() as db, db.transaction():
            db.execute(
                "UPDATE pipeline_runs SET status=%s, finished_at=%s WHERE run_id=%s",
                ("complete", load.now(), run_id),
            )
    except Exception as exc:
        _record_failure(run_id, exc)
        raise

"""Orchestrate extraction, transformation, artifacts and SQLite loading."""

from datetime import timedelta, timezone

from . import extract, transform
from server.db import load
from .config import database_config



def run(meeting_key, *, offline=False):

    client = extract.Client()
    exporter = None
    with load.connection() as db:
        config = database_config(db, meeting_key)
        if not offline:
            run_id = db.execute(
                "INSERT INTO pipeline_runs(meeting_key,status,started_at) VALUES (?, ?, ?)",
                (meeting_key, "running", load.now()),
            ).lastrowid
            db.commit()
    if offline:
        from server.db.export import SqliteExport
        exporter = SqliteExport(meeting_key, config)
    connection = exporter.connection if exporter else load.connection

    try:
        if exporter:
            with connection() as db:
                with db:
                    run_id = db.execute(
                        "INSERT INTO pipeline_runs(meeting_key,status,started_at) VALUES (?, ?, ?)",
                        (meeting_key, "running", load.now()),
                    ).lastrowid
        meetings = client.fetch("meetings", meeting_key=meeting_key)
        if len(meetings) != 1 or meetings[0]["meeting_key"] != meeting_key:
            raise ValueError("Expected exactly one matching meeting")
        meeting = meetings[0]
        sessions = client.fetch("sessions", meeting_key=meeting_key)
        sessions = [
            s
            for s in sessions
            if s["session_name"] in ("Race", "Sprint") and not s.get("is_cancelled")
        ]
        if not sessions:
            raise ValueError("No eligible sessions")
        circuit = client.get(meeting["circuit_info_url"])
        coordinates = transform.calculate(circuit, config)
        with connection() as db:
            with db:
                load.meeting(db, meeting)
            load.geometry(db, meeting_key, circuit, coordinates)
        for s in sessions:
            key = s["session_key"]
            drivers = client.fetch("drivers", session_key=key)
            if not drivers:
                raise ValueError(f"No drivers for session {key}")
            offset = s["gmt_offset"]
            sign = -1 if offset.startswith("-") else 1
            h, m, sec = map(int, offset.lstrip("+-").split(":"))
            tz = timezone(sign * timedelta(hours=h, minutes=m, seconds=sec))
            dates = {
                key: (transform.timestamp(s["date_start"]).astimezone(tz).date(), tz)
            }

            streams = {"car_data": [], "location": []}
            for driver in drivers:
                number = driver["driver_number"]
                for kind in streams:
                    rows = client.fetch(kind, session_key=key, driver_number=number)
                    if not rows:
                        raise ValueError(
                            f"Empty {kind} for session {key}, driver {number}"
                        )
                    if any(
                        r.get("session_key") != key or r.get("driver_number") != number
                        for r in rows
                    ):
                        raise ValueError("Response identifiers do not match request")
                    cleaned, quarantine, report = transform.clean(rows, kind, dates)
                    with connection() as db:
                        load.counters(db, run_id, report["counts"])
                    del quarantine
                    streams[kind].extend(cleaned)
                    print(key, number, kind, report["counts"])
            with connection() as db:
                load.session(db, key, drivers, streams, run_id=run_id, session_metadata=dict(s, meeting_key=meeting_key))

        with connection() as db:
            with db:
                db.execute("UPDATE pipeline_runs SET status=?, finished_at=? WHERE run_id=?", ("complete", load.now(), run_id))
        if exporter:
            return exporter.finish()
    except BaseException as exc:
        if exporter:
            exporter.abort()
            raise
        if not isinstance(exc, Exception):
            raise
        try:
            with load.connection() as db:
                with db:
                    db.execute("UPDATE pipeline_runs SET status=?, detail=?, finished_at=? WHERE run_id=?", ("failed", str(exc), load.now(), run_id))
        except Exception:
            pass
        raise

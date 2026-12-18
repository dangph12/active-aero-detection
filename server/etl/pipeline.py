"""Orchestrate extraction, transformation and PostgreSQL loading."""

from datetime import timedelta, timezone

from . import extract, transform
from server.db import load
from .config import database_config


def run(meeting_key):
    with load.connection() as db:
        config = database_config(db, meeting_key)
        with db.transaction():
            run_id = db.execute(
                "INSERT INTO pipeline_runs(meeting_key,status,started_at) VALUES (%s, %s, %s) RETURNING run_id",
                (meeting_key, "running", load.now()),
            ).fetchone()[0]

    try:
        client = extract.Client()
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
        with load.connection() as db:
            with db.transaction():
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
                    with load.connection() as db:
                        load.counters(db, run_id, report["counts"])
                    del quarantine
                    streams[kind].extend(cleaned)
                    print(key, number, kind, report["counts"])
            with load.connection() as db:
                load.session(db, key, drivers, streams, run_id=run_id, session_metadata=dict(s, meeting_key=meeting_key))

        with load.connection() as db:
            with db.transaction():
                db.execute(
                    "UPDATE pipeline_runs SET status=%s, finished_at=%s WHERE run_id=%s",
                    ("complete", load.now(), run_id),
                )
    except Exception as exc:
        try:
            with load.connection() as db:
                with db.transaction():
                    db.execute(
                        "UPDATE pipeline_runs SET status=%s, detail=%s, finished_at=%s WHERE run_id=%s",
                        ("failed", str(exc), load.now(), run_id),
                    )
        except Exception:
            pass
        raise

"""Transactional domain loaders for meetings, geometry, pipeline runs, and sessions."""
import logging
from datetime import UTC, datetime

from .formatters import (
    INTERVAL_COLUMNS,
    LAP_COLUMNS,
    RACE_CONTROL_COLUMNS,
    STINT_COLUMNS,
    WEATHER_COLUMNS,
    format_interval_rows,
    format_lap_rows,
    format_race_control_rows,
    format_stint_rows,
    format_weather_rows,
    straight_coord_rows,
)
from .writer import insert_rows, upsert

log = logging.getLogger(__name__)

COUNTERS = (
    'input', 'output', 'quarantined', 'exact_duplicates',
    'outside_race_date', 'leading_zero_rpm', 'zero_coordinates',
)


def meeting(db, value):
    columns = (
        'meeting_key', 'circuit_key', 'circuit_name', 'meeting_name',
        'meeting_official_name', 'year', 'location', 'country_key',
        'country_code', 'country_name', 'date_start', 'date_end',
    )
    upsert(db, 'meetings', {c: value.get(c) for c in columns}, ['meeting_key'])


def geometry(db, key, circuit, coordinates):
    with db.transaction():
        for table in ('straight_coordinates', 'circuit_points', 'circuit_corners'):
            db.execute(f'DELETE FROM {table} WHERE meeting_key=%s', (key,))
        insert_rows(
            db, 'circuit_points', ('meeting_key', 'point_index', 'x', 'y'),
            [(key, i, x, y) for i, (x, y) in enumerate(zip(circuit['x'], circuit['y'], strict=True))],
        )
        insert_rows(
            db, 'circuit_corners', ('meeting_key', 'corner_number', 'x', 'y'),
            [(key, c['number'], c['trackPosition']['x'], c['trackPosition']['y']) for c in circuit['corners']],
        )
        insert_rows(
            db, 'straight_coordinates',
            ('meeting_key', 'zone_code', 'grip_mode', 'x', 'y', 'coordinate_scale', 'estimated'),
            straight_coord_rows(key, coordinates),
        )


def counters(db, run_id, counts):
    with db.transaction():
        db.execute(
            'UPDATE pipeline_runs SET ' + ','.join(c + '_count=' + c + '_count+%s' for c in COUNTERS) + ' WHERE run_id=%s',
            [counts.get(c, 0) for c in COUNTERS] + [run_id],
        )


def _insert_context_tables(db, key, known_drivers, *, weather=None, race_control=None, intervals=None, stints=None):
    if weather:
        insert_rows(db, 'weather', WEATHER_COLUMNS, format_weather_rows(key, weather))
    if race_control:
        insert_rows(db, 'race_control', RACE_CONTROL_COLUMNS, format_race_control_rows(key, race_control))
    if intervals:
        insert_rows(db, 'intervals', INTERVAL_COLUMNS, format_interval_rows(key, intervals, known_drivers))
    if stints:
        insert_rows(db, 'stints', STINT_COLUMNS, format_stint_rows(key, stints, known_drivers))


def session_context(db, key, *, weather=None, race_control=None, intervals=None, stints=None):
    """Replace weather, race_control, intervals, and stints atomically for an existing session."""
    known_drivers = {
        row[0] for row in db.execute('SELECT driver_number FROM session_drivers WHERE session_key=%s', (key,)).fetchall()
    }
    with db.transaction():
        for table in ('intervals', 'stints', 'weather', 'race_control'):
            db.execute(f'DELETE FROM {table} WHERE session_key=%s', (key,))
        _insert_context_tables(
            db, key, known_drivers,
            weather=weather, race_control=race_control, intervals=intervals, stints=stints,
        )
    log.info('Session context replacement committed session=%s', key)


def _insert_telemetry_stream(db, key, kind, stream_rows):
    fields = ('rpm', 'speed', 'throttle', 'brake', 'n_gear') if kind == 'car_data' else ('x', 'y', 'z')
    columns = ('session_key', 'driver_number', 'timestamp') + fields
    rows = [
        [
            key,
            row['driver_number'],
            datetime.fromisoformat(row['date']).astimezone(UTC).isoformat(timespec='microseconds'),
        ] + [row.get(field) for field in fields]
        for row in stream_rows
    ]
    insert_rows(db, kind, columns, rows)
    row = db.execute(f'SELECT count(*) FROM {kind} WHERE session_key=%s', (key,)).fetchone()
    if row is None or row[0] != len(stream_rows):
        raise ValueError('Session row count mismatch')


def session(
    db, key, drivers, streams, *,
    run_id=None, session_metadata=None, laps=None,
    weather=None, race_control=None, intervals=None, stints=None,
):
    """Replace one session atomically, including drivers, laps, context tables, and every telemetry stream."""
    metadata = session_metadata
    if metadata is None:
        raise ValueError('Session metadata is required')
    values = {c: metadata.get(c) for c in (
        'session_key', 'meeting_key', 'session_name', 'session_type',
        'date_start', 'date_end', 'gmt_offset',
    )}
    if values['session_key'] != key:
        raise ValueError('Session metadata key does not match write')
    values['loaded_run_id'] = run_id
    driver_columns = (
        'driver_number', 'full_name', 'first_name', 'last_name', 'name_acronym',
        'team_name', 'team_colour', 'country_code', 'headshot_url',
    )
    known_drivers = {driver['driver_number'] for driver in drivers}
    with db.transaction():
        for table in ('aero_detections', 'car_data', 'location', 'intervals', 'stints', 'laps', 'weather', 'race_control', 'session_drivers'):
            db.execute(f'DELETE FROM {table} WHERE session_key=%s', (key,))
        upsert(db, 'sessions', values, ['session_key'])
        insert_rows(
            db, 'session_drivers', ('session_key',) + driver_columns,
            [[key] + [driver.get(c) for c in driver_columns] for driver in drivers],
        )
        if laps:
            insert_rows(db, 'laps', LAP_COLUMNS, format_lap_rows(key, laps, known_drivers))
        _insert_context_tables(
            db, key, known_drivers,
            weather=weather, race_control=race_control, intervals=intervals, stints=stints,
        )
        for kind in ('car_data', 'location'):
            _insert_telemetry_stream(db, key, kind, streams[kind])
    log.info('Session replacement committed session=%s', key)

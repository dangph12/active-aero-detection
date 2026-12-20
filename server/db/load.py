"""Relational PostgreSQL persistence."""
import logging
import math
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

log = logging.getLogger(__name__)

PROGRESS_INTERVAL = 50_000

LAP_COLUMNS = (
    'session_key', 'driver_number', 'lap_number', 'date_start',
    'lap_duration', 'duration_sector_1', 'duration_sector_2', 'duration_sector_3',
    'i1_speed', 'i2_speed', 'st_speed', 'is_pit_out_lap',
)
WEATHER_COLUMNS = (
    'session_key', 'timestamp', 'air_temperature', 'track_temperature',
    'pressure', 'humidity', 'wind_speed', 'wind_direction', 'rainfall',
)
RACE_CONTROL_COLUMNS = (
    'session_key', 'event_index', 'timestamp', 'category', 'flag', 'scope',
    'sector', 'driver_number', 'lap_number', 'message', 'qualifying_phase',
)
INTERVAL_COLUMNS = (
    'session_key', 'driver_number', 'timestamp',
    'gap_to_leader_s', 'gap_to_leader_laps', 'interval_s', 'interval_laps',
)
STINT_COLUMNS = (
    'session_key', 'driver_number', 'stint_number',
    'lap_start', 'lap_end', 'compound', 'tyre_age_at_start',
)

_LAPPED_RE = re.compile(r'^\+?(\d+)\s+LAPS?$', re.IGNORECASE)


def now():
    return datetime.now(UTC).isoformat(timespec='microseconds')


def connect():
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / '.env', override=False)
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL is required")
    import psycopg
    return psycopg.connect(url, autocommit=True)


@contextmanager
def connection():
    started = monotonic()
    log.info("Database connection starting")
    try:
        db = connect()
    except Exception as exc:
        log.error("Database connection failed elapsed=%.2fs error=%s", monotonic() - started, type(exc).__name__)
        raise
    log.info("Database connection ready elapsed=%.2fs", monotonic() - started)
    try:
        yield db
    finally:
        db.close()


def _schema_statements():
    path = Path(__file__).resolve().parents[2] / 'docs' / 'schema.sql'
    return [statement.strip() for statement in path.read_text(encoding='utf-8').split(';') if statement.strip()]


def _split_column_defs(body):
    cols, part, depth = [], [], 0
    for ch in body:
        depth += (ch == '(') - (ch == ')')
        if ch == ',' and depth == 0:
            cols.append(''.join(part).strip())
            part = []
            continue
        part.append(ch)
    if part:
        cols.append(''.join(part).strip())
    return cols


def _extract_table_columns(definition):
    body = definition[definition.index('(') + 1:definition.rindex(')')]
    col_names = []
    for item in _split_column_defs(body):
        first = item.split()[0].upper()
        if first not in ('PRIMARY', 'FOREIGN', 'UNIQUE', 'CHECK', 'CONSTRAINT'):
            col_names.append(item.split()[0].lower())
    return tuple(col_names)


def _parse_schema(statements):
    tables = {}
    indexes = set()
    for statement in statements:
        definition = statement[statement.index('CREATE '):]
        tokens = definition.split()
        kind, name = tokens[1].lower(), tokens[2].lower()
        if kind == 'table':
            tables[name] = _extract_table_columns(definition)
        elif kind == 'index':
            indexes.add(name)
    return tables, indexes


def _validate_existing_schema(db, existing_objects, expected_tables, expected_indexes):
    views = [name for name, kind in existing_objects if kind != 'BASE TABLE']
    actual_tables = {name.lower() for name, kind in existing_objects if kind == 'BASE TABLE'}
    if views or actual_tables != set(expected_tables):
        raise ValueError('Incompatible schema: use a fresh database')
    col_rows = db.execute(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' ORDER BY table_name, ordinal_position"
    ).fetchall()
    actual_columns = {}
    for table_name, column_name in col_rows:
        actual_columns.setdefault(table_name.lower(), []).append(column_name.lower())
    if {k: tuple(v) for k, v in actual_columns.items()} != expected_tables:
        raise ValueError('Incompatible schema: use a fresh database')
    actual_indexes = {
        row[0].lower()
        for row in db.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'").fetchall()
    }
    if not expected_indexes.issubset(actual_indexes):
        raise ValueError('Incompatible schema: use a fresh database')


def initialize(db):
    """Create the single fresh schema; never upgrade an existing layout."""
    statements = _schema_statements()
    expected_tables, expected_indexes = _parse_schema(statements)
    existing_objects = db.execute(
        "SELECT table_name, table_type FROM information_schema.tables WHERE table_schema = 'public'"
    ).fetchall()
    if existing_objects:
        _validate_existing_schema(db, existing_objects, expected_tables, expected_indexes)
        return
    with db.transaction():
        for statement in statements:
            db.execute(statement)


def _log_copy_progress(context, written, total, started):
    if written == 1 or written % PROGRESS_INTERVAL == 0 or written == total:
        log.info(
            "Insert progress %s rows=%d/%d elapsed=%.2fs (uncommitted)",
            context, written, total, monotonic() - started,
        )


def _stream_copy(db, copy_sql, rows, context, started):
    total = len(rows)
    written = 0
    with db.cursor() as cur, cur.copy(copy_sql) as copy:
        for row in rows:
            copy.write_row(row)
            written += 1
            _log_copy_progress(context, written, total, started)
    return written


def insert_rows(db, table, columns, rows):
    """Stream bulk rows using PostgreSQL COPY; caller owns the transaction."""
    started = monotonic()
    total = len(rows)
    context = f"session={rows[0][0]} stream={table}" if rows and table in ("car_data", "location") else f"table={table}"
    log.info("Insert starting %s rows=%d", context, total)
    if not rows:
        return
    copy_sql = f"COPY {table} ({','.join(columns)}) FROM STDIN"
    try:
        _stream_copy(db, copy_sql, rows, context, started)
    except Exception as exc:
        log.error(
            "Insert failed %s elapsed=%.2fs error=%s",
            context, monotonic() - started, type(exc).__name__,
        )
        raise


def upsert(db, table, values, keys):
    columns = list(values)
    updates = [c for c in columns if c not in keys]
    action = 'DO UPDATE SET ' + ','.join(c + '=EXCLUDED.' + c for c in updates) if updates else 'DO NOTHING'
    placeholders = ','.join('%s' for _ in columns)
    db.execute(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders}) ON CONFLICT ({','.join(keys)}) {action}",
        list(values.values()),
    )


def meeting(db, value):
    columns = (
        'meeting_key', 'circuit_key', 'circuit_name', 'meeting_name',
        'meeting_official_name', 'year', 'location', 'country_key',
        'country_code', 'country_name', 'date_start', 'date_end',
    )
    upsert(db, 'meetings', {c: value.get(c) for c in columns}, ['meeting_key'])


def _straight_coord_rows(key, coordinates):
    rows = []
    for zone, grips in coordinates['zones'].items():
        for grip, value in grips.items():
            if value is not None:
                rows.append((
                    key, zone, 'normal' if grip == 'normalGrip' else 'low',
                    value['trackPosition']['x'], value['trackPosition']['y'],
                    coordinates['coordinateUnitsPerMetre'], int(coordinates['estimated']),
                ))
    return rows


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
            _straight_coord_rows(key, coordinates),
        )


COUNTERS = (
    'input', 'output', 'quarantined', 'exact_duplicates',
    'outside_race_date', 'leading_zero_rpm', 'zero_coordinates',
)


def counters(db, run_id, counts):
    with db.transaction():
        db.execute(
            'UPDATE pipeline_runs SET ' + ','.join(c + '_count=' + c + '_count+%s' for c in COUNTERS) + ' WHERE run_id=%s',
            [counts.get(c, 0) for c in COUNTERS] + [run_id],
        )


def _iso_utc(raw):
    if not raw:
        return None
    return datetime.fromisoformat(raw).astimezone(UTC).isoformat(timespec='microseconds')


def _parse_interval_value(value):
    if value is None or isinstance(value, bool):
        return None, None
    if isinstance(value, (int, float)):
        return (float(value), None) if math.isfinite(value) else (None, None)
    if isinstance(value, str):
        text = value.strip()
        match = _LAPPED_RE.match(text)
        if match:
            return None, int(match.group(1))
        try:
            parsed = float(text)
        except ValueError:
            return None, None
        return (parsed, None) if math.isfinite(parsed) else (None, None)
    return None, None


def _format_lap_rows(key, laps, known_drivers):
    rows = []
    seen = set()
    for lap in laps:
        driver = lap.get('driver_number')
        lap_number = lap.get('lap_number')
        if driver not in known_drivers or not lap_number or (driver, lap_number) in seen:
            continue
        seen.add((driver, lap_number))
        date_start = _iso_utc(lap.get('date_start'))
        rows.append([
            key, driver, lap_number, date_start,
            lap.get('lap_duration'), lap.get('duration_sector_1'),
            lap.get('duration_sector_2'), lap.get('duration_sector_3'),
            lap.get('i1_speed'), lap.get('i2_speed'), lap.get('st_speed'),
            lap.get('is_pit_out_lap'),
        ])
    return rows


def _format_weather_rows(key, weather):
    rows = []
    seen = set()
    for item in weather:
        ts = _iso_utc(item.get('date'))
        if ts is None or ts in seen:
            continue
        seen.add(ts)
        rows.append([
            key, ts,
            item.get('air_temperature'), item.get('track_temperature'),
            item.get('pressure'), item.get('humidity'),
            item.get('wind_speed'), item.get('wind_direction'), item.get('rainfall'),
        ])
    rows.sort(key=lambda r: r[1])
    return rows


def _format_race_control_rows(key, race_control):
    entries = []
    seen = set()
    for item in race_control:
        ts = _iso_utc(item.get('date'))
        if ts is None:
            continue
        payload = (
            ts, item.get('category'), item.get('flag'), item.get('scope'),
            item.get('sector'), item.get('driver_number'), item.get('lap_number'),
            item.get('message'), item.get('qualifying_phase'),
        )
        if payload in seen:
            continue
        seen.add(payload)
        entries.append(payload)
    entries.sort(key=lambda r: r[0])
    return [[key, idx, *payload] for idx, payload in enumerate(entries)]


def _format_interval_rows(key, intervals, known_drivers):
    rows = []
    seen = set()
    for item in intervals:
        driver = item.get('driver_number')
        ts = _iso_utc(item.get('date'))
        if driver not in known_drivers or ts is None or (driver, ts) in seen:
            continue
        seen.add((driver, ts))
        gap_s, gap_laps = _parse_interval_value(item.get('gap_to_leader'))
        int_s, int_laps = _parse_interval_value(item.get('interval'))
        rows.append([key, driver, ts, gap_s, gap_laps, int_s, int_laps])
    return rows


def _format_stint_rows(key, stints, known_drivers):
    rows = []
    seen = set()
    for item in stints:
        driver = item.get('driver_number')
        stint_number = item.get('stint_number')
        if (
            driver not in known_drivers
            or not isinstance(stint_number, int)
            or isinstance(stint_number, bool)
            or stint_number <= 0
            or (driver, stint_number) in seen
        ):
            continue
        seen.add((driver, stint_number))
        rows.append([
            key, driver, stint_number,
            item.get('lap_start'), item.get('lap_end'),
            item.get('compound'), item.get('tyre_age_at_start'),
        ])
    return rows


def _insert_context_tables(db, key, known_drivers, *, weather=None, race_control=None, intervals=None, stints=None):
    if weather:
        insert_rows(db, 'weather', WEATHER_COLUMNS, _format_weather_rows(key, weather))
    if race_control:
        insert_rows(db, 'race_control', RACE_CONTROL_COLUMNS, _format_race_control_rows(key, race_control))
    if intervals:
        insert_rows(db, 'intervals', INTERVAL_COLUMNS, _format_interval_rows(key, intervals, known_drivers))
    if stints:
        insert_rows(db, 'stints', STINT_COLUMNS, _format_stint_rows(key, stints, known_drivers))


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
        for table in ('car_data', 'location', 'intervals', 'stints', 'laps', 'weather', 'race_control', 'session_drivers'):
            db.execute(f'DELETE FROM {table} WHERE session_key=%s', (key,))
        upsert(db, 'sessions', values, ['session_key'])
        insert_rows(
            db, 'session_drivers', ('session_key',) + driver_columns,
            [[key] + [driver.get(c) for c in driver_columns] for driver in drivers],
        )
        if laps:
            insert_rows(db, 'laps', LAP_COLUMNS, _format_lap_rows(key, laps, known_drivers))
        _insert_context_tables(
            db, key, known_drivers,
            weather=weather, race_control=race_control, intervals=intervals, stints=stints,
        )
        for kind in ('car_data', 'location'):
            _insert_telemetry_stream(db, key, kind, streams[kind])
    log.info('Session replacement committed session=%s', key)

"""Relational PostgreSQL persistence."""
from contextlib import contextmanager
from datetime import datetime, UTC
import logging
import os
from pathlib import Path
from time import monotonic

log = logging.getLogger(__name__)

PROGRESS_INTERVAL = 50_000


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


def _parse_schema(statements):
    tables = {}
    indexes = set()
    for statement in statements:
        definition = statement[statement.index('CREATE '):]
        tokens = definition.split()
        kind, name = tokens[1].lower(), tokens[2].lower()
        if kind == 'table':
            body = definition[definition.index('(') + 1:definition.rindex(')')]
            cols = []
            depth = 0
            part = []
            for ch in body:
                if ch == '(':
                    depth += 1
                    part.append(ch)
                elif ch == ')':
                    depth -= 1
                    part.append(ch)
                elif ch == ',' and depth == 0:
                    cols.append(''.join(part).strip())
                    part = []
                else:
                    part.append(ch)
            if part:
                cols.append(''.join(part).strip())
            col_names = []
            for item in cols:
                first = item.split()[0].upper()
                if first in ('PRIMARY', 'FOREIGN', 'UNIQUE', 'CHECK', 'CONSTRAINT'):
                    continue
                col_names.append(item.split()[0].lower())
            tables[name] = tuple(col_names)
        elif kind == 'index':
            indexes.add(name)
    return tables, indexes


def initialize(db):
    """Create the single fresh schema; never upgrade an existing layout."""
    statements = _schema_statements()
    expected_tables, expected_indexes = _parse_schema(statements)

    existing_objects = db.execute(
        "SELECT table_name, table_type FROM information_schema.tables WHERE table_schema = 'public'"
    ).fetchall()
    if existing_objects:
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
            for row in db.execute(
                "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
            ).fetchall()
        }
        if not expected_indexes.issubset(actual_indexes):
            raise ValueError('Incompatible schema: use a fresh database')
        return

    with db.transaction():
        for statement in statements:
            db.execute(statement)


def insert_rows(db, table, columns, rows):
    """Stream bulk rows using PostgreSQL COPY; caller owns the transaction."""
    started = monotonic()
    total = len(rows)
    context = f"session={rows[0][0]} stream={table}" if rows and table in ("car_data", "location") else f"table={table}"
    log.info("Insert starting %s rows=%d", context, total)
    if not rows:
        return
    copy_sql = f"COPY {table} ({','.join(columns)}) FROM STDIN"
    written = 0
    try:
        with db.cursor() as cur:
            with cur.copy(copy_sql) as copy:
                for row in rows:
                    copy.write_row(row)
                    written += 1
                    if written == 1 or written % PROGRESS_INTERVAL == 0 or written == total:
                        log.info(
                            "Insert progress %s rows=%d/%d elapsed=%.2fs (uncommitted)",
                            context, written, total, monotonic() - started,
                        )
    except Exception as exc:
        log.error(
            "Insert failed %s completed_rows=%d elapsed=%.2fs error=%s",
            context, written, monotonic() - started, type(exc).__name__,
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


def geometry(db, key, circuit, coordinates):
    with db.transaction():
        for table in ('straight_coordinates', 'circuit_points', 'circuit_corners'):
            db.execute(f'DELETE FROM {table} WHERE meeting_key=%s', (key,))
        insert_rows(
            db, 'circuit_points', ('meeting_key', 'point_index', 'x', 'y'),
            [(key, i, x, y) for i, (x, y) in enumerate(zip(circuit['x'], circuit['y']))],
        )
        insert_rows(
            db, 'circuit_corners', ('meeting_key', 'corner_number', 'x', 'y'),
            [(key, c['number'], c['trackPosition']['x'], c['trackPosition']['y']) for c in circuit['corners']],
        )
        coord_rows = []
        for zone, grips in coordinates['zones'].items():
            for grip, value in grips.items():
                if value is not None:
                    coord_rows.append((
                        key, zone, 'normal' if grip == 'normalGrip' else 'low',
                        value['trackPosition']['x'], value['trackPosition']['y'],
                        coordinates['coordinateUnitsPerMetre'], int(coordinates['estimated']),
                    ))
        insert_rows(
            db, 'straight_coordinates',
            ('meeting_key', 'zone_code', 'grip_mode', 'x', 'y', 'coordinate_scale', 'estimated'),
            coord_rows,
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


def session(db, key, drivers, streams, *, run_id=None, session_metadata=None):
    """Replace one session atomically, including every telemetry stream."""
    metadata = session_metadata
    values = {c: metadata.get(c) for c in (
        'session_key', 'meeting_key', 'session_name', 'session_type',
        'date_start', 'date_end', 'gmt_offset',
    )}
    if values['session_key'] != key:
        raise ValueError('Session metadata key does not match write')
    values['loaded_run_id'] = run_id
    with db.transaction():
        for table in ('car_data', 'location', 'session_drivers'):
            db.execute(f'DELETE FROM {table} WHERE session_key=%s', (key,))
        upsert(db, 'sessions', values, ['session_key'])
        driver_columns = (
            'driver_number', 'full_name', 'first_name', 'last_name', 'name_acronym',
            'team_name', 'team_colour', 'country_code', 'headshot_url',
        )
        insert_rows(
            db, 'session_drivers', ('session_key',) + driver_columns,
            [[key] + [driver.get(c) for c in driver_columns] for driver in drivers],
        )
        for kind in ('car_data', 'location'):
            fields = ('rpm', 'speed', 'throttle', 'brake', 'n_gear') if kind == 'car_data' else ('x', 'y', 'z')
            columns = ('session_key', 'driver_number', 'timestamp') + fields
            rows = [
                [
                    key,
                    row['driver_number'],
                    datetime.fromisoformat(row['date']).astimezone(UTC).isoformat(timespec='microseconds'),
                ] + [row.get(field) for field in fields]
                for row in streams[kind]
            ]
            insert_rows(db, kind, columns, rows)
            count = db.execute(f'SELECT count(*) FROM {kind} WHERE session_key=%s', (key,)).fetchone()[0]
            if count != len(streams[kind]):
                raise ValueError('Session row count mismatch')
    log.info('Session replacement committed session=%s', key)

"""Relational TursoDB persistence."""
from pathlib import Path
from datetime import datetime, UTC
from contextlib import contextmanager
import logging
from time import monotonic

log = logging.getLogger(__name__)

def now():
    return datetime.now(UTC).isoformat(timespec='microseconds')

def connect():
    import os
    from pathlib import Path
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / '.env', override=False)
    url = os.environ.get("TURSO_DATABASE_URL")
    token = os.environ.get("TURSO_AUTH_TOKEN")
    if not url or not token:
        raise ValueError("TURSO_DATABASE_URL and TURSO_AUTH_TOKEN are required")
    import turso_serverless
    db = turso_serverless.connect(url, auth_token=token)
    enable_foreign_keys(db)
    return db




@contextmanager
def connection():
    started = monotonic()
    log.info("Database connection starting")
    try:
        db = connect()
    except Exception as exc:
        log.error("Database connection failed elapsed=%.2fs error=%s", monotonic()-started, type(exc).__name__)
        raise
    log.info("Database connection ready elapsed=%.2fs", monotonic()-started)
    try:
        yield db
    finally:
        db.close()

def insert_rows(db, table, columns, rows):
    """Bound multi-row inserts; caller owns the transaction."""
    started = monotonic()
    context = f"session={rows[0][0]} stream={table}" if rows and table in ("car_data", "location") else f"table={table}"
    log.info("Insert starting %s rows=%d", context, len(rows))
    width = len(columns)
    size = max(1, 900 // width)
    for start in range(0, len(rows), size):
        chunk = rows[start:start+size]
        placeholders = ','.join('('+','.join('?' for _ in columns)+')' for _ in chunk)
        batch = start // size + 1
        try:
            db.execute(f"INSERT INTO {table} ({','.join(columns)}) VALUES {placeholders}", [value for row in chunk for value in row])
        except Exception as exc:
            log.error("Insert failed %s batch=%d completed_rows=%d elapsed=%.2fs error=%s", context, batch, start, monotonic()-started, type(exc).__name__)
            raise
        if batch == 1 or batch % 50 == 0 or start + len(chunk) == len(rows):
            log.info("Insert progress %s batch=%d rows=%d/%d elapsed=%.2fs (uncommitted)", context, batch, start+len(chunk), len(rows), monotonic()-started)

def enable_foreign_keys(db):
    db.execute('PRAGMA foreign_keys=ON')
    if db.execute('PRAGMA foreign_keys').fetchone()[0] != 1:
        raise RuntimeError('Foreign key enforcement is required')

def initialize(db):
    """Create the single fresh schema; never upgrade an existing layout."""
    enable_foreign_keys(db)
    statements = [
        statement.strip()
        for statement in (Path(__file__).resolve().parents[2] / 'docs' / 'schema.sql').read_text().split(';')
        if statement.strip()
    ]
    # Compare canonical definitions so repeat initialization is a no-op and
    # incompatible/partial schemas are refused before any writes.
    expected = {}
    for statement in statements:
        definition = statement[statement.index('CREATE '):]
        kind, name = definition.split()[1:3]
        expected[(kind.lower(), name)] = ' '.join(definition.split())
    actual = {
        (kind, name): ' '.join(sql.split())
        for kind, name, sql in db.execute(
            "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        if name != '__turso_internal_mvcc_meta'
    }
    if actual:
        if actual != expected:
            raise ValueError('Incompatible schema: use a fresh database')
        return
    with db:
        for statement in statements:
            db.execute(statement)


def upsert(db, table, values, keys):
    columns = list(values)
    updates = [c for c in columns if c not in keys]
    action = 'DO UPDATE SET ' + ','.join(c+'=excluded.'+c for c in updates) if updates else 'DO NOTHING'
    db.execute(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)}) ON CONFLICT ({','.join(keys)}) {action}", list(values.values()))

def meeting(db, value):
    columns = ('meeting_key','circuit_key','circuit_name','meeting_name','meeting_official_name','year','location','country_key','country_code','country_name','date_start','date_end')
    upsert(db,'meetings',{c:value.get(c) for c in columns},['meeting_key'])

def geometry(db, key, circuit, coordinates):
    with db:
        for table in ('straight_coordinates','circuit_points','circuit_corners'):
            db.execute(f'DELETE FROM {table} WHERE meeting_key=?',(key,))
        insert_rows(db,'circuit_points',('meeting_key','point_index','x','y'),[(key,i,x,y) for i,(x,y) in enumerate(zip(circuit['x'],circuit['y']))])
        insert_rows(db,'circuit_corners',('meeting_key','corner_number','x','y'),[(key,c['number'],c['trackPosition']['x'],c['trackPosition']['y']) for c in circuit['corners']])
        for zone, grips in coordinates['zones'].items():
            for grip, value in grips.items():
                if value is not None:
                    db.execute('INSERT INTO straight_coordinates VALUES (?,?,?,?,?,?,?)',(key,zone,'normal' if grip=='normalGrip' else 'low',value['trackPosition']['x'],value['trackPosition']['y'],coordinates['coordinateUnitsPerMetre'],int(coordinates['estimated'])))

COUNTERS = ('input','output','quarantined','exact_duplicates','outside_race_date','leading_zero_rpm','zero_coordinates')

def counters(db, run_id, counts):
    with db:
        db.execute('UPDATE pipeline_runs SET '+','.join(c+'_count='+c+'_count+?' for c in COUNTERS)+' WHERE run_id=?',[counts.get(c,0) for c in COUNTERS]+[run_id])

def session(db, key, drivers, streams, *, run_id=None, session_metadata=None):
    """Replace one session atomically, including every telemetry batch."""
    metadata = session_metadata
    values = {c: metadata.get(c) for c in (
        'session_key','meeting_key','session_name','session_type',
        'date_start','date_end','gmt_offset'
    )}
    if values['session_key'] != key:
        raise ValueError('Session metadata key does not match write')
    values['loaded_run_id'] = run_id
    with db:
        for table in ('car_data', 'location', 'session_drivers'):
            db.execute(f'DELETE FROM {table} WHERE session_key=?', (key,))
        upsert(db, 'sessions', values, ['session_key'])
        columns = ('driver_number','full_name','first_name','last_name','name_acronym',
                   'team_name','team_colour','country_code','headshot_url')
        insert_rows(db, 'session_drivers', ('session_key',) + columns,
                    [[key] + [driver.get(c) for c in columns] for driver in drivers])
        for kind in ('car_data', 'location'):
            fields = ('rpm','speed','throttle','brake','n_gear') if kind == 'car_data' else ('x','y','z')
            columns = ('session_key','driver_number','timestamp') + fields
            size = 900 // len(columns)
            for start in range(0, len(streams[kind]), size):
                rows = [
                    [key, row['driver_number'],
                     datetime.fromisoformat(row['date']).astimezone(UTC).isoformat(timespec='microseconds')]
                    + [row.get(field) for field in fields]
                    for row in streams[kind][start:start + size]
                ]
                insert_rows(db, kind, columns, rows)
            count = db.execute(f'SELECT count(*) FROM {kind} WHERE session_key=?', (key,)).fetchone()[0]
            if count != len(streams[kind]):
                raise ValueError('Session row count mismatch')
    log.info('Session replacement committed session=%s', key)

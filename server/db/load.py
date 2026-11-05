"""Relational TursoDB persistence."""
from pathlib import Path
from datetime import datetime, UTC
from contextlib import contextmanager
import logging
from time import monotonic, sleep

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
    enable_foreign_keys(db)
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()}
    names.discard('__turso_internal_mvcc_meta')
    if names and 'schema_migrations' not in names:
        raise ValueError('Legacy unversioned schema: use a fresh database')
    versions = [row[0] for row in db.execute('SELECT version FROM schema_migrations ORDER BY version').fetchall()] if 'schema_migrations' in names else []
    if versions not in ([], [1], [1,2]):
        raise ValueError('Unsupported schema version')
    for version, filename in ((1,'schema.sql'),(2,'schema-v2.sql')):
        if version in versions:
            continue
        with db:
            for statement in (Path(__file__).resolve().parents[2] / 'docs' / filename).read_text().split(';'):
                if statement.strip():
                    db.execute(statement)
            db.execute('INSERT INTO schema_migrations VALUES (?)',(version,))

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
    """Retry transport failures with a fresh dataset, never replay a COMMIT."""
    from turso_serverless import OperationalError
    for attempt in range(1, 4):
        try:
            return _session_once(db, key, drivers, streams, run_id=run_id,
                                 session_metadata=session_metadata)
        except OperationalError as exc:
            # Restrict retries to the driver's HTTP transport failures. SQL,
            # constraints, authentication and protocol errors must surface.
            message = str(exc)
            if not (message.startswith('request to ') and ' failed: ' in message) or attempt == 3:
                raise
            log.warning('Session upload transport failure session=%s attempt=%d/3; '
                        'retrying with a fresh dataset in %ds', key, attempt, attempt)
            sleep(attempt)


def _session_once(db, key, drivers, streams, *, run_id=None, session_metadata=None):
    """Upload immutable chunks, then atomically switch the active dataset."""
    from uuid import uuid4
    dataset = uuid4().hex
    # In-memory SQLite injection keeps offline tests deterministic. Runtime always
    # gets an independent remote connection for each committed chunk.
    import sqlite3
    @contextmanager
    def operation():
        if isinstance(db, sqlite3.Connection):
            yield db
        else:
            with connection() as current:
                yield current
    expected = {kind:len(streams[kind]) for kind in ('car_data','location')}
    with operation() as current:
        with current:
            current.execute('INSERT INTO session_datasets VALUES (?,?,?,?,?,?)',(dataset,key,run_id,'uploading',expected['car_data'],expected['location']))
            cols=('driver_number','full_name','first_name','last_name','name_acronym','team_name','team_colour','country_code','headshot_url')
            insert_rows(current,'dataset_drivers',('dataset_id',)+cols,[[dataset]+[driver.get(c) for c in cols] for driver in drivers])
    for kind in ('car_data','location'):
        fields=('rpm','speed','throttle','brake','n_gear') if kind=='car_data' else ('x','y','z')
        columns=('dataset_id','driver_number','timestamp')+fields
        size=900//len(columns)
        rows=streams[kind]
        for start in range(0,len(rows),size):
            values=[[dataset,row['driver_number'],datetime.fromisoformat(row['date']).astimezone(UTC).isoformat(timespec='microseconds')]+[row.get(f) for f in fields] for row in rows[start:start+size]]
            from turso_serverless import OperationalError
            for attempt in range(1, 6):
                try:
                    with operation() as current:
                        # A lost COMMIT response may mean the entire chunk is
                        # already durable. This dataset has one writer, and
                        # each chunk commits atomically; verify before replay.
                        if attempt > 1:
                            count = current.execute(
                                f'SELECT count(*) FROM dataset_{kind} WHERE dataset_id=?',
                                (dataset,)).fetchone()[0]
                            if count == start + len(values):
                                log.info('Upload commit confirmed session=%s stream=%s rows=%d', key, kind, count)
                                break
                            if count != start:
                                raise ValueError('Unexpected dataset row count during recovery')
                        with current:
                            insert_rows(current,'dataset_'+kind,columns,values)
                    break
                except OperationalError as exc:
                    message = str(exc)
                    if not (message.startswith('request to ') and ' failed: ' in message) or attempt == 5:
                        raise
                    delay = min(2 ** attempt, 16)
                    log.warning('Upload chunk transport failure session=%s stream=%s offset=%d attempt=%d/5; checking commit on a fresh connection in %ds',
                                key, kind, start, attempt, delay)
                    sleep(delay)
            if start==0 or (start//size+1)%50==0 or start+size>=len(rows):
                log.info('Upload committed session=%s dataset=%s stream=%s rows=%d/%d (not published)',key,dataset,kind,min(start+size,len(rows)),len(rows))
    with operation() as current:
        with current:
            for kind in ('car_data','location'):
                count=current.execute(f'SELECT count(*) FROM dataset_{kind} WHERE dataset_id=?',(dataset,)).fetchone()[0]
                if count!=expected[kind]:
                    raise ValueError('Dataset row count mismatch')
            s=session_metadata
            values={c:s.get(c) for c in ('session_key','meeting_key','session_name','session_type','date_start','date_end','gmt_offset')}
            values.update(active_dataset_id=dataset,loaded_run_id=run_id)
            current.execute("UPDATE session_datasets SET state='complete' WHERE dataset_id=?",(dataset,))
            upsert(current,'sessions',values,['session_key'])
    log.info('Dataset published session=%s dataset=%s',key,dataset)

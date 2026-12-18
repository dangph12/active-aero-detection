"""One-time import from an archived SQLite artifact into PostgreSQL.

Usage:
    python -m server.db.import_sqlite storage/artifacts/meeting-1289-....db
"""
import argparse
import logging
from pathlib import Path
import sqlite3
from time import monotonic

from . import load

log = logging.getLogger(__name__)

CHUNK_SIZE = 50_000

TABLE_COLUMNS = (
    ('meetings', (
        'meeting_key', 'circuit_key', 'circuit_name', 'meeting_name',
        'meeting_official_name', 'year', 'location', 'country_key',
        'country_code', 'country_name', 'date_start', 'date_end',
    )),
    ('pipeline_runs', (
        'run_id', 'meeting_key', 'status', 'started_at', 'finished_at', 'detail',
        'input_count', 'output_count', 'quarantined_count', 'exact_duplicates_count',
        'outside_race_date_count', 'leading_zero_rpm_count', 'zero_coordinates_count',
    )),
    ('sessions', (
        'session_key', 'meeting_key', 'session_name', 'session_type',
        'date_start', 'date_end', 'gmt_offset', 'loaded_run_id',
    )),
    ('session_drivers', (
        'session_key', 'driver_number', 'full_name', 'first_name', 'last_name',
        'name_acronym', 'team_name', 'team_colour', 'country_code', 'headshot_url',
    )),
    ('straight_configurations', ('meeting_key', 'circuit_length_m', 'source')),
    ('straight_zones', (
        'meeting_key', 'zone_code', 'corner_number',
        'normal_grip_offset_m', 'low_grip_offset_m',
    )),
    ('circuit_points', ('meeting_key', 'point_index', 'x', 'y')),
    ('circuit_corners', ('meeting_key', 'corner_number', 'x', 'y')),
    ('straight_coordinates', (
        'meeting_key', 'zone_code', 'grip_mode', 'x', 'y',
        'coordinate_scale', 'estimated',
    )),
    ('car_data', (
        'session_key', 'driver_number', 'timestamp',
        'rpm', 'speed', 'throttle', 'brake', 'n_gear',
    )),
    ('location', (
        'session_key', 'driver_number', 'timestamp', 'x', 'y', 'z',
    )),
)


def _delete_meetings(pg, meeting_keys):
    placeholders = ','.join('%s' for _ in meeting_keys)
    session_subquery = f'SELECT session_key FROM sessions WHERE meeting_key IN ({placeholders})'
    for table in ('car_data', 'location', 'session_drivers'):
        pg.execute(f'DELETE FROM {table} WHERE session_key IN ({session_subquery})', meeting_keys)
    pg.execute(f'DELETE FROM sessions WHERE meeting_key IN ({placeholders})', meeting_keys)
    for table in (
        'straight_coordinates', 'circuit_corners', 'circuit_points',
        'straight_zones', 'straight_configurations', 'pipeline_runs', 'meetings',
    ):
        pg.execute(f'DELETE FROM {table} WHERE meeting_key IN ({placeholders})', meeting_keys)


def import_sqlite(sqlite_path, pg, *, replace=False):
    """Copy all tables from a read-only SQLite artifact into PostgreSQL atomically."""
    source_path = Path(sqlite_path).resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f'SQLite file not found: {source_path}')

    load.initialize(pg)
    started = monotonic()
    src = sqlite3.connect(f'file:{source_path.as_posix()}?mode=ro', uri=True)
    counts = {}
    try:
        meeting_keys = [row[0] for row in src.execute('SELECT meeting_key FROM meetings ORDER BY meeting_key')]
        if not meeting_keys:
            raise ValueError('SQLite artifact contains no meetings')

        with pg.transaction():
            if replace:
                _delete_meetings(pg, meeting_keys)
            for table, columns in TABLE_COLUMNS:
                col_list = ','.join(columns)
                expected = src.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                if expected == 0:
                    counts[table] = 0
                    continue
                table_started = monotonic()
                log.info('Importing table=%s rows=%d', table, expected)
                src_cur = src.execute(f'SELECT {col_list} FROM {table}')
                copied = 0
                with pg.cursor() as pg_cur:
                    with pg_cur.copy(f'COPY {table} ({col_list}) FROM STDIN') as copy:
                        while True:
                            chunk = src_cur.fetchmany(CHUNK_SIZE)
                            if not chunk:
                                break
                            for row in chunk:
                                copy.write_row(row)
                            copied += len(chunk)
                            log.info(
                                'Import progress table=%s rows=%d/%d elapsed=%.2fs (uncommitted)',
                                table, copied, expected, monotonic() - table_started,
                            )
                if copied != expected:
                    raise ValueError(f'Row count mismatch importing {table}: expected {expected}, copied {copied}')
                counts[table] = copied

            pg.execute(
                "SELECT setval(pg_get_serial_sequence('pipeline_runs', 'run_id'), "
                "COALESCE((SELECT MAX(run_id) FROM pipeline_runs), 1), "
                "(SELECT COUNT(*) > 0 FROM pipeline_runs))"
            )
    finally:
        src.close()

    log.info('SQLite import committed meetings=%s elapsed=%.2fs', meeting_keys, monotonic() - started)
    return counts


def main():
    parser = argparse.ArgumentParser(
        description='Import an archived SQLite meeting artifact into PostgreSQL'
    )
    parser.add_argument('sqlite_path', type=Path, help='Path to the source SQLite .db file')
    parser.add_argument(
        '--replace', action='store_true',
        help='Delete existing rows for matching meeting_key(s) before importing',
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    with load.connection() as pg:
        counts = import_sqlite(args.sqlite_path, pg, replace=args.replace)
    for table, count in counts.items():
        print(f'{table}: {count}')


if __name__ == '__main__':
    main()

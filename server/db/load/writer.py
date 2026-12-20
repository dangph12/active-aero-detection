"""Bulk PostgreSQL COPY and single-row upsert helpers."""
import logging
from time import monotonic

log = logging.getLogger(__name__)

PROGRESS_INTERVAL = 50_000


def _log_copy_progress(context, written, total, started):
    if written == 1 or written % PROGRESS_INTERVAL == 0 or written == total:
        log.info(
            'Insert progress %s rows=%d/%d elapsed=%.2fs (uncommitted)',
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
    context = f'session={rows[0][0]} stream={table}' if rows and table in ('car_data', 'location') else f'table={table}'
    log.info('Insert starting %s rows=%d', context, total)
    if not rows:
        return
    copy_sql = f"COPY {table} ({','.join(columns)}) FROM STDIN"
    try:
        _stream_copy(db, copy_sql, rows, context, started)
    except Exception as exc:
        log.error(
            'Insert failed %s elapsed=%.2fs error=%s',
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

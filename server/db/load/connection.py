"""PostgreSQL connection management and UTC timestamps."""
import logging
import os
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

log = logging.getLogger(__name__)


def now():
    return datetime.now(UTC).isoformat(timespec='microseconds')


def _env_path():
    pkg = sys.modules.get('server.db.load')
    raw_file = getattr(pkg, '__file__', None) or __file__
    path = Path(raw_file).resolve()
    # Package __init__.py sits one level deeper than the legacy db/load.py path used in tests.
    server_dir = path.parents[2] if path.name == '__init__.py' else path.parents[1]
    return server_dir / '.env'


def connect():
    from dotenv import load_dotenv
    load_dotenv(_env_path(), override=False)
    url = os.environ.get('DATABASE_URL')
    if not url:
        raise ValueError('DATABASE_URL is required')
    import psycopg
    return psycopg.connect(url, autocommit=True)


@contextmanager
def connection():
    started = monotonic()
    log.info('Database connection starting')
    try:
        db = connect()
    except Exception as exc:
        log.error('Database connection failed elapsed=%.2fs error=%s', monotonic() - started, type(exc).__name__)
        raise
    log.info('Database connection ready elapsed=%.2fs', monotonic() - started)
    try:
        yield db
    finally:
        db.close()

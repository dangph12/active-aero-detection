"""Explicit, self-contained SQLite artifacts using the shared database writer."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from uuid import uuid4

from . import load


class SqliteExport:
    def __init__(self, meeting_key, config, directory=None):
        directory = Path(directory).resolve() if directory is not None else Path(__file__).resolve().parents[2] / 'storage' / 'artifacts'
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / f'meeting-{meeting_key}-{uuid4().hex}.db'
        self.partial = self.path.with_suffix('.db.partial')
        try:
            with self.connection() as db:
                db.execute('PRAGMA journal_mode=WAL')
                load.initialize(db)
                with db:
                    load.meeting(db, {'meeting_key': meeting_key})
                    load.upsert(db, 'straight_configurations', {
                        'meeting_key': meeting_key,
                        'circuit_length_m': config['circuitLengthM'],
                        'source': config['source'],
                    }, ['meeting_key'])
                    for code, zone in config['zones'].items():
                        db.execute('INSERT INTO straight_zones VALUES (?,?,?,?,?)',
                                   (meeting_key, code, zone['corner'], zone['normalGrip'], zone['lowGrip']))
        except BaseException:
            self.abort()
            raise

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.partial)
        try:
            load.enable_foreign_keys(db)
            yield db
        finally:
            db.close()

    def finish(self):
        # All writer contexts have closed before validation. Checkpointing makes
        # the main file independently uploadable while retaining WAL mode.
        with self.connection() as db:
            if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('SQLite artifact integrity check failed')
            if db.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('SQLite artifact foreign key check failed')
            if db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0] != 0:
                raise RuntimeError('SQLite artifact checkpoint is busy')
        self.partial.rename(self.path)
        return self.path

    def abort(self):
        for suffix in ('-wal', '-shm', '-journal', ''):
            Path(str(self.partial) + suffix).unlink(missing_ok=True)

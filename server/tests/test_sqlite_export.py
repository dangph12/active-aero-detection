"""Complete SQLite artifacts using disposable databases and mocked extraction."""
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from server.db import load
from server.db.export import SqliteExport
from server.etl import pipeline
from server.etl.config import database_config
from server.main import build_parser


CONFIG = dict(meeting_key=1, circuitLengthM=1000, source='test',
              zones={'A1':dict(corner=1, normalGrip=10, lowGrip=None)})


class SqliteExportTests(unittest.TestCase):
    def database(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        load.initialize(db)
        with db:
            db.execute('INSERT INTO meetings(meeting_key) VALUES (1)')
            db.execute("INSERT INTO straight_configurations VALUES (1,1000,'test')")
            db.execute("INSERT INTO straight_zones VALUES (1,'A1',1,10,NULL)")
        return db

    def test_complete_schema_shared_writes_and_standalone_file(self):
        reference = self.database()
        schema = reference.execute('SELECT type,name,sql FROM sqlite_master ORDER BY name').fetchall()
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as upload:
            output = SqliteExport(1, CONFIG, directory)
            name = "O'Brien ? — Việt\x00end"
            with output.connection() as db:
                self.assertEqual(database_config(db, 1), CONFIG)
                with db:
                    run = db.execute('INSERT INTO pipeline_runs(meeting_key,status,started_at) VALUES (?,?,?)',
                                     (1,'running',load.now())).lastrowid
                    load.meeting(db, {'meeting_key':1,'meeting_name':name})
                load.geometry(db, 1, {'x':[1], 'y':[2], 'corners':[]},
                              {'zones':{'A1':{'normalGrip':{'trackPosition':{'x':3,'y':4}},'lowGrip':None}},
                               'coordinateUnitsPerMetre':1,'estimated':False})
                for i in range(2):
                    load.counters(db, run, {'input':2,'output':2})
                    rows = [{'driver_number':3, 'date':(datetime(2026,7,5,12,tzinfo=UTC)+timedelta(seconds=j)).isoformat(), 'rpm':100+i}
                            for j in range(200)]
                    load.session(db, 2, [{'driver_number':3,'full_name':name}],
                                 {'car_data':rows,'location':[{'driver_number':3,'date':'2026-07-05T14:00:00+02:00','x':1.25,'y':-2,'z':None}]},
                                 run_id=run, session_metadata={'session_key':2,'meeting_key':1})
                before = db.execute('SELECT * FROM sessions').fetchall()
                with self.assertRaises(sqlite3.IntegrityError):
                    load.session(db, 2, [{'driver_number':3}], {'car_data':rows+[rows[0]],'location':[]},
                                 run_id=run, session_metadata={'session_key':2,'meeting_key':1})
                self.assertEqual(db.execute('SELECT * FROM sessions').fetchall(), before)
                with db:
                    db.execute('UPDATE pipeline_runs SET status=?,finished_at=? WHERE run_id=?',('complete',load.now(),run))
            path = output.finish()
            self.assertEqual(list(Path(directory).iterdir()), [path])
            copied = Path(upload) / 'upload.db'
            shutil.copyfile(path, copied)
            db = sqlite3.connect(copied)
            try:
                self.assertEqual(db.execute('SELECT type,name,sql FROM sqlite_master ORDER BY name').fetchall(), schema)
                self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(), ('wal',))
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchall(), [('ok',)])
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
                self.assertEqual(db.execute('SELECT count(*),min(rpm),max(rpm) FROM car_data').fetchone(), (200,101,101))
                self.assertEqual(db.execute('SELECT full_name FROM session_drivers').fetchone(), (name,))
                self.assertEqual(db.execute('SELECT x,y,z,timestamp FROM location').fetchone(), (1.25,-2,None,'2026-07-05T12:00:00.000000+00:00'))
                self.assertEqual(db.execute('SELECT input_count,output_count,status FROM pipeline_runs').fetchone(), (4,4,'complete'))
                self.assertEqual(db.execute('SELECT x,y FROM straight_coordinates').fetchone(), (3,4))
                self.assertEqual(database_config(db, 1), CONFIG)
            finally:
                db.close()

    def test_pipeline_reads_only_and_failure_cleanup(self):
        for fail in (False, True):
            with self.subTest(fail=fail), tempfile.TemporaryDirectory() as directory:
                config_db = self.database()
                statements = []
                config_db.set_trace_callback(statements.append)
                @contextmanager
                def connection():
                    yield config_db
                client = MagicMock()
                client.fetch.side_effect = [
                    [{'meeting_key':1,'circuit_info_url':'test'}],
                    [{'session_key':2,'session_name':'Race','gmt_offset':'+00:00:00','date_start':'2026-07-05T12:00:00Z'}],
                    [{'driver_number':3}], [{'session_key':2,'driver_number':3}], [{'session_key':2,'driver_number':3}],
                ]
                coordinates = {'zones':{},'coordinateUnitsPerMetre':1,'estimated':False}
                client.get.return_value = {'x':[], 'y':[], 'corners':[]}
                def clean(*args):
                    if fail:
                        raise ValueError('synthetic transformation failure')
                    return [{'driver_number':3,'date':'2026-07-05T12:00:00Z'}], [], {'counts':{'input':1,'output':1}}
                def exporter(key, config):
                    return SqliteExport(key, config, directory)
                with patch.object(load, 'connection', connection), patch.object(pipeline.extract, 'Client', return_value=client), patch.object(pipeline.transform, 'calculate', return_value=coordinates), patch.object(pipeline.transform, 'clean', side_effect=clean), patch('server.db.export.SqliteExport', side_effect=exporter), patch.object(load, 'session', wraps=load.session) as session:
                    if fail:
                        with self.assertRaisesRegex(ValueError, 'synthetic transformation failure'):
                            pipeline.run(1, offline=True)
                        self.assertEqual(list(Path(directory).iterdir()), [])
                    else:
                        path = pipeline.run(1, offline=True)
                        session.assert_called_once()
                        target = sqlite3.connect(path)
                        try:
                            self.assertEqual(target.execute('SELECT status,input_count FROM pipeline_runs').fetchone(), ('complete',2))
                            self.assertEqual(target.execute('SELECT count(*) FROM location').fetchone(), (1,))
                        finally:
                            target.close()
                self.assertTrue(statements)
                self.assertTrue(all(sql.startswith('SELECT ') for sql in statements), statements)

    def test_initialization_failure_cleans_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(load, 'initialize', side_effect=ValueError('schema failure')):
                with self.assertRaisesRegex(ValueError, 'schema failure'):
                    SqliteExport(1, CONFIG, directory)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_invalid_foreign_keys_prevent_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            output = SqliteExport(1, CONFIG, directory)
            db = sqlite3.connect(output.partial)
            try:
                db.execute('DELETE FROM meetings')
                db.commit()
            finally:
                db.close()
            with self.assertRaisesRegex(ValueError, 'foreign key check'):
                output.finish()
            self.assertFalse(output.path.exists())
            output.abort()
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_cli_defaults_and_forwarding(self):
        from server import main
        self.assertFalse(build_parser().parse_args(['--meeting-key','1']).offline)
        with patch('sys.argv', ['main','--meeting-key','1','--offline']), patch.object(main, 'run', return_value=Path('export.db')) as run:
            main.main()
        run.assert_called_once_with(1, offline=True)


if __name__ == '__main__':
    unittest.main()

"""Offline behavior checks captured before reorganizing modules."""
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, date, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from server.db import load
from server.etl import transform
from server.etl.config import read_config
from server.etl.extract import Client
from server.main import build_parser

class RegressionTests(unittest.TestCase):
    def test_existing_fixture_outputs(self):
        baseline = json.loads((ROOT / 'server/tests/refactor_baseline.json').read_text())
        for kind in ('car_data', 'location'):
            rows = json.loads((ROOT / f'storage/data/British Grand Prix/Race/NOR/{kind}.json').read_text())
            result = transform.clean(rows, kind, {11326: (date(2026, 7, 5), UTC)})
            digest = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
            self.assertEqual(digest, baseline['pipeline_' + kind])
        circuit = json.loads((ROOT / 'storage/data/British Grand Prix/circuits.json').read_text())
        self.assertEqual(transform.calculate(circuit), baseline['coordinates'])

    def test_local_day_and_later_zero_rpm(self):
        rows = [dict(session_key=1, driver_number=1, date=f'2026-07-04T23:0{i}:00+00:00', rpm=rpm, drs=12)
                for i, rpm in enumerate((0, 100, 0))]
        out, _, _ = transform.clean(rows, 'car_data', {1: (date(2026, 7, 5), timezone(timedelta(hours=1)))})
        self.assertEqual([r['rpm'] for r in out], [100, 0])
        self.assertTrue(all('drs' not in r for r in out))

    def test_rerun_and_rollback(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        load.initialize(db)
        load.initialize(db)
        db.execute('INSERT INTO meetings(meeting_key) VALUES (1)')
        db.execute("INSERT INTO pipeline_runs(run_id,meeting_key,status,started_at) VALUES (1,1,'running',?)",(load.now(),))
        db.commit()
        rows=[dict(driver_number=1,date='2026-07-05T12:00:00+00:00',rpm=100)]
        for _ in range(2):
            load.session(db,1,[{'driver_number':1}],{'car_data':rows,'location':[]},run_id=1,session_metadata={'session_key':1,'meeting_key':1})
        with self.assertRaises(sqlite3.IntegrityError):
            load.session(db,1,[{'driver_number':1}],{'car_data':rows+rows,'location':[]},run_id=1,session_metadata={'session_key':1,'meeting_key':1})
        self.assertEqual(db.execute('SELECT count(*) FROM current_car_data').fetchone()[0],1)
        self.assertEqual(db.execute('SELECT loaded_run_id FROM sessions').fetchone()[0],1)
        many=[dict(driver_number=1,date=f'2026-07-05T12:{i//60:02d}:{i%60:02d}+00:00',rpm=100) for i in range(200)]
        with self.assertRaises(sqlite3.IntegrityError):
            load.session(db,1,[{'driver_number':1}],{'car_data':many+[many[0]],'location':[]},run_id=1,session_metadata={'session_key':1,'meeting_key':1})
        self.assertEqual(db.execute('SELECT count(*) FROM current_car_data').fetchone()[0],1)
        self.assertGreater(db.execute("SELECT count(*) FROM dataset_car_data d JOIN session_datasets s USING(dataset_id) WHERE s.state='uploading'").fetchone()[0],0)


    def test_upload_recovers_when_commit_response_is_lost(self):
        from contextlib import contextmanager
        from unittest.mock import patch
        from turso_serverless import OperationalError
        # Lose the response after either the initial or publication commit.
        for failed_commit in (1, 2, 3):
            with self.subTest(failed_commit=failed_commit):
                db = sqlite3.connect(':memory:')
                self.addCleanup(db.close)
                load.initialize(db)
                db.execute('INSERT INTO meetings(meeting_key) VALUES (1)')
                db.commit()
                commits = []
                class Remote:
                    def execute(self, *args):
                        return db.execute(*args)
                    def __enter__(self):
                        return self
                    def __exit__(self, kind, value, tb):
                        if kind:
                            db.rollback()
                        else:
                            db.commit()
                            commits.append(1)
                            if len(commits) == failed_commit:
                                raise OperationalError('request to https://example.test/v3/cursor failed: timeout')
                @contextmanager
                def connection():
                    yield Remote()
                rows = [dict(driver_number=1, date='2026-07-05T12:00:00+00:00', rpm=100)]
                with patch.object(load, 'connection', connection), patch.object(load, 'sleep') as sleep:
                    load.session(object(), 1, [{'driver_number':1}],
                                 {'car_data':rows, 'location':[]},
                                 session_metadata={'session_key':1, 'meeting_key':1})
                sleep.assert_called_once_with(2 if failed_commit == 2 else 1)
                self.assertEqual(db.execute('SELECT count(*) FROM session_datasets').fetchone()[0], 1 if failed_commit == 2 else 2)
                self.assertEqual(db.execute('SELECT count(*) FROM current_car_data').fetchone()[0], 1)
                self.assertEqual(db.execute("SELECT state FROM session_datasets WHERE dataset_id=(SELECT active_dataset_id FROM sessions WHERE session_key=1)").fetchone()[0], 'complete')

    def test_upload_retry_is_bounded_and_transport_only(self):
        from unittest.mock import patch
        from turso_serverless import OperationalError
        for message, attempts in [('request to https://example.test failed: timeout', 3),
                                  ('HTTP status 401', 1), ('SQLITE_BUSY', 1)]:
            with self.subTest(message=message):
                with patch.object(load, '_session_once', side_effect=OperationalError(message)) as upload, patch.object(load, 'sleep'):
                    with self.assertRaises(OperationalError):
                        load.session(object(), 1, [], {})
                self.assertEqual(upload.call_count, attempts)

    def test_legacy_refusal(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE meetings(id INTEGER,payload TEXT)')
        with self.assertRaisesRegex(ValueError,'fresh database'):
            load.initialize(db)

    def test_main_entry_point_and_fresh_output_defaults(self):
        result = subprocess.run([sys.executable, str(ROOT / 'server/main.py'), '--help'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        args = build_parser().parse_args(['--meeting-key', '1'])
        self.assertEqual(args.meeting_key, 1)

    def test_silverstone_config_matches_integer_meeting_key(self):
        config = read_config(ROOT / 'storage/configs/silverstone-2026.json', 1289)
        self.assertEqual(config['meeting_key'], 1289)

    def test_http_client_uses_application_user_agent(self):
        self.assertEqual(
            Client().http.headers['User-Agent'], 'active-aero-detection/1.0',
        )

    def test_database_config_and_counts(self):
        from server.etl.config import database_config
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        load.initialize(db)
        with self.assertRaises(ValueError):
            database_config(db,1289)
        db.execute('INSERT INTO meetings(meeting_key) VALUES (1289)')
        db.execute("INSERT INTO straight_configurations VALUES (1289,5891,'FIA')")
        db.execute("INSERT INTO straight_zones VALUES (1289,'A1',18,65,NULL)")
        db.execute("INSERT INTO pipeline_runs(run_id,meeting_key,status,started_at) VALUES (1,1289,'running',?)",(load.now(),))
        db.commit()
        self.assertEqual(database_config(db,1289)['zones']['A1']['normalGrip'],65)
        load.counters(db,1,{'input':3,'quarantined':1})
        load.counters(db,1,{'input':2,'output':2})
        self.assertEqual(db.execute('SELECT input_count,output_count,quarantined_count FROM pipeline_runs').fetchone(),(5,2,1))
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute('INSERT INTO sessions(session_key,meeting_key) VALUES (2,999)')

    def test_missing_credentials(self):
        from unittest.mock import patch
        with patch.dict('os.environ', {}, clear=True), patch('dotenv.load_dotenv'):
            with self.assertRaisesRegex(ValueError, 'TURSO_DATABASE_URL'):
                load.connect()

    def test_env_file_loading(self):
        import os
        from unittest.mock import patch, Mock
        driver = Mock()
        driver.connect.return_value.execute.return_value.fetchone.return_value = (1,)
        with tempfile.TemporaryDirectory() as directory:
            db_module_path = Path(directory) / 'db' / 'load.py'
            env_path = Path(directory) / '.env'
            # Use synthetic credentials only; never access the user's .env or database.
            env_path.write_text('TURSO_DATABASE_URL=turso://file-test' + chr(10) + 'TURSO_AUTH_TOKEN=file-token' + chr(10))
            with patch.object(load, '__file__', str(db_module_path)), patch.dict(os.environ, {}, clear=True), patch.dict(sys.modules, {'turso_serverless': driver}):
                load.connect()
                driver.connect.assert_called_with('turso://file-test', auth_token='file-token')
                os.environ['TURSO_AUTH_TOKEN'] = 'process-token'
                load.connect()
                driver.connect.assert_called_with('turso://file-test', auth_token='process-token')

    def test_turso_internal_table_is_preserved(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE __turso_internal_mvcc_meta(marker TEXT)')
        db.execute("INSERT INTO __turso_internal_mvcc_meta VALUES ('preserve')")
        db.commit()
        load.initialize(db)
        load.initialize(db)
        self.assertEqual(db.execute('SELECT marker FROM __turso_internal_mvcc_meta').fetchone()[0], 'preserve')
        self.assertEqual(db.execute('SELECT version FROM schema_migrations').fetchall(), [(1,),(2,)])

    def test_internal_table_does_not_hide_legacy_schema(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE __turso_internal_mvcc_meta(marker TEXT)')
        db.execute('CREATE TABLE meetings(id INTEGER,payload TEXT)')
        with self.assertRaisesRegex(ValueError, 'fresh database'):
            load.initialize(db)

    def test_multirow_batches(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE samples(a INTEGER PRIMARY KEY,b TEXT)')
        load.insert_rows(db,'samples',('a','b'),[(i,str(i)) for i in range(1001)])
        self.assertEqual(db.execute('SELECT count(*) FROM samples').fetchone()[0],1001)

    def test_pipeline_connections_do_not_span_fetch_or_clean(self):
        from contextlib import contextmanager
        from unittest.mock import patch, MagicMock
        from server.etl import pipeline
        active = []
        connections = []
        @contextmanager
        def connection():
            db = MagicMock()
            db.execute.return_value.lastrowid = 1
            connections.append(db)
            active.append(db)
            try:
                yield db
            finally:
                active.remove(db)
        def fetch(endpoint, **kwargs):
            self.assertFalse(active, endpoint)
            return {'meetings':[{'meeting_key':1,'circuit_info_url':'test'}],
                    'sessions':[{'session_key':2,'session_name':'Race','gmt_offset':'+00:00:00','date_start':'2026-07-05T12:00:00+00:00'}],
                    'drivers':[{'driver_number':3}],
                    'car_data':[{'session_key':2,'driver_number':3}],
                    'location':[{'session_key':2,'driver_number':3}]}[endpoint]
        def clean(*args):
            self.assertFalse(active)
            return [], [], {'counts':{'input':1}}
        client = MagicMock()
        client.fetch.side_effect = fetch
        def get(*args):
            self.assertFalse(active)
            return {}
        client.get.side_effect = get
        with patch.object(load,'connection',connection), patch.object(pipeline,'database_config',return_value={}), patch.object(pipeline.extract,'Client',return_value=client), patch.object(pipeline.transform,'calculate',return_value={}), patch.object(pipeline.transform,'clean',side_effect=clean), patch.object(load,'meeting'), patch.object(load,'geometry'), patch.object(load,'counters'), patch.object(load,'session'):
            pipeline.run(1)
        self.assertFalse(active)
        self.assertEqual(len(connections),6)

    def test_original_failure_survives_status_failure(self):
        from unittest.mock import patch, MagicMock
        from contextlib import contextmanager
        from server.etl import pipeline
        calls=[]
        @contextmanager
        def connection():
            calls.append(1)
            if len(calls)>1:
                raise RuntimeError('status unavailable')
            yield MagicMock()
        client=MagicMock()
        client.fetch.side_effect=ValueError('original fetch failure')
        with patch.object(load,'connection',connection), patch.object(pipeline,'database_config',return_value={}), patch.object(pipeline.extract,'Client',return_value=client):
            with self.assertRaisesRegex(ValueError,'original fetch failure'):
                pipeline.run(1)
        self.assertEqual(len(calls),2)


    def test_debug_traceback(self):
        import io
        from contextlib import redirect_stderr
        from unittest.mock import patch
        from server import main as cli
        for debug in (False, True):
            stderr=io.StringIO()
            argv=['main','--meeting-key','1']+(['--debug'] if debug else [])
            with patch.object(sys,'argv',argv), patch.object(cli,'run',side_effect=RuntimeError('synthetic failure')), redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:
                    cli.main()
            self.assertEqual(error.exception.code,1)
            self.assertIn('Pipeline failed: synthetic failure',stderr.getvalue())
            self.assertEqual('Traceback (most recent call last)' in stderr.getvalue(),debug)

    def test_batch_logging(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE samples(a INTEGER)')
        with self.assertLogs(load.log,level='INFO') as logs:
            load.insert_rows(db,'samples',('a',),[(1,)])
        text=' '.join(logs.output)
        self.assertIn('Insert starting table=samples rows=1',text)
        self.assertIn('batch=1 rows=1/1',text)
        self.assertIn('uncommitted',text)


if __name__ == '__main__':
    unittest.main()

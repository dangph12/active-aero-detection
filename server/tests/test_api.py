"""API contract checks using an isolated fixture, never the configured database."""
import json
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from server.api.__main__ import application
from server.db import load
from server.tests.test_regression import FakePgConnection


class MeetingsApiTests(unittest.TestCase):
    def request(self, method='GET', path='/meetings'):
        response = []
        body = application(
            {'REQUEST_METHOD': method, 'PATH_INFO': path},
            lambda status, headers: response.extend((status, dict(headers))),
        )
        return response[0], response[1], json.loads(b''.join(body))

    def test_all_meetings_and_empty_database(self):
        db = FakePgConnection()
        self.addCleanup(db.close)
        load.initialize(db)

        @contextmanager
        def fixture_connection():
            yield db

        with patch('server.api.__main__.connection', fixture_connection):
            self.assertEqual(self.request()[2], [])
            db.execute("INSERT INTO meetings(meeting_key,meeting_name) VALUES (2,'Second')")
            db.execute("INSERT INTO meetings(meeting_key,meeting_name) VALUES (1,'First')")
            status, headers, meetings = self.request()
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'application/json; charset=utf-8')
        self.assertEqual([row['meeting_key'] for row in meetings], [1, 2])
        self.assertEqual(meetings[0]['meeting_name'], 'First')
        self.assertIsNone(meetings[0]['date_start'])
        self.assertEqual(len(meetings[0]), 12)

    def test_database_failure_is_sanitized(self):
        with patch('server.api.__main__.connection', side_effect=RuntimeError('secret-token')):
            status, _, payload = self.request()
        self.assertEqual(status, '503 Service Unavailable')
        self.assertEqual(payload, {'error': 'Database unavailable'})

    def test_unknown_paths_and_writes_do_not_connect(self):
        with patch('server.api.__main__.connection') as connect:
            self.assertEqual(self.request(path='/unknown')[0], '404 Not Found')
            status, headers, _ = self.request(method='POST')
            self.assertEqual(status, '405 Method Not Allowed')
            self.assertEqual(headers['Allow'], 'GET')
            connect.assert_not_called()


if __name__ == '__main__':
    unittest.main()

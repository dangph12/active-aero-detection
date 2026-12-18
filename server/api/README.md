# Meetings API

From the repository root, with server/requirements.txt installed:

```powershell
python -m server.api --host 127.0.0.1 --port 8000
curl.exe --fail http://127.0.0.1:8000/meetings
```

`GET /meetings` queries the PostgreSQL database configured by `DATABASE_URL`
(including `server/.env`). It returns a JSON array of all
meeting records, including every column, ordered by meeting_key. An empty table
returns `[]`. A connection or query failure returns HTTP 503 with
`{"error":"Database unavailable"}`; credentials and driver errors are not exposed.
There is no SQLite fallback and no schema initialization or ingestion.

The server defaults to localhost and uses Python's built-in WSGI server for
manual database verification. Keep this development server local.

API checks: `python -m unittest server.tests.test_api`.
Future protected operations must enforce admin permissions.

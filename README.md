# Active aero detection

Runtime requires Python 3.13+ and TursoDB. Install server/requirements.txt.
The environment template is server/.env.example. Copy it to server/.env for local credentials (never commit tokens). The server automatically loads server/.env when connecting to the database, regardless of working directory. Existing process environment variables take precedence.

Initialize schema: python -m server.db.init
Run ingestion: python server/main.py --meeting-key 1289
Offline checks: python server/tests/test_regression.py

Export a complete SQLite database without Turso:

```powershell
python server/main.py --meeting-key 1289 --offline --offline-config "storage/British Grand Prix" --output-dir "storage/artifacts"
```

Offline mode reads straight-zone configuration locally and fetches OpenF1 data.
It requires no Turso connection, credentials or .env file; OpenF1 connectivity
is still required. All writes use the shared writer against a new SQLite file.
`--offline-config` is required and accepts a JSON file or directory. A directory
is searched only at its top level for one configuration matching the meeting key;
unrelated valid JSON is ignored and missing/ambiguous matches are errors.
`--output-dir` is optional and defaults to repository-relative `storage/artifacts`.
Explicit relative paths use the current working directory. Output directories
are created as needed and input files remain untouched. Both options require
`--offline`. To select the configuration explicitly, use
`--offline-config "storage/British Grand Prix/silverstone-2026.json"`.
The uniquely named `storage/artifacts/meeting-1289-<unique-id>.db` includes the
complete single schema (tables, indexes and constraints; no version tracking),
this meeting's configuration, metadata, geometry, drivers, telemetry, counters
and run status. Other remote meetings and history are not copied. Session replacement,
row-count validation and a single transaction per session use the same writer as Turso.
Telemetry is stored directly in car_data and location, with drivers in session_drivers;
there are no dataset staging tables or current-data views.
Only successful exports are published, after integrity and foreign-key checks,
WAL checkpointing and closing all connections. Failed exports are cleaned up.
No remote writes occur; normal ingestion never falls back to local storage.

Manually import the completed file with `turso db import <path-to-file.db>`.
Turso's documented CLI/API upload creates a database; it does not merge this
meeting into an existing database. Dashboard upload support is not assumed.
See https://turso.tech/blog/migrating-and-importing-sqlite-to-turso-just-got-easier.
Artifact checks: `python -m unittest server.tests.test_sqlite_export`.

Before ingestion, enter relational configuration using the SQL in docs/schema.md. Legacy JSON payload tables are no longer supported.

By default the pipeline reads configuration from Turso, fetches OpenF1 in memory, and writes clean telemetry, metadata, aggregate counts and status to Turso. Raw responses are discarded. Normal mode creates no local database, replica, or JSON output. Archived files in storage/ remain untouched; explicit SQLite exports use the selected output directory. Old CLI file flags and ACTIVE_AERO_STORAGE are no longer used.

Initialize a dedicated test database and verify transactions there before production cutover. Historical archive import is not automatic. Keep the archive and previous code revision for rollback. API, detector, and clients remain placeholders.

Schema: docs/schema.sql is the only schema file; docs/schema.md documents relationships, units and setup. No schema migrations or version tracking are used. Use a fresh database; existing versioned databases are not upgraded. Quarantine records and detailed reports are discarded; run counters remain.

For full failure tracebacks use: python -m server.main --meeting-key 1289 --debug. Timed connection and session-write progress is logged to stderr. Batch progress is uncommitted until Commit complete. No write retry is performed automatically.

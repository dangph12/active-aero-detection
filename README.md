# Active aero detection

Runtime requires Python 3.13+ and TursoDB. Install server/requirements.txt.
The environment template is server/.env.example. Copy it to server/.env for local credentials (never commit tokens). The server automatically loads server/.env when connecting to the database, regardless of working directory. Existing process environment variables take precedence.

Initialize schema: python -m server.db.init
Run ingestion: python server/main.py --meeting-key 1289
Offline checks: python server/tests/test_regression.py

Before ingestion, enter relational configuration using the SQL in docs/schema.md. Legacy JSON payload tables are no longer supported.

The pipeline reads configuration from Turso, fetches OpenF1 in memory, and writes clean telemetry, metadata, aggregate counts and status to Turso. Raw responses are discarded. No local database, replica, or JSON output is created. storage/ is an untouched archive and offline test fixture source, not a runtime dependency. Old CLI file flags and ACTIVE_AERO_STORAGE are no longer used.

Initialize a dedicated test database and verify transactions there before production cutover. Historical archive import is not automatic. Keep the archive and previous code revision for rollback. API, detector, and clients remain placeholders.

Schema: docs/schema.sql is the canonical initial migration; docs/schema.md documents relationships, units and setup. Use a fresh database. Quarantine records and detailed reports are discarded; run counters remain.

For full failure tracebacks use: python -m server.main --meeting-key 1289 --debug. Timed connection and session-write progress is logged to stderr. Batch progress is uncommitted until Commit complete. No write retry is performed automatically.

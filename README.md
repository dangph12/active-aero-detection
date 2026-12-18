# Active aero detection

Runtime requires Python 3.13+ and PostgreSQL (`psycopg`). Install `server/requirements.txt`.
The environment template is `server/.env.example`. Copy it to `server/.env` and set `DATABASE_URL` (never commit credentials). The server automatically loads `server/.env` when connecting to PostgreSQL, regardless of working directory. Existing process environment variables take precedence.

Initialize schema: `python -m server.db.init`
Run ingestion: `python server/main.py --meeting-key 1289`
Import archived SQLite artifact: `python -m server.db.import_sqlite "storage/artifacts/meeting-1289-47380f52cbe94ff79398a25de25cea0b.db"`
Offline checks: `python server/tests/test_regression.py`
API checks: `python -m unittest server.tests.test_api`

Before ingestion, enter relational configuration using the SQL in `docs/schema.md` (or import an archived SQLite artifact with `server.db.import_sqlite`).

The pipeline reads configuration from PostgreSQL, fetches OpenF1 in memory, and streams clean telemetry (`car_data`, `location`), metadata, aggregate counts, and status to PostgreSQL using `COPY` inside a single transaction per session. Raw responses are discarded. Archived files in `storage/` remain untouched.

Schema: `docs/schema.sql` is the only schema file; `docs/schema.md` documents relationships, units and setup. No schema migrations or version tracking are used. Use a fresh database; existing incompatible databases are refused without mutation. Quarantine records and detailed reports are discarded; run counters remain.

For full failure tracebacks use: `python -m server.main --meeting-key 1289 --debug`. Timed connection and `COPY` progress is logged to stderr. Writes remain uncommitted until session replacement commits. No write retry is performed automatically.

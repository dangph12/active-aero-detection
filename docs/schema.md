# Relational ETL schema

`docs/schema.sql` is the single canonical PostgreSQL schema for fresh databases. There are no migrations or schema-version tables. Initialization is repeatable on the same layout and refuses incompatible schemas without modifying them.

Keys use OpenF1 identifiers. Drivers are session-scoped. Telemetry references `(session_key, driver_number)`. `sessions.loaded_run_id` identifies the successful run producing current data; `pipeline_runs` retains all attempts.

Times are UTC ISO 8601. Telemetry `timestamp` columns use `TIMESTAMPTZ` (microsecond UTC precision); session `gmt_offset` preserves local-day filtering. Speed is km/h; zone offsets and circuit length are metres; coordinates retain upstream units. `coordinate_scale` is coordinate units per metre. Nullable metadata is unavailable upstream. Nullable grip offsets disable that activation coordinate.

Only latest configuration and geometry are retained. Coordinate calculation uses closed-polyline corner projection and globally scaled arc-length interpolation; `estimated` indicates derived geometry.

Run counters accumulate after each cleaned stream, including processing whose later session load fails. They are processing counts, not committed database row counts. Missing counters count as zero. `input` counts fetched samples; `output` accepted samples; `quarantined` rejected samples; `exact_duplicates` identical rows; `outside_race_date` local-day exclusions; `leading_zero_rpm` and `zero_coordinates` cleaning exclusions. Raw responses, quarantine records, and gap/group diagnostics are discarded.

## Setup in a fresh PostgreSQL database

Create a fresh database (e.g. `CREATE DATABASE active_aero;`), set `DATABASE_URL` in `server/.env`, and run `python -m server.db.init` from the repository root.

To import an existing archived SQLite artifact instead of re-fetching OpenF1:

```powershell
python -m server.db.import_sqlite "storage/artifacts/meeting-1289-47380f52cbe94ff79398a25de25cea0b.db"
```

To configure a new meeting for live OpenF1 ingestion, enter this SQL in PostgreSQL:

```sql
INSERT INTO meetings(meeting_key) VALUES (1289);
INSERT INTO straight_configurations VALUES (1289,5891,'FIA British GP 2026 Circuit Map, page 2, version 2');
INSERT INTO straight_zones VALUES
(1289,'A1',18,65,115),(1289,'A2',5,55,115),
(1289,'A3',7,155,NULL),(1289,'A4',14,65,125);
```

Then run `python -m server.main --meeting-key 1289`. ETL fills meeting metadata without overwriting configuration. Session replacement commits metadata, drivers, telemetry and `loaded_run_id` together; earlier sessions survive failure.

## Session replacement

Telemetry is stored directly in `car_data` and `location`, with drivers in `session_drivers`. Each session replacement deletes its old telemetry and drivers, updates session metadata, streams all replacement rows via `COPY`, verifies stream counts, and commits once. Any error before commit rolls back the entire replacement. Other sessions remain unchanged. No dataset staging tables, active-dataset pointers, or current-data views exist.

A transport failure at commit is reported without replaying the transaction, because its outcome may be unknown.

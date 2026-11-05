# Relational ETL schema

schema.sql is the canonical initial migration, version 1. Initialization refuses legacy unversioned tables. Foreign keys are required.

Keys use OpenF1 identifiers. Drivers are session-scoped. Telemetry references (session_key, driver_number). sessions.loaded_run_id identifies the successful run producing current data; pipeline_runs retains all attempts.

Times are UTC ISO 8601. Telemetry uses fixed microseconds; session gmt_offset preserves local-day filtering. Speed is km/h; zone offsets and circuit length are metres; coordinates retain upstream units. coordinate_scale is coordinate units per metre. Nullable metadata is unavailable upstream. Nullable grip offsets disable that activation coordinate.

Only latest configuration and geometry are retained. Coordinate calculation uses closed-polyline corner projection and globally scaled arc-length interpolation; estimated indicates derived geometry.

Run counters accumulate after each cleaned stream, including processing whose later session load fails. They are processing counts, not committed database row counts. Missing counters count as zero. input counts fetched samples; output accepted samples; quarantined rejected samples; exact_duplicates identical rows; outside_race_date local-day exclusions; leading_zero_rpm and zero_coordinates cleaning exclusions. Raw responses, quarantine records, and gap/group diagnostics are discarded.

## Setup in a fresh database

Keep the old database and archive untouched. Update server/.env and run python -m server.db.init from the repository root. This command also needs docs/schema.sql available in the deployed project.

Enter this SQL in the new database console:

```sql
INSERT INTO meetings(meeting_key) VALUES (1289);
INSERT INTO straight_configurations VALUES (1289,5891,'FIA British GP 2026 Circuit Map, page 2, version 2');
INSERT INTO straight_zones VALUES
(1289,'A1',18,65,115),(1289,'A2',5,55,115),
(1289,'A3',7,155,NULL),(1289,'A4',14,65,125);
```

Run python -m server.main --meeting-key 1289. ETL fills meeting metadata without overwriting configuration. Session replacement commits metadata, drivers, telemetry and loaded_run_id together; earlier sessions survive failure.

Verify transactions against a disposable TursoDB database before cutover. Restore old credentials and the previous code revision to roll back. No old database or archive is automatically migrated or deleted.

## Version 2: staged publication
Run python -m server.db.init to apply additive docs/schema-v2.sql. Existing tables are retained. Telemetry readers must use current_car_data and current_location; drivers use current_drivers. New uploads use dataset_* tables, not legacy telemetry tables. Never read dataset_* without selecting the session active_dataset_id.
Each upload gets a UUID; chunks commit independently on short-lived connections. Count verification and the session pointer update publish a completed upload. Failed uploads remain unpublished and never replace current data. There is no automatic retry or resume: a rerun starts a new UUID. Retain old and incomplete datasets for now; automatic cleanup is not implemented. No local files are required.

# Active Aero Detection

**Active Aero Detection** analyzes real-world Formula 1 car telemetry to detect when drivers switch their car's movable wings between **low-drag mode** (for higher speed on straights) and **high-downforce mode** (for better grip in corners).

---

## What is "Active Aero"? (No F1 knowledge needed)

Imagine putting your hand out of a moving car window:
- Hold your palm **flat** — the air slides past smoothly (low resistance, great for going fast).
- Tilt your palm **up** — the air pushes your hand down firmly (high grip, great for turning safely).

Modern Formula 1 cars do the same thing automatically or on driver command with their wings. This is called **active aerodynamics** (or *active aero*).  
Because public race data doesn't always explicitly label every single wing adjustment, this project uses car sensor data—like speed, throttle, braking, RPM, gear, and track position—to **infer when those modes are active** and visualize them on a web dashboard.

---

## How It Works

1. **Fetch & clean data (`server/`)**: Connects to the [OpenF1](https://openf1.org/) API, downloads session telemetry (`car_data` and `location`) in memory, validates it, and discards raw responses.
2. **Store reliably (PostgreSQL)**: Streams clean telemetry, metadata, run counters, and status into PostgreSQL using `COPY` inside a single atomic transaction per session.
3. **Detect aero modes (`server/detector/`)**: Runs physics-based heuristics on telemetry to identify likely straight-line vs. cornering aero states.
4. **Visualize (`web/`)**: A Nuxt web application (API, live timing, dashboard, and Drizzle schema) for exploring the processed sessions.

---

## Project Structure

- `server/` — Python ETL pipeline, active aero detector, PostgreSQL loader, and regression tests.
- `web/` — Nuxt web app (dashboard, API routes, Drizzle ORM schema).
- `docs/` — Architecture diagrams, aerodynamics formulas, roadmap, and database schema (`schema.sql`, `schema.md`).
- `storage/` — Archived files (left untouched by the pipeline).

---

## Getting Started (Python Pipeline)

### Prerequisites
- Python 3.13+
- PostgreSQL (`psycopg`)

### 1. Install dependencies & configure environment
Install `server/requirements.txt`, then copy the environment template `server/.env.example` to `server/.env` and set `DATABASE_URL` (never commit credentials).

The server automatically loads `server/.env` when connecting to PostgreSQL, regardless of working directory. Existing process environment variables take precedence.

### 2. Initialize the database
```bash
python -m server.db.init
```

Before running ingestion, enter the relational configuration using the SQL in [`docs/schema.md`](docs/schema.md).

### 3. Run data ingestion
```bash
python server/main.py --meeting-key 1289
```

For full failure tracebacks:
```bash
python -m server.main --meeting-key 1289 --debug
```

### 4. Run offline checks
```bash
python server/tests/test_regression.py
```

---

## Pipeline Notes

- **Transactional writes**: Timed connection and `COPY` progress is logged to `stderr`. Writes remain uncommitted until session replacement commits. No write retry is performed automatically.
- **Schema**: [`docs/schema.sql`](docs/schema.sql) is the only schema file; [`docs/schema.md`](docs/schema.md) documents relationships, units, and setup. No schema migrations or version tracking are used. Use a fresh database—existing incompatible databases are refused without mutation.
- **Minimal retention**: Raw API responses, quarantine records, and detailed reports are discarded after processing; run counters remain in PostgreSQL.

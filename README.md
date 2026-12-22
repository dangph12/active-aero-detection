# Active Aero Detection

**Active Aero Detection** analyzes real-world Formula 1 car telemetry to detect when drivers switch their car's movable wings between **low-drag mode** (for higher speed on straights) and **high-downforce mode** (for better grip in corners).

---

## What is "Active Aero"? (No F1 knowledge needed)

Imagine putting your hand out of a moving car window:

- Hold your palm **flat** — the air slides past smoothly (low resistance, great for going fast).
- Tilt your palm **up** — the air pushes your hand down firmly (high grip, great for turning safely).

Modern Formula 1 cars do the same thing automatically or on driver command with their wings. This is called **active aerodynamics** (or _active aero_).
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

To make replay data available in the dashboard, find the loaded session keys and persist their detection results:

```sql
SELECT session_key, session_name FROM sessions WHERE meeting_key = 1289 ORDER BY session_key;
```

```bash
python -m server.detector.persist --session-keys <session-key>
```

For full failure tracebacks:

```bash
python -m server.main --meeting-key 1289 --debug
```

### 4. Run offline checks

```bash
python server/tests/test_regression.py
```

## Admin Dashboard

The protected admin dashboard can enqueue telemetry ingestion and detector jobs separately. It requires the web app, a configured GitHub OAuth app, and a Python environment with the server dependencies installed.

1. Copy `web/.env.example` to `web/.env`. Set `DATABASE_URL` to the same PostgreSQL database used by `server/.env`, set a strong `NUXT_APP_SECRET`, and configure the GitHub OAuth client ID and secret plus the authorized numeric GitHub account ID.
2. Set the GitHub OAuth callback URL to `http://localhost:3000/auth/github` for local development (or `https://<your-host>/auth/github` when deployed).
3. Initialize the Python database schema first if it has not already been initialized. Then, from `web/`, install dependencies and apply the additive admin-jobs migration:

   ```bash
   pnpm install
   pnpm db:migrate
   ```

4. Ensure the Python dependencies are available. The worker uses `server/.venv/bin/python` when present; otherwise it uses `python3`. Set `NUXT_ADMIN_PYTHON_EXECUTABLE` if Python is installed elsewhere.
5. Start the web app with `pnpm dev` from `web/`. The Nuxt server runs the worker and processes queued jobs. In production, run the Node server as a persistent process so the worker can poll the queue.

Use **Load telemetry** first. After it completes, select one or more loaded sessions and run the detector as a separate job. Job status, progress, output, errors, and recent ETL runs are shown in `/admin`.

---

## Pipeline Notes

- **Transactional writes**: Timed connection and `COPY` progress is logged to `stderr`. Writes remain uncommitted until session replacement commits. No write retry is performed automatically.
- **Schema**: [`docs/schema.sql`](docs/schema.sql) is the canonical base schema; [`docs/schema.md`](docs/schema.md) documents relationships, units, and setup. The web app uses a Drizzle migration only for its additive admin-job table. Use a fresh database for the Python schema—existing incompatible databases are refused without mutation.
- **Minimal retention**: Raw API responses, quarantine records, and detailed reports are discarded after processing; run counters remain in PostgreSQL.

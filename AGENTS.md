# Repository instructions

Python ETL/detector lives in server/; Nuxt web app (API, live timing, dashboard, Drizzle schema) lives in web/; research in docs/.
Runtime uses PostgreSQL via DATABASE_URL (local Postgres by default, Neon/cloud-ready). Never log credentials or fall back to SQLite.
storage/ is an archive and offline fixture source only. Preserve it.
Run python server/tests/test_regression.py. Preserve transformation outputs and transactional session replacement.
Do not commit generated artifacts or virtual environments.

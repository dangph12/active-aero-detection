# Repository instructions

Code lives in server/; clients in client/; research in docs/.
Runtime uses PostgreSQL via DATABASE_URL (local Postgres by default, Neon/cloud-ready). Never log credentials or fall back to SQLite.
storage/ is an archive and offline fixture source only. Preserve it.
Run python server/tests/test_regression.py. Preserve transformation outputs and transactional session replacement.
Keep ETL independent of API code. Do not commit generated artifacts or virtual environments.

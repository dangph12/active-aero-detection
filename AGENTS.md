# Repository instructions

Python ETL/detector lives in server/; Nuxt web app (API, live timing, dashboard, Drizzle schema) lives in web/; research in docs/.
Runtime uses PostgreSQL via DATABASE_URL. Never log credentials.
Run python server/tests/test_regression.py. Preserve transformation outputs and transactional session replacement.
Keep Python control-flow nesting <= 3 levels and avoid loop-jump keywords (break, continue, loop-else).
Write phase reports to reports/ only (gitignored, for user reading; never commit).
Do not commit generated artifacts or virtual environments.

#!/usr/bin/env bash
set -Eeuo pipefail

: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${DB_MIGRATOR_PASSWORD:?DB_MIGRATOR_PASSWORD is required}"
: "${DB_APP_PASSWORD:?DB_APP_PASSWORD is required}"
: "${DB_TEST_PASSWORD:?DB_TEST_PASSWORD is required}"

psql \
  --set=ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=db_name="$POSTGRES_DB" \
  --set=migrator_password="$DB_MIGRATOR_PASSWORD" \
  --set=app_password="$DB_APP_PASSWORD" \
  --set=test_password="$DB_TEST_PASSWORD" <<'SQL'
SELECT format(
  'CREATE ROLE fayis_migrator LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION',
  :'migrator_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fayis_migrator')
\gexec

SELECT format(
  'CREATE ROLE fayis_app LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION',
  :'app_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fayis_app')
\gexec

SELECT format(
  'CREATE ROLE fayis_test LOGIN PASSWORD %L NOSUPERUSER CREATEDB NOCREATEROLE NOREPLICATION',
  :'test_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fayis_test')
\gexec

REVOKE ALL ON DATABASE :"db_name" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db_name" TO fayis_migrator, fayis_app, fayis_test;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM fayis_app;
GRANT USAGE ON SCHEMA public TO fayis_app;
GRANT USAGE, CREATE ON SCHEMA public TO fayis_migrator;

ALTER DEFAULT PRIVILEGES FOR ROLE fayis_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO fayis_app;
ALTER DEFAULT PRIVILEGES FOR ROLE fayis_migrator IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO fayis_app;

ALTER ROLE fayis_app SET statement_timeout = '5s';
ALTER ROLE fayis_app SET lock_timeout = '2s';
ALTER ROLE fayis_app SET idle_in_transaction_session_timeout = '5s';

SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication
FROM pg_roles
WHERE rolname IN ('fayis_migrator', 'fayis_app', 'fayis_test')
ORDER BY rolname;
SQL

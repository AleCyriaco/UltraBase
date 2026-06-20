#!/bin/bash
# Runs before init.sql via docker-entrypoint-initdb.d.
# Creates the 'postgres' role that the rest of the stack expects
# (supabase/postgres uses 'supabase_admin' as default superuser).
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'postgres') THEN
            CREATE ROLE postgres SUPERUSER LOGIN PASSWORD '${POSTGRES_PASSWORD}';
        END IF;
    END
    \$\$;
EOSQL

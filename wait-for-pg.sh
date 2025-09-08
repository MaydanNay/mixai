#!/usr/bin/env bash
set -e

host=$1; port=$2; timeout=$3; shift 3

# fallback vars
PGUSER=${PGUSER:-$DB_USER}
PGDATABASE=${PGDATABASE:-$DB_NAME}
PGPASSWORD=${PGPASSWORD:-$DB_PASSWORD}
export PGUSER PGDATABASE PGPASSWORD

echo "Waiting up to $timeout s for Postgres at $host:$port as $PGUSER..."
for i in $(seq 1 $timeout); do
    if pg_isready -h "$host" -p "$port" -U "$PGUSER" -d "$PGDATABASE" >/dev/null 2>&1; then
        if psql -h "$host" -p "$port" -U "$PGUSER" -d "$PGDATABASE" -c "SELECT 1;" >/dev/null 2>&1; then
            echo "Postgres успешно запустился"
            exec "$@"
        else
            echo "pg_isready OK, но psql не подключился — ожидаем"
        fi
    fi
    sleep 1
done

echo "Timed out waiting for Postgres" >&2
exit 1

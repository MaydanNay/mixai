#!/usr/bin/env bash
set -e

host=$1; port=$2; timeout=$3; shift 3
echo "Waiting up to $timeout s for Postgres at $host:$port as $PGUSER..."
for i in $(seq 1 $timeout); do
    pg_isready -h "$host" -p "$port" -U "$PGUSER" -d "$PGDATABASE" \
      >/dev/null 2>&1 && { echo "Postgres успешно запустился"; exec "$@"; }
    sleep 1
done
echo "Timed out waiting for Postgres" >&2
exit 1

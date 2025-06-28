#!/usr/bin/env bash
host=$1; port=$2; user=$3; timeout=$4; shift 4
echo "Waiting up to $timeout s for Postgres at $host:$port as $user…"
for i in $(seq 1 $timeout); do
  if pg_isready -h "$host" -p "$port" -U "$user" >/dev/null 2>&1; then
    echo "Postgres is ready!"
    exec "$@"
  fi
  sleep 1
done
echo "Timed out waiting for Postgres" >&2
exit 1

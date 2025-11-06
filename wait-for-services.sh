#!/bin/bash
# wait-for-services.sh

set -e

host="$1"
shift
cmd="$@"

# Wait for PostgreSQL
until PGPASSWORD=$DB_PASS psql -h "$host" -U "$DB_USER" -d "$DB_NAME" -c '\q'; do
  >&2 echo "Postgres is unavailable - sleeping"
  sleep 1
done

# Wait for Redis
until redis-cli -h redis ping | grep -q PONG; do
  >&2 echo "Redis is unavailable - sleeping"
  sleep 1
done

>&2 echo "All services are up - executing command"
exec $cmd
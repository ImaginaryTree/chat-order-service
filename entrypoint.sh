#!/usr/bin/env bash
set -euo pipefail

# Wait for Postgres to be available, then run alembic migrations and start the app

# If DATABASE_URL is not provided, build it from DB_* vars (set by docker-compose or .env)
if [ -z "${DATABASE_URL:-}" ]; then
  if [ -n "${DB_USER:-}" ] || [ -n "${DB_HOST:-}" ]; then
    export DATABASE_URL="postgresql://${DB_USER:-postgres}:${DB_PASSWORD:-postgres}@${DB_HOST:-db}:${DB_PORT:-5432}/${DB_NAME:-chatbot}?sslmode=${DB_SSL_MODE:-disable}"
    echo "Constructed DATABASE_URL from DB_* env vars"
  else
    echo "DATABASE_URL is not set and DB_* variables are missing"
    exit 1
  fi
fi

# Determine DB host and port for readiness check. Prefer explicit DB_HOST/DB_PORT if set.
DB_CHECK_HOST=${DB_HOST:-}
DB_CHECK_PORT=${DB_PORT:-}
if [ -z "$DB_CHECK_HOST" ]; then
  # parse from DATABASE_URL, tolerant to missing port
  # format: postgresql://user:pass@host:port/db?params
  PARSED=$(echo "$DATABASE_URL" | sed -E 's|.*@([^/:\?]+):?([0-9]*).*|\1 \2|') || true
  DB_CHECK_HOST=$(echo "$PARSED" | awk '{print $1}')
  DB_CHECK_PORT=$(echo "$PARSED" | awk '{print $2}')
fi

if [ -n "$DB_CHECK_HOST" ]; then
  echo "Waiting for Postgres at ${DB_CHECK_HOST}:${DB_CHECK_PORT:-5432}..."
  until pg_isready -h "$DB_CHECK_HOST" -p "${DB_CHECK_PORT:-5432}" -q; do
    sleep 1
  done
  echo "Postgres is ready"
fi

echo "Running alembic migrations..."
alembic upgrade head

echo "Starting Uvicorn..."
exec uvicorn main:app --host 0.0.0.0 --port 8000 --reload

#!/bin/bash
# Run all application migrations in order
# This script is executed by the PostgreSQL container during initialization

set -e

MIGRATIONS_DIR="/migrations"

if [ -d "$MIGRATIONS_DIR" ]; then
  echo "Running application migrations..."
  for migration in $(ls -1 "$MIGRATIONS_DIR"/*.sql 2>/dev/null | sort); do
    echo "Applying migration: $(basename "$migration")"
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$migration"
  done
  echo "All migrations applied successfully."
else
  echo "No migrations directory found at $MIGRATIONS_DIR"
fi

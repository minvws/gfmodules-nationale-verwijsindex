#!/usr/bin/env bash

set -e

export FASTAPI_CONFIG_PATH="${FASTAPI_CONFIG_PATH:-app.conf}"

if [ ! -e "$FASTAPI_CONFIG_PATH" ]; then
  echo "Creating the configuration file"
  cp app.conf.example "$FASTAPI_CONFIG_PATH"
fi

if [ -e tools/migrate_db.sh ]; then
  echo "Migrating"
  DSN=$(sed -n 's/^dsn=postgresql+psycopg/postgresql/p' "$FASTAPI_CONFIG_PATH")
  export DSN
  tools/migrate_db.sh
  python tools/migrate_beheer_data.py
fi

echo "Starting ${SERVICE_PACKAGE}"
exec python -m "${SERVICE_PACKAGE}.main"

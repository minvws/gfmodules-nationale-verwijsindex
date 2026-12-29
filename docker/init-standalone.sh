#!/usr/bin/env bash

set -e

CONFIG_PATH="${FASTAPI_CONFIG_PATH:-/src/app.conf}"

if [ ! -e "$CONFIG_PATH" ]; then
  echo "No configuration found at $CONFIG_PATH. Mount an app.conf to run this image standalone:"
  echo "    docker run --mount type=bind,source=./app.conf,target=$CONFIG_PATH ..."
  exit 1
fi

echo "Starting ${SERVICE_PACKAGE}"
exec python -m "${SERVICE_PACKAGE}.main"

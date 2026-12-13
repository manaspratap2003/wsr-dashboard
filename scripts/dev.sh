#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if command -v docker >/dev/null 2>&1; then
  docker_bin=docker
elif [ -x /Applications/Docker.app/Contents/Resources/bin/docker ]; then
  docker_bin=/Applications/Docker.app/Contents/Resources/bin/docker
else
  echo 'Install Docker Desktop or Docker Engine first.' >&2
  exit 1
fi
python3 scripts/setup.py
exec "$docker_bin" compose up --build

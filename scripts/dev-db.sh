#!/usr/bin/env bash
# Usage: scripts/dev-db.sh [up|check|down]
# "down" stops the database and keeps its data.
set -euo pipefail
cd "$(dirname "$0")/.."

DOCKER="$(command -v docker || true)"
if [ -z "$DOCKER" ]; then DOCKER="$HOME/.docker/bin/docker"; fi
export PATH="$(dirname "$DOCKER"):$PATH"

if [ ! -f .env ]; then
  (umask 077; printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
  echo "created .env with a random database password"
fi

case "${1:-up}" in
  up)
    "$DOCKER" compose up --detach --wait postgres
    ;;
  check)
    # Connects over TCP so that the password is actually verified.
    "$DOCKER" compose exec -T postgres sh -c \
      'PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$(hostname -i)" -U autopilot -d autopilot -tAc "select version()"'
    ;;
  down)
    "$DOCKER" compose down
    ;;
  *)
    echo "usage: $0 [up|check|down]" >&2
    exit 2
    ;;
esac

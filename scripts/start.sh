#!/usr/bin/env bash
# Starts the control plane: database, API (127.0.0.1:8000) and web portal (127.0.0.1:3000).
# Ctrl-C stops the API and portal; the database keeps running (scripts/dev-db.sh down).
# The runner is separate: .venv/bin/ap runner start
set -euo pipefail
cd "$(dirname "$0")/.."

UV="$(command -v uv || true)"
if [ -z "$UV" ]; then UV=".tools/bin/uv"; fi
PNPM="$(command -v pnpm || true)"
if [ -z "$PNPM" ]; then PNPM="$PWD/.tools/node/node_modules/.bin/pnpm"; fi
if [ ! -x "$PNPM" ]; then
  npm install --silent --prefix .tools/node pnpm
fi
export NEXT_TELEMETRY_DISABLED=1

for port in 8000 3000; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $port is already in use; stop that program first" >&2
    exit 1
  fi
done

scripts/dev-db.sh up
"$UV" sync --quiet
"$PNPM" --dir apps/portal install --silent --frozen-lockfile
"$PNPM" --dir apps/portal run build

pids=()
trap 'kill "${pids[@]}" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
.venv/bin/autopilot-api & pids+=($!)
(cd apps/portal && exec node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3000) & pids+=($!)

echo
echo "Portal: http://127.0.0.1:3000"
# macOS ships bash 3.2, which has no `wait -n`.
while kill -0 "${pids[0]}" 2>/dev/null && kill -0 "${pids[1]}" 2>/dev/null; do sleep 1; done
echo "a service stopped; shutting down" >&2
exit 1

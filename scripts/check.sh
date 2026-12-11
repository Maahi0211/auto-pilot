#!/usr/bin/env bash
# Runs every check. Exits non-zero on the first failure.
set -euo pipefail
cd "$(dirname "$0")/.."

UV="$(command -v uv || true)"
if [ -z "$UV" ]; then UV=".tools/bin/uv"; fi

"$UV" sync --quiet
"$UV" run ruff format --check .
"$UV" run ruff check .
"$UV" run mypy
"$UV" run pytest -q

PNPM="$(command -v pnpm || true)"
if [ -z "$PNPM" ]; then PNPM="$PWD/.tools/node/node_modules/.bin/pnpm"; fi
if [ -d apps/portal/node_modules ]; then
  NEXT_TELEMETRY_DISABLED=1 "$PNPM" --dir apps/portal run build >/dev/null
  "$PNPM" --dir apps/portal run typecheck
else
  echo "portal checks skipped: dependencies are not installed"
fi

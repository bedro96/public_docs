#!/usr/bin/env bash
# Runs the full Bookshelf / Next.js 16 verification: build, next start checks, next dev checks.
# Prints PASS/FAIL per check and writes ../results/nextjs16.json (+ build/start/dev logs).
set -euo pipefail
cd "$(dirname "$0")"
[ -d node_modules ] || npm ci --no-audit --no-fund
[ -d ../bench/node_modules ] || (cd ../bench && npm ci --no-audit --no-fund)
exec node verify.mjs "$@"

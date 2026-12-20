#!/usr/bin/env bash
# Runs every check (a-k) and writes ../results/checks.json + ../results/checks.md.
# Usage: bash run_all.sh [prefix]   e.g. `bash run_all.sh e-` for the HMR check only.
set -euo pipefail
cd "$(dirname "$0")"
[ -d node_modules/vite ] || npm install --no-audit --no-fund
[ -d fixture/node_modules/react ] || npm --prefix fixture ci --no-audit --no-fund
exec node run-all.mjs "${1:-}"

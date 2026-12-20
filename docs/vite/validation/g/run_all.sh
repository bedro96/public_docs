#!/usr/bin/env bash
# Section g (cheat-sheet) evidence. Needs ../checks (vite 8.4.4) and ../nextjs16-app (next 16.4.6) to be installed:
#   (cd ../checks && npm install) && (cd ../nextjs16-app && npm ci)
# Prints PASS/FAIL per assertion; writes out/*.json|txt. Exit code 1 if any check fails.
set -u
cd "$(dirname "$0")"
rc=0
for s in config-defaults.mjs env-order.mjs cli-help.mjs; do
  echo "== $s"
  node "$s" || rc=1
done
exit $rc

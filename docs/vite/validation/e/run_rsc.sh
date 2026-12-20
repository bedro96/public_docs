#!/usr/bin/env bash
# Runs the Vite RSC Bookshelf (./rsc) in a private copy and records the output used on slide e08.
# usage: NM_SRC=<dir with installed node_modules> bash run_rsc.sh   (without NM_SRC it runs `npm install`)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HERE/.work/rsc"
OUT="$HERE/results"
PORT=5485
B="http://127.0.0.1:$PORT"
mkdir -p "$OUT" "$WORK"
rsync -a --delete --exclude node_modules --exclude dist "$HERE/rsc/" "$WORK/"
if [ ! -d "$WORK/node_modules" ]; then
  if [ -n "${NM_SRC:-}" ]; then rsync -a "$NM_SRC/" "$WORK/node_modules/"; else (cd "$WORK" && npm install --no-audit --no-fund); fi
fi
cp "$HERE"/rsc_probe/*.mjs "$WORK/"
cd "$WORK"
rm -rf dist
strip() { sed 's/\x1b\[[0-9;]*m//g'; }

{ node -v | sed 's/^/node /'; npm ls vite react @vitejs/plugin-rsc @vitejs/plugin-react --depth=0 2>/dev/null | tail -n +2 || true; } >"$OUT/rsc-env.txt"

echo "== dev environments (middlewareMode)" | tee "$OUT/rsc-envs.txt"
node env_probe.mjs 2>&1 | strip | tee -a "$OUT/rsc-envs.txt"

echo "== build" | tee "$OUT/rsc-build.txt"
npx vite build 2>&1 | strip | tee -a "$OUT/rsc-build.txt"
{ echo "== dist tree"; (cd dist && find . -type f | sort | xargs ls -l | awk '{print $5"\t"$9}'); } | tee "$OUT/rsc-dist-tree.txt"

echo "== preview server" | tee "$OUT/rsc-prod.txt"
node node_modules/vite/bin/vite.js preview --port $PORT --host 127.0.0.1 >"$OUT/rsc-preview-server.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do curl -s -o /dev/null "$B/" && break; sleep 0.2; done
{
  echo "-- GET / (title, li)"; curl -s $B/ | grep -o '<title>[^<]*</title>'; curl -s $B/ | grep -o '<li>[^<]*<!-- -->[^<]*<!-- -->[^<]*<!-- -->[^<]*' | sed 's/<!-- -->//g'
  echo "-- GET /_.rsc (content-type, first 300 bytes of Flight payload)"; curl -s -o /dev/null -D - $B/_.rsc | grep -i '^content-type'; curl -s $B/_.rsc | head -c 300; echo
  echo "-- who contains the book data? (files per bundle)"
  for d in client rsc ssr; do printf '%s: ' $d; (grep -rl Neuromancer dist/$d || true) | wc -l; done
  echo "-- no-JS server action"; node form_post.mjs $B
} 2>&1 | tee -a "$OUT/rsc-prod.txt"

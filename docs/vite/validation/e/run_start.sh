#!/usr/bin/env bash
# Runs the TanStack Start Bookshelf (./start) in a private copy and records the output used on slides e05/e10.
# usage: NM_SRC=<dir with installed node_modules> bash run_start.sh   (without NM_SRC it runs `npm install`)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HERE/.work/start"
OUT="$HERE/results"
PORT=5483
mkdir -p "$OUT" "$WORK"
rsync -a --delete --exclude node_modules --exclude .output --exclude .vercel --exclude src/routeTree.gen.ts "$HERE/start/" "$WORK/"
if [ ! -d "$WORK/node_modules" ]; then
  if [ -n "${NM_SRC:-}" ]; then rsync -a "$NM_SRC/" "$WORK/node_modules/"; else (cd "$WORK" && npm install --no-audit --no-fund); fi
fi
cd "$WORK"
rm -rf .output .vercel
strip() { sed 's/\x1b\[[0-9;]*m//g'; }

{ node -v | sed 's/^/node /'; npm ls vite react @tanstack/react-start @tanstack/react-router nitro @vitejs/plugin-react --depth=0 2>/dev/null | tail -n +2; } >"$OUT/start-env.txt"

if [ -z "${PRESETS_ONLY:-}" ]; then
echo "== build (default preset)" | tee "$OUT/start-build.txt"
npx vite build 2>&1 | strip | tee -a "$OUT/start-build.txt"
{ echo "== .output tree"; (cd .output && find . -type f -not -path './public/*' -not -path './server/node_modules/*' | sort | xargs ls -l | awk '{print $5"\t"$9}'); echo "-- public:"; (cd .output/public && find . -type f | sort | xargs ls -l | awk '{print $5"\t"$9}'); } | tee "$OUT/start-output-tree.txt"

echo "== production server" | tee "$OUT/start-prod.txt"
API_SECRET=lab-only-secret NODE_ENV=production PORT=$PORT node .output/server/index.mjs >"$OUT/start-prod-server.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break; sleep 0.2; done
B="http://127.0.0.1:$PORT"
{
  echo "-- GET / (title, li count)"; curl -s $B/ | grep -o '<title>[^<]*</title>'; curl -s $B/ | grep -o '<li>' | wc -l
  echo "-- GET /books/1"; curl -s $B/books/1 | grep -o '<h1>[^<]*</h1>'
  echo "-- GET /books/99"; curl -s -o /dev/null -w '%{http_code}\n' $B/books/99
  echo "-- GET /admin (no cookie)"; curl -s -o /dev/null -D - $B/admin | grep -Ei '^(HTTP|location)'
  echo "-- GET /admin (cookie session=u1)"; curl -s -H 'cookie: session=u1' $B/admin | grep -o 'admin ok:[^<]*<!-- -->[^<]*<!-- -->[^<]*<!-- -->[^<]*' | head -1
  echo "-- GET /api/books"; curl -s $B/api/books | head -c 160; echo
  echo "-- POST /_serverFn/x without Origin"; curl -s -o /dev/null -w '%{http_code}\n' -X POST $B/_serverFn/x
  echo "-- secret / data not in client bundle"
  for s in lab-only-secret Neuromancer; do printf '%s: ' "$s"; (grep -rl "$s" .output/public || true) | wc -l; done
} 2>&1 | tee -a "$OUT/start-prod.txt"
kill $PID 2>/dev/null || true; wait $PID 2>/dev/null || true

fi
echo "== preset switch: same source, different NITRO_PRESET" | tee "$OUT/start-presets.txt"
for P in node-server vercel cloudflare_module; do
  rm -rf .output .vercel .wrangler
  LOG=$(NITRO_PRESET=$P npx vite build 2>&1 | strip || true)
  {
    echo "-- NITRO_PRESET=$P"
    echo "$LOG" | grep -E 'Building \[Nitro\]|Generated|auto generated worker' | sed 's/^/   /'
    echo "   dirs created: $(ls -A | grep -E '^\.(output|vercel|wrangler)$' | tr '\n' ' ')"
    for d in .output .vercel/output; do
      [ -d "$d" ] && { echo "   $d (depth 2, no assets):"; (cd "$d" && find . -maxdepth 2 -not -path './static/*' -not -path './public/*' -not -path './server/_*' -not -path './functions/__server.func/_*' | sort | tail -n +2 | sed 's/^/     /'); } || true
    done
  } 2>&1 | tee -a "$OUT/start-presets.txt"
done

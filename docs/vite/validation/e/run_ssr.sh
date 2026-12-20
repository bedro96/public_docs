#!/usr/bin/env bash
# Re-runs the hand-rolled SSR (../vite-ssr) in a private copy and records the output used on slides e06/e07/e09.
# usage: bash run_ssr.sh   (needs ../vite-ssr/node_modules already installed: npm ci there first)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../vite-ssr"
WORK="$HERE/.work/ssr"
OUT="$HERE/results"
mkdir -p "$OUT" "$WORK"
rsync -a --delete --exclude /dist "$SRC/" "$WORK/"   # copies node_modules too, so the original dist/ is never touched
cp "$HERE"/ssr_probe/*.mjs "$WORK/"
cd "$WORK"
node -v | sed 's/^/node /' >"$OUT/ssr-env.txt"
npm ls vite react react-dom react-router express --depth=0 2>/dev/null | tail -n +2 >>"$OUT/ssr-env.txt"

echo "== build (client + ssr)" | tee "$OUT/ssr-build.txt"
npm run build 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | tee -a "$OUT/ssr-build.txt"
{ echo "== dist tree"; (cd dist && find . -type f | sort | xargs ls -l | awk '{print $5"\t"$9}'); } | tee "$OUT/ssr-dist-tree.txt"

echo "== env probe (dev, middlewareMode)" | tee "$OUT/ssr-env-probe.txt"
node env_probe.mjs 2>&1 | tee -a "$OUT/ssr-env-probe.txt"

echo "== production server" | tee "$OUT/ssr-prod.txt"
NODE_ENV=production PORT=5481 node server.js >"$OUT/ssr-prod-server.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT
for _ in $(seq 1 50); do curl -s -o /dev/null http://127.0.0.1:5481/about && break; sleep 0.2; done
{
  echo "-- GET /about (head of HTML)"; curl -s http://127.0.0.1:5481/about | head -c 420; echo
  echo "-- GET /admin (no cookie)"; curl -s -o /dev/null -D - http://127.0.0.1:5481/admin | grep -Ei '^(HTTP|location)'
  echo "-- GET /books/999"; curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:5481/books/999
  echo "-- GET /api/books (count)"; curl -s http://127.0.0.1:5481/api/books | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>console.log(JSON.parse(s).length+" books"))'
  echo "-- streaming /books/3"; node stream_probe.mjs http://127.0.0.1:5481/books/3
} 2>&1 | tee -a "$OUT/ssr-prod.txt"
kill $PID 2>/dev/null || true

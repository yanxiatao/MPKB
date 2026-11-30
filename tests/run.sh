#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tests/test_build.py
python3 src/compiler.py
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist >/tmp/mpkb-test-http.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..30}; do
  if curl -fsS http://127.0.0.1:8765/web/health.json >/dev/null 2>&1; then break; fi
  sleep 0.2
done
node tests/query.mjs

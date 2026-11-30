#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests/protocol -p 'test_*.py' -v
node tests/protocol/test.mjs

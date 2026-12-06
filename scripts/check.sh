#!/usr/bin/env bash
# The project check. Engineers, QA, and CI all run this one command.
# Usage: scripts/check.sh [unit|e2e|all]   (default: unit)
#   unit  pytest: rules, API, and saved data. Seconds. No browser.
#   e2e   test_harness.py: start_game.sh, the real server, headless Chromium.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
if [ -z "${PYTHON:-}" ] && [ -x .venv/bin/python ]; then PY=.venv/bin/python; fi
case ${1:-unit} in
  unit) "$PY" -m pytest ;;
  e2e) "$PY" test_harness.py ;;
  all) "$PY" -m pytest && "$PY" test_harness.py ;;
  *) echo "usage: scripts/check.sh [unit|e2e|all]" >&2; exit 2 ;;
esac

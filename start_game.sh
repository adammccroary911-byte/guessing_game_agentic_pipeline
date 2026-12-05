#!/usr/bin/env bash
# One command to play. Creates .venv, installs the game, and starts the page.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is not installed." >&2
  exit 1
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

PORT="${PORT:-8000}"
.venv/bin/pip install -q -r requirements.txt
echo "Open http://127.0.0.1:${PORT}/  Click Start, type a number, click Guess."
echo "Leave this window open. Closing it stops the game."
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "$PORT"

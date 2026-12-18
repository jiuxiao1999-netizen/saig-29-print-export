#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
python=.venv/bin/python3
if ! "$python" -B -c 'import sys, fastapi, uvicorn, PIL, xlsxwriter; assert sys.version_info[:2] == (3,12)' 2>/dev/null; then
  ./scripts/setup_offline.sh
fi
exec "$python" -B -m uvicorn backend.app:app --host 127.0.0.1 --port 8729 --no-access-log

#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
shared="${PRINTPREP_SHARED_VENV:-.venv}"
python="${PY312:-$shared/bin/python3}"
site="${PRINTPREP_SITE:-$shared/lib/python3.12/site-packages}"
if [ ! -x "$python" ] || [ ! -d "$site" ]; then
  echo "需本地 Python 3.12 环境，请指定 PRINTPREP_SHARED_VENV，或设置 PY312 和 PRINTPREP_SITE。" >&2
  exit 1
fi
"$python" -B -c 'import sys; assert sys.version_info[:2] == (3,12)'
if [ ! -x .venv/bin/python3 ]; then
  "$python" -B -m venv --without-pip .venv
fi
# Relative to this venv's site-packages. Never install into the shared environment.
.venv/bin/python3 -B -S -c '
import os, pathlib, sys
p=pathlib.Path(".venv/lib/python3.12/site-packages")
if not p.samefile(sys.argv[1]):
    (p / "_printprep.pth").write_text(os.path.relpath(sys.argv[1],p)+"\n")
' "$site"
.venv/bin/python3 -B -c 'import PIL,fastapi,uvicorn,xlsxwriter; print("Offline OK", PIL.__version__,fastapi.__version__)'

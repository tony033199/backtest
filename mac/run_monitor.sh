#!/bin/bash
# Nightly 0050 scan for macOS/Linux. Works from any current folder.
set -e
cd "$(dirname "$0")/.."
PY=python3
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; fi
exec "$PY" -I -W ignore scripts/monitor_email.py data_live scripts/vendor data

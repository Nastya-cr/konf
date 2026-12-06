#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec .venv/bin/python -X utf8 -m src "$@"
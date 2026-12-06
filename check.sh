#!/bin/sh
set -eu
cd "$(dirname "$0")"
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m ruff check .
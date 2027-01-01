#!/bin/zsh
set -eu
cd "${0:A:h}"
exec ../../.venv/bin/python -B control8.py status

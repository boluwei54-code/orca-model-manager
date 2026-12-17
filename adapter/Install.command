#!/bin/zsh
set -eu
cd "$(dirname "$0")"
/usr/bin/python3 scripts/migrate.py check
/usr/bin/python3 scripts/migrate.py install

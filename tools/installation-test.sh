#!/bin/bash
set -eu
test -f "$HOME/.hi-private-test"
timeout -k 2 15 python -B tools/verify_install.py
python -B -m tools.manager_test

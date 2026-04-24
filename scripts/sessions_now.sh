#!/usr/bin/env bash
set -euo pipefail
echo 'sessions'
who || true
echo
echo 'w'
w || true


#!/usr/bin/env bash
set -euo pipefail
printf '__PRE__\n'
echo 'top cpu/mem'
echo
ps -eo pid,comm,%cpu,%mem,etimes --sort=-%cpu | head -n 15


#!/usr/bin/env bash
set -euo pipefail
printf '__PRE__\n'
echo 'xray recent errors'
echo
(journalctl -u xray -n 300 --no-pager -o cat || true) | grep -iE 'error|failed|panic' | tail -n 40 || echo 'none'


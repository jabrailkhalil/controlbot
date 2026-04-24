#!/usr/bin/env bash
set -euo pipefail
echo 'ssh fails'
(journalctl -u ssh --since '3 days ago' --no-pager -o cat 2>/dev/null || true) | grep -E 'Failed password|Invalid user' | tail -n 30 || true


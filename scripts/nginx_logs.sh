#!/usr/bin/env bash
set -euo pipefail
journalctl -u nginx -n 80 --no-pager -l


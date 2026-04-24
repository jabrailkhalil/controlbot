#!/usr/bin/env bash
set -euo pipefail
journalctl -u xray -n 80 --no-pager -l


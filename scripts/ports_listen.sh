#!/usr/bin/env bash
set -euo pipefail
echo 'listeners'
ss -ltnp | awk 'NR==1 || /:80 |:443 |:10022 |:8444 / {print}'


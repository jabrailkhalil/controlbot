#!/usr/bin/env bash
set -euo pipefail
printf '__PRE__\n'
/usr/local/bin/xray run -test -config /usr/local/etc/xray/config.json 2>&1


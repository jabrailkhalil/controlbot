#!/usr/bin/env bash
set -euo pipefail
printf '__PRE__\n'
nginx -t 2>&1
systemctl reload nginx
printf '\nnginx active: '
systemctl is-active nginx


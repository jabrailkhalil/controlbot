#!/usr/bin/env bash
set -euo pipefail
systemctl status certbot.timer --no-pager -l


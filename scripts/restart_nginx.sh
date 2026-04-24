#!/usr/bin/env bash
set -euo pipefail
systemctl restart nginx
systemctl is-active nginx


#!/usr/bin/env bash
set -euo pipefail
systemctl restart the-guard-bot
sleep 1
systemctl is-active the-guard-bot


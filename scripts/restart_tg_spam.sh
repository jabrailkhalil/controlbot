#!/usr/bin/env bash
set -euo pipefail
systemctl restart tg-spam
sleep 1
systemctl is-active tg-spam


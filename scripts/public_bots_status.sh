#!/usr/bin/env bash
set -euo pipefail
for svc in tg-spam the-guard-bot; do
  state=$(systemctl is-active "$svc" 2>/dev/null || true)
  enabled=$(systemctl is-enabled "$svc" 2>/dev/null || true)
  printf '%-14s state=%-8s enabled=%s\n' "$svc" "$state" "$enabled"
done
printf '\n'
printf '%s\n' 'digital_watcher_bot (@example_digital_bot): quiet anti-spam in Digital chat via tg-spam.'
printf '%s\n' 'digitalguard_bot (@examplesaveguard_bot): moderation bot in Digital chat via The Guard.'


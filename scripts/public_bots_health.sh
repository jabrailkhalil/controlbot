#!/usr/bin/env bash
set -euo pipefail

service_row() {
  local label="$1"
  local svc="$2"
  local state pid etime rss_kb mem

  state=$(systemctl is-active "$svc" 2>/dev/null || true)
  pid=$(systemctl show -p MainPID --value "$svc" 2>/dev/null || echo 0)

  if [ "$state" = "active" ] && [ "${pid:-0}" -gt 0 ]; then
    state="up"
    etime=$(ps -o etime= -p "$pid" | awk '{$1=$1; print}')
    rss_kb=$(ps -o rss= -p "$pid" | awk '{print $1}')
    mem=$(awk -v kb="${rss_kb:-0}" 'BEGIN {
      if (kb >= 1048576) printf "%.1fG", kb / 1048576;
      else printf "%.0fM", kb / 1024;
    }')
  else
    state="${state:-down}"
    etime="-"
    mem="-"
  fi

  printf '%-5s %-4s %-8s %-5s\n' "$label" "$state" "$etime" "$mem"
}

printf '__PRE__\n'
printf 'bot   st   up       mem\n'
printf '%s\n' '------------------------'
service_row "guard" "the-guard-bot"
service_row "welcome" "welcome-bot"


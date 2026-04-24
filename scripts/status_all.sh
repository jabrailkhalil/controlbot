#!/usr/bin/env bash
set -euo pipefail

svc_state() {
  local svc="$1"
  local state
  state=$(systemctl is-active "$svc" 2>/dev/null || true)
  if [ "$state" = "active" ]; then
    printf 'up'
  else
    printf '%s' "${state:-down}"
  fi
}

uptime_short() {
  awk '{
    s=int($1)
    d=int(s/86400)
    h=int((s%86400)/3600)
    m=int((s%3600)/60)
    if (d>0) printf "%dd%dh", d, h
    else if (h>0) printf "%dh%dm", h, m
    else printf "%dm", m
  }' /proc/uptime
}

load_avg=$(awk '{print $1}' /proc/loadavg)
read -r mem_total mem_used < <(free -m | awk '/^Mem:/ {print $2, $3}')
read -r disk_total disk_used disk_pct < <(df -h / | awk 'NR==2 {print $2, $3, $5}')
xray_state=$(svc_state xray)
nginx_state=$(svc_state nginx)
cert_state=$(svc_state certbot.timer)

printf '__PRE__\n'
printf 'item   value\n'
printf '%s\n' '-------------------------------'
printf 'svc    xray %s | web %s | cert %s\n' "$xray_state" "$nginx_state" "$cert_state"
printf 'up     %s | load %s\n' "$(uptime_short)" "$load_avg"
printf 'ram    %s/%sM\n' "$mem_used" "$mem_total"
printf 'disk   %s (%s/%s)\n' "$disk_pct" "$disk_used" "$disk_total"
printf 'ports  80,443,10022\n'


#!/usr/bin/env bash
set -euo pipefail
. /usr/local/libexec/tgbot/lib_env.sh 2>/dev/null || true
load_tgbot_env 2>/dev/null || true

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

PUBLIC_DOMAIN=${PUBLIC_DOMAIN:-example.com}

https_code=$(curl -ksS -o /dev/null -w '%{http_code}' "https://${PUBLIC_DOMAIN}" || true)
http_code=$(curl -sS -o /dev/null -w '%{http_code}' "http://${PUBLIC_DOMAIN}" || true)

printf '__PRE__\n'
printf 'item   value\n'
printf '%s\n' '-------------------------------'
printf 'web    https %s | http %s\n' "${https_code:-ERR}" "${http_code:-ERR}"
printf 'svc    xray %s | nginx %s\n' "$(svc_state xray)" "$(svc_state nginx)"



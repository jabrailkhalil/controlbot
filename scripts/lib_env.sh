#!/usr/bin/env bash

load_tgbot_env() {
  local env_file="${TGBOT_ENV_FILE:-/etc/tgbot.env}"
  if [ -r "$env_file" ]; then
    set -a
    # shellcheck disable=SC1090
    . "$env_file"
    set +a
  fi
}

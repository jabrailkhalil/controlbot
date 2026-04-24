#!/usr/bin/env bash
set -euo pipefail
. /usr/local/libexec/tgbot/lib_env.sh 2>/dev/null || true
load_tgbot_env 2>/dev/null || true
CERT=${CERT_PATH:-/etc/letsencrypt/live/example.com/fullchain.pem}
echo 'cert expiry'
if [ -f "$CERT" ]; then
  openssl x509 -in "$CERT" -noout -subject -issuer -dates
else
  echo 'certificate not found'
fi



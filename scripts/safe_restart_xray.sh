#!/usr/bin/env bash
set -euo pipefail

CFG=/usr/local/etc/xray/config.json
BACKUP_DIR=/root/backups/xray-safe-restart
TS=$(date -u +%Y%m%d-%H%M%S)

printf '__PRE__\n'
printf 'safe xray restart\n\n'

mkdir -p "$BACKUP_DIR"
cp -a "$CFG" "$BACKUP_DIR/config-$TS.json"
printf 'backup ok: %s\n' "$BACKUP_DIR/config-$TS.json"

if /usr/local/bin/xray run -test -config "$CFG" >/tmp/xray-safe-test.out 2>&1; then
  printf 'config ok\n'
else
  printf 'config failed, restart skipped\n'
  cat /tmp/xray-safe-test.out
  exit 1
fi

systemctl restart xray
state=$(systemctl is-active xray 2>/dev/null || true)
printf 'xray %s\n' "${state:-unknown}"
if [ "$state" != "active" ]; then
  exit 1
fi


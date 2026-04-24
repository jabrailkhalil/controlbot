#!/usr/bin/env bash
set -euo pipefail
shutdown -r +1 'Telegram bot requested reboot'
printf '__PRE__\n'
echo 'reboot scheduled in 1 minute'


#!/usr/bin/env bash
set -euo pipefail
shutdown -c || true
printf '__PRE__\n'
echo 'reboot canceled or none scheduled'


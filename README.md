# Telegram VPS Admin Bot

Restricted Telegram bot for small VPS administration, VPN profile delivery, health checks, and lightweight alerts.

This repository is a sanitized release package. It contains no real Telegram tokens, Telegram IDs, access codes, server IPs, production domains, VPN UUIDs, VPN private keys, Xray client links, runtime state, logs, backups, or live configs.

## What It Does

- Shows a button-only admin panel in Telegram.
- Restricts access by Telegram user ID.
- Supports Russian and English UI.
- Shows compact server health.
- Checks website, nginx, Xray, and optional public bots.
- Shows VPN online/traffic/profile reports from Xray API stats.
- Sends VPN profile links or QR codes after an unlock code.
- Auto-deletes secret key/QR messages after a configurable delay.
- Provides temporary restricted console mode with a separate unlock code.
- Sends periodic health alerts to Telegram.
- Sends a daily summary.
- Restarts Xray safely by backing up config and running `xray -test` first.

## What Is Not Included

- No real `.env`.
- No `/upload` runtime state.
- No Xray config.
- No VPN client links.
- No server-specific notes.
- No certificates or keys.
- No logs.

## Directory Layout

```text
telegram-vps-admin-bot/
  bot/
    bot.py
    settings.py
    pyproject.toml
    poetry.lock
    setup.cfg
  scripts/
    *.sh
    *.py
  systemd/
    tgbot.service
  sudoers/
    tgbot
  docs/
    ARCHITECTURE.md
    SECURITY.md
  .env.example
  .gitignore
  requirements.txt
  README.md
```

## Requirements

- Ubuntu/Debian style VPS.
- Python 3.10 or newer recommended.
- systemd.
- nginx if website checks are enabled.
- Xray with local stats API if VPN reports are enabled.
- `qrencode` for QR generation.
- Telegram bot token from BotFather.

Install base packages:

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv curl openssl qrencode
```

## Create System User

```bash
sudo useradd --system --home /opt/tgbot --shell /usr/sbin/nologin tgbot || true
sudo mkdir -p /opt/tgbot/telegram-shell-bot
sudo mkdir -p /usr/local/libexec/tgbot
```

## Install Files

Run these commands from the release directory:

```bash
sudo cp -a bot/* /opt/tgbot/telegram-shell-bot/
sudo cp -a scripts/* /usr/local/libexec/tgbot/
sudo chmod +x /usr/local/libexec/tgbot/*
sudo chown -R tgbot:tgbot /opt/tgbot
```

## Python Environment

```bash
cd /opt/tgbot/telegram-shell-bot
sudo -u tgbot python3 -m venv .venv
sudo -u tgbot .venv/bin/pip install -U pip
sudo -u tgbot .venv/bin/pip install -r /path/to/telegram-vps-admin-bot/requirements.txt
```

## Configure Environment

Copy the example:

```bash
sudo cp /path/to/telegram-vps-admin-bot/.env.example /etc/tgbot.env
sudo chmod 600 /etc/tgbot.env
sudo nano /etc/tgbot.env
```

Required values:

```text
TELEGRAM_API_TOKEN=<telegram-bot-token>
ENABLED_USERS=<telegram-user-id>
VPN_ACCESS_CODE=<vpn-access-code>
VPN_LINKS_ALLOWED_USERS=<telegram-user-id>
SHELL_ACCESS_CODE=<console-access-code>
SHELL_ALLOWED_USERS=<telegram-user-id>
ALERT_USERS=<telegram-user-id>
PUBLIC_DOMAIN=example.com
VPN_PUBLIC_HOST=example.com
CERT_PATH=/etc/letsencrypt/live/example.com/fullchain.pem
XRAY_API_SERVER=127.0.0.1:10085
```

Use comma-separated IDs for multiple trusted users:

```text
ENABLED_USERS=111111111,222222222
```

## Install Sudoers

```bash
sudo cp sudoers/tgbot /etc/sudoers.d/tgbot
sudo chmod 440 /etc/sudoers.d/tgbot
sudo visudo -cf /etc/sudoers.d/tgbot
```

The bot does not receive unrestricted sudo. It can only run commands listed in `sudoers/tgbot`.

## Install systemd Service

```bash
sudo cp systemd/tgbot.service /etc/systemd/system/tgbot.service
sudo systemctl daemon-reload
sudo systemctl enable --now tgbot
sudo systemctl status tgbot --no-pager
```

## First Use

Open your bot in Telegram and send:

```text
/start
```

Typical key flow:

```text
Keys
VPN_ACCESS_CODE
choose profile
Key / QR / Both
```

Typical console flow:

```text
Console
SHELL_ACCESS_CODE
command
exite_console
```

## Main Buttons

- `Language`: choose Russian or English.
- `Help`: explains all buttons.
- `Server`: compact health report.
- `Website`: website check.
- `Bots`: optional public bot status.
- `Online`: recent VPN profile activity.
- `Traffic`: today, month, top, and all traffic reports.
- `Profiles`: VPN profile list.
- `Keys`: VPN link/QR delivery.
- `Console`: restricted command mode.
- `Lock`: closes console mode.
- `Daily`: manual daily summary.
- `Safe Xray`: backup, validate, restart Xray.
- `Clear`: deletes tracked bot messages.
- `Reboot 1m`: schedules reboot.
- `Stop reboot`: cancels scheduled reboot.

## Xray Notes

VPN features expect:

```text
/usr/local/bin/xray
/usr/local/etc/xray/config.json
XRAY_API_SERVER=127.0.0.1:10085
/var/lib/xray/user_traffic_state.json
```

If your Xray paths differ, edit the scripts in `scripts/`.

The bot reads clients from the Xray config and builds VLESS Reality links. It does not include any client UUIDs in this release.

## Health Alerts

Health alerts are controlled by:

```text
ALERTS_ENABLED=1
ALERT_INTERVAL_SECONDS=300
ALERT_REPEAT_SECONDS=3600
ALERT_USERS=<telegram-user-id>
```

The health check watches:

- `xray.service`
- `nginx.service`
- `tgbot.service`
- optional `the-guard-bot.service`
- optional `welcome-bot.service`
- public HTTPS check
- certificate expiration
- disk usage
- memory availability
- traffic snapshot freshness

## Daily Report

Daily report settings:

```text
DAILY_REPORT_ENABLED=1
DAILY_REPORT_HOUR_MSK=10
DAILY_REPORT_MINUTE_MSK=0
```

The current implementation uses Moscow time because the original bot was built for that timezone. Change `MSK` in `bot/bot.py` if needed.

## Security Model

This bot is intended for a personal VPS or a small trusted environment.

Controls:

- Telegram ID allow-list.
- Separate unlock code for VPN keys.
- Separate unlock code for console mode.
- Restricted sudo allow-list.
- systemd hardening with `ProtectSystem=strict`.
- Auto-delete for secret messages.

Limitations:

- Telegram chats are not a perfect secrets vault.
- Anyone who receives your bot token can control the bot.
- Anyone who passes your allowed Telegram ID check and unlock code can use the enabled functions.
- Console mode is powerful even with command filtering. Keep it restricted.

Read [docs/SECURITY.md](docs/SECURITY.md) before deploying publicly or sharing with others.

## Pre-Publish Secret Check

Before pushing your fork:

```bash
grep -RInE '([0-9]{8,12}:[A-Za-z0-9_-]{20,}|[0-9a-fA-F-]{36}|YOUR_REAL_DOMAIN|YOUR_REAL_IP|YOUR_TELEGRAM_ID|YOUR_ACCESS_CODE)' .
```

Also check manually:

```bash
find . -type f \( -name '*.env' -o -name '*.json' -o -name '*.log' -o -name '*.pem' -o -name '*.key' \)
```

## License

This package is based on a Telegram shell bot style workflow and project structure. Review upstream dependency licenses before publishing to a public registry or marketplace.

# Architecture

## Components

```text
Telegram user
  |
  v
Telegram Bot API
  |
  v
tgbot.service
  |
  +-- bot/bot.py
  +-- bot/settings.py
  |
  +-- sudo allow-list
        |
        v
      scripts/*
        |
        +-- systemctl status checks
        +-- nginx/site checks
        +-- Xray API stats
        +-- Xray config test
        +-- safe Xray restart
```

## Runtime Users

- `tgbot` runs the Telegram bot.
- root owns helper scripts and system files.
- `tgbot` can run only commands listed in `sudoers/tgbot`.

## Sensitive Operations

- VPN keys require `VPN_ACCESS_CODE`.
- Console mode requires `SHELL_ACCESS_CODE`.
- Secret key/QR messages are auto-deleted after `SECRET_AUTO_DELETE_SECONDS`.
- Safe Xray restart backs up the config and runs `xray -test` before restart.

## State

Runtime state is stored under:

```text
/opt/tgbot/telegram-shell-bot/upload/
```

Do not commit this directory.

## Xray Assumptions

The Xray helper scripts assume:

- Xray binary: `/usr/local/bin/xray`
- Xray config: `/usr/local/etc/xray/config.json`
- Xray API: `XRAY_API_SERVER`, default `127.0.0.1:10085`
- Traffic state: `/var/lib/xray/user_traffic_state.json`

Adjust the scripts if your layout differs.

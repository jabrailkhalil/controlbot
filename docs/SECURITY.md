# Security Checklist

This release is designed to be published without private infrastructure data.

## Never Commit

- Real Telegram bot tokens.
- Telegram user IDs or chat IDs.
- VPN access codes or console access codes.
- Xray private keys, UUIDs, short IDs, or full client links.
- Live Xray config files.
- Runtime state from `upload/`.
- Server IP addresses, real domains, SSH usernames, or hostnames.
- Backups, logs, screenshots, or copied terminal output.

## Required Before Deploying

1. Create your own Telegram bot with BotFather.
2. Copy `.env.example` to `/etc/tgbot.env`.
3. Replace every `<...>` placeholder.
4. Keep `/etc/tgbot.env` mode `600`.
5. Keep `upload/` out of git.
6. Review `/etc/sudoers.d/tgbot` with `visudo -cf`.
7. Restrict `ENABLED_USERS`, `VPN_LINKS_ALLOWED_USERS`, `SHELL_ALLOWED_USERS`, and `ALERT_USERS`.

## Recommended Runtime Hardening

- Run the bot as a dedicated `tgbot` system user.
- Keep sudo access limited to scripts in `/usr/local/libexec/tgbot`.
- Keep `ProtectSystem=strict` in systemd.
- Do not enable free-form shell for untrusted Telegram IDs.
- Use separate access codes for VPN keys and console mode.
- Rotate tokens if they were ever pasted into chats, tickets, screenshots, or logs.

## Secret Scan Used For This Package

The package was scanned for:

- Telegram token patterns.
- IPv4 addresses from the private deployment.
- Real public domain and hostname strings.
- Real Telegram user IDs.
- Real access codes.
- VPN UUID patterns.
- Known private profile names.

The sanitized package should contain only placeholders such as `example.com`,
`<telegram-user-id>`, and `<telegram-bot-token>`.

import os

TOKEN = os.environ.get("TELEGRAM_API_TOKEN", "")
PORT = int(os.environ.get("PORT", "8443"))
HEROKU_APP_NAME = os.environ.get("HEROKU_APP_NAME", "telegram-shell-bot")
IS_HEROKU = os.environ.get("IS_HEROKU", False)
ENABLED_USERS = os.environ.get("ENABLED_USERS", "0")
ENABLED_USERS = set(int(e.strip()) for e in ENABLED_USERS.split(",") if e.strip())
CMD_WHITE_LIST = set()
CMD_BLACK_LIST = {"rm"}
CMD_BLACK_CHARS = {';', '\n', '&'}
ONLY_SHORTCUT_CMD = True
MAX_TASK_OUTPUT = int(os.environ.get("MAX_TASK_OUTPUT", 12000))
PROXY_URL = os.environ.get("ALL_PROXY", "")

ROOT_PATH = os.path.dirname(os.path.realpath(__file__))
SCRIPTS_ROOT_PATH = os.path.join(ROOT_PATH, "scripts")
UPLOAD_PATH = os.path.join(ROOT_PATH, "upload")

VPN_ACCESS_CODE = os.environ.get("VPN_ACCESS_CODE", "")
VPN_LINKS_ALLOWED_USERS = os.environ.get("VPN_LINKS_ALLOWED_USERS", os.environ.get("ENABLED_USERS", "0"))
VPN_LINKS_ALLOWED_USERS = set(int(e.strip()) for e in VPN_LINKS_ALLOWED_USERS.split(",") if e.strip())
VPN_STATE_PATH = os.path.join(UPLOAD_PATH, "vpn_access_state.json")
VPN_LINKS_CALLBACK = "__vpn_links__"
VPN_USER_CALLBACK_PREFIX = "__vpn_user__:"
VPN_ACTION_CALLBACK_PREFIX = "__vpn_action__:"
VPN_PROFILE_LIST_CALLBACK = "__vpn_profile_list__"
VPN_BACK_CALLBACK = "__vpn_back__"
SHELL_ACCESS_CODE = os.environ.get("SHELL_ACCESS_CODE", VPN_ACCESS_CODE)
SHELL_ALLOWED_USERS = os.environ.get("SHELL_ALLOWED_USERS", os.environ.get("ENABLED_USERS", "0"))
SHELL_ALLOWED_USERS = set(int(e.strip()) for e in SHELL_ALLOWED_USERS.split(",") if e.strip())
SHELL_CALLBACK = "__shell__"
LOCK_SHELL_CALLBACK = "__lock_shell__"
CLEAR_DIALOG_CALLBACK = "__clear_dialog__"
HELP_CALLBACK = "__help__"
LANGUAGE_CALLBACK = "__language__"
LANGUAGE_SET_CALLBACK_PREFIX = "__language_set__:"
TRAFFIC_CALLBACK = "__traffic__"
TRAFFIC_MODE_CALLBACK_PREFIX = "__traffic_mode__:"
VPN_UNLOCK_MINUTES = int(os.environ.get("VPN_UNLOCK_MINUTES", "15"))
SHELL_UNLOCK_MINUTES = int(os.environ.get("SHELL_UNLOCK_MINUTES", "15"))
TRACKED_MESSAGE_LIMIT = int(os.environ.get("TRACKED_MESSAGE_LIMIT", "80"))
SECRET_AUTO_DELETE_SECONDS = int(os.environ.get("SECRET_AUTO_DELETE_SECONDS", "300"))
ALERTS_ENABLED = os.environ.get("ALERTS_ENABLED", "1") == "1"
ALERT_INTERVAL_SECONDS = int(os.environ.get("ALERT_INTERVAL_SECONDS", "300"))
ALERT_REPEAT_SECONDS = int(os.environ.get("ALERT_REPEAT_SECONDS", "3600"))
ALERT_USERS = os.environ.get("ALERT_USERS", os.environ.get("ENABLED_USERS", "0"))
ALERT_USERS = set(int(e.strip()) for e in ALERT_USERS.split(",") if e.strip())
DAILY_REPORT_ENABLED = os.environ.get("DAILY_REPORT_ENABLED", "1") == "1"
DAILY_REPORT_HOUR_MSK = int(os.environ.get("DAILY_REPORT_HOUR_MSK", "10"))
DAILY_REPORT_MINUTE_MSK = int(os.environ.get("DAILY_REPORT_MINUTE_MSK", "0"))
DEFAULT_LANGUAGE = os.environ.get("DEFAULT_LANGUAGE", "ru").lower()

SC_MENU_ITEM_ROWS = (
    (
        ("Language", LANGUAGE_CALLBACK),
        ("Help", HELP_CALLBACK),
        ("Server", "sudo /usr/local/libexec/tgbot/health_check.py"),
    ),
    (
        ("Website", "sudo /usr/local/libexec/tgbot/site_health.sh"),
        ("Bots", "sudo /usr/local/libexec/tgbot/public_bots_health.sh"),
        ("Online", "sudo /usr/local/libexec/tgbot/xray_active_profiles_report.py"),
        ("Traffic", TRAFFIC_CALLBACK),
        ("Profiles", "sudo /usr/local/libexec/tgbot/xray_profiles_report.py"),
    ),
    (
        ("Keys", VPN_LINKS_CALLBACK),
        ("Console", SHELL_CALLBACK),
        ("Lock console", LOCK_SHELL_CALLBACK),
    ),
    (
        ("Daily", "sudo /usr/local/libexec/tgbot/health_check.py --daily"),
        ("Safe Xray", "sudo /usr/local/libexec/tgbot/safe_restart_xray.sh"),
    ),
    (
        ("Clear chat", CLEAR_DIALOG_CALLBACK),
        ("Reboot 1m", "sudo /usr/local/libexec/tgbot/reboot_1m.sh"),
        ("Stop reboot", "sudo /usr/local/libexec/tgbot/cancel_reboot.sh"),
    ),
    # Hidden rows below. Uncomment and move back into SC_MENU_ITEM_ROWS if needed.
    # (
    #     ("Guard", "sudo /usr/local/libexec/tgbot/guard_status.sh"),
    #     ("Spam", "sudo /usr/local/libexec/tgbot/tg_spam_status.sh"),
    # ),
    # (
    #     ("Guard logs", "sudo /usr/local/libexec/tgbot/guard_logs.sh"),
    #     ("Spam logs", "sudo /usr/local/libexec/tgbot/tg_spam_logs.sh"),
    # ),
    # (
    #     ("Restart Guard", "sudo /usr/local/libexec/tgbot/restart_guard_bot.sh"),
    #     ("Restart Spam", "sudo /usr/local/libexec/tgbot/restart_tg_spam.sh"),
    # ),
    # (
    #     ("Users", "sudo /usr/local/libexec/tgbot/xray_users_report.py"),
    #     ("Ports", "sudo /usr/local/libexec/tgbot/ports_listen.sh"),
    #     ("Xray", "sudo /usr/local/libexec/tgbot/xray_status.sh"),
    # ),
    # (
    #     ("Nginx", "sudo /usr/local/libexec/tgbot/nginx_status.sh"),
    #     ("Xray errs", "sudo /usr/local/libexec/tgbot/xray_errors.sh"),
    #     ("Disk", "sudo /usr/local/libexec/tgbot/disk_usage.sh"),
    # ),
    # (
    #     ("Memory", "sudo /usr/local/libexec/tgbot/memory_usage.sh"),
    #     ("Top", "sudo /usr/local/libexec/tgbot/top_snapshot.sh"),
    #     ("Cert expiry", "sudo /usr/local/libexec/tgbot/cert_expiry.sh"),
    # ),
    # (
    #     ("SSH fails", "sudo /usr/local/libexec/tgbot/ssh_fails.sh"),
    #     ("Sessions", "sudo /usr/local/libexec/tgbot/sessions_now.sh"),
    #     ("Nginx test", "sudo /usr/local/libexec/tgbot/nginx_test.sh"),
    # ),
    # (
    #     ("Xray test", "sudo /usr/local/libexec/tgbot/xray_test.sh"),
    #     ("Reload nginx", "sudo /usr/local/libexec/tgbot/reload_nginx.sh"),
    #     ("Xray logs", "sudo /usr/local/libexec/tgbot/xray_logs.sh"),
    # ),
    # (
    #     ("Nginx logs", "sudo /usr/local/libexec/tgbot/nginx_logs.sh"),
    #     ("Certbot", "sudo /usr/local/libexec/tgbot/certbot_timer.sh"),
    #     ("Restart xray", "sudo /usr/local/libexec/tgbot/restart_xray.sh"),
    # ),
    # (
    #     ("Restart nginx", "sudo /usr/local/libexec/tgbot/restart_nginx.sh"),
    # ),
)

SC_MENU_ITEM_CMDS = {}
for row in SC_MENU_ITEM_ROWS:
    for cmd in row:
        SC_MENU_ITEM_CMDS[cmd[1]] = cmd
REQUEST_KWARGS = {"proxy_url": PROXY_URL}


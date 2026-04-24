import json
import logging
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
from zoneinfo import ZoneInfo

import delegator
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ParseMode, constants
from telegram.ext import CallbackQueryHandler, CommandHandler, Filters, MessageHandler, Updater

import settings

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

__tasks = set()
MSK = ZoneInfo("Europe/Moscow")
PANEL_TEXT = (
    "Available actions are restricted to the buttons below.\n"
    "Console access is locked by default. Upload, download, sudo login, scripts, task list, and kill stay disabled."
)
VPN_LINKS_CMD = "sudo /usr/local/libexec/tgbot/xray_vpn_links_report.py"
HEALTH_JSON_CMD = "sudo /usr/local/libexec/tgbot/health_check.py --json"
DAILY_REPORT_CMD = "sudo /usr/local/libexec/tgbot/health_check.py --daily"
TRAFFIC_COMMANDS = {
    "all": "sudo /usr/local/libexec/tgbot/xray_users_report.py",
    "today": "sudo /usr/local/libexec/tgbot/xray_traffic_period_report.py today",
    "month": "sudo /usr/local/libexec/tgbot/xray_traffic_period_report.py month",
    "top": "sudo /usr/local/libexec/tgbot/xray_traffic_period_report.py top",
}
TRAFFIC_LABELS = {
    "all": "All",
    "today": "Today",
    "month": "Month",
    "top": "Top",
}

TEXTS = {
    "ru": {
        "panel": "Доступ только через кнопки ниже.\nConsole по умолчанию закрыт. Upload/download/sudo login/scripts/task list/kill отключены.",
        "help": "Кнопки админ-бота\n\nЯзык - выбрать русский или English.\nПомощь - короткое объяснение кнопок.\nСервер - здоровье: VPN, сайт, боты, диск, cert, статистика.\nСайт - проверка сайта.\nБоты - статус публичных Telegram-ботов.\nОнлайн - кто недавно был активен в VPN.\nТрафик - today, month, top, all.\nПрофили - список VPN-профилей.\nКлючи - код, выбор профиля, потом Ключ или QR.\nConsole - временный режим команд.\nLock - закрыть режим команд.\nDaily - ручная дневная сводка.\nSafe Xray - backup конфига, xray -test, потом restart.\nОчистить - удалить сообщения бота с секретами.\nReboot 1m - перезагрузка через минуту.\nStop reboot - отменить перезагрузку.\n\nСценарий ключей: Ключи -> код из VPN_ACCESS_CODE -> профиль -> Ключ/QR.\nКлючи/QR удаляются автоматически через несколько минут.\nДля Console отдельный код.",
        "language_choose": "Выбери язык интерфейса:",
        "language_set": "Язык переключен на русский.",
        "choose_traffic": "Выбери отчет по трафику:",
        "traffic_not_found": "Отчет по трафику не найден.",
        "traffic_failed": "Не удалось получить отчет по трафику: {error}",
        "choose_user": "Выбери VPN-профиль:",
        "vpn_only": "Ключи VPN доступны только настроенному Telegram ID.",
        "vpn_banned": "Ключи VPN заблокированы до {until}.",
        "send_vpn_code": "Введи код для VPN-ключей. 3 ошибки подряд = блокировка на 24 часа.",
        "code_accepted": "Код принят. Ключи доступны до {until}. Выбери профиль:",
        "wrong_code": "Неверный код. Осталось попыток: {left}.",
        "wrong_vpn_blocked": "Неверный код. Ключи VPN заблокированы до {until}.",
        "unlock_keys_first": "Сначала нажми Ключи и введи код.",
        "failed_load_vpn": "Не удалось загрузить VPN-ключи: {error}",
        "profile_not_found": "Профиль не найден.",
        "choose_format": "{profile}: что отправить?",
        "failed_qr": "Не удалось создать QR: {error}",
        "vpn_sent_auto_delete": "VPN-данные отправлены. Секретные сообщения удалятся примерно через {minutes} мин.",
        "vpn_sent": "VPN-данные отправлены.",
        "console_only": "Console доступен только настроенному Telegram ID.",
        "console_banned": "Console заблокирован до {until}.",
        "console_unlocked": "Console открыт до {until}. Пиши команды текстом. Для выхода: exite_console.",
        "console_unlocked_short": "Console открыт.",
        "send_shell_code": "Введи admin-код для Console. 3 ошибки подряд = блокировка на 24 часа.",
        "console_closed": "Console закрыт.",
        "console_locked": "Console закрыт.",
        "wrong_shell_blocked": "Неверный код. Console заблокирован до {until}.",
        "cmd_illegal": "Команда запрещена.",
        "use_buttons": "Используй /start и кнопки.",
        "dialog_cleared": "Диалог очищен.",
        "vpn_action_not_found": "Действие VPN не найдено.",
        "action_failed": "Действие не выполнено: {error}",
        "last_action_failed": "Последнее действие не выполнено."
    },
    "en": {
        "panel": "Available actions are restricted to the buttons below.\nConsole access is locked by default. Upload, download, sudo login, scripts, task list, and kill stay disabled.",
        "help": "Admin bot buttons\n\nLanguage - choose Russian or English.\nHelp - short button explanation.\nServer - health: VPN, site, bots, disk, cert, stats.\nWebsite - checks the public site.\nBots - public Telegram bots status.\nOnline - recent VPN activity.\nTraffic - today, month, top, all.\nProfiles - VPN profiles.\nKeys - code, profile, then Key or QR.\nConsole - temporary command mode.\nLock - close command mode.\nDaily - manual daily summary.\nSafe Xray - backup config, xray -test, then restart.\nClear - delete tracked bot messages with secrets.\nReboot 1m - schedule reboot in one minute.\nStop reboot - cancel scheduled reboot.\n\nKeys flow: Keys -> VPN_ACCESS_CODE -> profile -> Key/QR.\nKeys/QR auto-delete after a few minutes. Console has a separate code.",
        "language_choose": "Choose interface language:",
        "language_set": "Language switched to English.",
        "choose_traffic": "Choose traffic report:",
        "traffic_not_found": "Traffic report not found.",
        "traffic_failed": "Traffic report failed: {error}",
        "choose_user": "Choose VPN profile:",
        "vpn_only": "VPN links are available only to the configured Telegram ID.",
        "vpn_banned": "VPN links are blocked until {until}.",
        "send_vpn_code": "Send VPN access code. 3 wrong attempts will block VPN links for 24 hours.",
        "code_accepted": "Code accepted. VPN links unlocked until {until}. Choose profile:",
        "wrong_code": "Wrong code. Attempts left: {left}.",
        "wrong_vpn_blocked": "Wrong code. VPN links are blocked until {until}.",
        "unlock_keys_first": "Unlock VPN links first: tap Keys and enter the code.",
        "failed_load_vpn": "Failed to load VPN links: {error}",
        "profile_not_found": "Profile not found.",
        "choose_format": "Choose format for {profile}:",
        "failed_qr": "Failed to create QR: {error}",
        "vpn_sent_auto_delete": "VPN data sent. Secret messages will auto-delete in about {minutes}m.",
        "vpn_sent": "VPN data sent.",
        "console_only": "Console is available only to the configured Telegram ID.",
        "console_banned": "Console is blocked until {until}.",
        "console_unlocked": "Console unlocked until {until}. Send commands. Type exite_console to leave.",
        "console_unlocked_short": "Console unlocked.",
        "send_shell_code": "Send admin code to unlock console. 3 wrong attempts will block console for 24 hours.",
        "console_closed": "Console closed.",
        "console_locked": "Console locked.",
        "wrong_shell_blocked": "Wrong code. Console is blocked until {until}.",
        "cmd_illegal": "This cmd is illegal.",
        "use_buttons": "Use /start and the buttons.",
        "dialog_cleared": "Dialog cleared.",
        "vpn_action_not_found": "VPN action not found.",
        "action_failed": "Action failed: {error}",
        "last_action_failed": "Last action failed."
    }
}

BUTTON_LABELS = {
    "Language": {
        "ru": "Язык",
        "en": "Language"
    },
    "Help": {
        "ru": "Помощь",
        "en": "Help"
    },
    "Server": {
        "ru": "Сервер",
        "en": "Server"
    },
    "Website": {
        "ru": "Сайт",
        "en": "Website"
    },
    "Bots": {
        "ru": "Боты",
        "en": "Bots"
    },
    "Online": {
        "ru": "Онлайн",
        "en": "Online"
    },
    "Traffic": {
        "ru": "Трафик",
        "en": "Traffic"
    },
    "Profiles": {
        "ru": "Профили",
        "en": "Profiles"
    },
    "Keys": {
        "ru": "Ключи",
        "en": "Keys"
    },
    "Console": {
        "ru": "Console",
        "en": "Console"
    },
    "Lock console": {
        "ru": "Lock",
        "en": "Lock"
    },
    "Daily": {
        "ru": "Daily",
        "en": "Daily"
    },
    "Safe Xray": {
        "ru": "Safe Xray",
        "en": "Safe Xray"
    },
    "Clear chat": {
        "ru": "Очистить",
        "en": "Clear"
    },
    "Reboot 1m": {
        "ru": "Reboot 1m",
        "en": "Reboot 1m"
    },
    "Stop reboot": {
        "ru": "Stop reboot",
        "en": "Stop reboot"
    },
    "Key": {
        "ru": "Ключ",
        "en": "Key"
    },
    "QR": {
        "ru": "QR",
        "en": "QR"
    },
    "Both": {
        "ru": "Оба",
        "en": "Both"
    },
    "Back": {
        "ru": "Назад",
        "en": "Back"
    },
    "Today": {
        "ru": "Сегодня",
        "en": "Today"
    },
    "Month": {
        "ru": "Месяц",
        "en": "Month"
    },
    "Top": {
        "ru": "Топ",
        "en": "Top"
    },
    "All": {
        "ru": "Все",
        "en": "All"
    }
}


def validate_settings():
    if -999999 not in settings.ENABLED_USERS:
        return
    if not (settings.CMD_WHITE_LIST or settings.ONLY_SHORTCUT_CMD):
        raise Exception(
            "It a public bot. "
            "Public bot is not safe, dont's use root to run this bot. "
            "You must add settings `CMD_WHITE_LIST` or "
            "`ONLY_SHORTCUT_CMD=True` for a public bot"
        )


def restricted(func):
    @wraps(func)
    def wrapped(update, context, *args, **kwargs):
        user_id = update.effective_user.id
        if not (user_id in settings.ENABLED_USERS or -999999 in settings.ENABLED_USERS):
            print(f"Unauthorized access denied for {user_id}.")
            return
        return func(update, context, *args, **kwargs)

    return wrapped


def utcnow():
    return datetime.now(timezone.utc)


def load_vpn_state():
    path = settings.VPN_STATE_PATH
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_vpn_state(state):
    os.makedirs(os.path.dirname(settings.VPN_STATE_PATH), exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        prefix="vpn_access_",
        suffix=".json",
        dir=os.path.dirname(settings.VPN_STATE_PATH),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, settings.VPN_STATE_PATH)
    finally:
        try:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except OSError:
            pass


def get_user_vpn_state(user_id):
    state = load_vpn_state()
    return state, state.get(str(user_id), {})


def set_user_vpn_state(user_id, user_state):
    state = load_vpn_state()
    state[str(user_id)] = user_state
    save_vpn_state(state)


def user_language(user_id):
    _, user_state = get_user_vpn_state(user_id)
    lang = str(user_state.get("language") or settings.DEFAULT_LANGUAGE or "ru").lower()
    return lang if lang in TEXTS else "ru"


def set_user_language(user_id, lang):
    lang = lang if lang in TEXTS else "ru"
    _, user_state = get_user_vpn_state(user_id)
    user_state["language"] = lang
    set_user_vpn_state(user_id, user_state)


def tr(user_id, key, **kwargs):
    lang = user_language(user_id)
    template = TEXTS.get(lang, TEXTS["ru"]).get(key, TEXTS["ru"].get(key, key))
    return template.format(**kwargs)


def button_label(label, user_id):
    lang = user_language(user_id)
    return BUTTON_LABELS.get(label, {}).get(lang, label)


def parse_iso_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def fmt_msk(dt):
    return dt.astimezone(MSK).strftime("%m-%d %H:%M MSK")


def vpn_user_allowed(user_id):
    return user_id in settings.VPN_LINKS_ALLOWED_USERS


def vpn_banned_message(user_state):
    banned_until = parse_iso_dt(user_state.get("banned_until"))
    if banned_until and banned_until > utcnow():
        return banned_until
    return None


def vpn_unlocked(user_state):
    unlocked_until = parse_iso_dt(user_state.get("unlocked_until"))
    return bool(unlocked_until and unlocked_until > utcnow())


def shell_user_allowed(user_id):
    return user_id in settings.SHELL_ALLOWED_USERS


def shell_banned_message(user_state):
    banned_until = parse_iso_dt(user_state.get("shell_banned_until"))
    if banned_until and banned_until > utcnow():
        return banned_until
    return None


def shell_unlocked(user_state):
    unlocked_until = parse_iso_dt(user_state.get("shell_unlocked_until"))
    return bool(unlocked_until and unlocked_until > utcnow())


def sort_key(name: str):
    m = re.match(r"^(.*?)-(\d+)$", name)
    if m:
        return (m.group(1), int(m.group(2)))
    return (name, 0)


def unique_ids(ids):
    out = []
    seen = set()
    for item in ids:
        if not isinstance(item, int):
            continue
        if item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out


def remember_message_id(user_id, message_id):
    _, user_state = get_user_vpn_state(user_id)
    tracked = unique_ids(user_state.get("tracked_message_ids", []))
    tracked.append(message_id)
    user_state["tracked_message_ids"] = unique_ids(tracked)[-settings.TRACKED_MESSAGE_LIMIT :]
    set_user_vpn_state(user_id, user_state)


def forget_message_id(user_id, message_id):
    _, user_state = get_user_vpn_state(user_id)
    tracked = [mid for mid in user_state.get("tracked_message_ids", []) if mid != message_id]
    user_state["tracked_message_ids"] = tracked
    if user_state.get("panel_message_id") == message_id:
        user_state.pop("panel_message_id", None)
    set_user_vpn_state(user_id, user_state)


def safe_delete_message(bot, chat_id, message_id):
    try:
        bot.delete_message(chat_id=chat_id, message_id=message_id)
        return True
    except Exception:
        return False


def send_tracked_text(context, chat_id, user_id, text, **kwargs):
    sent = context.bot.send_message(chat_id=chat_id, text=text, **kwargs)
    remember_message_id(user_id, sent.message_id)
    return sent


def send_tracked_photo(context, chat_id, user_id, photo_path, **kwargs):
    with open(photo_path, "rb") as fh:
        sent = context.bot.send_photo(chat_id=chat_id, photo=fh, **kwargs)
    remember_message_id(user_id, sent.message_id)
    return sent


def schedule_secret_delete(context, chat_id, user_id, message_id):
    if settings.SECRET_AUTO_DELETE_SECONDS <= 0:
        return
    context.job_queue.run_once(
        delete_secret_message_job,
        settings.SECRET_AUTO_DELETE_SECONDS,
        context={"chat_id": chat_id, "user_id": user_id, "message_id": message_id},
    )


def delete_secret_message_job(context):
    data = context.job.context or {}
    chat_id = data.get("chat_id")
    user_id = data.get("user_id")
    message_id = data.get("message_id")
    if not chat_id or not user_id or not message_id:
        return
    if safe_delete_message(context.bot, chat_id, message_id):
        forget_message_id(user_id, message_id)


def delete_callback_message(update, context):
    query = update.callback_query
    if not query or not query.message:
        return
    user_id = update.effective_user.id
    chat_id = query.message.chat_id
    message_id = query.message.message_id
    safe_delete_message(context.bot, chat_id, message_id)
    forget_message_id(user_id, message_id)


def build_main_keyboard(user_id):
    keyboard = []
    for row in settings.SC_MENU_ITEM_ROWS:
        keyboard.append([InlineKeyboardButton(button_label(item[0], user_id), callback_data=item[1]) for item in row])
    return InlineKeyboardMarkup(keyboard)


def show_main_panel(context, chat_id, user_id, notice=None):
    _, user_state = get_user_vpn_state(user_id)
    old_panel_id = user_state.get("panel_message_id")
    if old_panel_id:
        safe_delete_message(context.bot, chat_id, old_panel_id)
        forget_message_id(user_id, old_panel_id)

    panel_text = tr(user_id, "panel")
    text = panel_text if not notice else f"{notice}\n\n{panel_text}"
    sent = send_tracked_text(context, chat_id, user_id, text, reply_markup=build_main_keyboard(user_id))

    _, user_state = get_user_vpn_state(user_id)
    user_state["panel_message_id"] = sent.message_id
    set_user_vpn_state(user_id, user_state)
    return sent


def delete_tracked_dialog(context, chat_id, user_id, extra_ids=None):
    _, user_state = get_user_vpn_state(user_id)
    ids = list(user_state.get("tracked_message_ids", []))
    if user_state.get("panel_message_id"):
        ids.append(user_state["panel_message_id"])
    if extra_ids:
        ids.extend(extra_ids)

    deleted = 0
    for message_id in unique_ids(ids):
        if safe_delete_message(context.bot, chat_id, message_id):
            deleted += 1

    user_state["tracked_message_ids"] = []
    user_state.pop("panel_message_id", None)
    set_user_vpn_state(user_id, user_state)
    return deleted


def parse_vpn_profiles_report(report_text: str):
    lines = [line.strip() for line in report_text.splitlines()]
    if lines and lines[0] == "__PRE__":
        lines = lines[1:]
    lines = [line for line in lines if line]
    if lines and lines[0].lower() == "vpn links":
        lines = lines[1:]

    profiles = {}
    for idx in range(0, len(lines), 2):
        if idx + 1 >= len(lines):
            break
        display = lines[idx]
        uri = lines[idx + 1]
        item = profiles.setdefault(display, {"display": display, "links": []})
        item["links"].append(uri)

    return dict(sorted(profiles.items(), key=lambda kv: sort_key(kv[1]["display"])))


def load_vpn_profiles():
    proc = delegator.run(VPN_LINKS_CMD)
    if proc.return_code != 0:
        raise RuntimeError(proc.err or proc.out or "VPN links helper failed")
    return parse_vpn_profiles_report(proc.out or "")


def build_vpn_users_keyboard(user_id):
    profiles = load_vpn_profiles()
    buttons = []
    for profile_key, item in profiles.items():
        buttons.append(
            InlineKeyboardButton(
                item["display"], callback_data=f"{settings.VPN_USER_CALLBACK_PREFIX}{profile_key}"
            )
        )
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton(button_label("Back", user_id), callback_data=settings.VPN_BACK_CALLBACK)])
    return InlineKeyboardMarkup(rows)


def build_vpn_delivery_keyboard(profile_key, user_id):
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    button_label("Key", user_id),
                    callback_data=f"{settings.VPN_ACTION_CALLBACK_PREFIX}key:{profile_key}",
                ),
                InlineKeyboardButton(
                    button_label("QR", user_id),
                    callback_data=f"{settings.VPN_ACTION_CALLBACK_PREFIX}qr:{profile_key}",
                ),
            ],
            [
                InlineKeyboardButton(
                    button_label("Both", user_id),
                    callback_data=f"{settings.VPN_ACTION_CALLBACK_PREFIX}both:{profile_key}",
                )
            ],
            [InlineKeyboardButton(button_label("Back", user_id), callback_data=settings.VPN_PROFILE_LIST_CALLBACK)],
        ]
    )


def build_traffic_keyboard(user_id):
    rows = [
        [
            InlineKeyboardButton(button_label("Today", user_id), callback_data=f"{settings.TRAFFIC_MODE_CALLBACK_PREFIX}today"),
            InlineKeyboardButton(button_label("Month", user_id), callback_data=f"{settings.TRAFFIC_MODE_CALLBACK_PREFIX}month"),
        ],
        [
            InlineKeyboardButton(button_label("Top", user_id), callback_data=f"{settings.TRAFFIC_MODE_CALLBACK_PREFIX}top"),
            InlineKeyboardButton(button_label("All", user_id), callback_data=f"{settings.TRAFFIC_MODE_CALLBACK_PREFIX}all"),
        ],
        [InlineKeyboardButton(button_label("Back", user_id), callback_data=settings.VPN_BACK_CALLBACK)],
    ]
    return InlineKeyboardMarkup(rows)


def build_language_keyboard(user_id):
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Р СѓСЃСЃРєРёР№", callback_data=f"{settings.LANGUAGE_SET_CALLBACK_PREFIX}ru"),
                InlineKeyboardButton("English", callback_data=f"{settings.LANGUAGE_SET_CALLBACK_PREFIX}en"),
            ],
            [InlineKeyboardButton(button_label("Back", user_id), callback_data=settings.VPN_BACK_CALLBACK)],
        ]
    )


@restricted
def start(update, context):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    show_main_panel(context, chat_id, user_id)


def error(update, context):
    logger.warning('Update "%s" caused error "%s"', update, context.error)


def __is_out_all(cmd: str) -> tuple[str, bool]:
    param = "oa;"
    if cmd.startswith(param):
        return cmd[len(param) :], True
    return cmd, False


def tg_fenced_pre(body: str) -> str:
    body = body.replace(chr(92), chr(92) * 2).replace("`", chr(92) + "`")
    return "```\n" + body + "\n```"


def has_sendable_output(msg: str) -> bool:
    stripped = (msg or "").strip()
    if not stripped:
        return False
    return stripped != "__PRE__"


def __do_exec(cmd, update, context, is_script=False, need_filter_cmd=True):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    def reply_text(msg: str, *args, **kwargs):
        if not msg.strip():
            return
        pre_marker = "__PRE__\n"
        if msg.startswith(pre_marker):
            body = msg[len(pre_marker) :]
            wrapped = tg_fenced_pre(body)
            if len(wrapped) < 3500:
                send_tracked_text(
                    context,
                    chat_id,
                    user_id,
                    wrapped,
                    parse_mode=ParseMode.MARKDOWN_V2,
                    disable_web_page_preview=True,
                )
                return
            msg = body
        max_length = constants.MAX_MESSAGE_LENGTH // 2
        while msg:
            send_tracked_text(context, chat_id, user_id, msg[:max_length], *args, **kwargs)
            msg = msg[max_length:]

    logger.debug('exec command "%s", is_script "%s"', cmd, is_script)

    max_idx = 3
    cmd, is_out_all = __is_out_all(cmd)
    if is_out_all:
        max_idx = 999999

    if need_filter_cmd and not __check_cmd_chars(cmd):
        reply_text(tr(user_id, "cmd_illegal"))
        return

    if is_script:
        cmd = os.path.join(settings.SCRIPTS_ROOT_PATH, cmd)

    try:
        c = delegator.run(cmd, block=False, timeout=1e6)
    except FileNotFoundError as exc:
        reply_text(f"{exc}")
        return

    out = ""
    task = (f"{c.pid}", cmd, c)
    __tasks.add(task)
    start_time = time.time()
    idx = 0

    for line in c.subprocess:
        out += line
        cost_time = time.time() - start_time
        if cost_time > 1:
            if not has_sendable_output(out):
                start_time = time.time()
                continue
            reply_text(out[: settings.MAX_TASK_OUTPUT])
            idx += 1
            out = ""
            start_time = time.time()
        if idx > max_idx:
            reply_text(f"Command not finished. You can kill it by sending /kill {c.pid}")
            break
    c.block()

    __tasks.remove(task)
    if has_sendable_output(out):
        reply_text(out[: settings.MAX_TASK_OUTPUT])
    if idx > 3:
        reply_text(f"Task finished: {cmd}")


def __do_cd(update, context):
    cmd: str = update.message.text
    if not cmd.startswith("cd "):
        return False
    try:
        os.chdir(cmd[3:])
        send_tracked_text(context, update.effective_chat.id, update.effective_user.id, f"pwd: {os.getcwd()}")
    except FileNotFoundError as exc:
        send_tracked_text(context, update.effective_chat.id, update.effective_user.id, f"{exc}")
    return True


def __check_cmd(cmd: str):
    cmd = cmd.lower()
    if cmd.startswith("sudo"):
        cmd = cmd[4:].strip()
    cmd = cmd.split(" ")[0]
    if settings.CMD_WHITE_LIST and cmd not in settings.CMD_WHITE_LIST:
        return False
    if cmd in settings.CMD_BLACK_LIST:
        return False
    return True


def __check_cmd_chars(cmd: str):
    return all(char not in cmd for char in settings.CMD_BLACK_CHARS)


def shell_unlock_notice(user_id, user_state):
    unlocked_until = parse_iso_dt(user_state.get("shell_unlocked_until"))
    if unlocked_until:
        return tr(user_id, "console_unlocked", until=fmt_msk(unlocked_until))
    return tr(user_id, "console_unlocked_short")


@restricted
def prompt_vpn_links(update, context):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not vpn_user_allowed(user_id):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "vpn_only"),
        )
        show_main_panel(context, chat_id, user_id)
        return

    _, user_state = get_user_vpn_state(user_id)
    banned = vpn_banned_message(user_state)
    if banned:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "vpn_banned", until=fmt_msk(banned)))
        show_main_panel(context, chat_id, user_id)
        return

    if vpn_unlocked(user_state):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "choose_user"),
            reply_markup=build_vpn_users_keyboard(user_id),
        )
        return

    user_state["awaiting_code"] = True
    user_state.setdefault("attempts", 0)
    user_state.pop("last_success_at", None)
    set_user_vpn_state(user_id, user_state)
    send_tracked_text(
        context,
        chat_id,
        user_id,
        tr(user_id, "send_vpn_code"),
    )


@restricted
def prompt_shell_access(update, context):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not shell_user_allowed(user_id):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "console_only"),
        )
        show_main_panel(context, chat_id, user_id)
        return

    _, user_state = get_user_vpn_state(user_id)
    banned = shell_banned_message(user_state)
    if banned:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "console_banned", until=fmt_msk(banned)))
        show_main_panel(context, chat_id, user_id)
        return

    if shell_unlocked(user_state):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            shell_unlock_notice(user_id, user_state),
        )
        return

    user_state["awaiting_shell_code"] = True
    user_state["shell_attempts"] = int(user_state.get("shell_attempts", 0))
    set_user_vpn_state(user_id, user_state)
    send_tracked_text(
        context,
        chat_id,
        user_id,
        tr(user_id, "send_shell_code"),
    )


@restricted
def lock_shell_access(update, context, notice=None, show_panel=True):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    _, user_state = get_user_vpn_state(user_id)
    user_state["awaiting_shell_code"] = False
    user_state["shell_attempts"] = 0
    user_state.pop("shell_unlocked_until", None)
    set_user_vpn_state(user_id, user_state)
    notice = notice or tr(user_id, "console_locked")
    if show_panel:
        show_main_panel(context, chat_id, user_id, notice)
    else:
        send_tracked_text(context, chat_id, user_id, notice)


def make_qr_png(uri):
    fd, path = tempfile.mkstemp(prefix="vpn_qr_", suffix=".png")
    os.close(fd)
    try:
        proc = subprocess.run(
            ["qrencode", "-o", path, "-s", "8", "-m", "2", uri],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "qrencode failed")
        return path
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


@restricted
def prompt_vpn_delivery(update, context, profile_key):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not vpn_user_allowed(user_id):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "vpn_only"),
        )
        show_main_panel(context, chat_id, user_id)
        return

    _, user_state = get_user_vpn_state(user_id)
    banned = vpn_banned_message(user_state)
    if banned:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "vpn_banned", until=fmt_msk(banned)))
        show_main_panel(context, chat_id, user_id)
        return

    if not vpn_unlocked(user_state):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "unlock_keys_first"),
        )
        show_main_panel(context, chat_id, user_id)
        return

    try:
        profiles = load_vpn_profiles()
    except Exception as exc:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "failed_load_vpn", error=exc))
        show_main_panel(context, chat_id, user_id)
        return

    item = profiles.get(profile_key)
    if not item:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "profile_not_found"))
        show_main_panel(context, chat_id, user_id)
        return

    send_tracked_text(
        context,
        chat_id,
        user_id,
        tr(user_id, "choose_format", profile=item["display"]),
        reply_markup=build_vpn_delivery_keyboard(profile_key, user_id),
    )


@restricted
def send_vpn_links_for_user(update, context, profile_key, delivery="key"):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not vpn_user_allowed(user_id):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "vpn_only"),
        )
        show_main_panel(context, chat_id, user_id)
        return

    _, user_state = get_user_vpn_state(user_id)
    banned = vpn_banned_message(user_state)
    if banned:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "vpn_banned", until=fmt_msk(banned)))
        show_main_panel(context, chat_id, user_id)
        return

    if not vpn_unlocked(user_state):
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "unlock_keys_first"),
        )
        show_main_panel(context, chat_id, user_id)
        return

    try:
        profiles = load_vpn_profiles()
    except Exception as exc:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "failed_load_vpn", error=exc))
        show_main_panel(context, chat_id, user_id)
        return

    item = profiles.get(profile_key)
    if not item:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "profile_not_found"))
        show_main_panel(context, chat_id, user_id)
        return

    sent_any = False
    for idx, uri in enumerate(item["links"], start=1):
        title = item["display"] if len(item["links"]) == 1 else f"{item['display']} #{idx}"
        if delivery in {"key", "both"}:
            title_msg = send_tracked_text(context, chat_id, user_id, title)
            key_msg = send_tracked_text(
                context,
                chat_id,
                user_id,
                tg_fenced_pre(uri),
                parse_mode=ParseMode.MARKDOWN_V2,
                disable_web_page_preview=True,
            )
            schedule_secret_delete(context, chat_id, user_id, title_msg.message_id)
            schedule_secret_delete(context, chat_id, user_id, key_msg.message_id)
            sent_any = True
        if delivery in {"qr", "both"}:
            qr_path = None
            try:
                qr_path = make_qr_png(uri)
                qr_msg = send_tracked_photo(context, chat_id, user_id, qr_path, caption=title)
                schedule_secret_delete(context, chat_id, user_id, qr_msg.message_id)
                sent_any = True
            except Exception as exc:
                send_tracked_text(context, chat_id, user_id, tr(user_id, "failed_qr", error=exc))
            finally:
                try:
                    if qr_path and os.path.exists(qr_path):
                        os.unlink(qr_path)
                except OSError:
                    pass

    if sent_any and settings.SECRET_AUTO_DELETE_SECONDS > 0:
        minutes = max(1, settings.SECRET_AUTO_DELETE_SECONDS // 60)
        notice = tr(user_id, "vpn_sent_auto_delete", minutes=minutes)
    else:
        notice = tr(user_id, "vpn_sent")
    show_main_panel(context, chat_id, user_id, notice)


@restricted
def clear_dialog(update, context):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    delete_tracked_dialog(context, chat_id, user_id)
    show_main_panel(context, chat_id, user_id, tr(user_id, "dialog_cleared"))


@restricted
def handle_text(update, context):
    if not update.message:
        return

    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    _, user_state = get_user_vpn_state(user_id)

    if not user_state.get("awaiting_code") and not user_state.get("awaiting_shell_code"):
        if shell_unlocked(user_state) and shell_user_allowed(user_id):
            safe_delete_message(context.bot, chat_id, update.message.message_id)
            cmd = (update.message.text or "").strip()
            if not cmd:
                send_tracked_text(context, chat_id, user_id, shell_unlock_notice(user_id, user_state))
                return
            if cmd in {"exite_console", "exit_console"}:
                lock_shell_access(update, context, notice=tr(user_id, "console_closed"), show_panel=True)
                return
            if not __check_cmd(cmd):
                send_tracked_text(context, chat_id, user_id, tr(user_id, "cmd_illegal"))
                return
            if __do_cd(update, context):
                return
            __do_exec(cmd, update, context, is_script=False, need_filter_cmd=True)
            return
        show_main_panel(context, chat_id, user_id, tr(user_id, "use_buttons"))
        return

    safe_delete_message(context.bot, chat_id, update.message.message_id)

    code = (update.message.text or "").strip()

    if user_state.get("awaiting_code"):
        banned = vpn_banned_message(user_state)
        if banned:
            user_state["awaiting_code"] = False
            set_user_vpn_state(user_id, user_state)
            send_tracked_text(context, chat_id, user_id, tr(user_id, "vpn_banned", until=fmt_msk(banned)))
            show_main_panel(context, chat_id, user_id)
            return

        if settings.VPN_ACCESS_CODE and code == settings.VPN_ACCESS_CODE and vpn_user_allowed(user_id):
            user_state = {
                **user_state,
                "awaiting_code": False,
                "attempts": 0,
                "unlocked_until": (utcnow() + timedelta(minutes=settings.VPN_UNLOCK_MINUTES)).isoformat(),
                "last_success_at": utcnow().isoformat(),
                "tracked_message_ids": user_state.get("tracked_message_ids", []),
            }
            set_user_vpn_state(user_id, user_state)
            send_tracked_text(
                context,
                chat_id,
                user_id,
                tr(
                    user_id,
                    "code_accepted",
                    until=fmt_msk(parse_iso_dt(user_state["unlocked_until"])),
                ),
                reply_markup=build_vpn_users_keyboard(user_id),
            )
            return

        attempts = int(user_state.get("attempts", 0)) + 1
        if attempts >= 3:
            banned_until = utcnow() + timedelta(days=1)
            user_state["awaiting_code"] = False
            user_state["attempts"] = 0
            user_state["banned_until"] = banned_until.isoformat()
            set_user_vpn_state(user_id, user_state)
            send_tracked_text(
                context,
                chat_id,
                user_id,
                tr(user_id, "wrong_vpn_blocked", until=fmt_msk(banned_until)),
            )
            show_main_panel(context, chat_id, user_id)
            return

        user_state["attempts"] = attempts
        user_state["awaiting_code"] = True
        set_user_vpn_state(user_id, user_state)
        send_tracked_text(context, chat_id, user_id, tr(user_id, "wrong_code", left=3 - attempts))
        return

    banned = shell_banned_message(user_state)
    if banned:
        user_state["awaiting_shell_code"] = False
        set_user_vpn_state(user_id, user_state)
        send_tracked_text(context, chat_id, user_id, tr(user_id, "console_banned", until=fmt_msk(banned)))
        show_main_panel(context, chat_id, user_id)
        return

    if settings.SHELL_ACCESS_CODE and code == settings.SHELL_ACCESS_CODE and shell_user_allowed(user_id):
        user_state["awaiting_shell_code"] = False
        user_state["shell_attempts"] = 0
        user_state["shell_unlocked_until"] = (
            utcnow() + timedelta(minutes=settings.SHELL_UNLOCK_MINUTES)
        ).isoformat()
        set_user_vpn_state(user_id, user_state)
        send_tracked_text(
            context,
            chat_id,
            user_id,
            shell_unlock_notice(user_id, user_state),
        )
        return

    attempts = int(user_state.get("shell_attempts", 0)) + 1
    if attempts >= 3:
        banned_until = utcnow() + timedelta(days=1)
        user_state["awaiting_shell_code"] = False
        user_state["shell_attempts"] = 0
        user_state["shell_banned_until"] = banned_until.isoformat()
        set_user_vpn_state(user_id, user_state)
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "wrong_shell_blocked", until=fmt_msk(banned_until)),
        )
        show_main_panel(context, chat_id, user_id)
        return

    user_state["shell_attempts"] = attempts
    user_state["awaiting_shell_code"] = True
    set_user_vpn_state(user_id, user_state)
    send_tracked_text(context, chat_id, user_id, tr(user_id, "wrong_code", left=3 - attempts))


@restricted
def shortcut_cb(update, context):
    query = update.callback_query
    query.answer()
    cmd = query.data
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    delete_callback_message(update, context)

    if cmd == settings.LANGUAGE_CALLBACK:
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "language_choose"),
            reply_markup=build_language_keyboard(user_id),
        )
        return
    if cmd.startswith(settings.LANGUAGE_SET_CALLBACK_PREFIX):
        lang = cmd[len(settings.LANGUAGE_SET_CALLBACK_PREFIX) :]
        set_user_language(user_id, lang)
        show_main_panel(context, chat_id, user_id, tr(user_id, "language_set"))
        return
    if cmd == settings.HELP_CALLBACK:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "help"))
        show_main_panel(context, chat_id, user_id)
        return
    if cmd == settings.TRAFFIC_CALLBACK:
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "choose_traffic"),
            reply_markup=build_traffic_keyboard(user_id),
        )
        return
    if cmd.startswith(settings.TRAFFIC_MODE_CALLBACK_PREFIX):
        mode = cmd[len(settings.TRAFFIC_MODE_CALLBACK_PREFIX) :]
        traffic_cmd = TRAFFIC_COMMANDS.get(mode)
        if not traffic_cmd:
            send_tracked_text(context, chat_id, user_id, tr(user_id, "traffic_not_found"))
            show_main_panel(context, chat_id, user_id)
            return
        try:
            __do_exec(traffic_cmd, update, context, is_script=False, need_filter_cmd=False)
        except Exception as exc:
            logger.exception("traffic report failed: %s", mode)
            send_tracked_text(context, chat_id, user_id, tr(user_id, "traffic_failed", error=exc))
        show_main_panel(context, chat_id, user_id)
        return
    if cmd == settings.VPN_LINKS_CALLBACK:
        prompt_vpn_links(update, context)
        return
    if cmd == settings.VPN_PROFILE_LIST_CALLBACK:
        send_tracked_text(
            context,
            chat_id,
            user_id,
            tr(user_id, "choose_user"),
            reply_markup=build_vpn_users_keyboard(user_id),
        )
        return
    if cmd == settings.VPN_BACK_CALLBACK:
        show_main_panel(context, chat_id, user_id)
        return
    if cmd == settings.SHELL_CALLBACK:
        prompt_shell_access(update, context)
        return
    if cmd == settings.LOCK_SHELL_CALLBACK:
        lock_shell_access(update, context)
        return
    if cmd == settings.CLEAR_DIALOG_CALLBACK:
        clear_dialog(update, context)
        return
    if cmd.startswith(settings.VPN_USER_CALLBACK_PREFIX):
        prompt_vpn_delivery(update, context, cmd[len(settings.VPN_USER_CALLBACK_PREFIX) :])
        return
    if cmd.startswith(settings.VPN_ACTION_CALLBACK_PREFIX):
        parts = cmd[len(settings.VPN_ACTION_CALLBACK_PREFIX) :].split(":", 1)
        if len(parts) != 2:
            send_tracked_text(context, chat_id, user_id, tr(user_id, "vpn_action_not_found"))
            show_main_panel(context, chat_id, user_id)
            return
        delivery, profile_key = parts
        send_vpn_links_for_user(update, context, profile_key, delivery=delivery)
        return
    if cmd not in settings.SC_MENU_ITEM_CMDS:
        send_tracked_text(context, chat_id, user_id, tr(user_id, "cmd_illegal"))
        show_main_panel(context, chat_id, user_id)
        return

    cmd_info = settings.SC_MENU_ITEM_CMDS[cmd]
    is_script = cmd_info[2] if len(cmd_info) >= 3 else False
    notice = None
    try:
        __do_exec(cmd, update, context, is_script=is_script, need_filter_cmd=False)
    except Exception as exc:
        logger.exception("shortcut command failed: %s", cmd)
        send_tracked_text(context, chat_id, user_id, tr(user_id, "action_failed", error=exc))
        notice = tr(user_id, "last_action_failed")
    show_main_panel(context, chat_id, user_id, notice)


def send_job_text(context, chat_id, user_id, text):
    if not text:
        return
    if text.startswith("__PRE__\n"):
        wrapped = tg_fenced_pre(text[len("__PRE__\n") :])
        if len(wrapped) < 3500:
            send_tracked_text(
                context,
                chat_id,
                user_id,
                wrapped,
                parse_mode=ParseMode.MARKDOWN_V2,
                disable_web_page_preview=True,
            )
            return
    send_tracked_text(context, chat_id, user_id, text[: constants.MAX_MESSAGE_LENGTH // 2])


def send_to_alert_users(context, text):
    for chat_id in settings.ALERT_USERS:
        if chat_id == -999999:
            continue
        try:
            send_job_text(context, chat_id, chat_id, text)
        except Exception:
            logger.exception("failed to send alert to %s", chat_id)


def load_health_json():
    proc = delegator.run(HEALTH_JSON_CMD)
    if proc.return_code != 0:
        return {"ok": False, "issues": [f"health helper failed: {(proc.err or proc.out).strip()}"]}
    try:
        return json.loads(proc.out or "{}")
    except Exception as exc:
        return {"ok": False, "issues": [f"health helper returned invalid json: {exc}"]}


def alerts_job(context):
    if not settings.ALERTS_ENABLED:
        return
    data = load_health_json()
    issues = data.get("issues") or []
    signature = "\n".join(sorted(issues))
    state = load_vpn_state()
    alert_state = state.setdefault("__alerts__", {})
    last_signature = alert_state.get("last_signature", "")
    last_sent_at = parse_iso_dt(alert_state.get("last_sent_at"))
    now = utcnow()
    should_repeat = bool(
        last_sent_at and (now - last_sent_at).total_seconds() >= settings.ALERT_REPEAT_SECONDS
    )

    if signature:
        if signature != last_signature or should_repeat or not last_sent_at:
            text = "Server alert\n\n" + "\n".join(f"- {item}" for item in issues)
            send_to_alert_users(context, text)
            alert_state["last_signature"] = signature
            alert_state["last_sent_at"] = now.isoformat()
            state["__alerts__"] = alert_state
            save_vpn_state(state)
        return

    if last_signature:
        send_to_alert_users(context, "Server alert resolved. Current health is OK.")
        alert_state["last_signature"] = ""
        alert_state["last_sent_at"] = now.isoformat()
        state["__alerts__"] = alert_state
        save_vpn_state(state)


def daily_report_job(context):
    if not settings.DAILY_REPORT_ENABLED:
        return
    proc = delegator.run(DAILY_REPORT_CMD)
    if proc.return_code != 0:
        text = "Daily report failed:\n" + (proc.err or proc.out or "unknown error")
    else:
        text = proc.out or "Daily report is empty."
    send_to_alert_users(context, text)


def schedule_jobs(updater):
    job_queue = updater.job_queue
    if settings.ALERTS_ENABLED:
        job_queue.run_repeating(
            alerts_job,
            interval=settings.ALERT_INTERVAL_SECONDS,
            first=60,
            name="health-alerts",
        )
    if settings.DAILY_REPORT_ENABLED:
        now = datetime.now(MSK)
        target = now.replace(
            hour=settings.DAILY_REPORT_HOUR_MSK,
            minute=settings.DAILY_REPORT_MINUTE_MSK,
            second=0,
            microsecond=0,
        )
        if target <= now:
            target += timedelta(days=1)
        first = max(60, int((target - now).total_seconds()))
        job_queue.run_repeating(
            daily_report_job,
            interval=24 * 60 * 60,
            first=first,
            name="daily-report",
        )


def main():
    updater = Updater(
        settings.TOKEN, use_context=True, request_kwargs=settings.REQUEST_KWARGS
    )

    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("help", start))
    dp.add_handler(CallbackQueryHandler(shortcut_cb, run_async=True))
    dp.add_handler(MessageHandler(Filters.text & (~Filters.command), handle_text))

    dp.add_error_handler(error)
    schedule_jobs(updater)
    if settings.IS_HEROKU:
        updater.start_webhook(
            listen="0.0.0.0",
            port=settings.PORT,
            url_path=settings.TOKEN,
            webhook_url="https://{}.herokuapp.com/{}".format(
                settings.HEROKU_APP_NAME, settings.TOKEN
            ),
        )
    else:
        updater.start_polling()
    logger.info("Telegram shell bot started.")
    updater.idle()


if __name__ == "__main__":
    os.makedirs(settings.UPLOAD_PATH, exist_ok=True)
    validate_settings()
    main()


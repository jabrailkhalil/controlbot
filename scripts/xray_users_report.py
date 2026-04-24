#!/usr/bin/env python3
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tgbot_env import load_env
from zoneinfo import ZoneInfo

load_env()

XRAY_BIN = '/usr/local/bin/xray'
CFG_PATH = Path('/usr/local/etc/xray/config.json')
STATE_PATH = Path('/var/lib/xray/user_traffic_state.json')
SERVER = os.environ.get('XRAY_API_SERVER', '127.0.0.1:10085')
TZ = ZoneInfo('Europe/Moscow')
STATE_VERSION = 2
PRE = '__PRE__\n'
OLD_TO_NEW = {}
DISPLAY_ALIASES = {}


def human_cell(n: int) -> str:
    if n < 1024:
        return f'{n}B'
    units = ['K', 'M', 'G', 'T']
    v = float(n)
    for unit in units:
        v /= 1024.0
        if v < 1024.0 or unit == units[-1]:
            return f'{v:.1f}{unit}'
    return f'{n}B'


def normalize_user(user: str) -> str:
    return OLD_TO_NEW.get(user, user)


def display_name(user: str) -> str:
    user = normalize_user(user)
    if user in DISPLAY_ALIASES:
        return DISPLAY_ALIASES[user]
    if user.startswith('tcp-profile-'):
        rest = user[len('tcp-profile-'):]
        m = re.match(r'^\d+-(.+)$', rest)
        if m:
            return m.group(1)
        return rest
    return user


def sort_key(user: str):
    name = display_name(user)
    m = re.match(r'^(.*?)-(\d+)$', name)
    if m:
        return (m.group(1), int(m.group(2)))
    return (name, 0)


def query_raw_stats():
    proc = subprocess.run(
        [XRAY_BIN, 'api', 'statsquery', f'--server={SERVER}', '-pattern', 'user>>>'],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        raise SystemExit('xray stats unavailable')
    data = json.loads(proc.stdout or '{}')
    raw = {}
    for item in data.get('stat', []):
        name = item.get('name', '')
        value = int(item.get('value', 0))
        parts = name.split('>>>')
        if len(parts) < 4 or parts[0] != 'user':
            continue
        user = normalize_user(parts[1])
        direction = parts[3]
        raw.setdefault(user, {'uplink': 0, 'downlink': 0})
        if direction in ('uplink', 'downlink'):
            raw[user][direction] = value
    return raw


def load_config_users():
    cfg = json.loads(CFG_PATH.read_text(encoding='utf-8'))
    users = []
    for ib in cfg.get('inbounds', []):
        for client in ib.get('settings', {}).get('clients', []):
            email = client.get('email')
            if email:
                users.append(normalize_user(email))
    return users


def load_state():
    if not STATE_PATH.exists():
        return {'version': STATE_VERSION, 'created_at': None, 'updated_at': None, 'users': {}}
    data = json.loads(STATE_PATH.read_text(encoding='utf-8'))
    if data.get('version') != STATE_VERSION:
        return {'version': STATE_VERSION, 'created_at': None, 'updated_at': None, 'users': {}}
    users = data.get('users', {})
    migrated = {}
    for k, v in users.items():
        migrated[normalize_user(k)] = v
    data['users'] = migrated
    return data


def effective_totals(state_user, raw_user):
    if not state_user:
        return 0, 0
    raw_user = raw_user or {'uplink': 0, 'downlink': 0}
    def calc(direction):
        total = int(state_user.get(f'total_{direction}', 0))
        last_raw = int(state_user.get(f'last_raw_{direction}', 0))
        cur = int(raw_user.get(direction, 0))
        delta = cur - last_raw if cur >= last_raw else cur
        return total + max(delta, 0)
    return calc('uplink'), calc('downlink')


def load_last_seen():
    proc = subprocess.run(
        ['journalctl', '-u', 'xray', '--since', '7 days ago', '--no-pager', '-o', 'cat'],
        capture_output=True, text=True, check=False,
    )
    last = {}
    pat = re.compile(r'^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}).* email: (\S+)$')
    for line in proc.stdout.splitlines():
        m = pat.search(line.strip())
        if not m:
            continue
        ts = datetime.strptime(m.group(1), '%Y/%m/%d %H:%M:%S').replace(tzinfo=timezone.utc).astimezone(TZ)
        user = normalize_user(m.group(2))
        last[user] = ts
    return last


def status_code(last_seen, now):
    if not last_seen:
        return '--'
    delta = now - last_seen
    if delta <= timedelta(minutes=5):
        return 'on'
    if delta <= timedelta(hours=1):
        return '1h'
    if delta <= timedelta(days=1):
        return '24h'
    return 'idle'


def fmt_since(s):
    if not s:
        return 'n/a'
    dt = datetime.fromisoformat(s).astimezone(TZ)
    return dt.strftime('%m-%d %H:%M MSK')


def fmt_last(dt, now):
    if not dt:
        return '--'
    if dt.date() == now.date():
        return dt.strftime('%H:%M')
    return dt.strftime('%m-%d')


def main():
    users = sorted(load_config_users(), key=sort_key)
    state = load_state()
    raw = query_raw_stats()
    last_seen = load_last_seen()
    now = datetime.now(TZ)

    lines = []
    lines.append('since {}'.format(fmt_since(state.get('created_at'))))
    lines.append('')
    header = '{:<10} {:>7} {:>7} {:>7} {:>4} {:>5}'.format('prof', 'sum', 'up', 'down', 'st', 'last')
    lines.append(header)
    lines.append('-' * len(header))
    for user in users:
        up, down = effective_totals(state.get('users', {}).get(user), raw.get(user))
        total = up + down
        seen = last_seen.get(user)
        lines.append('{:<10} {:>7} {:>7} {:>7} {:>4} {:>5}'.format(
            display_name(user), human_cell(total), human_cell(up), human_cell(down), status_code(seen, now), fmt_last(seen, now)
        ))
    print(PRE + '\n'.join(lines))


if __name__ == '__main__':
    main()



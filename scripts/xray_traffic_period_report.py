#!/usr/bin/env python3
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

CFG_PATH = Path('/usr/local/etc/xray/config.json')
STATE_PATH = Path('/var/lib/xray/user_traffic_state.json')
TZ = ZoneInfo('Europe/Moscow')
PRE = '__PRE__\n'
OLD_TO_NEW = {}
DISPLAY_ALIASES = {}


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
        return {'users': {}, 'periods': {'days': {}, 'months': {}}}
    return json.loads(STATE_PATH.read_text(encoding='utf-8'))


def merge_period_bucket(bucket):
    merged = {}
    for raw_user, vals in bucket.items():
        user = normalize_user(raw_user)
        item = merged.setdefault(user, {'uplink': 0, 'downlink': 0})
        item['uplink'] += int(vals.get('uplink', 0))
        item['downlink'] += int(vals.get('downlink', 0))
    return merged


def cumulative_bucket(state):
    merged = {}
    for raw_user, vals in state.get('users', {}).items():
        user = normalize_user(raw_user)
        item = merged.setdefault(user, {'uplink': 0, 'downlink': 0})
        item['uplink'] += int(vals.get('total_uplink', 0))
        item['downlink'] += int(vals.get('total_downlink', 0))
    return merged


def fmt_since(value):
    if not value:
        return 'n/a'
    return datetime.fromisoformat(value).astimezone(TZ).strftime('%m-%d %H:%M MSK')


def print_table(title, users, bucket, top_only=False):
    rows = []
    for user in users:
        vals = bucket.get(user, {})
        up = int(vals.get('uplink', 0))
        down = int(vals.get('downlink', 0))
        total = up + down
        if top_only and total == 0:
            continue
        rows.append((user, total, up, down))
    if top_only:
        rows.sort(key=lambda row: row[1], reverse=True)
        rows = rows[:8]
    else:
        rows.sort(key=lambda row: sort_key(row[0]))

    lines = [title, '']
    header = '{:<10} {:>7} {:>7} {:>7}'.format('prof', 'sum', 'up', 'down')
    lines.append(header)
    lines.append('-' * len(header))
    if not rows:
        lines.append('no data yet')
    for user, total, up, down in rows:
        lines.append(
            '{:<10} {:>7} {:>7} {:>7}'.format(
                display_name(user), human_cell(total), human_cell(up), human_cell(down)
            )
        )
    print(PRE + '\n'.join(lines))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'today'
    now = datetime.now(TZ)
    state = load_state()
    users = sorted(set(load_config_users()) | {normalize_user(u) for u in state.get('users', {})}, key=sort_key)
    periods = state.get('periods', {})

    if mode == 'today':
        key = now.strftime('%Y-%m-%d')
        bucket = merge_period_bucket(periods.get('days', {}).get(key, {}))
        print_table(f'traffic today {key}\nperiod data since {fmt_since(state.get("periods_created_at"))}', users, bucket)
        return

    if mode == 'month':
        key = now.strftime('%Y-%m')
        bucket = merge_period_bucket(periods.get('months', {}).get(key, {}))
        print_table(f'traffic month {key}\nperiod data since {fmt_since(state.get("periods_created_at"))}', users, bucket)
        return

    if mode == 'top':
        bucket = cumulative_bucket(state)
        print_table(f'top traffic\nsince {fmt_since(state.get("created_at"))}', users, bucket, top_only=True)
        return

    raise SystemExit('usage: xray_traffic_period_report.py [today|month|top]')


if __name__ == '__main__':
    main()


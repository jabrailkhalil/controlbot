#!/usr/bin/env python3
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from tgbot_env import load_env
from zoneinfo import ZoneInfo

load_env()

XRAY_BIN = '/usr/local/bin/xray'
STATE_PATH = Path('/var/lib/xray/user_traffic_state.json')
SERVER = os.environ.get('XRAY_API_SERVER', '127.0.0.1:10085')
STATE_VERSION = 2
TZ = ZoneInfo('Europe/Moscow')


def query_raw_stats():
    proc = subprocess.run(
        [XRAY_BIN, 'api', 'statsquery', f'--server={SERVER}', '-pattern', 'user>>>'],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.strip() or proc.stdout.strip() or 'statsquery failed')
    data = json.loads(proc.stdout or '{}')
    raw = {}
    for item in data.get('stat', []):
        name = item.get('name', '')
        value = int(item.get('value', 0))
        parts = name.split('>>>')
        if len(parts) < 4 or parts[0] != 'user':
            continue
        user = parts[1]
        direction = parts[3]
        raw.setdefault(user, {'uplink': 0, 'downlink': 0})
        if direction in ('uplink', 'downlink'):
            raw[user][direction] = value
    return raw


def blank_state(ts):
    return {
        'version': STATE_VERSION,
        'created_at': ts.isoformat(),
        'updated_at': ts.isoformat(),
        'users': {},
        'periods': {'days': {}, 'months': {}},
        'periods_created_at': ts.isoformat(),
    }


def load_state(ts):
    if not STATE_PATH.exists():
        return blank_state(ts)
    data = json.loads(STATE_PATH.read_text(encoding='utf-8'))
    if data.get('version') != STATE_VERSION:
        return blank_state(ts)
    data.setdefault('periods', {'days': {}, 'months': {}})
    data['periods'].setdefault('days', {})
    data['periods'].setdefault('months', {})
    data.setdefault('periods_created_at', ts.isoformat())
    return data


def add_period_delta(state, user, direction, delta, ts):
    if delta <= 0:
        return
    local_ts = ts.astimezone(TZ)
    day_key = local_ts.strftime('%Y-%m-%d')
    month_key = local_ts.strftime('%Y-%m')
    for bucket_name, key in (('days', day_key), ('months', month_key)):
        bucket = state.setdefault('periods', {}).setdefault(bucket_name, {}).setdefault(key, {})
        item = bucket.setdefault(user, {'uplink': 0, 'downlink': 0})
        item[direction] = int(item.get(direction, 0)) + delta


def prune_periods(state):
    periods = state.setdefault('periods', {'days': {}, 'months': {}})
    days = periods.setdefault('days', {})
    months = periods.setdefault('months', {})
    for key in sorted(days)[:-45]:
        days.pop(key, None)
    for key in sorted(months)[:-14]:
        months.pop(key, None)


def main():
    ts = datetime.now(timezone.utc)
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw = query_raw_stats()
    state = load_state(ts)
    users = state.setdefault('users', {})

    for user, cur in raw.items():
        prev = users.get(user)
        if not prev:
            users[user] = {
                'total_uplink': 0,
                'total_downlink': 0,
                'last_raw_uplink': int(cur.get('uplink', 0)),
                'last_raw_downlink': int(cur.get('downlink', 0)),
            }
            continue

        for direction in ('uplink', 'downlink'):
            prev_total = int(prev.get(f'total_{direction}', 0))
            prev_raw = int(prev.get(f'last_raw_{direction}', 0))
            cur_raw = int(cur.get(direction, 0))
            delta = cur_raw - prev_raw if cur_raw >= prev_raw else cur_raw
            prev[f'total_{direction}'] = prev_total + delta
            prev[f'last_raw_{direction}'] = cur_raw
            add_period_delta(state, user, direction, max(delta, 0), ts)

    prune_periods(state)
    state['updated_at'] = ts.isoformat()
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=str(STATE_PATH.parent), delete=False) as tmp:
        json.dump(state, tmp, indent=2, ensure_ascii=False)
        tmp.write('\n')
        tmp_path = tmp.name
    os.replace(tmp_path, STATE_PATH)
    print(f'OK {STATE_PATH}')


if __name__ == '__main__':
    main()



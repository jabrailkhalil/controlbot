#!/usr/bin/env python3
import argparse
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from tgbot_env import load_env
from zoneinfo import ZoneInfo

load_env()

TZ = ZoneInfo('Europe/Moscow')
PRE = '__PRE__\n'
STATE_PATH = Path('/var/lib/xray/user_traffic_state.json')
PUBLIC_DOMAIN = os.environ.get('PUBLIC_DOMAIN', 'example.com')
CERT_PATH = Path(os.environ.get('CERT_PATH', f'/etc/letsencrypt/live/{PUBLIC_DOMAIN}/fullchain.pem'))
SERVICES = {
    'vpn': 'xray',
    'web': 'nginx',
    'admin': 'tgbot',
    'guard': 'the-guard-bot',
    'welcome': 'welcome-bot',
}
OLD_TO_NEW = {}
DISPLAY_ALIASES = {}


def run(cmd, timeout=10):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def service_state(service):
    proc = run(['systemctl', 'is-active', service], timeout=5)
    return (proc.stdout or proc.stderr).strip() or 'unknown'


def site_code():
    proc = run(
        [
            'curl',
            '-ksS',
            '--resolve',
            f'{PUBLIC_DOMAIN}:443:127.0.0.1',
            '-o',
            '/dev/null',
            '-w',
            '%{http_code}',
            f'https://{PUBLIC_DOMAIN}/',
        ],
        timeout=10,
    )
    if proc.returncode != 0:
        return 'ERR'
    return (proc.stdout or '').strip() or 'ERR'


def cert_days_left():
    if not CERT_PATH.exists():
        return None
    proc = run(['openssl', 'x509', '-enddate', '-noout', '-in', str(CERT_PATH)], timeout=5)
    if proc.returncode != 0:
        return None
    value = proc.stdout.strip().split('=', 1)[-1]
    try:
        expires = datetime.strptime(value, '%b %d %H:%M:%S %Y %Z').replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return int((expires - datetime.now(timezone.utc)).total_seconds() // 86400)


def stats_age_minutes():
    if not STATE_PATH.exists():
        return None
    try:
        data = json.loads(STATE_PATH.read_text(encoding='utf-8'))
        updated = datetime.fromisoformat(data.get('updated_at', ''))
    except Exception:
        updated = datetime.fromtimestamp(STATE_PATH.stat().st_mtime, tz=timezone.utc)
    return int((datetime.now(timezone.utc) - updated).total_seconds() // 60)


def memory_mb():
    values = {}
    with open('/proc/meminfo', encoding='utf-8') as fh:
        for line in fh:
            parts = line.split()
            if len(parts) >= 2:
                values[parts[0].rstrip(':')] = int(parts[1]) // 1024
    return values.get('MemTotal', 0), values.get('MemAvailable', 0)


def xray_config_ok():
    proc = run(['/usr/local/bin/xray', 'run', '-test', '-config', '/usr/local/etc/xray/config.json'], timeout=15)
    return proc.returncode == 0


def normalize_user(user):
    return OLD_TO_NEW.get(user, user)


def display_name(user):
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


def human_cell(n):
    if n < 1024:
        return f'{n}B'
    units = ['K', 'M', 'G', 'T']
    v = float(n)
    for unit in units:
        v /= 1024.0
        if v < 1024.0 or unit == units[-1]:
            return f'{v:.1f}{unit}'
    return f'{n}B'


def traffic_top(limit=5):
    if not STATE_PATH.exists():
        return []
    data = json.loads(STATE_PATH.read_text(encoding='utf-8'))
    merged = {}
    for raw_user, vals in data.get('users', {}).items():
        user = normalize_user(raw_user)
        item = merged.setdefault(user, {'up': 0, 'down': 0})
        item['up'] += int(vals.get('total_uplink', 0))
        item['down'] += int(vals.get('total_downlink', 0))
    rows = []
    for user, vals in merged.items():
        total = vals['up'] + vals['down']
        rows.append((display_name(user), total))
    rows.sort(key=lambda item: item[1], reverse=True)
    return rows[:limit]


def collect(deep=False):
    service_states = {label: service_state(svc) for label, svc in SERVICES.items()}
    code = site_code()
    cert_days = cert_days_left()
    stats_age = stats_age_minutes()
    disk = shutil.disk_usage('/')
    disk_pct = int(disk.used * 100 / disk.total)
    mem_total, mem_available = memory_mb()
    load1 = os.getloadavg()[0]
    config_ok = xray_config_ok() if deep else None

    issues = []
    for label, state in service_states.items():
        if state != 'active':
            issues.append(f'{label} service is {state}')
    if code != '200':
        issues.append(f'site HTTPS check returned {code}')
    if disk_pct >= 85:
        issues.append(f'disk usage is {disk_pct}%')
    if cert_days is None:
        issues.append('certificate expiry is unknown')
    elif cert_days <= 14:
        issues.append(f'certificate expires in {cert_days}d')
    if stats_age is None:
        issues.append('traffic stats snapshot is missing')
    elif stats_age > 15:
        issues.append(f'traffic stats snapshot is stale: {stats_age}m')
    if mem_available and mem_available < 150:
        issues.append(f'available memory is low: {mem_available}M')
    if config_ok is False:
        issues.append('xray config test failed')

    return {
        'ok': not issues,
        'issues': issues,
        'services': service_states,
        'site_code': code,
        'cert_days': cert_days,
        'stats_age_min': stats_age,
        'disk_pct': disk_pct,
        'disk_used_gb': round(disk.used / 1024 / 1024 / 1024, 1),
        'disk_total_gb': round(disk.total / 1024 / 1024 / 1024, 1),
        'mem_total_mb': mem_total,
        'mem_available_mb': mem_available,
        'load1': load1,
        'xray_config_ok': config_ok,
    }


def fmt_state(state):
    return 'up' if state == 'active' else state


def print_report(deep=True):
    data = collect(deep=deep)
    svc = data['services']
    if data.get('xray_config_ok') is True:
        config_state = 'ok'
    elif data.get('xray_config_ok') is False:
        config_state = 'fail'
    else:
        config_state = 'skip'
    lines = []
    lines.append('health {}'.format('OK' if data['ok'] else 'ISSUES'))
    lines.append('')
    lines.append('vpn   {} | config {}'.format(fmt_state(svc['vpn']), config_state))
    lines.append('site  https {} | nginx {} | cert {}d'.format(
        data['site_code'], fmt_state(svc['web']), data['cert_days'] if data['cert_days'] is not None else '?'
    ))
    lines.append('bots  admin {} | guard {} | welcome {}'.format(
        fmt_state(svc['admin']), fmt_state(svc['guard']), fmt_state(svc['welcome'])
    ))
    lines.append('sys   disk {}% | ram {}M free | load {:.2f}'.format(
        data['disk_pct'], data['mem_available_mb'], data['load1']
    ))
    lines.append('stats {}m ago'.format(data['stats_age_min'] if data['stats_age_min'] is not None else '?'))
    if data['issues']:
        lines.append('')
        lines.append('issues')
        for item in data['issues']:
            lines.append('- ' + item)
    print(PRE + '\n'.join(lines))


def print_daily():
    data = collect(deep=False)
    now = datetime.now(TZ).strftime('%Y-%m-%d %H:%M MSK')
    lines = [f'daily {now}', '']
    lines.append('health {}'.format('OK' if data['ok'] else 'ISSUES'))
    lines.append('vpn {} | site {} | bots {}/{}/{}'.format(
        fmt_state(data['services']['vpn']),
        data['site_code'],
        fmt_state(data['services']['admin']),
        fmt_state(data['services']['guard']),
        fmt_state(data['services']['welcome']),
    ))
    lines.append('disk {}% | cert {}d | stats {}m'.format(
        data['disk_pct'],
        data['cert_days'] if data['cert_days'] is not None else '?',
        data['stats_age_min'] if data['stats_age_min'] is not None else '?',
    ))
    lines.append('')
    lines.append('top traffic')
    top = traffic_top()
    if not top:
        lines.append('no data')
    for name, total in top:
        lines.append('{:<10} {}'.format(name, human_cell(total)))
    if data['issues']:
        lines.append('')
        lines.append('issues')
        for item in data['issues']:
            lines.append('- ' + item)
    print(PRE + '\n'.join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--daily', action='store_true')
    args = parser.parse_args()

    if args.json:
        print(json.dumps(collect(deep=False), ensure_ascii=False))
        return
    if args.daily:
        print_daily()
        return
    print_report(deep=True)


if __name__ == '__main__':
    main()



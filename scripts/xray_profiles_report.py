#!/usr/bin/env python3
import json
import re
from pathlib import Path

CFG_PATH = Path('/usr/local/etc/xray/config.json')
PRE = '__PRE__\n'
DISPLAY_ALIASES = {}


def display_name(user: str) -> str:
    if user in DISPLAY_ALIASES:
        return DISPLAY_ALIASES[user]
    if user.startswith('tcp-profile-'):
        rest = user[len('tcp-profile-'):]
        m = re.match(r'^\d+-(.+)$', rest)
        if m:
            return m.group(1)
        return rest
    return user


def mask_uuid(u: str) -> str:
    if len(u) < 8:
        return u
    return u[:8] + '...'


def sort_key(user: str):
    name = display_name(user)
    m = re.match(r'^(.*?)-(\d+)$', name)
    if m:
        return (m.group(1), int(m.group(2)))
    return (name, 0)


def main():
    cfg = json.loads(CFG_PATH.read_text(encoding='utf-8'))
    rows = []
    for ib in cfg.get('inbounds', []):
        if ib.get('protocol') != 'vless':
            continue
        for c in ib.get('settings', {}).get('clients', []):
            user = c.get('email') or '-'
            rows.append((display_name(user), mask_uuid(c.get('id', '-')), c.get('flow', '-')))
    rows.sort(key=lambda x: sort_key(x[0]))
    lines = []
    lines.append('profiles')
    lines.append('')
    header = '{:<10} {:<12} {:<16}'.format('name', 'uuid', 'flow')
    lines.append(header)
    lines.append('-' * len(header))
    for name, uid, flow in rows:
        lines.append('{:<10} {:<12} {:<16}'.format(name, uid, flow))
    print(PRE + '\n'.join(lines))


if __name__ == '__main__':
    main()


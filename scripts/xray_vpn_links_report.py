#!/usr/bin/env python3
import json
import os
import re
import subprocess
from pathlib import Path
from tgbot_env import load_env

load_env()
from urllib.parse import quote

CFG_PATH = Path('/usr/local/etc/xray/config.json')
XRAY_BIN = '/usr/local/bin/xray'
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


def get_public_key(private_key: str) -> str:
    proc = subprocess.run([XRAY_BIN, 'x25519', '-i', private_key], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.strip() or proc.stdout.strip() or 'x25519 failed')
    for line in proc.stdout.splitlines():
        if 'Password (PublicKey):' in line:
            return line.split(':', 1)[1].strip()
    raise SystemExit('public key not found')


def main():
    cfg = json.loads(CFG_PATH.read_text(encoding='utf-8'))
    inbound = next((ib for ib in cfg.get('inbounds', []) if ib.get('tag') == 'reality-tcp-443-main'), None)
    if not inbound:
        raise SystemExit('reality inbound not found')
    reality = inbound.get('streamSettings', {}).get('realitySettings', {})
    server_name = os.environ.get('VPN_PUBLIC_HOST') or (reality.get('serverNames') or ['example.com'])[0]
    public_key = get_public_key(reality.get('privateKey', ''))
    short_ids = reality.get('shortIds', [])
    clients = inbound.get('settings', {}).get('clients', [])

    lines = ['vpn links', '']
    for idx, client in enumerate(clients):
        name = display_name(client.get('email', f'profile-{idx+1}'))
        sid = short_ids[idx] if idx < len(short_ids) else ''
        flow = client.get('flow', 'xtls-rprx-vision')
        uuid = client.get('id', '')
        params = [
            'security=reality',
            'type=tcp',
            f'flow={quote(flow, safe="")}',
            f'sni={quote(server_name, safe="")}',
            'fp=chrome',
            f'pbk={quote(public_key, safe="")}',
            f'sid={quote(sid, safe="")}',
        ]
        uri = f'vless://{uuid}@{server_name}:443?' + '&'.join(params) + f'#{quote(name, safe="")}'
        lines.append(name)
        lines.append(uri)
        lines.append('')
    print(PRE + '\n'.join(lines).rstrip())


if __name__ == '__main__':
    main()



#!/usr/bin/env python3
"""Build 7035k = 7035h (Wi-Fi fixed) + auto-enable SSH with our public key.

Starts from the validated 7035h payload (37 addon entries, trustcache with the
supplicant CDHash, args 997 B).  Appends three non-Mach-O files to the addon (no
trustcache change):
  Library/LaunchDaemons/org.unixnu.remote-access.plist
  Library/Application Support/UniXNU/AutoLogin/enable-ssh.sh
  Library/Application Support/UniXNU/AutoLogin/authorized_keys
The daemon runs as root at boot: writes host keys/config if missing, installs the
public key for uke (501), adds uke to com.apple.access_ssh, enables and bootstraps
com.openssh.sshd, and logs to /Users/Shared/unixnu-remote-access.log.
"""
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tomllib
import zlib
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
OUT = ROOT / 'build' / 'images-clean'
BASE = OUT / 'payload-clean-addon-7035h.img'
BASE_VB = OUT / 'vendor_boot-clean-addon-7035h.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
TAG = '7035k'
PREFIX = 'NGPUADD2'
PAYLOAD_SIZE = 83886080


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def pad(b):
    return b + bytes(-len(b) % 8)


def read_addon(data):
    assert data[:8] == PREFIX.encode()
    count = struct.unpack_from('<I', data, 8)[0]
    total = struct.unpack_from('<Q', data, 16)[0]
    assert total == len(data)
    at, files = 24, []
    for _ in range(count):
        plen, mode, size, packed = struct.unpack_from('<IIQQ', data, at)
        at += 24
        name = data[at:at + plen].split(b'\0', 1)[0].decode()
        at += (plen + 7) & ~7
        body = zlib.decompress(data[at:at + packed])
        assert len(body) == size
        at += (packed + 7) & ~7
        files.append((name, mode, body))
    assert at == len(data)
    return files


def pack_addon(files):
    out = b''
    for name, mode, body in files:
        raw = name.encode() + b'\0'
        assert 2 <= len(raw) <= 160 and not name.startswith('/') and '..' not in name
        assert mode & ~0o777 == 0
        packed = zlib.compress(body, 9)
        out += struct.pack('<IIQQ', len(raw), mode, len(body), len(packed)) + pad(raw) + pad(packed)
    blob = PREFIX.encode() + struct.pack('<IIQ', len(files), 0, 24 + len(out)) + out
    assert struct.unpack_from('<Q', blob, 16)[0] == len(blob)
    return blob


SSH_PLIST = '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
\t<key>Label</key>
\t<string>org.unixnu.remote-access</string>
\t<key>ProgramArguments</key>
\t<array>
\t\t<string>/bin/sh</string>
\t\t<string>/Library/Application Support/UniXNU/AutoLogin/enable-ssh.sh</string>
\t</array>
\t<key>RunAtLoad</key>
\t<true/>
</dict>
</plist>
'''

ENABLE_SSH = r'''#!/bin/sh
# org.unixnu.remote-access: enable Remote Login for user uke (501) with the
# public key shipped beside this script.  Runs once as root at boot.
PATH=/usr/bin:/bin:/usr/sbin:/sbin
L=/Users/Shared/unixnu-remote-access.log
say() { echo "$(date -u '+%Y-%m-%dT%H:%M:%SZ') ssh: $*" >> "$L" 2>/dev/null; }
say "start"
mkdir -p /private/etc/ssh /Users/uke/.ssh
chmod 755 /private/etc/ssh 2>/dev/null
chown root:wheel /private/etc/ssh 2>/dev/null

# host keys (sshd-keygen-wrapper also does this, but make it deterministic)
if [ ! -f /private/etc/ssh/ssh_host_ed25519_key ]; then
  /usr/bin/ssh-keygen -q -t ed25519 -N '' -f /private/etc/ssh/ssh_host_ed25519_key >>"$L" 2>&1
  say "ed25519 host key rc=$?"
fi
if [ ! -f /private/etc/ssh/ssh_host_rsa_key ]; then
  /usr/bin/ssh-keygen -q -t rsa -b 3072 -N '' -f /private/etc/ssh/ssh_host_rsa_key >>"$L" 2>&1
  say "rsa host key rc=$?"
fi
chmod 600 /private/etc/ssh/ssh_host_*_key 2>/dev/null
chmod 644 /private/etc/ssh/ssh_host_*_key.pub 2>/dev/null

# our public key for uke
cp "/Library/Application Support/UniXNU/AutoLogin/authorized_keys" /Users/uke/.ssh/authorized_keys >>"$L" 2>&1
chown -R 501:20 /Users/uke/.ssh 2>/dev/null
chmod 700 /Users/uke/.ssh 2>/dev/null
chmod 600 /Users/uke/.ssh/authorized_keys 2>/dev/null
say "authorized_keys: $(wc -c < /Users/uke/.ssh/authorized_keys 2>/dev/null) bytes"

# default config if Remote Login has never been enabled
if [ ! -f /private/etc/ssh/sshd_config ]; then
  cat > /private/etc/ssh/sshd_config <<'EOF'
Port 22
ListenAddress 0.0.0.0
PermitRootLogin no
PubkeyAuthentication yes
AuthorizedKeysFile .ssh/authorized_keys
PasswordAuthentication yes
KbdInteractiveAuthentication yes
UsePAM yes
PidFile /private/var/run/sshd.pid
Subsystem sftp /usr/libexec/sftp-server
EOF
  say "wrote default sshd_config"
fi
/usr/sbin/sshd -t -f /private/etc/ssh/sshd_config >>"$L" 2>&1
say "sshd -t rc=$?"

# allow uke in the Remote Login access group, then enable + start sshd
/usr/sbin/dseditgroup -o edit -a uke -t user com.apple.access_ssh >>"$L" 2>&1
say "dseditgroup rc=$?"
/usr/sbin/systemsetup -setremotelogin on >>"$L" 2>&1
say "systemsetup rc=$?"
/bin/launchctl enable system/com.openssh.sshd >>"$L" 2>&1
say "launchctl enable rc=$?"
/bin/launchctl bootstrap system /System/Library/LaunchDaemons/ssh.plist >>"$L" 2>&1
say "launchctl bootstrap rc=$?"
i=0
while [ $i -lt 20 ]; do
  /usr/bin/nc -z 127.0.0.1 22 >/dev/null 2>&1 && break
  sleep 1; i=$((i+1))
done
say "port 22 ready after ${i}s"
say "launchctl: $(/bin/launchctl print system/com.openssh.sshd 2>&1 | head -4 | tr '\n' ' ')"
say "done"
exit 0
'''


def main():
    pub = (ROOT / 'tools' / 'ssh' / 'uke_ed25519.pub').read_text().strip() + '\n'
    assert pub.startswith('ssh-ed25519 ')
    base = BASE.read_bytes()
    assert len(base) == PAYLOAD_SIZE
    fs = PyFatFS(str(BASE), read_only=True)
    base_addon = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    base_tc = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    base_toml = fs.readbytes('/EFI/UniXNU/unixnu.toml')
    base_ads = {n: fs.readbytes('/EFI/UniXNU/Payloads/' + n) for n in fs.listdir('/EFI/UniXNU/Payloads')}
    fs.close()
    args = tomllib.loads(base_toml.decode())['entry'][0]['args']
    print('base addon entries', struct.unpack_from('<I', base_addon, 8)[0], 'args', len(args.encode()), 'tc sha', sha256(base_tc)[:16])
    assert struct.unpack_from('<I', base_addon, 8)[0] == 37
    assert len(args.encode()) == 997 and 'gpu-bundle-system=0' in args and 'uke-wifi=3' in args
    assert sha256(base_tc) == '382de5f6d0f03164a5aedceb29f02f81c390106b25548b1500d2ba3e91e977fc'

    files = read_addon(base_addon)
    new_entries = [
        ('Library/LaunchDaemons/org.unixnu.remote-access.plist', 0o644, SSH_PLIST.encode()),
        ('Library/Application Support/UniXNU/AutoLogin/enable-ssh.sh', 0o755, ENABLE_SSH.encode()),
        ('Library/Application Support/UniXNU/AutoLogin/authorized_keys', 0o644, pub.encode()),
    ]
    names = {n for n, _, _ in files}
    for n, _, _ in new_entries:
        assert n not in names
    all_files = files + new_entries
    addon = pack_addon(all_files)
    check = read_addon(addon)
    assert check[:len(files)] == files and check[len(files):] == new_entries
    print('new addon', len(addon), 'entries', len(check), 'sha', sha256(addon)[:16])

    dst = OUT / f'payload-clean-addon-{TAG}.img'
    shutil.copyfile(BASE, dst)
    fs = PyFatFS(str(dst), read_only=False)
    fs.remove('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    fs.writebytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon', addon)
    fs.close()
    fs = PyFatFS(str(dst), read_only=True)
    got = {n: fs.readbytes('/EFI/UniXNU/Payloads/' + n) for n in fs.listdir('/EFI/UniXNU/Payloads')}
    got_toml = fs.readbytes('/EFI/UniXNU/unixnu.toml')
    fs.close()
    assert got['kernel.macho.gpuaddon'] == addon
    assert got['kernel.macho.trustcache'] == base_tc
    assert got_toml == base_toml
    for n, v in base_ads.items():
        if n != 'kernel.macho.gpuaddon':
            assert got[n] == v, n
    assert dst.stat().st_size == PAYLOAD_SIZE
    print('payload', dst.stat().st_size, 'sha', sha256(dst.read_bytes()))

    vb = OUT / f'vendor_boot-clean-addon-{TAG}.img'
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(dst), str(vb)], check=True, stdout=subprocess.DEVNULL)
    print('vendor_boot', vb.stat().st_size, 'sha', sha256(vb.read_bytes()))
    rep = {
        'tag': TAG, 'base': str(BASE), 'payload': sha256(dst.read_bytes()),
        'vendor_boot': sha256(vb.read_bytes()), 'addon_entries': len(check),
        'addon_sha256': sha256(addon), 'trustcache_sha256': sha256(base_tc),
        'args': args, 'public_key': pub.strip(),
    }
    (OUT / f'candidate-{TAG}-report.json').write_text(json.dumps(rep, indent=2) + '\n')


if __name__ == '__main__':
    main()

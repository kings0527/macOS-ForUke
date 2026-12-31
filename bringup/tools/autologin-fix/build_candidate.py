#!/usr/bin/env python3
"""Build a candidate vendor_boot = 7035f payload (daily args, autologin 87 GiB seed)
+ 4 new addon files that (a) clear autoLoginUserScreenLocked=false and restart
loginwindow if needed, (b) kill the stuck Installer Progress boot curtain once the
auto-login session is up.  Outputs stay under this artifacts directory; nothing in
the repository, build/ or logs/ is modified and nothing is flashed.

Run:  python build_candidate.py
"""
import hashlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
HERE = Path(__file__).resolve().parent
BASE_PAYLOAD = ROOT / 'build' / 'images-clean' / 'payload-clean-addon-7035f.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
ADDON_ADD = ROOT / 'gh-repos' / 'UniXNU-core' / 'scripts' / 'addon-add-dir.py'
MAKE_VB = ROOT / 'tools' / 'make_vendor_boot.py'
STAGE = HERE / 'stage' / 'Library'
OUT = HERE / 'out'
TAG = 'autofix-7035g'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / 'work'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()

    # 1. old addon out of the 7035f payload
    fs = PyFatFS(str(BASE_PAYLOAD), read_only=True)
    old_addon = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    fs.close()
    assert old_addon[:8] == b'NGPUADD2'
    (work / 'old.gpuaddon').write_bytes(old_addon)
    old_count = struct.unpack_from('<I', old_addon, 8)[0]
    print('base addon files:', old_count, 'bytes:', len(old_addon))

    # 2. merge the four new files below Library/
    merged = work / 'merged.gpuaddon'
    subprocess.run([sys.executable, str(ADDON_ADD), str(work / 'old.gpuaddon'), str(merged),
                    'Library', str(STAGE)], check=True)
    new_addon = merged.read_bytes()
    new_count = struct.unpack_from('<I', new_addon, 8)[0]
    assert new_count == old_count + 4, (new_count, old_count)

    # 3. payload copy + addon replacement + add exec-log=1 to args (diagnostic:
    #    clean 12-30 kernel already compiles macos-exec-log.patch; every exec/exit
    #    is printed to the kernel log, proving whether the two LaunchDaemons ran
    #    and what UAU/Setup Assistant/Dock/Finder/Installer Progress did).
    payload = OUT / f'payload-{TAG}.img'
    shutil.copyfile(BASE_PAYLOAD, payload)
    fs = PyFatFS(str(payload), read_only=False)
    p = '/EFI/UniXNU/Payloads/kernel.macho.gpuaddon'
    fs.remove(p)
    fs.writebytes(p, new_addon)
    import re
    tomlp = '/EFI/UniXNU/unixnu.toml'
    t = fs.readbytes(tomlp).decode()
    m = re.search(r'args = "([^"]*)"', t)
    assert m
    old = m.group(1)
    if 'exec-log=1' not in old:
        new = old + ' exec-log=1'
        assert len(new) <= 1000, len(new)
        t2 = t[:m.start(1)] + new + t[m.end(1):]
        fs.remove(tomlp)
        fs.writebytes(tomlp, t2.encode())
        print('args', len(old), '->', len(new), '(exec-log=1)')
    fs.close()
    fs = PyFatFS(str(payload), read_only=True)
    back = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    fs.close()
    assert hashlib.sha256(back).digest() == hashlib.sha256(new_addon).digest()

    # 4. vendor_boot from stock + payload
    vb = OUT / f'vendor_boot-{TAG}.img'
    subprocess.run([sys.executable, str(MAKE_VB), str(STOCK_VB), str(payload), str(vb)], check=True)

    print('payload ', payload, payload.stat().st_size, sha(payload))
    print('vendor  ', vb, vb.stat().st_size, sha(vb))
    print('addon files', new_count, 'new:',
          'Library/LaunchDaemons/org.unixnu.autologin-unlocked.plist',
          'Library/LaunchDaemons/org.unixnu.dismiss-installer-progress.plist',
          'Library/Application Support/UniXNU/AutoLogin/unlock.sh',
          'Library/Application Support/UniXNU/AutoLogin/dismiss-installer-progress.sh')


if __name__ == '__main__':
    main()

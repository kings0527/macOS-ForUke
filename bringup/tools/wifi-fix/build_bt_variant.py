#!/usr/bin/env python3
"""Optional BT variant: 7035i = 7035h (Wi-Fi candidate) + ` bluetooth=1` in args.

Only the TOML args change (997 -> 1009 bytes, <= 1023). Addon/trustcache/kernel/seed are
byte-identical to 7035h. Flash vendor_boot_a only; rollback = 7035g (or 7035h to drop BT).
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
CAND = Path(__file__).resolve().parent
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
SRC = CAND / 'payload-clean-addon-7035h.img'
DST = CAND / 'payload-clean-addon-7035i.img'
VB = CAND / 'vendor_boot-clean-addon-7035i.img'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    shutil.copyfile(SRC, DST)
    fs = PyFatFS(str(DST), read_only=False)
    t = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
    m = re.search(r'args = "([^"]*)"', t)
    old = m.group(1)
    assert len(old.encode()) == 997 and 'bluetooth=' not in old and 'data-reset' not in old
    new = old + ' bluetooth=1'
    assert len(new.encode()) == 1009 and len(new.encode()) <= 1023
    t2 = t[:m.start(1)] + new + t[m.end(1):]
    fs.remove('/EFI/UniXNU/unixnu.toml')
    fs.writebytes('/EFI/UniXNU/unixnu.toml', t2.encode())
    fs.close()
    fs = PyFatFS(str(DST), read_only=True)
    args = tomllib.loads(fs.readbytes('/EFI/UniXNU/unixnu.toml').decode())['entry'][0]['args']
    assert args == new and len(args.encode()) == 1009
    base = tomllib.loads(PyFatFS(str(SRC), read_only=True).readbytes('/EFI/UniXNU/unixnu.toml').decode())['entry'][0]['args']
    assert args == base + ' bluetooth=1'
    fs.close()
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(DST), str(VB)], check=True)
    rep = {
        'name': 'candidate-7035i (Wi-Fi + BT)',
        'base': 'candidate-7035h', 'payload_sha256': sha(DST.read_bytes()), 'payload_bytes': DST.stat().st_size,
        'vendor_boot_sha256': sha(VB.read_bytes()), 'vendor_boot_bytes': VB.stat().st_size,
        'args_bytes': len(args.encode()), 'added_arg': 'bluetooth=1', 'args_tail': args[-40:],
        'diff_vs_7035h': 'unixnu.toml args only; addon/trustcache/kernel/seed byte-identical',
        'flash': 'fastboot flash vendor_boot_a ' + str(VB) + ' ; fastboot set_active a ; fastboot reboot',
        'rollback': 'flash vendor_boot-clean-addon-7035h.img (drop BT, keep Wi-Fi) or D:\\mipad\\build\\images-clean\\vendor_boot-clean-addon-7035g.img (baseline)',
    }
    (CAND / 'candidate-7035i-report.json').write_text(json.dumps(rep, indent=2) + '\n')
    print(json.dumps(rep, indent=2))
    print('args len', len(args.encode()))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Build 7035l = 7035k (Wi-Fi + SSH autologin fix) + ` bluetooth=1` in args.
Only unixnu.toml changes; addon/trustcache/seed/kernel identical to 7035k."""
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
OUT = ROOT / 'build' / 'images-clean'
SRC = OUT / 'payload-clean-addon-7035k.img'
SRC_VB = OUT / 'vendor_boot-clean-addon-7035k.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
DST = OUT / 'payload-clean-addon-7035l.img'
VB = OUT / 'vendor_boot-clean-addon-7035l.img'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    shutil.copyfile(SRC, DST)
    fs = PyFatFS(str(DST), read_only=False)
    t = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
    m = re.search(r'args = "([^"]*)"', t)
    assert m
    old = m.group(1)
    assert 'bluetooth=' not in old, old
    new = old + ' bluetooth=1'
    assert len(new) <= 1023 and len(new) == 1009, len(new)
    t2 = t[:m.start(1)] + new + t[m.end(1):]
    fs.remove('/EFI/UniXNU/unixnu.toml')
    fs.writebytes('/EFI/UniXNU/unixnu.toml', t2.encode())
    fs.close()
    fs = PyFatFS(str(DST), read_only=True)
    t3 = tomllib.loads(fs.readbytes('/EFI/UniXNU/unixnu.toml').decode())['entry'][0]['args']
    fs.close()
    assert t3 == new
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(DST), str(VB)], check=True, stdout=subprocess.DEVNULL)
    rep = {'tag': '7035l', 'base': str(SRC), 'args': new, 'args_bytes': len(new),
           'payload_sha256': sha(DST), 'vendor_boot_sha256': sha(VB)}
    (OUT / 'candidate-7035l-report.json').write_text(json.dumps(rep, indent=2) + '\n')
    print(json.dumps(rep, indent=2))


if __name__ == '__main__':
    main()

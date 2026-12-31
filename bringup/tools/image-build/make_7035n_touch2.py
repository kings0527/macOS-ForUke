#!/usr/bin/env python3
"""7035n = 7035m (audio HAL + uke-sensors=0 + BT + SSH + Wi-Fi) with touch-hid=2
(macOS absolute mouse mode) instead of touch-hid=1 (digitizer mode).
Only unixnu.toml changes; addon/trustcache/seed/kernel identical to 7035m."""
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

ROOT = Path(r'D:\mipad'); OUT = ROOT / 'build' / 'images-clean'
SRC = OUT / 'payload-clean-addon-7035m.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
DST = OUT / 'payload-clean-addon-7035n.img'
VB = OUT / 'vendor_boot-clean-addon-7035n.img'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    shutil.copyfile(SRC, DST)
    fs = PyFatFS(str(DST), read_only=False)
    t = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
    m = re.search(r'args = "([^"]*)"', t)
    assert m
    old = m.group(1)
    assert ' touch-hid=1 ' in old and ' touch-hid=2 ' not in old
    new = old.replace(' touch-hid=1 ', ' touch-hid=2 ', 1)
    assert len(new) == len(old) == 1023
    assert 'uke-sensors=0' in new and 'bluetooth=1' in new
    t2 = t[:m.start(1)] + new + t[m.end(1):]
    fs.remove('/EFI/UniXNU/unixnu.toml')
    fs.writebytes('/EFI/UniXNU/unixnu.toml', t2.encode())
    fs.close()
    fs = PyFatFS(str(DST), read_only=True)
    t3 = tomllib.loads(fs.readbytes('/EFI/UniXNU/unixnu.toml').decode())['entry'][0]['args']
    fs.close()
    assert t3 == new and 'touch-hid=2' in t3
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(DST), str(VB)], check=True, stdout=subprocess.DEVNULL)
    rep = {'tag': '7035n', 'base': str(SRC), 'args_bytes': len(new),
           'payload_sha256': sha(DST), 'vendor_boot_sha256': sha(VB),
           'touch-hid': 2, 'uke-sensors': 0, 'addon_entries': 43,
           'note': '7035n = 7035m with touch-hid=2; full args at 1023 bytes'}
    (OUT / 'candidate-7035n-report.json').write_text(json.dumps(rep, indent=2) + '\n')
    print(json.dumps(rep, indent=2))


if __name__ == '__main__':
    main()

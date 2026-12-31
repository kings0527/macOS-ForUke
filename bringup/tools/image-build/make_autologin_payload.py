"""Build a payload with a new Data seed (DBRDISK1) and optionally strip first-boot args.

  python make_autologin_payload.py --seed <data.dbr> --tag 7035e
  python make_autologin_payload.py --seed <data.dbr> --tag 7035f --daily

Source is payload-clean-addon-7035c.img (clean 12-30 kernel + ADT GpuAddon +
30-file addon with re-signed NativeMetal 7035cd1 V2 + gpu-bundle-system=0).
Replaces /EFI/UniXNU/Payloads/scratch-data.img with the seed.  --daily also
removes `data-reset=1` and `data-fua=1` from the args so the Data store written
by the first boot persists.
"""
import argparse
import hashlib
import re
import shutil
import struct
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
OUT = ROOT / 'build' / 'images-clean'
SRC = OUT / 'payload-clean-addon-7035c.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--daily', action='store_true')
    args = ap.parse_args()
    seed = Path(args.seed)
    seed_b = seed.read_bytes()
    assert seed_b[:8] == b'DBRDISK1', seed
    print('seed', seed, len(seed_b), hashlib.sha256(seed_b).hexdigest())

    dst = OUT / f'payload-clean-addon-{args.tag}.img'
    shutil.copyfile(SRC, dst)
    fs = PyFatFS(str(dst), read_only=False)
    fs.remove('/EFI/UniXNU/Payloads/scratch-data.img')
    fs.writebytes('/EFI/UniXNU/Payloads/scratch-data.img', seed_b)
    if args.daily:
        t = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
        m = re.search(r'args = "([^"]*)"', t)
        assert m
        old = m.group(1)
        new = old.replace(' data-reset=1', '', 1).replace(' data-fua=1', '', 1)
        assert new != old and len(new) <= 1023 and 'gpu-bundle-system=0' in new
        t2 = t[:m.start(1)] + new + t[m.end(1):]
        fs.remove('/EFI/UniXNU/unixnu.toml')
        fs.writebytes('/EFI/UniXNU/unixnu.toml', t2.encode())
        print('args %d -> %d bytes (daily)' % (len(old), len(new)))
    fs.close()

    fs = PyFatFS(str(dst), read_only=True)
    s = fs.readbytes('/EFI/UniXNU/Payloads/scratch-data.img')
    d = tomllib.loads(fs.readbytes('/EFI/UniXNU/unixnu.toml').decode())
    adt = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
    tc = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    add = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    fs.close()
    assert hashlib.sha256(s).digest() == hashlib.sha256(seed_b).digest()
    a = d['entry'][0]['args']
    print('args', len(a), 'gpu-bundle-system=0', 'gpu-bundle-system=0' in a,
          'data-reset', 'data-reset=1' in a, 'data-fua', 'data-fua=1' in a,
          'gpu-addon=1', 'gpu-addon=1' in a)
    assert 'gpu-bundle-system=0' in a and 'gpu-addon=1' in a
    assert adt.find(b'GpuAddon\0') == 13256 and struct.unpack_from('<I', adt, 13044)[0] == 5
    assert add[:8] == b'NGPUADD2' and struct.unpack_from('<I', add, 8)[0] == 30
    assert bytes.fromhex('cfa6cee8131cd73177f6440c4d02823182e6243f') in tc
    vb = OUT / f'vendor_boot-clean-addon-{args.tag}.img'
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(dst), str(vb)], check=True)
    print('payload sha256', hashlib.sha256(dst.read_bytes()).hexdigest())
    print('vendor_boot sha256', hashlib.sha256(vb.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()

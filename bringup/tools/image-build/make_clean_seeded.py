"""Rebuild the clean 12-30 payload with THIS device's platform seed.

The zz324 clean artifact was baked with unique-chip-id 0xf1a11b72 (their unit).
Our device's seed is 0x296d02a0 (low 32 bits of the UEFI serial 045b296d02a0; also
the value in our old working payload's kernel.macho.adt). Without this, the clean
kernel fails root-policy handoff before mounting userdata, so no UKELLOG1 records
are written and the kernel never reaches userland.

Only the 8-byte value of /chosen/unique-chip-id in kernel.macho.adt is changed;
everything else in the clean payload (kernel lzma, vroot, trustcache, 80 GiB seed,
crypto-hmac, ADT layout, TOML edited by make_clean_initial.py) stays byte-identical.
"""
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
OUT = ROOT / 'build' / 'images-clean'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
SRC_PAYLOAD = OUT / 'payload-clean-initial.img'
OLD_SEED = struct.pack('<Q', 0xf1a11b72)
NEW_SEED = struct.pack('<Q', 0x296d02a0)

raw = SRC_PAYLOAD.read_bytes()
fs = PyFatFS(str(SRC_PAYLOAD), read_only=True)
adt = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
toml_before = fs.readbytes('/EFI/UniXNU/unixnu.toml')
print('payload', len(raw), 'adt', len(adt), 'OLD_SEED count in adt', adt.count(OLD_SEED), 'in raw', raw.count(OLD_SEED))
assert adt.count(OLD_SEED) == 1 and raw.count(OLD_SEED) == 1
adt2 = adt.replace(OLD_SEED, NEW_SEED, 1)
raw2 = raw.replace(OLD_SEED, NEW_SEED, 1)
assert len(raw2) == len(raw)
payload_out = OUT / 'payload-clean-seeded.img'
payload_out.write_bytes(raw2)
print('wrote', payload_out, len(raw2), hashlib.sha256(raw2).hexdigest()[:16])

fs2 = PyFatFS(str(payload_out), read_only=True)
adt_rb = fs2.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
assert adt_rb == adt2 and adt_rb.count(NEW_SEED) == 1
assert fs2.readbytes('/EFI/UniXNU/unixnu.toml') == toml_before
files = fs2.listdir('/EFI/UniXNU/Payloads')
print('payload readback ok: seed 0x296d02a0; files', files)

vb_out = OUT / 'vendor_boot-clean-seeded.img'
subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'), str(STOCK_VB), str(payload_out), str(vb_out)], check=True)
print('wrote', vb_out, vb_out.stat().st_size, hashlib.sha256(vb_out.read_bytes()).hexdigest()[:16])
print('DONE')

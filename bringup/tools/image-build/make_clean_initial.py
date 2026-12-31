"""Build the first-boot flashables from the verified clean 8+128GB artifact (zz324 images-uke128-clean):
  - boot-clean-avb.img: the unified 16K UEFI boot.img + the stock AVB props footer our ABL requires
  - vendor_boot-clean-initial.img: our stock vendor_boot_a.img repacked with the clean payload,
    whose unixnu.toml is edited IN PLACE (same 1464 bytes) to:
        timeout = -1 -> timeout = 0            (auto-boot the default xnu entry)
        fallback_timeout = 86400 -> fallback_timeout = 1
        args += " data-reset=1 data-fua=1"     (first-boot SHNGDATA seed write, 80 GiB seed)
The clean payload's kernel.macho.vroot policy digests (OS/SystemOS/App) equal our verified
userdata-root.img's <window>.vroot SHA-256s (f10b77a0../48402d8e../8e0bfe4d..), so the existing
userdata stays valid.
"""
import hashlib
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
SRC = ROOT / 'artifacts' / 'uke128-clean' / 'extracted'
OUT = ROOT / 'build' / 'images-clean'
OUT.mkdir(parents=True, exist_ok=True)
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
AVB = ROOT / 'tools' / 'avbtool.py'

fs = PyFatFS(str(SRC / 'payload.img'), read_only=True)
toml = fs.readbytes('/EFI/UniXNU/unixnu.toml')
text = toml.decode('utf-8')
assert len(toml) == 1464, len(toml)

lines = text.splitlines(keepends=True)
new = []
for ln in lines:
    if ln == 'timeout = -1\n':
        ln = 'timeout = 0\n'
    elif ln == 'fallback_timeout = 86400\n':
        ln = 'fallback_timeout = 1\n'
    elif ln.startswith('args = "'):
        assert ln.endswith('"\n')
        ln = ln[:-2] + ' data-reset=1 data-fua=1"\n'
    new.append(ln)

# Compact "key = value" lines to "key=value" (2 bytes each) until the file is exactly 1464 bytes.
compacted = 0
i = 0
while len(''.join(new)) > 1464:
    ln = new[i]
    if ' = ' in ln and not ln.startswith('args') and not ln.startswith('timeout') and not ln.startswith('fallback'):
        new[i] = ln.replace(' = ', '=', 1)
        compacted += 1
    i += 1
    assert i < len(new) + 1
out_text = ''.join(new)
if len(out_text.encode('utf-8')) < 1464:
    out_text = out_text + ' ' * (1464 - len(out_text.encode('utf-8')))
assert len(out_text.encode('utf-8')) == 1464, (len(out_text.encode('utf-8')), compacted)
d = tomllib.loads(out_text)
a = d['entry'][0]['args']
assert d['boot']['timeout'] == 0 and d['boot']['fallback_timeout'] == 1
assert 'data-reset=1' in a and 'data-fua=1' in a and a.endswith('data-fua=1')
print('new toml ok: timeout', d['boot']['timeout'], 'fallback', d['boot']['fallback_timeout'],
      'args tokens', len(a.split()), 'args bytes', len(a.encode()), 'compacted lines', compacted)
nb = out_text.encode('utf-8')
raw = (SRC / 'payload.img').read_bytes()
assert raw.count(toml) == 1, raw.count(toml)
raw2 = raw.replace(toml, nb, 1)
assert len(raw2) == len(raw)
payload_out = OUT / 'payload-clean-initial.img'
payload_out.write_bytes(raw2)
print('wrote', payload_out, len(raw2), hashlib.sha256(raw2).hexdigest()[:16])

# verify the patched payload reads back
fs2 = PyFatFS(str(payload_out), read_only=True)
t2 = fs2.readbytes('/EFI/UniXNU/unixnu.toml')
assert t2 == nb
d2 = tomllib.loads(t2.decode())
assert d2['boot']['timeout'] == 0 and 'data-reset=1' in d2['entry'][0]['args']
print('payload readback ok')

# vendor_boot from OUR stock vendor_boot_a.img (right DTB for OS3.0.306) + clean payload
vb_out = OUT / 'vendor_boot-clean-initial.img'
subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'), str(STOCK_VB), str(payload_out), str(vb_out)], check=True)
print('wrote', vb_out, vb_out.stat().st_size, hashlib.sha256(vb_out.read_bytes()).hexdigest()[:16])

# boot.img + AVB footer with the stock props (same as prep-ufslog.py)
boot_out = OUT / 'boot-clean-avb.img'
boot_out.write_bytes((SRC / 'boot.img').read_bytes())
subprocess.run([sys.executable, str(AVB), 'add_hash_footer', '--image', str(boot_out),
                '--partition_size', '100663296', '--partition_name', 'boot', '--algorithm', 'NONE',
                '--rollback_index', '1769904000',
                '--prop', 'com.android.build.boot.os_version:14',
                '--prop', 'com.android.build.boot.fingerprint:Xiaomi/uke/uke:14/UKQ1.240624.001/OS3.0.306.0.WOZCNXM:user/release-keys',
                '--prop', 'com.android.build.boot.security_patch:2026-02-01'], check=True)
print('wrote', boot_out, boot_out.stat().st_size, hashlib.sha256(boot_out.read_bytes()).hexdigest()[:16])
print('DONE')

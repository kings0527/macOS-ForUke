#!/usr/bin/env python3
"""Build 7035m = 7035l + ShengAudio HAL + `uke-sensors=0`.

Audio: the macOS arm64e ShengAudio.driver extracted from yunbim/UniXNU-uke-macos
v0.1.0 (v1 ABI, CDHash c2f5570d31cdc715ee90f82a49e55a34e03365c8) is added to the
payload's gpuaddon under Library/Audio/Plug-Ins/HAL/ShengAudio.driver (3 files,
40 -> 43 entries), and its 24-byte owner-trust record is inserted in the last
trustcache segment (12 -> 13 entries, +24 B, sorted ascending).

ADSP: `uke-sensors=0` is appended to unixnu.toml args (1009 -> 1023 chars, the
DarwinBoot CommandLine[1024] hard limit) so the missing sensor pack no longer
drives the sensors SSR path and the ADSP is not reset at ~278 s.

Writes new candidate files only; does not flash or reboot.
"""
import bisect
import hashlib
import json
import re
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
ART = ROOT / '.pi-board' / 'fields' / 'uke-productivity-audio-camera-battery-perf--field-1798711587174' / 'artifacts'
SRC = OUT / 'payload-clean-addon-7035l.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
DST = OUT / 'payload-clean-addon-7035m.img'
VB = OUT / 'vendor_boot-clean-addon-7035m.img'
DRIVER = ART / 't6-yunbim' / 'extracted' / 'driver' / 'ShengAudio.driver'

AUDIO_CDHASH = bytes.fromhex('c2f5570d31cdc715ee90f82a49e55a34e03365c8')
AUDIO_PREFIX = 'Library/Audio/Plug-Ins/HAL/ShengAudio.driver'
AUDIO_FILES = (
    ('Contents/Info.plist', 0o644),
    ('Contents/MacOS/ShengAudio', 0o755),
    ('Contents/_CodeSignature/CodeResources', 0o644),
)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pad(b):
    return b + bytes(-len(b) % 8)


def read_addon(data):
    assert data[:8] == b'NGPUADD2'
    count = struct.unpack_from('<I', data, 8)[0]
    assert struct.unpack_from('<Q', data, 16)[0] == len(data)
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
    blob = b'NGPUADD2' + struct.pack('<IIQ', len(files), 0, 24 + len(out)) + out
    assert struct.unpack_from('<Q', blob, 16)[0] == len(blob)
    return blob


def insert_trust_record(tc, record):
    """Insert a 24-byte record into the last (owner) segment, keep it sorted."""
    assert tc.count(record[:20]) == 0, 'audio CDHash already in trustcache'
    count = struct.unpack_from('<I', tc, 0)[0]
    offsets = list(struct.unpack_from(f'<{count}I', tc, 4))
    starts = offsets + [len(tc)]
    # Validate every original segment first.
    for i in range(count):
        s, e = starts[i], starts[i + 1]
        entries = struct.unpack_from('<I', tc, s + 20)[0]
        assert e - s == 24 + entries * 24, (i, e - s, entries)
    last = count - 1
    s, e = starts[last], starts[last + 1]
    entries = struct.unpack_from('<I', tc, s + 20)[0]
    recs = [tc[s + 24 + j * 24:s + 24 + j * 24 + 24] for j in range(entries)]
    assert recs == sorted(recs), 'last segment not sorted'
    # Sorted insertion (hash bytes; record = hash + flags).
    idx = bisect.bisect_left([r[:20] for r in recs], record[:20])
    recs.insert(idx, record)
    assert [r[:20] for r in recs] == sorted(r[:20] for r in recs)
    seg = tc[s:s + 20] + struct.pack('<I', len(recs)) + b''.join(recs)
    new_tc = tc[:s] + seg
    # Validate result: all segments intact, last one grew by 24, header offsets unchanged.
    assert len(new_tc) == len(tc) + 24
    assert struct.unpack_from('<I', new_tc, 0)[0] == count
    new_offsets = list(struct.unpack_from(f'<{count}I', new_tc, 4))
    assert new_offsets == offsets
    ns = new_offsets + [len(new_tc)]
    for i in range(count):
        a, b = ns[i], ns[i + 1]
        n = struct.unpack_from('<I', new_tc, a + 20)[0]
        assert b - a == 24 + n * 24
        hs = [new_tc[a + 24 + j * 24:a + 24 + j * 24 + 20] for j in range(n)]
        assert hs == sorted(hs) and len(set(hs)) == n
        for j in range(n):
            assert 1 <= new_tc[a + 24 + j * 24 + 20] <= 4
    assert new_tc.count(AUDIO_CDHASH) == 1
    return new_tc, idx, len(recs)


def main():
    # ---- stage/verify the extracted audio bundle --------------------------------
    assert DRIVER.is_dir(), DRIVER
    audio = []
    for rel, mode in AUDIO_FILES:
        p = DRIVER / rel
        assert p.is_file(), p
        audio.append((AUDIO_PREFIX + '/' + rel, mode, p.read_bytes()))
    assert [a[1] for a in audio] == [0o644, 0o755, 0o644]

    # ---- stage payload -----------------------------------------------------------
    shutil.copyfile(SRC, DST)
    fs = PyFatFS(str(DST), read_only=True)
    addon = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    tc = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    toml_bytes = fs.readbytes('/EFI/UniXNU/unixnu.toml')
    fs.close()
    files = read_addon(addon)
    assert len(files) == 40, len(files)
    assert not any(AUDIO_PREFIX in f[0] for f in files)
    audio_names = {a[0] for a in audio}
    files = [f for f in files if f[0] not in audio_names] + audio
    new_addon = pack_addon(files)
    assert len(read_addon(new_addon)) == 43
    assert [f[0] for f in read_addon(new_addon)][-3:] == [a[0] for a in audio]

    record = AUDIO_CDHASH + b'\x02\x00\x00\x00'
    new_tc, idx, n_entries = insert_trust_record(tc, record)

    t = toml_bytes.decode()
    m = re.search(r'args = "([^"]*)"', t)
    assert m
    old_args = m.group(1)
    assert len(old_args) == 1009 and 'uke-sensors=' not in old_args
    new_args = old_args + ' uke-sensors=0'
    assert len(new_args) == 1023, len(new_args)
    t2 = t[:m.start(1)] + new_args + t[m.end(1):]
    parsed = tomllib.loads(t2)['entry'][0]['args']
    assert parsed == new_args

    # ---- write payload -----------------------------------------------------------
    fs = PyFatFS(str(DST), read_only=False)
    for name, data in (('kernel.macho.gpuaddon', new_addon),
                       ('kernel.macho.trustcache', new_tc),
                       ('unixnu.toml', t2.encode())):
        p = '/EFI/UniXNU/Payloads/' + name if name != 'unixnu.toml' else '/EFI/UniXNU/unixnu.toml'
        if fs.exists(p):
            fs.remove(p)
        fs.writebytes(p, data)
        print('wrote', p, len(data))
    fs.close()

    # ---- verify payload ----------------------------------------------------------
    fs = PyFatFS(str(DST), read_only=True)
    addon_rb = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    tc_rb = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    toml_rb = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
    fs.close()
    assert addon_rb == new_addon and tc_rb == new_tc
    assert tomllib.loads(toml_rb)['entry'][0]['args'] == new_args
    assert len(re.findall(r'args = "([^"]*)"', toml_rb)[0]) == 1023
    assert tc_rb.count(AUDIO_CDHASH) == 1
    print('payload checks OK; audio trust index', idx, 'of', n_entries)

    # ---- repack vendor_boot and verify ------------------------------------------
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(DST), str(VB)], check=True, stdout=subprocess.DEVNULL)
    vb = VB.read_bytes()
    magic = vb[:8]
    ver, page, kaddr, raddr, vrsize = struct.unpack_from('<5I', vb, 8)
    assert magic == b'VNDRBOOT' and ver == 4 and page == 4096, (magic, ver, page)
    ram = vb[page:page + vrsize]
    assert hashlib.sha256(ram).hexdigest() == sha(DST), 'vendor_boot ramdisk != payload'

    rep = {
        'tag': '7035m',
        'base': str(SRC),
        'args': new_args,
        'args_bytes': len(new_args),
        'audio_cdhash': AUDIO_CDHASH.hex(),
        'audio_trust_segment': 3,
        'audio_trust_index': idx,
        'trustcache_entries_seg3': n_entries,
        'trustcache_bytes': len(new_tc),
        'addon_entries': 43,
        'payload_sha256': sha(DST),
        'vendor_boot_sha256': sha(VB),
    }
    (OUT / 'candidate-7035m-report.json').write_text(json.dumps(rep, indent=2) + '\n')
    print(json.dumps(rep, indent=2))


if __name__ == '__main__':
    main()

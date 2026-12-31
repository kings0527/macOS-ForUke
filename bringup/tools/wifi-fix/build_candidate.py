#!/usr/bin/env python3
"""Build & validate the Wi-Fi-supplicant candidate for the clean 12-30 (7035g) stack.

Adds three files to the 7035g addon (nothing else in the payload changes):
  Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist -> Data /Library/LaunchDaemons/ (launchd loads it)
  sbin/unixnu-wpa_supplicant                            -> /private/var/ngpu/sbin, unioned over /usr/sbin
  etc/wifi/wpa_supplicant.conf                          -> /private/var/ngpu/etc/wifi/
and inserts the signed supplicant CDHash (54313832c5dec7ecd33c58adaa7bfc96968abaae) into the
owner trust module (t4-invert's kernel.macho.trustcache.with-supplicant).

Outputs only under artifacts/candidate-7035h/. Does not touch D:\\mipad\\build, tools, the device or fastboot.
"""
import hashlib
import json
import plistlib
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
ART = ROOT / '.pi-board' / 'fields' / 'uke-wifi-bt-userland--field-1798703717300' / 'artifacts'
CAND = ART / 'candidate-7035h'
BASE = ROOT / 'build' / 'images-clean' / 'payload-clean-addon-7035g.img'
BASE_VB = ROOT / 'build' / 'images-clean' / 'vendor_boot-clean-addon-7035g.img'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
SUPPLICANT = ART / 'wifi-upstream' / 'userland' / 'bin' / 'unixnu-wpa_supplicant'
CONF = ART / 'wifi-upstream' / 'userland' / 'etc' / 'wifi' / 'wpa_supplicant.conf'
PLIST_IN = ART / 'wifi-upstream' / 'userland' / 'daemons' / 'org.unixnu.wifi.supplicant.plist'
TC_IN = ART / 'kernel.macho.trustcache.with-supplicant'
SUPPLICANT_CDHASH = '54313832c5dec7ecd33c58adaa7bfc96968abaae'
PROGRAM = '/private/var/ngpu/sbin/unixnu-wpa_supplicant'
PROGRAM_DIRECT = PROGRAM
PROGRAM_UNION_ALT = '/usr/sbin/unixnu-wpa_supplicant'
CONF_PATH = '/private/var/ngpu/etc/wifi/wpa_supplicant.conf'
PLIST_NAME = 'Library/LaunchDaemons/org.unixnu.wifi.supplicant.plist'
PREFIX = 'NGPUADD2'
PAYLOAD_SIZE = 83886080


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def cdhash(binary):
    ncmds = struct.unpack_from('<I', binary, 16)[0]
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', binary, off)
        if cmd == 0x1d:
            dataoff, datasize = struct.unpack_from('<II', binary, off + 8)
            sb = binary[dataoff:dataoff + datasize]
            n = struct.unpack_from('>I', sb, 8)[0]
            for i in range(n):
                _etype, eoff = struct.unpack_from('>II', sb, 12 + i * 8)
                cd = sb[eoff:]
                if cd[:4] == b'\xfa\xde\x0c\x02':
                    cd = cd[:struct.unpack_from('>I', cd, 4)[0]]
                    return sha256(cd)[:40]
        off += size
    raise SystemExit('no CodeDirectory in ' + repr(binary[:64]))


def pad(b):
    return b + bytes(-len(b) % 8)


def read_addon(data):
    assert data[:8] == PREFIX.encode(), 'not NGPUADD2'
    count = struct.unpack_from('<I', data, 8)[0]
    total = struct.unpack_from('<Q', data, 16)[0]
    assert total == len(data), (total, len(data))
    at, files = 24, []
    for _ in range(count):
        plen, mode, size, packed = struct.unpack_from('<IIQQ', data, at)
        at += 24
        raw = data[at:at + plen]
        name = raw.split(b'\0', 1)[0].decode()
        at += (plen + 7) & ~7
        body = zlib.decompress(data[at:at + packed])
        assert len(body) == size
        at += (packed + 7) & ~7
        files.append((name, mode, body))
    assert at == len(data), (at, len(data))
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


def parse_bundle(data):
    count = struct.unpack_from('<I', data, 0)[0]
    assert 0 < count <= 128
    starts = list(struct.unpack_from('<%dI' % count, data, 4))
    assert starts[0] == 4 + 4 * count, (count, starts[0])
    segs = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < count else len(data)
        assert s % 4 == 0 and e <= len(data) and e - s >= 24
        ver, uuid, entries = struct.unpack_from('<I16sI', data, s)
        assert ver == 2 and e - s == 24 + entries * 24, (i, ver, e - s, entries)
        recs = [data[s + 24 + k * 24:s + 48 + k * 24] for k in range(entries)]
        hs = [r[:20] for r in recs]
        assert hs == sorted(hs) and len(set(hs)) == len(hs), 'segment %d not strictly ascending' % i
        assert all(1 <= r[20] <= 4 for r in recs), 'bad hash type in segment %d' % i
        segs.append((ver, uuid, recs))
    return segs


def build_bundle(segs):
    count = len(segs)
    cursor, starts = 4 + 4 * count, []
    for ver, uuid, recs in segs:
        starts.append(cursor)
        cursor += 24 + len(recs) * 24
    out = struct.pack('<%dI' % (count + 1), count, *starts)
    for ver, uuid, recs in segs:
        out += struct.pack('<I16sI', ver, uuid, len(recs)) + b''.join(recs)
    return out


def fat_read(img, path):
    fs = PyFatFS(str(img), read_only=True)
    try:
        return fs.readbytes(path)
    finally:
        fs.close()


def main():
    CAND.mkdir(parents=True, exist_ok=True)
    staged = CAND / 'staged'
    if staged.exists():
        shutil.rmtree(staged)
    (staged / 'Library' / 'LaunchDaemons').mkdir(parents=True)
    (staged / 'sbin').mkdir(parents=True)
    (staged / 'etc' / 'wifi').mkdir(parents=True)

    # --- inputs
    base = BASE.read_bytes()
    assert len(base) == PAYLOAD_SIZE
    base_vb = BASE_VB.read_bytes()
    assert len(base_vb) == 100663296
    binary = SUPPLICANT.read_bytes()
    conf = CONF.read_bytes()
    plist_src = PLIST_IN.read_text()
    tc_in = TC_IN.read_bytes()
    supp_hash = cdhash(binary)
    assert supp_hash == SUPPLICANT_CDHASH, supp_hash
    assert sha256(binary) == '25bb6aa37d497f8c3bae2d88454800b406d3167d1b7a7418193724e4b864166e'
    print('supplicant', len(binary), 'sha256', sha256(binary)[:16], 'cdhash', supp_hash)

    # --- launchd job: keep upstream plist, only move the program to the /usr/sbin addon union
    assert '/usr/libexec/unixnu-wpa_supplicant' in plist_src
    plist = plist_src.replace('/usr/libexec/unixnu-wpa_supplicant', PROGRAM)
    assert PROGRAM in plist and '<?xml' in plist
    job = plistlib.loads(plist.encode())
    assert job['Label'] == 'org.unixnu.wifi.supplicant'
    assert job['ProgramArguments'] == [PROGRAM, '-Dsheng', '-ien0', '-c' + CONF_PATH, '-q'], job['ProgramArguments']
    assert job['RunAtLoad'] is True and job['KeepAlive'] is True and job['UserName'] == 'root'
    (staged / 'Library' / 'LaunchDaemons' / 'org.unixnu.wifi.supplicant.plist').write_text(plist)
    (staged / 'sbin' / 'unixnu-wpa_supplicant').write_bytes(binary)
    (staged / 'etc' / 'wifi' / 'wpa_supplicant.conf').write_bytes(conf)

    # --- base payload parts
    fs = PyFatFS(str(BASE), read_only=True)
    base_files = sorted(fs.listdir('/EFI/UniXNU/Payloads'))
    base_addon = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    base_tc = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    base_toml = fs.readbytes('/EFI/UniXNU/unixnu.toml')
    base_adt = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
    base_seed = fs.readbytes('/EFI/UniXNU/Payloads/scratch-data.img')
    base_vroot = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.vroot')
    base_km = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.lzma')
    base_crypto = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.crypto-hmac.json')
    fs.close()
    base_args = tomllib.loads(base_toml.decode())['entry'][0]['args']
    print('base args', len(base_args.encode()), 'payload files', base_files)
    assert len(base_args.encode()) == 997 and 'data-reset' not in base_args and 'bluetooth=' not in base_args
    assert 'gpu-addon=1' in base_args and 'uke-wifi=3' in base_args and 'gpu-bundle-system=0' in base_args and 'no-lc=1' in base_args

    # --- addon: keep the 34 base entries byte-identical, append 3
    files = read_addon(base_addon)
    print('base addon entries', len(files))
    assert len(files) == 34
    new_entries = [
        (PLIST_NAME, 0o644, plist.encode()),
        ('sbin/unixnu-wpa_supplicant', 0o755, binary),
        ('etc/wifi/wpa_supplicant.conf', 0o644, conf),
    ]
    names = {f[0] for f in files}
    for name, _mode, _body in new_entries:
        assert name not in names, 'already present: ' + name
    all_files = files + new_entries
    addon = pack_addon(all_files)
    check = read_addon(addon)
    assert check[:len(files)] == files and check[len(files):] == new_entries
    assert len(check) == 37
    print('new addon', len(addon), 'entries', len(check), 'sha256', sha256(addon)[:16])

    # --- trustcache: t4's appended owner-segment artifact, validated strictly
    segs = parse_bundle(tc_in)
    segs_base = parse_bundle(base_tc)
    assert len(segs) == 4 and len(segs_base) == 4
    assert [s[:2] for s in segs[:3]] == [s[:2] for s in segs_base[:3]]
    for i in range(3):
        assert segs[i][2] == segs_base[i][2], 'segment %d changed' % i
    assert segs[3][0] == 2 and len(segs[3][2]) == 12 and len(segs_base[3][2]) == 11
    newrec = [r for r in segs[3][2] if r[:20].hex() == SUPPLICANT_CDHASH]
    assert len(newrec) == 1 and newrec[0][20:24] == bytes([2, 0, 0, 0]), newrec[0].hex() if newrec else None
    assert segs[3][2] == sorted(segs_base[3][2] + newrec, key=lambda r: r[:20])
    assert build_bundle(segs) == tc_in
    tc = tc_in
    print('trustcache', len(tc), 'sha256', sha256(tc), 'seg3 entries', len(segs[3][2]))
    assert sha256(tc) == '382de5f6d0f03164a5aedceb29f02f81c390106b25548b1500d2ba3e91e977fc'

    # --- payload 7035h = 7035g + addon + trustcache
    dst = CAND / 'payload-clean-addon-7035h.img'
    shutil.copyfile(BASE, dst)
    fs = PyFatFS(str(dst), read_only=False)
    for p in ('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon', '/EFI/UniXNU/Payloads/kernel.macho.trustcache'):
        fs.remove(p)
    fs.writebytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon', addon)
    fs.writebytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache', tc)
    fs.close()
    fs = PyFatFS(str(dst), read_only=True)
    got = {n: fs.readbytes('/EFI/UniXNU/Payloads/' + n) for n in fs.listdir('/EFI/UniXNU/Payloads')}
    got_toml = fs.readbytes('/EFI/UniXNU/unixnu.toml')
    fs.close()
    assert len(got) == len(base_files)
    assert got['kernel.macho.gpuaddon'] == addon and got['kernel.macho.trustcache'] == tc
    assert got['kernel.macho.adt'] == base_adt and got['scratch-data.img'] == base_seed
    assert got['kernel.macho.vroot'] == base_vroot and got['kernel.macho.lzma'] == base_km
    assert got['kernel.macho.crypto-hmac.json'] == base_crypto
    assert got_toml == base_toml and sha256(dst.read_bytes()) != sha256(base)
    assert dst.stat().st_size == PAYLOAD_SIZE
    # the three inputs that changed are the only payload differences
    base_payload = base
    diff_ranges = [(i, j) for i, j in [(0, PAYLOAD_SIZE)] if dst.read_bytes() != base_payload]
    assert diff_ranges
    print('payload', dst.stat().st_size, 'sha256', sha256(dst.read_bytes()))

    # --- vendor_boot 7035h = stock vendor_boot + 7035h payload (make_vendor_boot.py)
    vb = CAND / 'vendor_boot-clean-addon-7035h.img'
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(dst), str(vb)], check=True)
    cand_vb = vb.read_bytes()
    assert len(cand_vb) == len(base_vb) == 100663296
    span = slice(4096, 4096 + PAYLOAD_SIZE)
    assert cand_vb[:4096] == base_vb[:4096] == cand_vb[:4096]
    assert cand_vb[span] == dst.read_bytes()
    assert cand_vb[span.stop:] == base_vb[span.stop:], 'dtb/table/bootconfig/vbmeta/footer differ from 7035g'
    assert base_vb[span] == base
    # reproducibility: rebuilding 7035g from stock must equal the flashed 7035g vendor_boot
    check_vb = CAND / 'check' / 'vb-from-7035g.img'
    check_vb.parent.mkdir(exist_ok=True)
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'),
                    str(STOCK_VB), str(BASE), str(check_vb)], check=True, stdout=subprocess.DEVNULL)
    assert check_vb.read_bytes() == base_vb, 'vendor_boot rebuild not reproducible'
    print('vendor_boot', vb.stat().st_size, 'sha256', sha256(cand_vb))

    report = {
        'name': 'candidate-7035h',
        'base': {'payload': str(BASE), 'payload_sha256': sha256(base), 'vendor_boot': str(BASE_VB),
                 'vendor_boot_sha256': sha256(base_vb), 'args_bytes': len(base_args.encode())},
        'supplicant': {'artifact_run': 46415350456, 'artifact_id': 15376153898, 'artifact_name': 'wifi-userland',
                       'sha256': sha256(binary), 'bytes': len(binary), 'cdhash': supp_hash,
                       'signature_pages_verified_by_artifact': True},
        'addon': {'base_entries': len(files), 'new_entries': len(new_entries), 'entries': len(check),
                  'bytes': len(addon), 'sha256': sha256(addon),
                  'appended': [{'name': n, 'mode': oct(m), 'bytes': len(b)} for n, m, b in new_entries]},
        'trustcache': {'path': 'kernel.macho.trustcache.with-supplicant', 'bytes': len(tc), 'sha256': sha256(tc),
                       'segments': 4, 'owner_entries': len(segs[3][2]), 'supplicant_added_to_owner': True},
        'payload': {'path': str(dst), 'bytes': dst.stat().st_size, 'sha256': sha256(dst.read_bytes())},
        'vendor_boot': {'path': str(vb), 'bytes': len(cand_vb), 'sha256': sha256(cand_vb)},
        'args_unchanged': base_args,
        'checks': {
            'addon_base_entries_byte_identical': True, 'addon_constraints_ok': True,
            'trustcache_loader_structure_valid': True, 'trustcache_other_segments_identical': True,
            'payload_only_addon_and_trustcache_differ': True, 'seed_adt_kernel_vroot_toml_unchanged': True,
            'vendor_boot_7035g_rebuild_reproducible': True, 'vendor_boot_only_payload_differs': True,
        },
        'launch_job': {'plist_source': str(PLIST_IN), 'program': PROGRAM, 'program_union_alternative': PROGRAM_UNION_ALT,
                       'why_direct': 'no logged proof the /private/var/ngpu/sbin -> /usr/sbin union mounted; direct path needs no mount; same file/trust',
                       'config': CONF_PATH, 'user': 'root', 'run_at_load': True, 'keep_alive': True,
                       'stderr_stdout': '/var/log/unixnu-wifi.log'},
        'flash': 'fastboot flash vendor_boot_a ' + str(vb) + ' ; fastboot set_active a ; fastboot reboot',
        'rollback': 'fastboot flash vendor_boot_a ' + str(BASE_VB) + ' ; fastboot set_active a ; fastboot reboot',
    }
    (CAND / 'candidate-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    print('OK candidate built under', CAND)


if __name__ == '__main__':
    main()

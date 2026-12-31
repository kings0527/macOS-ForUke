"""Build a clean payload whose GPU addon carries a freshly built NativeAdrenoMetalV2
bundle (NativeMetal 7035cd1 + PR102) and whose trust cache trusts that build.

Inputs:
  - payload-clean-seeded.img (clean 12-30 payload, TOML timeout=0/args+data-reset=1,
    device seed 0x296d02a0, no gpuaddon)
  - old GPU addon (V1 base + publish markers + old V2) and old trust cache, both
    taken from build/images-16k-ufslog/.../payload.img (the old payload)
  - a directory containing NativeAdrenoMetalV2.bundle (from build-nativemetal-v2)

Steps:
  1. stage the new V2 bundle + both publish markers, merge into the old addon with
     core scripts/addon-add-dir.py under GPUBundles/
  2. compute old and new V2 executable CDHashes (SHA-256 of CodeDirectory, 20 B);
     replace the old V2 CDHash in the old trust cache with the new one
  3. start from payload-clean-seeded.img, insert the 52-byte GpuAddon ADT property,
     add the merged addon, replace the trust cache
  4. repack vendor_boot with our stock vendor_boot_a.img
"""
import argparse
import hashlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
OUT = ROOT / 'build' / 'images-clean'
OLD_PAYLOAD = ROOT / 'build' / 'images-16k-ufslog' / 'macos-27.3-uke' / 'uke-macos' / 'payload' / 'payload.img'
BASE_PAYLOAD = OUT / 'payload-clean-seeded.img'
ADDON_SCRIPT = ROOT / 'gh-repos' / 'UniXNU-core' / 'scripts' / 'addon-add-dir.py'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')


def fat_bytes(img, path):
    fs = PyFatFS(str(img), read_only=True)
    try:
        return fs.readbytes(path)
    finally:
        fs.close()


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
                etype, eoff = struct.unpack_from('>II', sb, 12 + i * 8)
                cd = sb[eoff:]
                if cd[:4] == b'\xfa\xde\x0c\x02':
                    cd = cd[:struct.unpack_from('>I', cd, 4)[0]]
                    return hashlib.sha256(cd).digest()[:20]
        off += size
    raise SystemExit('no CodeDirectory found')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bundle-dir', required=True, help='directory containing NativeAdrenoMetalV2.bundle')
    ap.add_argument('--tag', default='v2', help='output tag, e.g. v2-7035')
    args = ap.parse_args()
    bundle_dir = Path(args.bundle_dir)
    if not (bundle_dir / 'NativeAdrenoMetalV2.bundle' / 'Contents' / 'MacOS' / 'NativeAdrenoMetalV2').is_file():
        raise SystemExit(f'bundle not found under {bundle_dir}')
    work = ROOT / 'build' / f'addon-merge-{args.tag}'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    # 1. old addon + old trust cache
    old_addon = fat_bytes(OLD_PAYLOAD, '/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    old_tc = fat_bytes(OLD_PAYLOAD, '/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    (work / 'old.gpuaddon').write_bytes(old_addon)

    # 2. stage new V2 bundle + publish markers (both read "1\n")
    stage = work / 'stage'
    stage.mkdir()
    shutil.copytree(bundle_dir / 'NativeAdrenoMetalV2.bundle', stage / 'NativeAdrenoMetalV2.bundle')
    for marker in ('NativeAdrenoMetal.publish', 'NativeAdrenoMetalV2.publish'):
        (stage / marker).write_bytes(b'1\n')
    merged_addon = work / 'merged.gpuaddon'
    subprocess.run([sys.executable, str(ADDON_SCRIPT), str(work / 'old.gpuaddon'), str(merged_addon),
                    'GPUBundles', str(stage)], check=True)

    # 3. CDHashes: old V2 comes from old addon, new V2 from stage
    old_v2 = None
    blob = old_addon
    count = struct.unpack_from('<I', blob, 8)[0]
    at = 24
    import zlib
    for _ in range(count):
        nb, mode, size, packed = struct.unpack_from('<IIQQ', blob, at)
        at += 24
        name = blob[at:at + nb].split(b'\0', 1)[0].decode()
        at += (nb + 7) & ~7
        data = zlib.decompress(blob[at:at + packed])
        at += (packed + 7) & ~7
        if name.endswith('MacOS/NativeAdrenoMetalV2'):
            old_v2 = data
    if old_v2 is None:
        raise SystemExit('old V2 not found')
    old_hash = cdhash(old_v2)
    new_hash = cdhash((stage / 'NativeAdrenoMetalV2.bundle' / 'Contents' / 'MacOS' / 'NativeAdrenoMetalV2').read_bytes())
    print('old V2 CDHash', old_hash.hex(), 'new V2 CDHash', new_hash.hex())
    if old_tc.count(old_hash) != 1:
        raise SystemExit(f'old V2 CDHash occurs {old_tc.count(old_hash)} times in trust cache')
    # DarwinBoot ValidTrustCaches requires the 20-byte hashes inside every segment to
    # be strictly ascending. Replace the hash inside its own segment and re-sort that
    # segment (length and entry count unchanged).
    seg_count = struct.unpack_from('<I', old_tc, 0)[0]
    offsets = list(struct.unpack_from('<%dI' % seg_count, old_tc, 4))
    new_tc = None
    for idx, start in enumerate(offsets):
        end = offsets[idx + 1] if idx + 1 < seg_count else len(old_tc)
        entries = struct.unpack_from('<I', old_tc, start + 20)[0]
        if end - start != 24 + entries * 24:
            continue
        records = []
        hit = False
        for e in range(entries):
            rec = bytearray(old_tc[start + 24 + e * 24:start + 24 + e * 24 + 24])
            if bytes(rec[:20]) == old_hash:
                rec[:20] = new_hash
                hit = True
            records.append(bytes(rec))
        if hit:
            records.sort(key=lambda r: r[:20])
            if len({r[:20] for r in records}) != entries:
                raise SystemExit('duplicate CDHash after replacement')
            seg = old_tc[start:start + 24] + b''.join(records)
            new_tc = old_tc[:start] + seg + old_tc[end:]
            break
    if new_tc is None:
        raise SystemExit('old V2 CDHash not found in any trustcache segment')
    # Validate the way r16 DarwinBoot ValidTrustCaches does.
    vcount = struct.unpack_from('<I', new_tc, 0)[0]
    voffs = list(struct.unpack_from('<%dI' % vcount, new_tc, 4))
    if vcount == 0 or vcount > 128:
        raise SystemExit('trustcache count invalid')
    for idx, start in enumerate(voffs):
        end = voffs[idx + 1] if idx + 1 < vcount else len(new_tc)
        if start < 4 + vcount * 4 or start & 3 or end > len(new_tc) or end - start < 24 or struct.unpack_from('<I', new_tc, start)[0] != 2:
            raise SystemExit('trustcache segment header invalid')
        entries = struct.unpack_from('<I', new_tc, start + 20)[0]
        if entries > (end - start - 24) // 24 or end - start != 24 + entries * 24:
            raise SystemExit('trustcache segment entries invalid')
        prev = None
        for e in range(entries):
            h = new_tc[start + 24 + e * 24:start + 24 + e * 24 + 20]
            if new_tc[start + 24 + e * 24 + 20] < 1 or new_tc[start + 24 + e * 24 + 20] > 4:
                raise SystemExit('trustcache flag invalid')
            if prev is not None and not (prev < h):
                raise SystemExit('trustcache hashes not strictly ascending')
            prev = h
    (work / 'new.trustcache').write_bytes(new_tc)

    # 4. patch clean seeded payload: insert GpuAddon ADT + add addon + swap trustcache
    payload_out = OUT / f'payload-clean-addon-{args.tag}.img'
    shutil.copyfile(BASE_PAYLOAD, payload_out)
    fs = PyFatFS(str(BASE_PAYLOAD), read_only=True)
    adt = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
    fs.close()
    if struct.pack('<Q', 0x296d02a0) not in adt:
        raise SystemExit('base payload does not carry device seed')
    props, children = struct.unpack_from('<II', adt, 13044)
    if (props, children) != (4, 0):
        raise SystemExit(f'unexpected memory-map node at 13044: {props}/{children}')
    if adt[13256:13260] != struct.pack('<I', 1):
        raise SystemExit('unexpected next node')
    # GpuAddon property copied from the old ADT (name[32], len=16, 16 zero bytes)
    old_adt = fat_bytes(OLD_PAYLOAD, '/EFI/UniXNU/Payloads/kernel.macho.adt')
    gi = old_adt.find(b'GpuAddon\0')
    prop = old_adt[gi:gi + 52]
    if len(prop) != 52 or prop[:8] != b'GpuAddon' or prop[36:] != bytes(16):
        raise SystemExit('bad GpuAddon property in old ADT')
    adt2 = adt[:13044] + struct.pack('<I', 5) + adt[13048:13256] + prop + adt[13256:]
    if len(adt2) != len(adt) + 52:
        raise SystemExit('ADT insert length wrong')

    fs = PyFatFS(str(payload_out), read_only=False)
    for name, data in (('kernel.macho.gpuaddon', merged_addon.read_bytes()),
                       ('kernel.macho.trustcache', new_tc),
                       ('kernel.macho.adt', adt2)):
        p = '/EFI/UniXNU/Payloads/' + name
        if fs.exists(p):
            fs.remove(p)
        fs.writebytes(p, data)
        print('wrote', name, len(data))
    fs.close()

    # 5. verify payload + repack vendor_boot
    fs = PyFatFS(str(payload_out), read_only=True)
    files = fs.listdir('/EFI/UniXNU/Payloads')
    tc = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    adt_rb = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.adt')
    addon_rb = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.gpuaddon')
    fs.close()
    assert tc == new_tc and adt_rb == adt2 and addon_rb == merged_addon.read_bytes()
    assert tc.count(new_hash) == 1 and tc.count(old_hash) == 0
    assert adt_rb.find(b'GpuAddon\0') == 13256 and struct.unpack_from('<I', adt_rb, 13044)[0] == 5
    print('payload ok:', payload_out, hashlib.sha256(payload_out.read_bytes()).hexdigest()[:16], 'files', files)
    vb_out = OUT / f'vendor_boot-clean-addon-{args.tag}.img'
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'make_vendor_boot.py'), str(STOCK_VB),
                    str(payload_out), str(vb_out)], check=True)
    print('wrote', vb_out, hashlib.sha256(vb_out.read_bytes()).hexdigest()[:16])


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Build 7037a = 7035m payload (HAL + trustcache + addon + seed) with a new kernel
built from upstream TongHuaQWQ main (post-12-30 Wi-Fi Auto-Join / battery reconnect /
touch wake-stall / auth fixes), and updated boot args:

  - remove `offline-legacy-cpu-present=1` (upstream board.toml dropped it for 16K room)
  - keep `-v -uketextconsole`, `gpu-metal=2`, `gpu-bundle-system=0`, `exec-log=1`,
    `bluetooth=1`, `uke-sensors=0`, `touch-hid=1`
  - append `acm=3 sep=3` (GUI auth path; install uke-sep-tool + com.uke.sep-sync after boot)

The ADT (unique-chip-id 0x296d02a0 + GpuAddon), vroot, trustcache, gpuaddon (GPU V2 +
ShengAudio HAL), and scratch-data.img are preserved, mirroring UniXNU Updater's
"replace kernel in healthy vendor_boot" daily-update contract.

Does not flash or reboot. Usage:
  python make_7036a_upstream_kernel.py [KERNEL_MACHO]
Default KERNEL_MACHO = D:\\mipad\\artifacts\\upstream-kernel-52761672662\\kernel.macho
(upstream build-kernel-linux run 52761672662, head f4b3c859, 2026-12-30; latest
default-kernel commit before OTA-only changes).
"""
import hashlib
import json
import lzma
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, r'C:\Users\kings\AppData\Local\Programs\Python\Python313\Lib\site-packages')
from pyfatfs.PyFatFS import PyFatFS

ROOT = Path(r'D:\mipad')
OUT = ROOT / 'build' / 'images-clean'
STOCK_VB = Path(r'D:\uke-dump\stock\vendor_boot_a.img')
SEAL = ROOT / 'gh-repos' / 'UniXNU-core' / 'scripts' / 'seal-source-crypto-kernel.py'
MAKE_VB = ROOT / 'tools' / 'make_vendor_boot.py'
BASE_PAYLOAD = OUT / 'payload-clean-addon-7035m.img'
DEFAULT_KERNEL = ROOT / 'artifacts' / 'camera-kernel-52972024466' / 'kernel.macho'
TAG = '7037a'
DST = OUT / f'payload-clean-addon-{TAG}.img'
VB = OUT / f'vendor_boot-clean-addon-{TAG}.img'


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha_bytes(Path(p).read_bytes())


def main():
    kernel_src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_KERNEL
    if not kernel_src.exists():
        raise SystemExit(f'missing kernel: {kernel_src}')
    if not BASE_PAYLOAD.exists():
        raise SystemExit(f'missing base payload: {BASE_PAYLOAD}')

    # --- read base payload TOML and derive args ---
    fs = PyFatFS(str(BASE_PAYLOAD), read_only=True)
    toml = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
    old_trust = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    fs.close()
    m = re.search(r'args = "([^"]*)"', toml)
    if not m:
        raise SystemExit('args not found in base TOML')
    old_args = m.group(1)
    assert ' offline-legacy-cpu-present=1' in old_args
    assert ' acm=3' not in old_args and ' sep=3' not in old_args
    args = old_args.replace(' offline-legacy-cpu-present=1', '') + ' acm=3 sep=3'
    if len(args) > 1023:
        raise SystemExit(f'args too long: {len(args)}')
    print(f'args: {len(old_args)} -> {len(args)} bytes')

    # --- seal kernel with our final boot args + generate crypto-hmac.json ---
    tmp = Path(tempfile.mkdtemp(prefix='uke7037a-'))
    try:
        k = tmp / 'kernel.macho'
        shutil.copyfile(kernel_src, k)
        env = dict(os.environ, UNIXNU_XNU_ARCH='arm64e')
        r = subprocess.run([sys.executable, str(SEAL), str(k), '--kernel-args', args],
                           cwd=str(SEAL.parent), env=env, capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stderr)
            raise SystemExit(f'seal failed rc={r.returncode}')
        hmac_path = tmp / 'kernel.macho.crypto-hmac.json'
        if not hmac_path.exists():
            raise SystemExit('seal script did not write crypto-hmac json')
        raw = k.read_bytes()
        hmac_json = hmac_path.read_bytes()
        hmac = json.loads(hmac_json)
        if hmac['kernel_sha256'] != sha_bytes(raw):
            raise SystemExit('sealed kernel hash != hmac json kernel_sha256')

        # --- LZMA exactly like unixnu/payload.py: FORMAT_ALONE preset 6 + real size @5:13 ---
        blob = bytearray(lzma.compress(raw, format=lzma.FORMAT_ALONE, preset=6))
        blob[5:13] = struct.pack('<Q', len(raw))
        print(f'kernel {len(raw)} -> lzma {len(blob)} bytes (old lzma from payload below)')

        # --- edit payload ---
        shutil.copyfile(BASE_PAYLOAD, DST)
        fs = PyFatFS(str(DST), read_only=False)
        old_lz = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.lzma')
        print(f'old lzma {len(old_lz)} bytes; delta {len(blob) - len(old_lz):+d}')
        for path, data in [
            ('/EFI/UniXNU/Payloads/kernel.macho.lzma', bytes(blob)),
            ('/EFI/UniXNU/Payloads/kernel.macho.crypto-hmac.json', hmac_json),
            ('/EFI/UniXNU/unixnu.toml', toml[:m.start(1)].encode() + args.encode() + toml[m.end(1):].encode()),
        ]:
            fs.remove(path)
            fs.writebytes(path, data)
        fs.close()

        # --- verify round-trip ---
        fs = PyFatFS(str(DST), read_only=True)
        t2 = fs.readbytes('/EFI/UniXNU/unixnu.toml').decode()
        lz2 = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.lzma')
        hj2 = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.crypto-hmac.json')
        trust2 = fs.readbytes('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
        fs.close()
        m2 = re.search(r'args = "([^"]*)"', t2)
        if not m2 or m2.group(1) != args or args not in t2:
            raise SystemExit('TOML round-trip args mismatch')
        dec = bytearray(lz2)
        dec[5:13] = b'\xff' * 8
        k2 = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(bytes(dec))
        if sha_bytes(k2) != sha_bytes(raw):
            raise SystemExit('LZMA round-trip kernel mismatch')
        if json.loads(hj2)['kernel_sha256'] != sha_bytes(raw):
            raise SystemExit('hmac json round-trip mismatch')
        if trust2 != old_trust:
            raise SystemExit('trustcache changed unexpectedly')

        # --- repack vendor_boot ---
        subprocess.run([sys.executable, str(MAKE_VB), str(STOCK_VB), str(DST), str(VB)],
                       check=True, stdout=subprocess.DEVNULL)

        rep = {
            'tag': TAG,
            'base_payload': str(BASE_PAYLOAD),
            'kernel_source': str(kernel_src),
            'kernel_source_sha256': sha_file(kernel_src),
            'kernel_sha256': sha_bytes(raw),
            'kernel_bytes': len(raw),
            'kernel_lzma_bytes': len(blob),
            'kernel_crypto_hmac': hmac,
            'args': args,
            'args_bytes': len(args),
            'trustcache_sha256': sha_bytes(trust2),
            'trustcache_bytes': len(trust2),
            'payload_sha256': sha_file(DST),
            'vendor_boot_sha256': sha_file(VB),
            'payload_bytes': DST.stat().st_size,
            'vendor_boot_bytes': VB.stat().st_size,
            'note': '7035m payload + camera-bringup kernel (run 52972024466, branch camera-bringup @255bb70); ADT/vroot/gpuaddon(HAL)/trustcache/seed preserved; args identical to 7036a (+acm=3 sep=3, -offline-legacy-cpu-present); no data-reset; adds opt-in OV13B10 Stage 1 camera sysctls',
        }
        (OUT / f'candidate-{TAG}-report.json').write_text(json.dumps(rep, indent=2) + '\n')
        print(json.dumps({k: rep[k] for k in ('tag', 'kernel_sha256', 'kernel_lzma_bytes', 'args_bytes', 'payload_sha256', 'vendor_boot_sha256')}, indent=2))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()

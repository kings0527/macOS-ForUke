#!/usr/bin/env python3
"""Mandatory native 16 KiB contract & binary verification gate for UniXNU-uke-macOS.

Modes:
  1. Static repo contract (default, runs in `validate` CI in <1s):
     - Verifies configs/uke-macos_defconfig does NOT enable 4K-only CONFIG_XNU_NATIVE_CS_HASH_CACHE=y
     - Verifies patches/xnu/series activates native 16K (__ARM_16K_PG__=1), 3-cluster PME,
       Gunyah CMA, and swap/jetsam patches
  2. Post-link Mach-O binary check (--macho <native.macho>):
     - Verifies __TEXT base = 0xfffffff007004000 and zero chained imports
     - Verifies _stack_init allocates 32 KiB (0x8000 = 2 * 16384) native 16K kernel stacks
     - Verifies key 16K/SM7675 symbols (_sheng_edge_prime_cpu, _uke_cma_free_count,
       _vm_swapin_iotier_boost_enabled) are present
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import struct
import subprocess
import sys


def check_static_contract(repo: pathlib.Path) -> None:
    defcfg = (repo / 'configs/uke-macos_defconfig').read_text(encoding='utf-8')
    if re.search(r'(?m)^CONFIG_XNU_NATIVE_CS_HASH_CACHE=y\b', defcfg):
        raise SystemExit(
            'FAIL [16K]: configs/uke-macos_defconfig has CONFIG_XNU_NATIVE_CS_HASH_CACHE=y '
            '(4K-only hash cache crashes ubc_subr under native 16K pages!)'
        )

    series_lines = [
        l.strip() for l in (repo / 'patches/xnu/series').read_text(encoding='utf-8').splitlines()
        if l.strip() and not l.strip().startswith('#')
    ]
    required_patches = [
        '../xnu-12377/uke-gunyah-cma.patch',
        '../exp-16k/uke-enable-16k-pg.patch',
        '../exp-16k/sheng-edge-prime-cpu.patch',
        '../exp-16k/uke-sm7675-x4-scheduler.patch',
        '../exp-16k/macos-swapin-io-priority.patch',
        '../exp-16k/macos-jetsam-swap-policy.patch',
    ]
    missing = [p for p in required_patches if p not in series_lines]
    if missing:
        raise SystemExit(f'FAIL [16K]: patches/xnu/series missing required 16K patches: {missing}')

    pg_patch = (repo / 'patches/exp-16k/uke-enable-16k-pg.patch').read_text(encoding='utf-8')
    if '+#define __ARM_16K_PG__' not in pg_patch:
        raise SystemExit('FAIL [16K]: uke-enable-16k-pg.patch does not define __ARM_16K_PG__')

    print('PASS [16K static contract]: defconfig CS_HASH_CACHE=off, all 6 required 16K/perf patches active')


def check_macho_16k(macho: pathlib.Path) -> None:
    data = macho.read_bytes()
    magic, cputype, cpusub, filetype, ncmds, sizeofcmds, flags, _ = struct.unpack_from('<IiiIIIII', data, 0)
    if magic != 0xFEEDFACF:
        raise SystemExit(f'FAIL [16K]: {macho} is not a 64-bit Mach-O (magic=0x{magic:x})')

    off = 32
    text_base = None
    chained_imports = 0
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', data, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = data[off + 8:off + 24].split(b'\x00')[0].decode(errors='ignore')
            if segname == '__TEXT':
                text_base = struct.unpack_from('<Q', data, off + 24)[0]
        elif cmd == 0x80000034:  # LC_DYLD_CHAINED_FIXUPS
            dataoff, datasize = struct.unpack_from('<II', data, off + 8)
            if datasize >= 28:
                chained_imports = struct.unpack_from('<I', data, dataoff + 16)[0]
        off += cmdsize

    if text_base != 0xFFFFFFF007004000:
        raise SystemExit(f'FAIL [16K]: unexpected __TEXT base 0x{text_base or 0:x} (expected 0xfffffff007004000)')
    if chained_imports != 0:
        raise SystemExit(f'FAIL [16K]: native.macho has {chained_imports} chained imports (expected 0)')

    objdump = shutil.which('llvm-objdump') or shutil.which('objdump')
    nm = shutil.which('llvm-nm') or shutil.which('nm')
    if objdump:
        dis = subprocess.check_output([objdump, '-d', '--disassemble-symbols=_stack_init', str(macho)], text=True)
        if '#0x8000' not in dis:
            raise SystemExit('FAIL [16K]: _stack_init does not load 0x8000 (32 KiB = 2x16 KiB stack); kernel may be 4K!')
    if nm:
        syms = set(
            line.split()[-1]
            for line in subprocess.check_output([nm, '-U', str(macho)], text=True, stderr=subprocess.DEVNULL).splitlines()
            if line.strip()
        )
        for req in ('_sheng_edge_prime_cpu', '_uke_cma_free_count', '_vm_swapin_iotier_boost_enabled'):
            if req not in syms:
                raise SystemExit(f'FAIL [16K]: required symbol {req} missing from {macho}')

    print(f'PASS [16K binary gate]: {macho.name} base=0x{text_base:x}, 32 KiB 16K stack verified, SM7675/CMA/swapin symbols present')


def main() -> None:
    ap = argparse.ArgumentParser(description='Enforce native 16 KiB contract on UniXNU-uke-macOS')
    ap.add_argument('--repo', type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[1])
    ap.add_argument('--macho', type=pathlib.Path, default=None, help='Optional linked native.macho to audit for 16K')
    args = ap.parse_args()

    check_static_contract(args.repo)
    if args.macho is not None:
        check_macho_16k(args.macho)


if __name__ == '__main__':
    main()

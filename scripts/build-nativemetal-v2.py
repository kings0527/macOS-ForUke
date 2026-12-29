#!/usr/bin/env python3
"""Build NativeAdrenoMetalV2.bundle (arm64e-apple-macos15.0) on macOS CI runners
from TongHuaQWQ/NativeMetal + pinned Mesa (manifests/mesa_pin.json)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

BUNDLE = 'NativeAdrenoMetalV2'
IDENTIFIER = 'org.unixnu.NativeAdrenoMetalV2'
TARGET_TRIPLE = 'arm64e-apple-macos15.0'

MESA_LIBS = (
    'freedreno/ir3/libfreedreno_ir3.a',
    'freedreno/isa/libir3encode.a',
    'freedreno/isa/libir3decode.a',
    'freedreno/common/libfreedreno_common.a',
    'compiler/nir/libnir.a',
    'compiler/isaspec/libisaspec.a',
    'compiler/libcompiler.a',
    'util/libmesa_util.a',
    'c11/impl/libmesa_util_c11.a',
    'util/libmesa_util_simd.a',
    'util/blake3/libblake3.a',
)

PAC_SYMBOLS = (
    'pthread_create', '_tlv_atexit', 'atexit', '__cxa_atexit',
    '_dyld_register_func_for_add_image', '_Unwind_Backtrace', 'dlsym',
)


def run(*args, **kwargs):
    cmd = [str(a) for a in args]
    print('+', ' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True, **kwargs)


def read(*args):
    return subprocess.check_output([str(a) for a in args], text=True).strip()


def find_tool(name: str, fallback: str | None = None) -> str:
    p = shutil.which(name)
    if p:
        return p
    if fallback:
        p = shutil.which(fallback)
        if p:
            return p
    raise SystemExit(f'Missing required tool: {name}')


def main() -> None:
    ap = argparse.ArgumentParser(description='Build NativeAdrenoMetalV2.bundle on macOS')
    ap.add_argument('--source', required=True, type=Path, help='NativeMetal checkout directory')
    ap.add_argument('--mesa', required=True, type=Path, help='Pinned Mesa checkout directory')
    ap.add_argument('--mesa-build', required=True, type=Path, help='Mesa meson build directory')
    ap.add_argument('--output', required=True, type=Path, help='Output directory')
    ap.add_argument('--pac-rewriter', type=Path, default=Path(__file__).resolve().parent / 'rust-pac-rewrite.py')
    ap.add_argument('--sdk', type=Path, default=None, help='macOS SDK path (default: xcrun --sdk macosx --show-sdk-path)')
    args = ap.parse_args()

    source = args.source.resolve()
    mesa_src = args.mesa.resolve()
    mesa_build = args.mesa_build.resolve()
    output = args.output.resolve()
    pac_py = args.pac_rewriter.resolve()
    sdk = args.sdk.resolve() if args.sdk else Path(read('xcrun', '--sdk', 'macosx', '--show-sdk-path'))

    assert source.is_dir(), f'Missing NativeMetal source: {source}'
    assert mesa_src.is_dir(), f'Missing Mesa source: {mesa_src}'
    assert pac_py.is_file(), f'Missing PAC rewriter: {pac_py}'
    assert sdk.is_dir(), f'Missing macOS SDK: {sdk}'

    clang = read('xcrun', '--find', 'clang')
    clangxx = read('xcrun', '--find', 'clang++')
    ar = read('xcrun', '--find', 'ar')
    strip = read('xcrun', '--find', 'strip')
    objcopy = find_tool('llvm-objcopy')
    meson = find_tool('meson')
    ninja = find_tool('ninja')

    # 1. Ensure ir3_sched_set_tight_sy_cap hook is present in pinned Mesa
    sched_c = mesa_src / 'src/freedreno/ir3/ir3_sched.c'
    sc = sched_c.read_text(encoding='utf-8')
    if 'ir3_sched_set_tight_sy_cap' not in sc:
        hook = (
            'static _Thread_local int nm_tight_sy_cap = 0;\n'
            'void ir3_sched_set_tight_sy_cap(int cap);\n'
            'void ir3_sched_set_tight_sy_cap(int cap) { nm_tight_sy_cap = cap; }\n'
        )
        assert '#include "ir3.h"' in sc, 'ir3.h anchor missing in ir3_sched.c'
        sc = sc.replace('#include "ir3.h"', '#include "ir3.h"\n' + hook, 1)
        sched_c.write_text(sc, encoding='utf-8')
        print('Patched mesa src/freedreno/ir3/ir3_sched.c', flush=True)

    # 2. Configure & build 11 Mesa static libraries
    flags = ['-target', TARGET_TRIPLE, '-isysroot', str(sdk), '-fstack-protector-strong']
    cross = mesa_build.with_suffix('.cross')
    cross.parent.mkdir(parents=True, exist_ok=True)
    cross.write_text(
        f"[binaries]\nc = {clang!r}\ncpp = {clangxx!r}\nobjc = {clang!r}\n"
        f"ar = {ar!r}\nstrip = {strip!r}\npkg-config = '/usr/bin/false'\n"
        "[host_machine]\nsystem = 'darwin'\ncpu_family = 'aarch64'\ncpu = 'arm64'\nendian = 'little'\n"
        "[properties]\nneeds_exe_wrapper = true\n[built-in options]\n"
        f"c_args = {[*flags, '-D_DARWIN_C_SOURCE', '-DHAVE_DLFCN_H=1']!r}\n"
        f"cpp_args = {flags!r}\nobjc_args = {flags!r}\n"
        + ''.join(f"{lang}_link_args = {flags!r}\n" for lang in ('c', 'cpp', 'objc')),
        encoding='utf-8',
    )
    if not (mesa_build / 'build.ninja').exists():
        run(
            meson, 'setup', mesa_build, mesa_src, '--wrap-mode=nodownload',
            '--cross-file', cross, '-Db_ndebug=true',
            '-Dgallium-drivers=', '-Dvulkan-drivers=freedreno', '-Dfreedreno-kmds=kgsl', '-Dtools=freedreno',
            '-Dplatforms=macos', '-Dglx=disabled', '-Degl=disabled', '-Dgbm=disabled',
            '-Dopengl=false', '-Dgles1=disabled', '-Dgles2=disabled', '-Dllvm=disabled',
            '-Dlibunwind=disabled', '-Dshared-glapi=disabled', '-Dxmlconfig=disabled',
            '-Dshader-cache=disabled', '-Dbuild-tests=false', '-Dvideo-codecs=', '-Dvulkan-layers=',
        )
    run(ninja, '-C', mesa_build, *(f'src/{name}' for name in MESA_LIBS))
    libs = [mesa_build / 'src' / name for name in MESA_LIBS]

    # 3. Compile NativeMetal C++ & ObjC++ sources
    output.mkdir(parents=True, exist_ok=True)
    bundle = output / f'{BUNDLE}.bundle'
    contents = bundle / 'Contents'
    macos_dir = contents / 'MacOS'
    res_dir = contents / 'Resources'
    macos_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    compiler = source / 'cpp/air-to-nir'
    pm4 = source / 'cpp/pm4-a740'
    frontend = source / 'objc' / BUNDLE
    target = ['-target', TARGET_TRIPLE]
    base = [*target, '-isysroot', str(sdk), '-O2', '-fstack-protector-strong']
    local_includes = [
        '-I', source / 'schema/include', '-I', compiler / 'include', '-I', pm4 / 'include',
        '-I', pm4 / 'third_party/mesa-registers/generated',
    ]
    mesa_includes = []
    for parent, paths in (
        (mesa_src, ('include', 'src', 'src/compiler', 'src/compiler/nir', 'src/freedreno',
                    'src/freedreno/common', 'src/freedreno/ir3')),
        (mesa_build, ('src', 'src/compiler', 'src/compiler/nir', 'src/freedreno/ir3', 'src/freedreno/isa')),
    ):
        for path in paths:
            mesa_includes.extend(('-isystem', parent / path))
    air_flags = [
        '-DNM_AIR_HAS_MESA=1', '-DNDEBUG', '-DUTIL_ARCH_LITTLE_ENDIAN=1', '-DUTIL_ARCH_BIG_ENDIAN=0',
        '-DHAVE_PTHREAD=1', '-DHAVE_TIMESPEC_GET=1', '-DHAVE_STRUCT_TIMESPEC=1', *mesa_includes,
    ]
    frontend_flags = ['-fobjc-arc', '-Wno-deprecated-declarations']
    files = [
        *((path, air_flags) for path in sorted((compiler / 'src').glob('*.cpp'))),
        *((path, []) for path in sorted((pm4 / 'src').glob('*.cpp'))),
        (frontend / f'{BUNDLE}.mm', frontend_flags),
    ]

    def compile_source(entry):
        path, fl = entry
        obj = output / f'{path.stem}.o'
        run(clangxx, *base, '-std=c++20', *local_includes, *fl, '-c', path, '-o', obj)
        return obj

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as ex:
        objects = list(ex.map(compile_source, files))

    boundary = output / 'RustPacBoundary.o'
    run(clang, *base, '-std=c11', '-c', frontend / 'RustPacBoundary.c', '-o', boundary)

    # 4. Build Rust native-metal-v2-ffi staticlib for arm64e-apple-darwin
    target_dir = output / 'cargo'
    rust_env = dict(
        os.environ,
        RUSTC_BOOTSTRAP='1',
        MACOSX_DEPLOYMENT_TARGET='15.0',
        SDKROOT=str(sdk),
        CC_arm64e_apple_darwin=clang,
        CFLAGS_arm64e_apple_darwin=f'-target {TARGET_TRIPLE} -isysroot {sdk}',
        AR_arm64e_apple_darwin=ar,
    )
    run(
        'cargo', '-Z', 'build-std=std,panic_unwind', 'build', '--locked',
        '--target', 'arm64e-apple-darwin', '--target-dir', target_dir, '--release',
        '-p', 'native-metal-v2-ffi', cwd=source, env=rust_env,
    )
    raw_archive = target_dir / 'arm64e-apple-darwin/release/libnative_metal_v2_ffi.a'
    archive = output / 'libnative_metal_v2_ffi_pac.a'
    renames = [f'--redefine-sym=_{s}=_nmb_pac_{s.lstrip("_")}' for s in PAC_SYMBOLS]
    run(objcopy, *renames, raw_archive, archive)

    # 5. Link arm64e Mach-O bundle with native Apple ld
    executable = macos_dir / BUNDLE
    linkmap = output / f'{BUNDLE}.map'
    iogpu = ('-framework', 'IOGPU') if (sdk / 'System/Library/PrivateFrameworks/IOGPU.framework').exists() else ()
    run(
        clangxx, *target, '-isysroot', str(sdk), '-bundle',
        *objects, boundary, archive, *libs,
        '-Wl,-dead_strip', '-Wl,-fixup_chains', f'-Wl,-map,{linkmap}', '-lobjc', '-lz',
        '-F', sdk / 'System/Library/PrivateFrameworks',
        '-framework', 'Foundation', '-framework', 'Metal', '-framework', 'IOSurface',
        '-framework', 'IOKit', *iogpu, '-o', executable,
    )

    # 6. Rewrite Rust PAC indirect calls + strip
    run(sys.executable, pac_py, executable, linkmap, archive.name)
    run(strip, '-x', executable)

    # 7. Bundle metadata
    pin = json.loads((source / 'manifests/mesa_pin.json').read_text(encoding='utf-8'))
    (contents / 'Info.plist').write_bytes(plistlib.dumps({
        'CFBundleIdentifier': IDENTIFIER,
        'CFBundleExecutable': BUNDLE,
        'CFBundlePackageType': 'BNDL',
        'CFBundleVersion': '1',
        'CFBundleShortVersionString': '1',
        'LSMinimumSystemVersion': '15.0',
        'NSPrincipalClass': 'NativeAdrenoMetalDevice',
    }))
    identity = {
        'native_metal_commit': read('git', '-C', source, 'rev-parse', 'HEAD'),
        'mesa_commit': pin['mesa_commit'],
        'chip_id': '0x43030b00',
        'target': TARGET_TRIPLE,
        'rust_toolchain': read('rustc', '--version'),
    }
    (res_dir / 'gpu-build.json').write_text(json.dumps(identity, indent=2) + '\n', encoding='utf-8')
    # 8. Sign the complete bundle, after Info.plist and Resources exist: the bundle signature seals
    # them through CodeResources. Signing the executable alone before the metadata is written left
    # `codesign --verify --strict` failing in build-boot-runtime.py's addon_hashes with
    # "a sealed resource is missing or invalid". The 4 KiB CodeDirectory is the page size the
    # owner trust cache and AMFI expect for this arm64e bundle.
    run('codesign', '--force', '--sign', '-', '--pagesize', '4096', '--identifier', IDENTIFIER, str(bundle))
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    (output / f'{BUNDLE}.sha256').write_text(f'{digest}  {BUNDLE}.bundle/Contents/MacOS/{BUNDLE}\n', encoding='utf-8')
    print(f'\n[OK] Built {executable} ({executable.stat().st_size} B) sha256={digest}', flush=True)


if __name__ == '__main__':
    main()

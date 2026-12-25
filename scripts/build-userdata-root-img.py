#!/usr/bin/env python3
"""Build the raw SHNGROOT userdata image for this uke unit from the macOS 27.3 IPSW.

What it does (all on macOS, in the CI job):
  1. for every window of board.toml [userdata] (OS, SystemOS, App) finds the extracted IPSW
     member in <core>/out/ipsw/<build>/ (decrypting .aea first with unixnu.ipsw.decrypt_aea);
  2. computes the per-4KiB-block SHA-256 table (<window>.vroot) of each disk image, i.e. the
     hashes.bin the owner signed header binds (header[88:120] is SHA-256 of the table), and
     refuses to continue unless the image digest, block count and table digest equal the
     committed scripts/policies/<build>/<window>/{manifest.header.bin,verification.json};
  3. writes the tables to <tree>/scripts/policies/<build>/<window>/hashes.bin where
     `unixnu userdata` reads them ([userdata] objects, {tree} placeholder);
  4. assembles the raw userdata image exactly as scripts/unixnu/userdata.py does:

        0x000000  4096-byte manifest block: "SHNGROOT", u32 version=2, u32 count,
                  u64 image_bytes, then `count` entries of 128 bytes
                  {char name[32], u64 offset, u64 size, u32 block_size, u32 flags,
                   u8 sha256[32], 40 reserved}; bytes 4064..4096 = SHA-256 of bytes 0..4064
        0x100000  windows OS, SystemOS, App (block_size 512, flags 1), each 1 MiB aligned
        ....      objects OS.vroot, SystemOS.vroot, App.vroot (block_size 4096, flags 3)

     and writes a report next to it.

The image is not flashed here. Usage:
  python3 scripts/build-userdata-root-img.py --core UniXNU --device . --output build/userdata-root/userdata-root.img
"""
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tomllib
from pathlib import Path

MIB = 1024 * 1024
PAGE = 4096


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(8 * MIB), b''):
            digest.update(chunk)
    return digest.hexdigest()


def parse_header(header):
    if header[:8] != b'VROOT01\0':
        raise SystemExit('not a VROOT01 header')
    version, header_bytes, block_bytes, flags = struct.unpack_from('<4I', header, 8)
    image_bytes, count = struct.unpack_from('<2Q', header, 24)
    uuid_bytes = header[40:56]
    image_sha = header[56:88].hex()
    table_sha = header[88:120].hex()
    anchor_sha = header[120:152].hex()
    generation = struct.unpack_from('<Q', header, 152)[0]
    if header_bytes != 160 or block_bytes != PAGE or flags != 0:
        raise SystemExit(f'unexpected header fields: header={header_bytes} block={block_bytes} flags={flags}')
    return dict(version=version, image_bytes=image_bytes, count=count, uuid=uuid_bytes, image_sha=image_sha,
                table_sha=table_sha, anchor_sha=anchor_sha, generation=generation)


def components_to_plain(cache):
    """component -> plain disk image path, from the extraction records the ipsw step left behind."""
    mapping = {}
    for record in cache.glob('*.json'):
        try:
            data = json.loads(record.read_text())
        except Exception:
            continue
        member = data.get('member')
        component = data.get('component')
        if not member or not component:
            continue
        # `member` is the path inside the IPSW (it may contain directories); the extracted file
        # lives flat in the cache under its basename (Ipsw.extract: destination = cache / Path(name).name).
        base = Path(member).name
        archive = cache / base
        plain = cache / (base[:-4] if base.endswith('.aea') else base)
        mapping.setdefault(component, {'member': member, 'archive': archive, 'plain': plain, 'record': record})
    return mapping


def hdiutil_raw(plain, size):
    """Raw disk bytes of an attached image, as unixnu.userdata.disk_blocks reads them."""
    out = subprocess.run(['hdiutil', 'attach', '-nomount', '-readonly', '-noverify', '-noautofsck', str(plain)],
                         capture_output=True, text=True, check=True).stdout
    device = None
    for line in out.splitlines():
        if line.startswith('/dev/disk'):
            device = line.split()[0]
            break
    if not device:
        raise SystemExit(f'could not attach {plain}')
    raw = device.replace('/dev/disk', '/dev/rdisk')
    try:
        with open(raw, 'rb', buffering=0) as handle:
            while True:
                data = handle.read(8 * MIB)
                if not data:
                    break
                yield data
    finally:
        subprocess.run(['hdiutil', 'detach', device], capture_output=True)


def digest_stream(chunks, block=4096):
    """Yield (sha256 of every block, sha256 of whole image) for a stream of chunks."""
    image_hash = hashlib.sha256()
    pending = b''
    blocks = []
    total = 0
    for chunk in chunks:
        image_hash.update(chunk)
        total += len(chunk)
        pending += chunk
        while len(pending) >= block:
            blocks.append(hashlib.sha256(pending[:block]).digest())
            pending = pending[block:]
    if pending:
        blocks.append(hashlib.sha256(pending).digest())
    return blocks, image_hash.hexdigest(), total


def file_chunks(path):
    with open(path, 'rb', buffering=0) as handle:
        while True:
            data = handle.read(8 * MIB)
            if not data:
                break
            yield data


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--core', type=Path, required=True, help='UniXNU checkout (contains unixnu, out/, build/)')
    parser.add_argument('--device', type=Path, required=True, help='this device repository')
    parser.add_argument('--output', type=Path, default=None)
    parser.add_argument('--cache', type=Path, default=None, help='IPSW extraction cache (default <core>/out/ipsw/<build>)')
    args = parser.parse_args()
    core = args.core.resolve()
    device = args.device.resolve()
    board = tomllib.loads((device / 'board.toml').read_text())
    build = board['ipsw']['build']
    cache = (args.cache or core / 'out/ipsw' / build).resolve()
    tree = core / 'out/uke' / 'macos-27.3-uke' / 'uke-macos' / 'tree'
    output = (args.output or core / 'build/userdata-root/userdata-root.img').resolve()
    sys.path.insert(0, str(core / 'scripts'))
    from unixnu.ipsw import decrypt_aea  # noqa: E402

    mapping = components_to_plain(cache)
    windows = board['userdata']['windows']
    tables = {}
    modes = {}
    layout = []
    for window in windows:
        component = window['component']
        name = window['name']
        if component not in mapping:
            raise SystemExit(f'{name}: component {component} was not extracted into {cache}; run the ipsw fetch step first')
        info = mapping[component]
        plain = info['plain']
        if not plain.is_file():
            print(f'{name}: decrypting {info["archive"].name}')
            plain = decrypt_aea(info['archive'])
        policies = device / 'scripts/policies' / build / name
        header = parse_header((policies / 'manifest.header.bin').read_bytes())
        trusted_key = (policies / 'trusted-key.bin').read_bytes()
        verification = json.loads((policies / 'verification.json').read_text())
        if hashlib.sha256(trusted_key).hexdigest() != header['anchor_sha'] or header['anchor_sha'] != verification['trusted_key_sha256']:
            raise SystemExit(f'{name}: trusted-key.bin does not match the signed header anchor')
        expected_bytes, expected_sha, expected_count = header['image_bytes'], header['image_sha'], header['count']
        if expected_bytes != verification['image_bytes'] or expected_bytes != verification['blocks_verified'] * PAGE:
            raise SystemExit(f'{name}: verification record and header disagree on the image size')

        blocks = None
        source = None
        # 1) a plain raw image: the file itself has the signed size and digest
        if plain.stat().st_size == expected_bytes:
            blocks, image_sha, total = digest_stream(file_chunks(plain))
            if image_sha == expected_sha and total == expected_bytes and len(blocks) == expected_count:
                source = 'file'
            else:
                blocks = None
        # 2) an attached disk image whose raw stream is the signed image
        if blocks is None:
            for attempt in ('rdisk',):
                blocks, image_sha, total = digest_stream(hdiutil_raw(plain, expected_bytes))
                if image_sha == expected_sha and total == expected_bytes and len(blocks) == expected_count:
                    source = 'hdiutil-raw'
                    break
                raise SystemExit(f'{name}: {plain} does not hash to the signed image ({image_sha} vs {expected_sha}, {total} B)')
        table = b''.join(blocks)
        table_sha = hashlib.sha256(table).hexdigest()
        if table_sha != header['table_sha']:
            raise SystemExit(f'{name}: block table SHA-256 {table_sha} != signed header table_hash {header["table_sha"]}')
        tables[name] = (table, expected_bytes, expected_sha, table_sha)
        modes[name] = source
        dest = tree / 'scripts/policies' / build / name / 'hashes.bin'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(table)
        print(f'{name}: {plain.name}: {len(blocks)} blocks, image {image_sha} ({source}), table {len(table)} bytes sha256 {table_sha} OK')

    # assemble SHNGROOT v2 byte-for-byte like scripts/unixnu/userdata.py
    cursor = MIB
    entries = []
    for window in windows:
        name = window['name']
        table, size, image_sha, table_sha = tables[name]
        layout.append((name, cursor, size, image_sha))
        cursor += (size + MIB - 1) // MIB * MIB
        tables[name] = (table, size, image_sha, table_sha)
    objects = []
    for window in windows:
        name = window['name'] + '.vroot'
        table, size, image_sha, table_sha = tables[window['name']]
        objects.append((name, cursor, len(table), table_sha))
        cursor += (len(table) + MIB - 1) // MIB * MIB
    total = cursor
    print(f'userdata image: {total} bytes ({total / 2**30:.2f} GiB), {len(layout)} windows, {len(objects)} objects')
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, 'wb') as out:
        out.truncate(total)
        for name, offset, size, image_sha in layout:
            plain = mapping[next(w['component'] for w in windows if w['name'] == name)]['plain']
            out.seek(offset)
            digest = hashlib.sha256()
            done = 0
            if modes[name] == 'file':
                chunks = file_chunks(plain)
            else:
                chunks = hdiutil_raw(plain, size)
            for chunk in chunks:
                if done + len(chunk) > size:
                    chunk = chunk[:size - done]
                if not chunk:
                    break
                digest.update(chunk)
                out.write(chunk)
                done += len(chunk)
                if done == size:
                    break
            if done != size or digest.hexdigest() != image_sha:
                raise SystemExit(f'{name}: copied stream does not match the verified image')
            entries.append((name, offset, size, digest.digest()))
            print(f'  window {name}: {size} bytes at {offset:#x}')
        for name, offset, size, table_sha in objects:
            digest = hashlib.sha256()
            out.seek(offset)
            # table bytes come from the verified table built above
            for wname, (table, _s, _i, _t) in tables.items():
                if wname + '.vroot' == name:
                    out.write(table)
                    digest.update(table)
                    break
            entries.append((name, offset, size, digest.digest()))
            print(f'  object {name}: {size} bytes at {offset:#x}')
        header = bytearray(PAGE)
        header[0:8] = b'SHNGROOT'
        struct.pack_into('<IIQ', header, 8, 2, len(entries), total)
        for index, (name, offset, size, digest) in enumerate(entries):
            block, flags = (512, 1) if index < len(layout) else (4096, 3)
            struct.pack_into('<32sQQII32s40s', header, 24 + 128 * index, name.encode(), offset, size, block, flags, digest, bytes(40))
        header[4064:4096] = hashlib.sha256(bytes(header[:4064])).digest()
        out.seek(0)
        out.write(header)
    partition_bytes = (board['userdata']['last_lba'] - board['userdata']['first_lba'] + 1) * board['userdata'].get('lba_bytes', 4096)
    report = {'image': str(output), 'image_bytes': total, 'image_sha256': sha256_file(output),
              'manifest_sha256': hashlib.sha256(bytes(header)).hexdigest(), 'partition_bytes': partition_bytes,
              'windows': [{'name': n, 'offset': o, 'size': s, 'sha256': d.hex()} for n, o, s, d in entries if not n.endswith('.vroot')],
              'objects': [{'name': n, 'offset': o, 'size': s, 'sha256': d.hex()} for n, o, s, d in entries if n.endswith('.vroot')],
              'tables': {n: {'bytes': len(t), 'sha256': tsha, 'signed_image_sha256': isha} for n, (t, _s, isha, tsha) in tables.items()}}
    if total > report['partition_bytes']:
        raise SystemExit(f'userdata image {total} exceeds the partition {report["partition_bytes"]}')
    report_path = output.with_suffix('.json')
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('image_bytes', 'image_sha256', 'manifest_sha256', 'partition_bytes')}, indent=2))
    print(f'report: {report_path}')


if __name__ == '__main__':
    main()

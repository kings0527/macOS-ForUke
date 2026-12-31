#!/usr/bin/env python3
"""Build vendor_boot_a.img for the macOS payload from the stock vendor_boot backup.

This mirrors `unixnu vendor_boot --stock STOCK --ramdisk payload.img` (unixnu/vendor_boot.py):
the stock vendor boot v4 image is parsed, only the vendor ramdisk bytes (and the header size /
table entries / AVB footer vbmeta offset) are rewritten. Everything else (dtb, bootconfig, vbmeta,
footer) is copied verbatim.

usage: make_vendor_boot.py STOCK_VENDOR_BOOT PAYLOAD_IMG OUTPUT_IMG
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

PAGE = 4096
VERSION = 4
HEADER_MAGIC = b'VNDRBOOT'
TABLE_OFFSET = 28 + 2048 + 4 + 16 + 8 + 8
FOOTER_MAGIC = b'AVBf'


def align(value, alignment=PAGE):
    return -(-value // alignment) * alignment


def parse(stock):
    data = stock
    if data[:8] != HEADER_MAGIC:
        raise SystemExit('not a vendor_boot image: header magic missing')
    version, page = struct.unpack_from('<2I', data, 8)
    if version != VERSION or page != PAGE:
        raise SystemExit(f'unexpected vendor_boot v{version} page {page}')
    ramdisk_size = struct.unpack_from('<I', data, 24)[0]
    ramdisk_address = struct.unpack_from('<I', data, 20)[0]
    dtb_size = struct.unpack_from('<I', data, 2100)[0]
    table_size, table_count, table_entry, bootconfig_size = struct.unpack_from('<4I', data, TABLE_OFFSET)
    dtb_start = align(PAGE + ramdisk_size)
    table_start = align(dtb_start + dtb_size)
    bootconfig_start = align(table_start + table_size)
    vbmeta_start = align(bootconfig_start + bootconfig_size)
    footer = data[-64:]
    vbmeta = b''
    if footer[:4] == FOOTER_MAGIC:
        vbmeta_offset, vbmeta_size = struct.unpack_from('>2Q', footer, 20)
        if vbmeta_offset + vbmeta_size > len(data):
            raise SystemExit('AVB footer points outside the image')
        vbmeta = data[vbmeta_offset:vbmeta_offset + vbmeta_size]
    return {'header': data[:PAGE], 'ramdisk': data[PAGE:PAGE + ramdisk_size], 'ramdisk_address': ramdisk_address,
            'dtb': data[dtb_start:dtb_start + dtb_size], 'table': bytearray(data[table_start:table_start + table_size]),
            'table_count': table_count, 'table_entry': table_entry,
            'bootconfig': data[bootconfig_start:bootconfig_start + bootconfig_size], 'vbmeta': vbmeta,
            'footer': footer, 'partition_bytes': len(data)}


def pack(parts, ramdisk, ramdisk_address=None):
    dtb_start = align(PAGE + len(ramdisk))
    table_start = align(dtb_start + len(parts['dtb']))
    bootconfig_start = align(table_start + len(parts['table']))
    vbmeta_start = align(bootconfig_start + len(parts['bootconfig']))
    total = vbmeta_start + len(parts['vbmeta'])
    if total > parts['partition_bytes']:
        raise SystemExit(f'image needs {total} bytes but the partition holds {parts["partition_bytes"]}')
    header = bytearray(parts['header'])
    struct.pack_into('<I', header, 24, len(ramdisk))
    address = parts['ramdisk_address'] if ramdisk_address is None else ramdisk_address
    struct.pack_into('<I', header, 20, address)
    table = bytearray(parts['table'])
    for index in range(parts['table_count']):
        struct.pack_into('<2I', table, index * parts['table_entry'], len(ramdisk), 0)
    image = bytearray(parts['partition_bytes'])
    image[0:PAGE] = header
    image[PAGE:PAGE + len(ramdisk)] = ramdisk
    image[dtb_start:dtb_start + len(parts['dtb'])] = parts['dtb']
    image[table_start:table_start + len(table)] = table
    image[bootconfig_start:bootconfig_start + len(parts['bootconfig'])] = parts['bootconfig']
    image[vbmeta_start:vbmeta_start + len(parts['vbmeta'])] = parts['vbmeta']
    if parts['vbmeta']:
        footer = bytearray(parts['footer'])
        struct.pack_into('>3Q', footer, 12, vbmeta_start, vbmeta_start, len(parts['vbmeta']))
        image[-64:] = footer
    return bytes(image), {'ramdisk_bytes': len(ramdisk), 'ramdisk_address': address, 'dtb_offset': dtb_start,
                          'table_offset': table_start, 'bootconfig_offset': bootconfig_start, 'vbmeta_offset': vbmeta_start}


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    stock, ramdisk_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    stock_bytes = stock.read_bytes()
    parts = parse(stock_bytes)
    # 1) the tool's own selftest: repacking with the stock ramdisk must reproduce the stock image byte for byte
    rebuilt, _ = pack(parts, parts['ramdisk'], parts['ramdisk_address'])
    if rebuilt != stock_bytes:
        raise SystemExit('repacking the stock ramdisk did not reproduce the stock image; layout assumption wrong')
    print(f'stock layout reproduced byte for byte ({len(stock_bytes)} B, dtb {len(parts["dtb"])} B, table {len(parts["table"])} B, '
          f'bootconfig {len(parts["bootconfig"])} B, vbmeta {len(parts["vbmeta"])} B)')
    ramdisk = ramdisk_path.read_bytes()
    image, report = pack(parts, ramdisk, None)
    out.write_bytes(image)
    report.update(image_sha256=hashlib.sha256(image).hexdigest(), image_bytes=len(image),
                  stock_sha256=hashlib.sha256(stock_bytes).hexdigest(), stock=str(stock), ramdisk=str(ramdisk_path),
                  ramdisk_sha256=hashlib.sha256(ramdisk).hexdigest())
    out.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    print(f'wrote {out} ({len(image)} bytes)')


if __name__ == '__main__':
    main()

